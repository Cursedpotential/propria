"""Read canonical normalized context after exact actor-scoped unit visibility checks.

Inputs: trusted BFF actor/matter headers and exact unit/source/generation pins.
Outputs: native source, generation, ordered records or version-pinned original
bytes. Effects: existing hosted reads only; no parsing, schema, historical fallback,
standalone-dataset copy (retired, ADR-0101) or package-membership completion claim.
"""

from __future__ import annotations

import json
import re
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import Annotated
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask
from surrealdb import RecordID

from ..context.api import require_context_service
from ..context.models import Generation, SourceVersion
from ..context.sources import PinnedSourceReader, SourceReadError
from ..context.store import ContextStoreError
from .synapse_activity import graph_session
from .unit_catalog import SCOPE, identity

router = APIRouter(
    prefix="/context/reader",
    tags=["canonical-context-reader"],
    dependencies=[Depends(require_context_service)],
)
Reference = Annotated[str, Query(min_length=1, max_length=512)]
OptionalReference = Annotated[str | None, Query(min_length=1, max_length=512)]
MAX_PAGE_BYTES = 8 * 1024 * 1024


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
) -> Selection:
    """Validate reader pins without accepting caller-selected authorization scope.

    Inputs: source selection and trusted request headers. Outputs: exact selection.
    Effects: none; actor/matter/database/provider override parameters are rejected
    before hosted access, while Dev/Live never select different case identities.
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
    header_mode = request.headers.get("X-Propria-Operating-Mode")
    query_mode = request.query_params.get("mode")
    if header_mode and query_mode and header_mode != query_mode:
        raise HTTPException(409, "Operating modes disagree")
    if (header_mode or query_mode or "LIVE") not in {"LIVE", "DEV"}:
        raise HTTPException(422, "Operating mode must be LIVE or DEV")
    return Selection(unit_id, occurrence_id, version_id, generation_id)


Selected = Annotated[Selection, Depends(selected)]


def _scope(request: Request) -> tuple[str, str]:
    subject = request.headers.get("X-Propria-Subject", "")
    matter = request.headers.get("X-Propria-Matter-Id", "")
    if any(
        not value.strip() or len(value) > 512 or any(c in value for c in "\x00\r\n")
        for value in (subject, matter)
    ):
        raise HTTPException(403, "Authenticated subject and server-approved matter are required")
    return subject, matter


async def _authorize(store, binding, matter: str, selection: Selection) -> tuple[dict, list[dict]]:
    """Check the exact fresh actor/matter/unit projection before reading source data.

    Inputs: bound connection, approved matter and selection. Outputs: validated
    projection and matching version entries. Effects: one read-only query; this
    grants visibility only and never asserts independent package-membership authority.
    """
    key = identity([SCOPE, binding.actor, matter, selection.unit_id])
    results = await store._query(
        "SELECT * FROM ONLY $id;", {"id": RecordID("context_unit_catalog", key)}
    )
    row = results[0] if results else None
    if not row or any(
        row.get(name) != expected
        for name, expected in (
            ("scope", SCOPE),
            ("actor", binding.actor),
            ("matter_id", matter),
            ("unit_id", selection.unit_id),
        )
    ):
        raise HTTPException(404, "Selected source is unavailable in the active unit catalog")
    payload = json.loads(row["payload_json"])
    if payload.get("unit_id") != selection.unit_id or not isinstance(payload.get("versions"), dict):
        raise HTTPException(503, "Active unit projection identity is invalid")
    matches = []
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
        if (
            selection.generation_id is not None
            and coordinates.get("generation_id") != selection.generation_id
        ):
            continue
        matches.append(entry)
    if not matches:
        raise HTTPException(404, "Exact source selection is unavailable in the active unit catalog")
    return {"revision": row["revision"], "projection": payload}, matches


@asynccontextmanager
async def canonical_selection(
    subject: str,
    matter_id: str,
    unit_id: str,
    occurrence_id: str,
    version_id: str,
    generation_id: str | None = None,
):
    """Open authorized native context without reading historical stores.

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
    selection = Selection(unit_id, occurrence_id, version_id, generation_id)
    matter = matter_id
    try:
        async with graph_session(subject) as (store, _, binding):
            projection, matches = await _authorize(store, binding, matter, selection)
            source = await store.get_source(matter, selection.occurrence_id, selection.version_id)
            if source is None:
                raise HTTPException(404, "Exact canonical source occurrence/version is unavailable")
            if (source.matter_id, source.unit_id, source.occurrence_id, source.version_id) != (
                matter,
                selection.unit_id,
                selection.occurrence_id,
                selection.version_id,
            ):
                raise HTTPException(
                    409, "Canonical source/unit identity differs from the selection"
                )
            native = source.model_dump(mode="json")
            for match in matches:
                projected = SourceVersion.model_validate(match["source"]).model_dump(mode="json")
                if projected != native:
                    raise HTTPException(
                        409, "Projected source/provider pins differ from canonical context"
                    )
            missing = sorted(
                {name for entry in matches for name in entry.get("missing_metadata", [])}
            )
            members_declared = isinstance(source.metadata.get("members"), list)
            metadata_states = sorted({entry.get("metadata_state", "unknown") for entry in matches})
            envelope = {
                "scope": SCOPE,
                "selection": selection.payload(),
                "source": native,
                "catalog": {
                    "revision": projection["revision"],
                    "metadata_state": metadata_states[0] if len(metadata_states) == 1 else "mixed",
                    "metadata_states": metadata_states,
                    "missing_metadata": missing,
                    "membership_state": "declared_unverified" if members_declared else "unknown",
                    "membership_complete": None,
                    "projection_only": True,
                },
            }
            yield store, source, matches, envelope
    except HTTPException:
        raise
    except (ContextStoreError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            503, "Canonical context or its visibility projection is unavailable"
        ) from exc
    except Exception as exc:
        raise HTTPException(503, "Hosted canonical context reader is unavailable") from exc


