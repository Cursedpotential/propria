"""Retain full streaming SBV wire records and independently verify hosted results.

Inputs: exact authenticated source/unit/generation and bounded full native record JSON.
Outputs: extracted or independently verified/partial receipts. Effects: existing hosted
Surreal context writes and reads only; original parsing and orchestration remain in Go.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from surrealdb import RecordID
from temporalio import activity

from ..context.models import ContextBatch, ContextRecord, Generation, SourceVersion
from ..context.store import ContextConflict, generation_key
from ..identity import Identity, caller
from .synapse import canonical, operation_key
from .synapse_activity import graph_session
from .synapse_api import Selection

router = APIRouter(prefix="/context/sbv", tags=["streaming-sbv-context"])
Caller = Annotated[Identity, Depends(caller)]
# One parser identity per registry format: parser_id "sbv_streaming:<registry format id>" and version
# PARSER_VERSION. The Go side builds it in exactly one place (engine adapters/sbv/streaming_identity.go,
# StreamingParserID / StreamingParserIdentity), which feeds GenerationID; bump PARSER_VERSION only together with
# StreamingParserVersion there, or generations split or collide. tests/test_sbv_context_identity.py and the Go
# TestStreamingIdentityParity pin the same SMS string. Claude Code · Opus 5.5 · 2026-11-21 (task sbvroutes;
# replaces the SMS-only "sbv_streaming_sms").
# 1.5.0 (Claude Code · Opus 5.5 · 2026-11-20): every SMS Backup & Restore attribute and the BackupRoot are in
# each record's Metadata, so the wire differs from 1.4.0 and lands as a new generation.
PARSER_PREFIX = "sbv_streaming:"
PARSER_VERSION = "1.5.0"
SMS_PARSER_VERSION = "1.6.0"
HTML_PARSER_VERSION = "1.7.0"
ORIGINAL_XML_RANGE = "b2_original_xml_range"
_PARSER_ID = re.compile(r"sbv_streaming:([a-z][a-z0-9_]*)\Z")
# The XML formats whose SBV importer numbers records element:N (sms_xml_importer recordNo++); every other format's
# SourcePos is the importer's opaque locator and its ordinal is the stream position Go sends as first_ordinal.
# The last two are the IDs before the 2026-11-22 rename: generations stored under sbv_streaming:<old id> keep that
# parser ID, and a cold re-read of them must still take the element:N branch (Claude Code · Opus 5.5, fmtrename).
ELEMENT_POSITION_FORMATS = frozenset(("smsbackuprestore_sms_xml", "smsbackuprestore_calls_xml",
                                      "smsbackuprestore_xml", "callsbackuprestore_xml"))
ALGORITHM = "sbv-wire-ndjson-v1"
MALFORMED_KIND = "sbv.malformed"
SCOPE = "intake-probata-rebuild-20261029"
_FIELDS = frozenset(("Status", "StatusReason", "Kind", "SourcePos", "Raw", "OccurredAt",
    "Participants", "Sender", "Recipients", "Content", "Metadata", "RawLocator", "Attachments",
    "AttachmentReferences", "AttachmentFailures", "CapturedAttachments"))
_POSITION = re.compile(r"element:([1-9][0-9]*)\Z")
_SHA = re.compile(r"[0-9a-f]{64}\Z")


def parser_id_for(format_id: str) -> str:
    """Return the SBV streaming parser ID of one registry format.

    Inputs: a registry format ID (for example smsbackuprestore_sms_xml). Output: "sbv_streaming:<format>".
    Effects: none. Raises ValueError for an ID outside the scheme.
    """
    parser_id = PARSER_PREFIX + format_id
    parser_format(parser_id)
    return parser_id


def parser_format(parser_id: str) -> str:
    """Validate an SBV streaming parser ID against the scheme and return its registry format.

    Inputs: a parser ID from Go. Output: the registry format ID it names. Effects: none.
    Raises ValueError for anything outside "sbv_streaming:<format>".
    """
    match = _PARSER_ID.fullmatch(parser_id) if isinstance(parser_id, str) else None
    if match is None:
        raise ValueError("SBV parser ID differs from the sbv_streaming:<format> scheme")
    return match.group(1)


def element_positions(parser_id: str) -> bool:
    """Say whether a parser's records carry element:N source positions (the SMS/calls XML importer)."""
    return parser_format(parser_id) in ELEMENT_POSITION_FORMATS


