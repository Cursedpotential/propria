"""Read canonical normalized context after exact unit visibility checks.

Inputs: caller identity headers and exact unit/source/generation pins.
Outputs: native source, generation, ordered records or version-pinned original
bytes. Effects: existing hosted reads only; no parsing, schema, historical fallback,
standalone-dataset copy (retired, ADR-0101) or package-membership completion claim.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import json
import re
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import Annotated, Literal
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.background import BackgroundTask
from surrealdb import RecordID

from ..context.models import SourceVersion
from ..context.sources import PinnedSourceReader, SourceReadError
from ..context.store import ContextStoreError
from ..identity import Identity, caller_with_matter
from .synapse_activity import graph_session
from .unit_catalog import SCOPE, identity

router = APIRouter(prefix="/context/reader", tags=["canonical-context-reader"])
Caller = Annotated[Identity, Depends(caller_with_matter)]
Reference = Annotated[str, Query(min_length=1, max_length=512)]
OptionalReference = Annotated[str | None, Query(min_length=1, max_length=512)]


@dataclass(frozen=True)
class Selection:
    """Keep exact supplied source pins independently of server-owned authorization.

    Inputs: unit, occurrence, version and optional generation. Outputs: immutable
    selection. Effects: none; an omitted generation never means a guessed latest.
    """

    unit_id: str
    occurrence_id: str
    version_id: str
    generation_id: str | None
    p2_workflow_id: str | None = None

    def payload(self) -> dict:
        """Serialize the unchanged selection for response identity verification.

        Inputs: validated exact pins. Outputs: JSON selection. Effects: none;
        choose in every response to detect stale selection in asynchronous clients.
        """
        return {
            "unit_id": self.unit_id,
            "occurrence_id": self.occurrence_id,
            "version_id": self.version_id,
            "generation_id": self.generation_id,
        }


def selected(
    request: Request,
    unit_id: Reference,
    occurrence_id: Reference,
    version_id: Reference,
    generation_id: OptionalReference = None,
    p2_workflow_id: OptionalReference = None,
) -> Selection:
    """Validate reader pins without accepting caller-selected authorization scope.

    Inputs: source selection and request query. Outputs: exact selection.
    Effects: none; actor/matter/database/provider override parameters are rejected
    before hosted access.
    """
    forbidden = {
        "matter_id",
        "court_case_id",
        "subject",
        "actor",
        "actor_subject_uid",
        "scope",
        "namespace",
        "database",
        "source_ref",
        "provider_version_id",
    }
    if forbidden.intersection(request.query_params):
        raise HTTPException(422, "Reader authorization scope and provider pins are server-owned")
    for value in (unit_id, occurrence_id, version_id, generation_id):
        if value is not None and (not value.strip() or any(c in value for c in "\x00\r\n")):
            raise HTTPException(422, "Reader identities must be bounded nonblank references")
    if p2_workflow_id is not None and (
        generation_id is None or not re.fullmatch(r"package-process-[0-9a-f]{64}", p2_workflow_id)
    ):
        raise HTTPException(422, "A P2 reader requires an exact generation and package workflow")
    if p2_workflow_id is not None and (
        request.method != "GET" or not request.url.path.startswith("/api/context-reader/")
        or not getattr(request.state, "subject_uid", "")
    ):
        raise HTTPException(403, "P2 reader access requires a signed-in Workbench read")
    return Selection(unit_id, occurrence_id, version_id, generation_id, p2_workflow_id)


Selected = Annotated[Selection, Depends(selected)]


class AnnotationEdit(BaseModel):
    """Explicit display metadata for a pinned original, with an optimistic revision."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    expected_revision: int = Field(ge=0)
    title: str = Field(max_length=256)
    notes: str = Field(max_length=4000)