@asynccontextmanager
async def _request_selection(request: Request, selection: Selection):
    subject, matter = _scope(request)
    async with canonical_selection(
        subject,
        matter,
        selection.unit_id,
        selection.occurrence_id,
        selection.version_id,
        selection.generation_id,
    ) as result:
        yield result


async def _generation(
    store, source: SourceVersion, selection: Selection, matches: list[dict]
) -> dict:
    if selection.generation_id is None:
        raise HTTPException(422, "An exact generation_id is required")
    generation = await store.get_generation(
        source.matter_id, source.occurrence_id, source.version_id, selection.generation_id
    )
    if generation is None:
        raise HTTPException(404, "Exact canonical parser generation is unavailable")
    if generation.generation_id != selection.generation_id:
        raise HTTPException(409, "Canonical parser generation identity differs")
    native = generation.model_dump(mode="json")
    for match in matches:
        projected = match.get("generation")
        if (
            projected is not None
            and Generation.model_validate(projected).model_dump(mode="json") != native
        ):
            raise HTTPException(409, "Projected generation differs from canonical context")
    return native


def _bounded(value: dict) -> dict:
    if len(json.dumps(value, ensure_ascii=False, allow_nan=False).encode()) > MAX_PAGE_BYTES:
        raise HTTPException(413, "Reader page exceeds eight MiB; request fewer records")
    return value


@router.get("/source")
async def read_source(request: Request, selection: Selected) -> dict:
    """Read one exact canonical source after fresh actor/unit visibility authorization.

    Inputs: unit/occurrence/version and optional exact generation. Outputs: native
    SourceVersion plus selection/catalog receipt. Effects: hosted reads only;
    source access does not require parsing or complete package membership.
    """
    async with _request_selection(request, selection) as (_, _, _, envelope):
        return _bounded(envelope)


@router.get("/generation")
async def read_generation(request: Request, selection: Selected) -> dict:
    """Read an explicitly selected canonical parser generation without a latest fallback.

    Inputs: exact unit/source/generation. Outputs: native Generation and source
    envelope. Effects: authorized hosted reads only; no parsing, repair or state change.
    """
    async with _request_selection(request, selection) as (store, source, matches, envelope):
        generation = await _generation(store, source, selection, matches)
        return _bounded(envelope | {"generation": generation})


@router.get("/records")
async def read_records(
    request: Request,
    selection: Selected,
    after_ordinal: Annotated[int, Query(ge=-1)] = -1,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> dict:
    """Page native context records within one authorized exact source generation.

    Inputs: unit/source/generation, ordinal cursor and limit up to 500. Outputs:
    complete ContextRecord JSON, next_after_ordinal and identity envelope. Effects:
    hosted reads only; branches, tool payloads, unknown dates and native fields
    remain intact, with explicit errors instead of field truncation or old-PG fallback.
    """
    async with _request_selection(request, selection) as (store, source, matches, envelope):
        generation = await _generation(store, source, selection, matches)
        page = await store.list_records(
            source.matter_id,
            source.occurrence_id,
            source.version_id,
            selection.generation_id,
            after_ordinal=after_ordinal,
            limit=limit,
        )
        return _bounded(envelope | {"generation": generation, **page})


@router.get("/original")
async def read_original(request: Request, selection: Selected) -> StreamingResponse:
    """Stream the exact authorized original through the existing pinned object reader.

    Inputs: exact source selection and optional single Range. Outputs: verified
    provider bytes, original MIME and range headers. Effects: signed object GET
    only; no hydration copy, parse-on-read, guessed provider version or credential
    exposure. CSP and nosniff constrain active source content in the reader.
    """
    async with _request_selection(request, selection) as (_, source, _, _):
        stack = AsyncExitStack()
        try:
            client = await stack.enter_async_context(httpx.AsyncClient(timeout=60))
            reader = PinnedSourceReader.configured(client)
            ranges = request.headers.getlist("range")
            byte_range = ranges[0] if len(ranges) == 1 else ",".join(ranges) or None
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
                "Content-Disposition": "inline; filename*=UTF-8''" + quote(filename, safe=""),
            }
        )
        return StreamingResponse(
            windows(),
            status_code=response.status_code,
            media_type=media_type,
            headers=headers,
            background=BackgroundTask(stack.aclose),
        )