def validate_parser_version(parser_id: str, version: str) -> None:
    """Accept stored legacy generations and scope each new identity to the affected formats."""
    format_id = parser_format(parser_id)
    current = {
        "smsbackuprestore_sms_xml": SMS_PARSER_VERSION,
        "imessage_html": HTML_PARSER_VERSION,
        "google_voice_html": HTML_PARSER_VERSION,
    }
    if version != PARSER_VERSION and version != current.get(format_id):
        raise ValueError("SBV parser version differs from the format's wire contract")


class WireBatch(BaseModel):
    """Validate the existing Go parser's full-wire batch without imposing a total-source cap.

    Inputs: selection, fixed parser identity and <=500 wire strings. Output: validated batch.
    Effects: none; unknown fields inside each native record remain preserved.
    """
    model_config = ConfigDict(extra="forbid")
    selection: Selection
    # "sbv_streaming:<registry format id>", validated by parser_format (2026-11-21, task sbvroutes).
    parser_id: str = Field(pattern=r"^sbv_streaming:[a-z][a-z0-9_]*$")
    # Bump with PARSER_VERSION and Go's StreamingParserVersion (adapters/sbv/streaming_identity.go).
    parser_version: Literal["1.5.0", "1.6.0", "1.7.0"] = PARSER_VERSION
    # The 1-based stream ordinal of the first wire record; it numbers records without element:N positions.
    first_ordinal: int = Field(strict=True, ge=1)
    wire_records: list[str] = Field(min_length=1, max_length=500)