async def _annotation(store, matter: str, selection: Selection) -> dict:
    """Read the latest attributed annotation for this source version across parser generations."""
    key = identity([matter, selection.unit_id, selection.occurrence_id, selection.version_id])
    results = await store._query(
        "SELECT title, notes, revision, edited_at, edited_by FROM context_source_annotation "
        "WHERE source_key = $key ORDER BY revision DESC LIMIT 1;",
        {"key": key},
    )
    return results[0][0] if results[0] else {"title": "", "notes": "", "revision": 0}


async def _p2_draft_is_visible(store, matter: str, selection: Selection) -> bool:
    """Check the running workflow's current verified P2 member and its stored plan pins."""
    from temporalio.client import WorkflowExecutionStatus
    from temporalio.service import RPCError, RPCStatusCode

    from .unit_catalog import temporal_client

    try:
        async with asyncio.timeout(8):
            client = await temporal_client()
            handle = client.get_workflow_handle(selection.p2_workflow_id)
            run, progress = await asyncio.gather(handle.describe(), handle.query("progress"))
    except RPCError as exc:
        if exc.status == RPCStatusCode.NOT_FOUND:
            return False
        raise HTTPException(503, "P2 workflow verification is unavailable") from exc
    except TimeoutError as exc:
        raise HTTPException(503, "P2 workflow verification timed out") from exc
    if (
        run.status != WorkflowExecutionStatus.RUNNING
        or progress.get("package_id") != selection.unit_id
        or progress.get("state") != "running"
    ):
        return False
    members = [
        member for member in progress.get("members", [])
        if member.get("occurrence_id") == selection.occurrence_id
        and member.get("version_id") == selection.version_id
        and member.get("generation_id") == selection.generation_id
        and member.get("stage") == "awaiting_chunks"
        and member.get("pause") == "P2"
        and member.get("output_state") == "draft"
        and member.get("verify_result") == "verified"
    ]
    if len(members) != 1:
        return False
    member = members[0]
    plan_ref = re.fullmatch(r"package_chunk_plan:([a-f0-9]{64})", member.get("plan_ref") or "")
    if not plan_ref or not member.get("file_key"):
        return False
    rows = await store._query(
        "SELECT matter_id, package_id, file_key, generation_id, revision FROM ONLY $id;",
        {"id": RecordID("package_chunk_plan", plan_ref[1])},
    )
    expected = {
        "matter_id": matter,
        "package_id": selection.unit_id,
        "file_key": member["file_key"],
        "generation_id": selection.generation_id,
        "revision": member.get("plan_store_revision") or member.get("revision"),
    }
    return bool(rows and rows[0] and all(rows[0].get(key) == value for key, value in expected.items()))


async def _authorize(store, matter: str, selection: Selection) -> tuple[dict, list[dict]]:
    """Read the unit projection and the version entries that match the exact selection.

    Inputs: connected store, approved matter and selection. Outputs: projection and matching
    version entries. Effects: one read-only query; this grants visibility only and never asserts
    independent package-membership authority. The row is found by its key (scope, matter, unit).
    """
    key = identity([SCOPE, matter, selection.unit_id])
    results = await store._query(
        "SELECT payload_json, revision FROM ONLY $id;", {"id": RecordID("context_unit_catalog", key)}
    )
    row = results[0] if results else None
    if not row:
        raise HTTPException(404, "Selected source is unavailable in the active unit catalog")
    payload = json.loads(row["payload_json"])
    matches = []
    source_matches = []
    for entry in payload["versions"].values():
        coordinates = entry.get("selection", {})
        if any(
            coordinates.get(name) != expected
            for name, expected in (
                ("unit_id", selection.unit_id),
                ("occurrence_id", selection.occurrence_id),
                ("version_id", selection.version_id),
            )
        ):
            continue
        source_matches.append(entry)
        if (
            selection.generation_id is not None
            and coordinates.get("generation_id") != selection.generation_id
        ):
            continue
        matches.append(entry)
    if matches:
        return {"revision": row["revision"]}, matches
    if source_matches and selection.p2_workflow_id and await _p2_draft_is_visible(store, matter, selection):
        return {"revision": row["revision"], "review_state": "pending_p2"}, source_matches
    raise HTTPException(404, "Exact source selection is unavailable in the active unit catalog")