class StreamComplete(BaseModel):
    """Bind expected total count and exact wire digest without claiming independent verification.

    Inputs: existing selection and Go's streaming digest. Output: completion assertion.
    Effects: none; actual stored rows are reread before retaining the assertion.
    """
    model_config = ConfigDict(extra="forbid")
    selection: Selection
    parser_id: str = Field(pattern=r"^sbv_streaming:[a-z][a-z0-9_]*$")
    parser_version: Literal["1.5.0", "1.6.0", "1.7.0"] = PARSER_VERSION
    record_count: int = Field(strict=True, gt=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    algorithm: Literal["sbv-wire-ndjson-v1"]


def _pairs(pairs: list[tuple[str, object]]) -> dict:
    """Reject ambiguous duplicate JSON keys while preserving every unique native field."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate SBV JSON key")
        result[key] = value
    return result


def parse_wire(wire: str, parser_id: str, ordinal: int | None = None) -> tuple[dict, int]:
    """Decode complete Go Record JSON and its stream ordinal.

    Inputs: untouched wire JSON, the parser ID and, for formats without element:N positions, the record's
    stream ordinal from Go. Outputs: full native object and actual source ordinal. Effects: none; element:N
    is emitted by sms_xml_importer recordNo++ and is required for the XML formats; every other format's
    SourcePos is the importer's opaque, non-empty locator and the ordinal is the one Go sent, never guessed.
    """
    def invalid_constant(_: str):
        raise ValueError("Nonfinite SBV JSON value")
    value = json.loads(wire, object_pairs_hook=_pairs, parse_constant=invalid_constant)
    if not isinstance(value, dict) or not _FIELDS.issubset(value):
        raise ValueError("Complete SBV Record fields required")
    if value.get("Status") not in {"parsed", "rejected"}:
        raise ValueError("Explicit SBV source status required")
    position = value.get("SourcePos")
    if element_positions(parser_id):
        match = _POSITION.fullmatch(position if isinstance(position, str) else "")
        if match is None:
            raise ValueError("Explicit SBV element:N source position required")
        ordinal = int(match.group(1))
    elif not isinstance(position, str) or not position.strip():
        raise ValueError("Explicit SBV source position required")
    elif type(ordinal) is not int or ordinal < 1:
        raise ValueError("SBV stream ordinal required")
    if not all(isinstance(value.get(k), str) for k in ("Content", "Kind", "Sender", "StatusReason")):
        raise ValueError("SBV native scalar fields differ from the parser contract")
    if value["OccurredAt"] is not None and not isinstance(value["OccurredAt"], str):
        raise ValueError("SBV native timestamp must remain explicit")
    for key in ("Attachments", "AttachmentReferences", "AttachmentFailures", "Participants", "Recipients"):
        if value[key] is not None and not isinstance(value[key], list):
            raise ValueError("SBV native lists differ from the parser contract")
    captured = value["CapturedAttachments"]
    if type(captured) is not int or captured < 0 or captured != len(value["Attachments"] or []) + len(value["AttachmentFailures"] or []):
        raise ValueError("SBV attachment accounting differs")
    return value, ordinal


def context_record(wire: str, parser_id: str, ordinal: int | None = None, version: str = PARSER_VERSION) -> ContextRecord:
    """Project explicit reading fields while retaining the complete native object and exact wire.

    Inputs: one full Go Record, its parser ID and (for formats without element:N positions) its stream ordinal.
    Output: source-located context record. Effects: none;
    no sender-to-role guess, timestamp inference, attachment suppression or evidence admission.
    """
    value, ordinal = parse_wire(wire, parser_id, ordinal)
    native = {"sbv_record": value, "sbv_wire_json": wire}
    paths = [{"attachment_ordinal": a["AttachmentOrdinal"], "relative_path": p}
             for a in value["Attachments"] or [] if (p := attachment_relative_path(a))]
    if paths:  # only beside-source records carry it, so records without it project exactly as before
        native["sbv_attachment_relative_paths"] = paths
    return ContextRecord(native_id=value["SourcePos"], ordinal=ordinal,
        locator={"kind": "sbv_source_position", "source_pos": value["SourcePos"],
                 "parser_id": parser_id, "parser_version": version},
        kind=value["Kind"] or "sbv.rejected", content=value["Content"],
        occurred_at=value["OccurredAt"], native=native)


def flagged_record(wire: str, ordinal: int, error: str, parser_id: str, version: str = PARSER_VERSION) -> ContextRecord:
    """Keep a malformed wire record as a visible flagged record instead of refusing its batch.

    Inputs: the untouched wire text, the record's source ordinal and why it failed the contract.
    Output: a context record of kind sbv.malformed carrying the wire verbatim and the error.
    Effects: none. Nothing is dropped, repaired or guessed; the flag travels with the record.
    """
    digest = hashlib.sha256(wire.encode("utf-8", "replace")).hexdigest()[:16]
    return ContextRecord(native_id=f"malformed:{ordinal}:{digest}", ordinal=ordinal,
        locator={"kind": "sbv_malformed_record", "parser_id": parser_id, "parser_version": version},
        kind=MALFORMED_KIND, content=wire, native={"sbv_wire_json": wire, "sbv_error": error})


def records_for_batch(wires: list[str], parser_id: str, first_ordinal: int, version: str = PARSER_VERSION) -> list[ContextRecord]:
    """Project every wire string of a batch; a malformed one becomes a flagged record.

    Inputs: the batch's wire strings in stream order, the parser ID and the 1-based stream ordinal of the
    first wire. Output: one context record per wire. Effects: none. For the element:N XML formats a flagged
    record takes its own SourcePos ordinal when it has one, else the ordinal after the previous record (or
    before the next); a batch with no way to place a bad record raises ValueError naming its index so the Go
    side shows what to fix. Every other format numbers each wire first_ordinal + its index in the batch.
    """
    elements = element_positions(parser_id)
    parsed: list[ContextRecord | tuple[str, str]] = []
    for index, wire in enumerate(wires):
        try:
            parsed.append(context_record(wire, parser_id, None if elements else first_ordinal + index, version))
        except ValueError as exc:
            parsed.append((wire, str(exc)))
    result: list[ContextRecord] = []
    for index, item in enumerate(parsed):
        if isinstance(item, ContextRecord):
            result.append(item)
            continue
        wire, error = item
        if not elements:
            result.append(flagged_record(wire, first_ordinal + index, error, parser_id, version))
            continue
        ordinal = None
        try:
            match = _POSITION.fullmatch(json.loads(wire).get("SourcePos", ""))
            ordinal = int(match.group(1)) if match else None
        except (ValueError, AttributeError, TypeError):
            pass
        if ordinal is None and result:
            ordinal = result[-1].ordinal + 1
        if ordinal is None:
            ahead = next(
                ((k, p) for k, p in enumerate(parsed[index + 1:], 1) if isinstance(p, ContextRecord)), None
            )
            ordinal = ahead[1].ordinal - ahead[0] if ahead else None
        if ordinal is None or ordinal < 1:
            raise ValueError(f"SBV wire record {index} is malformed ({error}) and has no place in the stream")
        result.append(flagged_record(wire, ordinal, error, parser_id, version))
    return result


def _generation(selection: Selection, parser_id: str, version: str = PARSER_VERSION) -> Generation:
    """Keep immutable generation metadata independent of final counts and partial decode status."""
    return Generation(generation_id=selection.generation_id, parser_id=parser_id,
        parser_version=version, metadata={"streaming": True, "algorithm": ALGORITHM})


def _receipt_id(selection: Selection, parser_id: str, version: str = PARSER_VERSION) -> RecordID:
    """Scope a completion metadata identity to the exact unit/source/generation and parser."""
    key = hashlib.sha256(canonical([selection.model_dump(), parser_id, version]).encode()).hexdigest()
    return RecordID("context_stream_receipt", key)


async def _bound_source(store, selection: Selection):
    """Require the registered human source and the current unit catalog row.

    Inputs: existing session and exact selection. Output: source. Effects: scoped reads;
    uses unit_catalog.project's SHA256([SCOPE,matter,unit]) identity formula.
    """
    source = await store.get_source(selection.matter_id, selection.occurrence_id, selection.version_id)
    if source is None or source.unit_id != selection.unit_id or source.source_kind != "human_messaging":
        raise ValueError("Exact registered human source/unit unavailable")
    key = hashlib.sha256(canonical([SCOPE, selection.matter_id, selection.unit_id]).encode()).hexdigest()
    row = (await store._query("SELECT * FROM ONLY $id;", {"id": RecordID("context_unit_catalog", key)}))[0]
    if not row:
        raise ValueError("Unit catalog row unavailable for this matter and unit")
    return source


async def _body(request: Request, model):
    """Read the HTTP body and validate it against the model, answering 422 on a bad contract."""
    try:
        return model.model_validate_json(await request.body())
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, f"Invalid SBV publication contract: {exc}") from None


def _authenticated(who: Identity, selection: Selection) -> dict:
    """Build the trusted refs from the caller's subject and the selection.

    Inputs: caller identity and exact selection. Output: trusted refs. Effects: none; unit
    ownership and source scope are subsequently read from hosted state.
    """
    trusted = selection.model_dump() | {"subject": who.subject}
    operation_key(trusted)
    return trusted


@router.post("/batches")
async def publish_batch(request: Request, who: Caller) -> dict:
    """Persist one full native SBV wire batch idempotently under the exact unit/source.

    Inputs: Go batch. Output: submitted-count acknowledgment. Effects: existing context batch
    write; rejected and malformed records and unknown native fields stay visible (a malformed
    record is stored flagged, it does not refuse the batch).
    """
    batch = await _body(request, WireBatch)
    trusted = _authenticated(who, batch.selection)
    try:
        validate_parser_version(batch.parser_id, batch.parser_version)
        records = records_for_batch(batch.wire_records, batch.parser_id, batch.first_ordinal, batch.parser_version)
        async with graph_session(trusted["subject"]) as (store, _, _):
            source = await _bound_source(store, batch.selection)
            old = (await store._query("SELECT * FROM ONLY $id;", {"id": _receipt_id(batch.selection, batch.parser_id, batch.parser_version)}))[0]
            if old and any(record.ordinal > json.loads(old["payload_json"])["record_count"] for record in records):
                raise ValueError("Completed SBV generation cannot acquire new records")
            return await store.ingest_batch(ContextBatch(source=source, generation=_generation(batch.selection, batch.parser_id, batch.parser_version), records=records))
    except (ValueError, TypeError, ContextConflict) as exc:
        raise HTTPException(409, f"SBV batch refused: {exc}") from None


def _heartbeat(count: int) -> None:
    """Report incremental cold-read progress only when invoked inside a real Activity."""
    if activity.in_activity():
        activity.heartbeat({"verified_records": count})


def original_xml_range(locator: dict, source: SourceVersion) -> tuple[int, int, str]:
    """Validate the half-open MMS element range against the registered immutable original."""
    start, end, digest = locator.get("ByteStart"), locator.get("ByteEnd"), locator.get("ContentHash")
    size = source.metadata.get("byte_length", source.metadata.get("bytes"))
    if (locator.get("StorageClass") != ORIGINAL_XML_RANGE or locator.get("URI") != source.source_ref
            or not source.provider_version_id or source.provider_version_id == "null"
            or locator.get("VersionID") != source.provider_version_id or type(start) is not int
            or type(end) is not int or type(size) is not int or not 0 <= start < end <= size
            or not isinstance(digest, str) or not _SHA.fullmatch(digest)):
        raise ValueError("SBV raw XML range does not identify the registered original record")
    return start, end, digest


def attachment_relative_path(attachment: dict) -> str | None:
    """Return the beside-source relative_path an attachment entry carries, if any.

    Inputs: one Go Attachment entry (key ``relative_path``, or Go-style ``RelativePath``; the Go
    sink writes it on the entry's Locator, which is read when the entry itself has none).
    Output: the string (``attachments/<name>``), or None. Effects: none; a non-string value raises ValueError.
    """
    locator = attachment.get("Locator") if isinstance(attachment.get("Locator"), dict) else {}
    value = attachment.get("relative_path", attachment.get("RelativePath", locator.get("RelativePath")))
    if value is not None and (not isinstance(value, str) or not value):
        raise ValueError("SBV attachment relative_path differs from the parser contract")
    return value


async def _artifact(fs, binding, selection: Selection, value: dict, locator: dict,
                    *, kind: str, ordinal: int, byte_count: int | None, sha256: str,
                    relative_path: str | None = None, reader=None) -> None:
    """Reopen every typed raw/decoded artifact and bind it back to source and parent.

    Inputs: one locator routed by its StorageClass: ``surrealfs_chunked`` (manifest reopened in
    SurrealFS) or ``b2_beside_source`` (attachments only; read pinned to the locator's VersionID,
    or HEAD-then-GET when none, and hashed with SHA-256; the record's own entry must carry
    ``relative_path`` equal to ``attachments/<name>``, and that entry is the binding to the record:
    attachments are shared by every XML in the package folder, so the key holds no record folder).
    Effects: cold reads; ValueError on any mismatch. Never splits a file; never separates an
    attachment from the package of the XMLs that reference it.
    """
    from .attachments import BESIDE_SOURCE_STORAGE_CLASS, verify_reference
    storage_class = locator.get("StorageClass")
    if not _SHA.fullmatch(sha256 or "") or storage_class not in ("surrealfs_chunked", BESIDE_SOURCE_STORAGE_CLASS):
        raise ValueError("SBV artifact locator contract differs")
    if storage_class == BESIDE_SOURCE_STORAGE_CLASS:
        if kind != "attachment":
            raise ValueError("SBV raw records are never stored beside the source")
        relative_path = relative_path or locator.get("RelativePath")
        if not relative_path:
            raise ValueError("SBV beside-source attachment carries no relative_path")
        try:
            result = await verify_reference(fs, binding, locator.get("URI", ""), sha256, byte_count,
                                            storage_class=storage_class, relative_path=relative_path, reader=reader,
                                            version_id=locator.get("VersionID") or None)
        except HTTPException as exc:
            raise ValueError(f"SBV beside-source attachment refused: {exc.detail}") from None
        if locator.get("ContentHash") != sha256:
            raise ValueError("SBV attachment integrity differs")
        return
    result = await verify_reference(fs, binding, locator.get("URI", ""), sha256, byte_count)
    descriptor = result["descriptor"]
    if descriptor.get("selection") != selection.model_dump() or descriptor.get("kind") != kind or descriptor.get("parent_native_id") != value["SourcePos"] or descriptor.get("attachment_ordinal") != ordinal:
        raise ValueError("SBV attachment source/parent scope differs")
    if locator.get("ContentHash") != sha256 or result.get("status") != "verified":
        raise ValueError("SBV attachment integrity differs")


async def scan_generation(store, fs, binding, selection: Selection, parser_id: str, *, artifacts: bool) -> dict:
    """Cold-read every stored wire record in bounded pages, retaining full native equality.

    Inputs: exact generation, its parser ID and optional binary verification. Output: incremental count/SHA
    and visible partial-decode and flagged-record counts. Effects: hosted reads only, with no total record cap.
    Every format's ordinals must run 1, 2, 3... with no gap or duplicate; the element:N XML formats must also
    carry SourcePos element:<ordinal>, and every other format's source positions must be non-empty and unique.
    """
    args = (selection.matter_id, selection.occurrence_id, selection.version_id)
    generation = await store.get_generation(*args, selection.generation_id)
    if generation is None or generation != _generation(selection, parser_id, generation.parser_version):
        raise ValueError("SBV generation parser or streaming contract differs")
    version = generation.parser_version
    validate_parser_version(parser_id, version)
    source = await _bound_source(store, selection) if artifacts and version == SMS_PARSER_VERSION else None
    elements = element_positions(parser_id)
    positions: set[str] = set()
    digest = hashlib.sha256()
    count = failures = rejected = references = flagged = 0
    after = -1
    while True:
        page = await store.list_records(*args, selection.generation_id, after_ordinal=after, limit=500)
        for record in page["items"]:
            wire = record.get("native", {}).get("sbv_wire_json")
            if not isinstance(wire, str):
                raise ValueError("Stored SBV wire JSON missing")
            if record.get("kind") == MALFORMED_KIND:
                # A flagged record is kept verbatim; it counts, takes its place in the stream and
                # is reported, but has no native fields or artifacts to compare.
                count += 1
                flagged += 1
                if record["ordinal"] != count:
                    raise ValueError("SBV source ordinal gap or duplicate")
                digest.update(wire.encode("utf-8")); digest.update(b"\n")
                _heartbeat(count)
                continue
            stored_ordinal = None if elements else record["ordinal"]
            value, ordinal = parse_wire(wire, parser_id, stored_ordinal)
            if canonical(value) != canonical(record["native"].get("sbv_record")) or canonical(context_record(wire, parser_id, stored_ordinal, version).model_dump(mode="json")) != canonical(record):
                raise ValueError("Stored SBV native fields or projections differ")
            count += 1
            if ordinal != count:
                raise ValueError("SBV source ordinal gap or duplicate")
            if not elements:
                if value["SourcePos"] in positions:
                    raise ValueError("SBV source position repeated")
                positions.add(value["SourcePos"])
            digest.update(wire.encode("utf-8")); digest.update(b"\n")
            failures += len(value["AttachmentFailures"] or [])
            references += len(value["AttachmentReferences"] or [])
            rejected += value["Status"] == "rejected"
            if artifacts:
                raw = value["RawLocator"]
                if raw and source is not None:
                    original_xml_range(raw, source)
                elif raw:
                    await _artifact(fs, binding, selection, value, raw, kind="raw_record", ordinal=0,
                                    byte_count=None, sha256=raw.get("ContentHash", ""))
                for attachment in value["Attachments"] or []:
                    if attachment.get("SourceAssociation") != selection.version_id or attachment.get("ParentSourcePos") != value["SourcePos"]:
                        raise ValueError("SBV decoded attachment parent/source association differs")
                    await _artifact(fs, binding, selection, value, attachment["Locator"], kind="attachment",
                        ordinal=attachment["AttachmentOrdinal"], byte_count=attachment["ByteCount"], sha256=attachment["DigestSHA256"],
                        relative_path=attachment_relative_path(attachment))
            _heartbeat(count)
        after = page["next_after_ordinal"]
        if after is None:
            break
    return {"generation_key": generation_key(*args, selection.generation_id), "record_count": count,
            "sha256": digest.hexdigest(), "attachment_failures": failures, "rejected_records": rejected,
            "attachment_references": references, "flagged_records": flagged, "parser_id": parser_id, "parser_version": version}


@router.post("/complete")
async def complete_stream(request: Request, who: Caller) -> dict:
    """Verify stored wire completeness and retain an immutable expected completion receipt.

    Inputs: Go's exact count/digest assertion. Output: extracted receipt only. Effects:
    full paged wire readback and scoped metadata row; independent binary verification follows.
    """
    complete = await _body(request, StreamComplete)
    trusted = _authenticated(who, complete.selection)
    try:
        async with graph_session(trusted["subject"]) as (store, fs, binding):
            validate_parser_version(complete.parser_id, complete.parser_version)
            await _bound_source(store, complete.selection)
            result = await scan_generation(store, fs, binding, complete.selection, complete.parser_id, artifacts=False)
            if result["parser_version"] != complete.parser_version:
                raise ValueError("SBV completed generation parser version differs")
            if result["record_count"] != complete.record_count or result["sha256"] != complete.sha256:
                raise ValueError(
                    f"verify mismatch: stored {result['record_count']} records "
                    f"(sha256 {result['sha256'][:12]}) vs Go asserted {complete.record_count} "
                    f"(sha256 {complete.sha256[:12]})"
                )
            receipt = {**result, "status": "extracted", "algorithm": ALGORITHM,
                       "selection": complete.selection.model_dump()}
            payload = canonical(receipt)
            await store._query("""BEGIN TRANSACTION;
                LET $old = SELECT * FROM ONLY $id;
                IF $old != NONE AND $old.payload_json != $payload { THROW 'context_stream_receipt_conflict'; };
                IF $old = NONE { CREATE $id CONTENT {payload_json:$payload}; };
                COMMIT TRANSACTION;""", {"id": _receipt_id(complete.selection, complete.parser_id, complete.parser_version), "payload": payload})
            return {k: v for k, v in receipt.items() if k != "selection"}
    except (ValueError, TypeError, ContextConflict) as exc:
        raise HTTPException(409, f"SBV completion refused: {exc}") from None


@activity.defn(name="sbv_verify_context_activity")
async def verify_sbv_context(request: dict) -> dict:
    """Independently reopen all full native records and every persisted raw/decoded artifact.

    Inputs: exact source refs and the parser_id Go sent (superindex.SBVContextRequest). Output: a verified
    or partial receipt, or {status: "mismatch",
    message} when the readback differs from the completion receipt or a record or artifact does
    not match (for example "verify mismatch: stored N vs extracted M"). Effects: new hosted
    connection and paged/chunked reads only. A mismatch never raises: the records stay readable
    and the caller records the message as a visible error. Only an unreachable database raises,
    so Temporal retries it.
    """
    operation_key(request)
    selection = Selection.model_validate(
        {key: value for key, value in request.items() if key in Selection.model_fields}
    )
    parser_id = request.get("parser_id")
    try:
        parser_format(parser_id)
    except ValueError as exc:
        return {"status": "mismatch", "message": f"verify mismatch: {exc}"}
    try:
        async with graph_session(request["subject"]) as (store, fs, binding):
            await _bound_source(store, selection)
            generation = await store.get_generation(selection.matter_id, selection.occurrence_id,
                                                    selection.version_id, selection.generation_id)
            version = generation.parser_version if generation else PARSER_VERSION
            row = (await store._query("SELECT * FROM ONLY $id;", {"id": _receipt_id(selection, parser_id, version)}))[0]
            if not row:
                return {"status": "mismatch", "message": "verify mismatch: no completion receipt "
                        "is stored for this generation; run the stream completion step first"}
            expected = json.loads(row["payload_json"])
            result = await scan_generation(store, fs, binding, selection, parser_id, artifacts=True)
            for key in result:
                if result[key] != expected.get(key, 0):
                    return {"status": "mismatch", "message": f"verify mismatch: stored "
                            f"{expected.get(key)} vs extracted {result[key]} ({key})", **result}
            return {**result, "status": "partial" if result["attachment_failures"] or result["rejected_records"] or result["flagged_records"] else "verified"}
    except (ValueError, TypeError, ContextConflict, KeyError) as exc:
        return {"status": "mismatch", "message": f"verify mismatch: {exc}"}


ACTIVITIES = [verify_sbv_context]