@asynccontextmanager
async def canonical_selection(
    subject: str,
    matter_id: str,
    unit_id: str,
    occurrence_id: str,
    version_id: str,
    generation_id: str | None = None,
    *,
    p2_workflow_id: str | None = None,
):
    """Open native context for a selection without reading historical stores.

    The standalone dataset store is retired (ADR-0101).

    Inputs: trusted subject/matter and exact reader selection. Outputs: existing
    store, native source and additive visibility receipt. Effects: hosted reads
    only; missing projection/source pins fail before any original object fetch.
    """
    values = (subject, matter_id, unit_id, occurrence_id, version_id)
    if generation_id is not None:
        values += (generation_id,)
    if any(
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 512
        or any(c in value for c in "\x00\r\n")
        for value in values
    ):
        raise HTTPException(
            422, "Canonical context authorization requires bounded exact identities"
        )
    selection = Selection(unit_id, occurrence_id, version_id, generation_id, p2_workflow_id)
    matter = matter_id
    cm = graph_session(subject)
    try:
        store, _, _ = await cm.__aenter__()
    except HTTPException:
        raise
    except (ContextStoreError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            503, "Canonical context or its visibility projection is unavailable"
        ) from exc
    except Exception as exc:
        raise HTTPException(503, "Hosted canonical context reader is unavailable") from exc
    try:
        try:
            projection, matches = await _authorize(store, matter, selection)
            source = await store.get_source(matter, selection.occurrence_id, selection.version_id)
            if source is None:
                raise HTTPException(404, "Exact canonical source occurrence/version is unavailable")
            if projection.get("review_state") and source.source_kind != "ai_conversation":
                raise HTTPException(404, "P2 review source is unavailable")
            native = source.model_dump(mode="json")
            missing = sorted(
                {name for entry in matches for name in entry.get("missing_metadata", [])}
            )
            members_declared = isinstance(source.metadata.get("members"), list)
            review_state = projection.get("review_state")
            metadata_states = (
                [review_state] if review_state
                else sorted({entry.get("metadata_state", "unknown") for entry in matches})
            )
            commits = set() if review_state else {entry.get("committed_by_decision") for entry in matches}
            envelope = {
                "scope": SCOPE,
                "selection": selection.payload(),
                "source": native,
                "catalog": {
                    "revision": projection["revision"],
                    "metadata_state": metadata_states[0] if len(metadata_states) == 1 else "mixed",
                    "committed_by_decision": next(iter(commits)) if len(commits) == 1 else None,
                    "metadata_states": metadata_states,
                    "missing_metadata": missing,
                    "membership_state": "declared_unverified" if members_declared else "unknown",
                    "membership_complete": None,
                    "projection_only": True,
                    **({"review_state": review_state} if review_state else {}),
                },
            }
        except HTTPException:
            raise
        except (ContextStoreError, ValueError, KeyError, TypeError) as exc:
            raise HTTPException(
                503, "Canonical context or its visibility projection is unavailable"
            ) from exc
        except Exception as exc:
            raise HTTPException(503, "Hosted canonical context reader is unavailable") from exc
        yield store, source, matches, envelope
    finally:
        await cm.__aexit__(None, None, None)


@asynccontextmanager
async def _request_selection(who: Identity, selection: Selection):
    subject, matter = who
    async with canonical_selection(
        subject,
        matter,
        selection.unit_id,
        selection.occurrence_id,
        selection.version_id,
        selection.generation_id,
        p2_workflow_id=selection.p2_workflow_id,
    ) as result:
        yield result


async def _generation(store, source: SourceVersion, selection: Selection) -> dict:
    """Read the exact parser generation, or answer 422/404 naming what is missing."""
    if selection.generation_id is None:
        raise HTTPException(422, "An exact generation_id is required")
    generation = await store.get_generation(
        source.matter_id, source.occurrence_id, source.version_id, selection.generation_id
    )
    if generation is None:
        raise HTTPException(404, "Exact canonical parser generation is unavailable")
    return generation.model_dump(mode="json")


@router.get("/source")
async def read_source(who: Caller, selection: Selected) -> dict:
    """Read one exact canonical source after the unit visibility lookup.

    Inputs: unit/occurrence/version and optional exact generation. Outputs: native
    SourceVersion plus selection/catalog receipt. Effects: hosted reads only;
    source access does not require parsing or complete package membership.
    """
    async with _request_selection(who, selection) as (store, source, _, envelope):
        return envelope | {"annotation": await _annotation(store, source.matter_id, selection)}


@router.patch("/source/annotation")
async def edit_annotation(request: Request, who: Caller, selection: Selected, body: AnnotationEdit) -> dict:
    """Append a signed-in Workbench edit for one exact original and return the saved revision.

    Inputs: source pins, expected revision, display title and notes. Effects: creates one
    annotation revision; a concurrent edit returns 409 and native provenance stays pinned.
    """
    subject, matter = who
    if not getattr(request.state, "subject_uid", None):
        raise HTTPException(403, "Sign in to Workbench to edit source metadata")
    async with _request_selection(who, selection) as (store, _, _, envelope):
        current = await _annotation(store, matter, selection)
        if current["revision"] != body.expected_revision:
            raise HTTPException(409, "Source metadata changed. Reload before saving.")
        if current["title"] == body.title and current["notes"] == body.notes:
            return envelope | {"annotation": current}
        key = identity([matter, selection.unit_id, selection.occurrence_id, selection.version_id])
        revision = body.expected_revision + 1
        row = {"source_key": key, "revision": revision, "title": body.title,
               "notes": body.notes, "edited_by": subject}
        try:
            await store._query(
                "CREATE ONLY $id SET source_key = $row.source_key, revision = $row.revision, "
                "title = $row.title, notes = $row.notes, edited_by = $row.edited_by, edited_at = time::now();",
                {"id": RecordID("context_source_annotation", identity([key, str(revision)])), "row": row},
            )
        except ContextStoreError:
            if (await _annotation(store, matter, selection))["revision"] != body.expected_revision:
                raise HTTPException(409, "Source metadata changed. Reload before saving.") from None
            raise
        return envelope | {"annotation": await _annotation(store, matter, selection)}


@router.get("/generation")
async def read_generation(who: Caller, selection: Selected) -> dict:
    """Read an explicitly selected canonical parser generation without a latest fallback.

    Inputs: exact unit/source/generation. Outputs: native Generation and source
    envelope. Effects: authorized hosted reads only; no parsing, repair or state change.
    """
    async with _request_selection(who, selection) as (store, source, matches, envelope):
        generation = await _generation(store, source, selection)
        return envelope | {"generation": generation}


@router.get("/records")
async def read_records(
    who: Caller,
    selection: Selected,
    after_ordinal: Annotated[int, Query(ge=-1)] = -1,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    view: Annotated[Literal["records", "sbv-directory"], Query()] = "records",
    ordinal: Annotated[list[int] | None, Query(max_length=500)] = None,
) -> dict:
    """Page an authorized source or read the exact positions in one visible message page."""
    if ordinal and (view != "records" or any(position < 0 for position in ordinal)):
        raise HTTPException(422, "Exact record positions require the records view")
    async with _request_selection(who, selection) as (store, source, matches, envelope):
        generation = await _generation(store, source, selection)
        page = await store.list_records(
            source.matter_id,
            source.occurrence_id,
            source.version_id,
            selection.generation_id,
            after_ordinal=after_ordinal,
            limit=limit,
            sbv_directory=view == "sbv-directory",
            ordinals=tuple(dict.fromkeys(ordinal or ())),
        )
        return envelope | {"generation": generation, "record_view": view, **page}


@router.get("/records/{ordinal}/original")
async def read_original_record(
    request: Request, who: Caller, selection: Selected, ordinal: int,
    sha256: Annotated[str | None, Query(pattern=r"^[a-f0-9]{64}$")] = None,
) -> Response:
    """Stream a retained SBV original record from the exact selected generation and ordinal.

    Messenger and streamed MMS records reopen the original B2 version at the stored byte range.
    Inline SMS bytes and older verified artifact manifests keep their existing read paths.
    A supplied digest binds the selected Analysis row to the retained record.
    """
    from .attachments import read_content, read_manifest
    from .sbv_context import ORIGINAL_XML_RANGE, SMS_PARSER_VERSION, original_xml_range

    if ordinal < 0 or selection.generation_id is None:
        raise HTTPException(422, "An exact generation and record ordinal are required")
    async with _request_selection(who, selection) as (store, source, _, _):
        page = await store.list_records(source.matter_id, source.occurrence_id,
                                        source.version_id, selection.generation_id,
                                        after_ordinal=ordinal - 1, limit=1)
        items = page["items"]
        if not items or items[0]["ordinal"] != ordinal:
            raise HTTPException(404, "Original record unavailable")
        record = items[0]
        wire = record["native"].get("sbv_record") or {}
        messenger = (wire.get("Metadata") or {}).get("MessengerSource")
        if isinstance(messenger, dict):
            start, end = messenger.get("byte_start"), messenger.get("byte_end")
            size = source.metadata.get("byte_length", source.metadata.get("bytes"))
            if (
                type(start) is not int or type(end) is not int or type(size) is not int
                or not (0 <= start < end <= size) or messenger.get("byte_complete") is not True
            ):
                raise HTTPException(409, "Messenger original record has no complete source byte range")
            return await _stream_original_source(source, f"bytes={start}-{end - 1}", fragment=True)
        raw = wire.get("RawLocator") or {}
        if raw.get("StorageClass") == ORIGINAL_XML_RANGE:
            generation = await _generation(store, source, selection)
            position = f"element:{ordinal}"
            try:
                start, end, digest = original_xml_range(raw, source)
            except ValueError as exc:
                raise HTTPException(409, str(exc)) from None
            if (generation["parser_id"] != "sbv_streaming:smsbackuprestore_sms_xml"
                    or generation["parser_version"] != SMS_PARSER_VERSION or wire.get("Kind") != "message"
                    or wire.get("SourcePos") != position or record["native_id"] != position
                    or record["locator"].get("source_pos") != position or (sha256 is not None and sha256 != digest)):
                raise HTTPException(409, "MMS original range does not match its selected source coordinates")
            return await _stream_original_source(source, f"bytes={start}-{end - 1}", fragment=True)
        inline = wire.get("Raw")
        if inline and not raw:
            generation = await _generation(store, source, selection)
            if generation["parser_id"] not in {
                "sbv_streaming:smsbackuprestore_sms_xml", "sbv_streaming:smsbackuprestore_xml",
            }:
                raise HTTPException(404, "No separate original record artifact was retained")
            position = f"element:{ordinal}"
            if (
                wire.get("Kind") != "message" or wire.get("Status") != "parsed"
                or wire.get("SourcePos") != position or record["native_id"] != position
                or record["locator"].get("source_pos") != position
            ):
                raise HTTPException(409, "Inline SMS original does not match its source coordinates")
            try:
                payload = base64.b64decode(inline, validate=True)
            except (TypeError, ValueError, binascii.Error):
                raise HTTPException(409, "Retained inline SMS original is malformed") from None
            digest = hashlib.sha256(payload).hexdigest()
            if sha256 is not None and digest != sha256:
                raise HTTPException(409, "Inline SMS original does not match the selected SHA-256")
            return Response(
                payload, media_type="application/xml",
                headers={
                    "Cache-Control": "private, no-store",
                    "X-Content-Type-Options": "nosniff",
                    "Content-Security-Policy": "sandbox; default-src 'none'; frame-ancestors 'self'",
                    "Content-Disposition": f'inline; filename="sms-{ordinal}.xml"',
                    "ETag": f'"{digest}"',
                },
            )
        match = re.fullmatch(r"surrealfs\+chunks:///home/[^/]+/intake_attachments/([a-f0-9]{64})/manifest\.json",
                             raw.get("URI", ""))
        if raw.get("StorageClass") != "surrealfs_chunked" or not match:
            raise HTTPException(404, "No separate original record artifact was retained")
    attachment_id = match.group(1)
    manifest = await read_manifest(attachment_id, who)
    descriptor = manifest.get("descriptor") or {}
    expected = selection.payload() | {"matter_id": source.matter_id}
    artifact_selection = descriptor.get("selection") or {}
    if (manifest.get("status") != "ready" or not raw.get("ContentHash")
            or manifest.get("sha256") != raw["ContentHash"]
            or (sha256 is not None and raw["ContentHash"] != sha256)
            or descriptor.get("kind") != "raw_record"
            or descriptor.get("parent_native_id") != record["native_id"]
            or any(artifact_selection.get(key) != value for key, value in expected.items())):
        raise HTTPException(409, "Original record artifact does not match this selection")
    return await read_content(attachment_id, request, who)


@router.get("/original")
async def read_original(request: Request, who: Caller, selection: Selected) -> StreamingResponse:
    """Stream the exact authorized original through the existing pinned object reader.

    Inputs: exact source selection and optional single Range. Outputs: verified
    provider bytes, original MIME and range headers. Effects: signed object GET
    only; no hydration copy, parse-on-read, guessed provider version or credential
    exposure. CSP and nosniff constrain active source content in the reader.
    """
    ranges = request.headers.getlist("range")
    byte_range = ranges[0] if len(ranges) == 1 else ",".join(ranges) or None
    async with _request_selection(who, selection) as (_, source, _, _):
        return await _stream_original_source(source, byte_range)


async def _stream_original_source(
    source: SourceVersion, byte_range: str | None, *, fragment: bool = False
) -> StreamingResponse:
    stack = AsyncExitStack()
    try:
        client = await stack.enter_async_context(httpx.AsyncClient(timeout=60))
        reader = PinnedSourceReader.configured(client)
        response = await stack.enter_async_context(reader.open(source, byte_range=byte_range))
    except SourceReadError as exc:
        await stack.aclose()
        raise HTTPException(exc.status, str(exc), headers=exc.headers) from None
    except Exception:
        await stack.aclose()
        raise

    async def windows():
        """Yield original byte windows and release the pinned provider connection.

        Inputs: authorized open provider response. Outputs: unchanged bytes.
        Effects: network reads/close only; cancellation closes the owned stack.
        """
        try:
            async for window in response.aiter_raw():
                yield window
        finally:
            await stack.aclose()

    media_type = source.metadata.get("media_type") or source.metadata.get("mime_type")
    if (
        not isinstance(media_type, str)
        or len(media_type) > 256
        or not media_type.isascii()
        or any(c in media_type for c in "\x00\r\n")
        or not re.fullmatch(
            r"[A-Za-z0-9!#$&^_.+-]+/[A-Za-z0-9!#$&^_.+-]+", media_type.split(";", 1)[0].strip()
        )
    ):
        media_type = "application/octet-stream"
    if fragment:
        media_type = "application/octet-stream"
    filename = source.metadata.get("filename")
    if not isinstance(filename, str) or not filename or len(filename) > 1000:
        filename = "original"
    headers = {
        key: response.headers[key]
        for key in (
            "content-length",
            "content-range",
            "etag",
            "x-amz-version-id",
            "last-modified",
        )
        if key in response.headers
    }
    headers.update(
        {
            "Accept-Ranges": "bytes",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'; frame-ancestors 'self'",
            "Content-Disposition": ("attachment" if fragment else "inline")
            + "; filename*=UTF-8''" + quote(filename, safe=""),
        }
    )
    return StreamingResponse(
        windows(),
        status_code=response.status_code,
        media_type=media_type,
        headers=headers,
        background=BackgroundTask(stack.aclose),
    )
