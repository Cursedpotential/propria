"""Compose exact saved selections and one-at-a-time native metadata commands.

Inputs: verified case policy, authenticated actor and reference-only requests.
Outputs: saved manifests, reopened state and truthful outcomes. Effects: bounded
reader calls and one existing Go correction transaction per command. Choose for
review; durable bulk scheduling belongs to the Go/Temporal owner.
"""

from __future__ import annotations

import hashlib
import json
from uuid import UUID

from starlette.concurrency import run_in_threadpool

from app.repo import bulk_review as repo
from app.service import proffer
from app.service.case_scope import verify_case_scope
from app.service.matter_mode import configured_court_case_id, configured_matter_id
from app.service.proffer_errors import ProfferError
from app.types.bulk_review import (
    MAX_MEMBERS,
    CommandOutcome,
    ReviewCommand,
    ReviewState,
    SavedSelection,
    SaveSelection,
    SourcePin,
)
from app.types.matter_mode import MatterMode
from app.types.proffer import ProfferDecisionActor

# Only registered native message formats with primary-source provenance can be
# shortlisted by this first adapter. Generic documents need U04 origin resolution.
# The last two are the IDs before the 2026-11-22 format ID rename, still carried by sources registered before it.
_PRIMARY_FORMATS = {"smsbackuprestore_sms_xml", "smsbackuprestore_calls_xml", "facebook_messenger_json",
                    "smsbackuprestore_xml", "callsbackuprestore_xml"}


def _scope(mode: MatterMode) -> tuple[str, str]:
    return str(configured_matter_id()), str(configured_court_case_id())


async def _write_scope(mode: MatterMode) -> tuple[str, str]:
    await verify_case_scope()
    return _scope(mode)


def _pin(row: dict) -> SourcePin:
    return SourcePin(source_version_ref=row["source_version_ref"], source_ref=row["source_ref"])


def eligibility(row: dict) -> tuple[bool, str]:
    """Classify evidence shortlisting from registered provenance, never client labels.

    Inputs: source registration. Output: eligibility and explanation. No effects;
    unknown or generic/derived formats await the source-owner adapter.
    """
    format_name = str(row.get("declared_format", "")).lower()
    if any(name in format_name for name in ("chatgpt", "claude", "gemini", "ai_chat", "ai_context")):
        return False, "AI context cannot become evidence"
    if row.get("provenance_class") in {"first_party_authored", "acquired_third_party"} and format_name in _PRIMARY_FORMATS:
        return True, "For later evidence review; this mark does not promote evidence"
    return False, "Primary-source origin needs the source reader's verification"


async def _persist(version: UUID, item: str, fields: dict, revision: str, pin: SourcePin,
                   key: str, actor: ProfferDecisionActor) -> dict:
    body = {"operation": "metadata", "item_id": item, "revision": revision,
            "fields": fields, "source_refs": [pin.model_dump(mode="json")],
            "reason": "Owner review annotation"}
    if len(json.dumps(body, ensure_ascii=False).encode()) > 60000:
        raise ProfferError("Selection exceeds the existing correction payload budget; narrow the selection", 413)
    response = await proffer._request(
        "POST", f"/reference-import/context/packages/{version}/review", json=body,
        headers={"X-authentik-uid": actor.subject_uid, "X-authentik-username": actor.username,
                 "Idempotency-Key": key},
    )
    receipt = proffer._json_payload(response, "native review receipt")
    if not isinstance(receipt, dict) or not receipt.get("receipt_ref") or not receipt.get("correction_ref"):
        raise ProfferError("Review outcome is unknown; retry the unchanged command to reconcile", 502)
    try:
        UUID(receipt["correction_ref"])
    except (ValueError, TypeError, AttributeError):
        raise ProfferError("Review returned an invalid revision; outcome is unknown", 502) from None
    return receipt


def _saved(row: dict) -> SavedSelection:
    fields = row["corrected_value"]["fields"]
    return SavedSelection(**fields, revision=row["correction_ref"], receipt_ref=row["receipt_ref"])


async def read_selection(anchor: UUID, selection_id: UUID, *, mode: MatterMode) -> SavedSelection:
    """Reopen the frozen manifest from the existing ledger, never rerun its query.

    Inputs: anchor/selection IDs and case mode. Output: exact saved membership and
    receipt. Effects: SELECT only; use query creation only for a new selection.
    """
    rows = await run_in_threadpool(repo.overlays, *_scope(mode), str(anchor), "u10:selection:" + str(selection_id))
    if not rows:
        raise ProfferError("Saved selection was not found", 404)
    return _saved(rows[0])


async def save_selection(body: SaveSelection, actor: ProfferDecisionActor, *, mode: MatterMode) -> SavedSelection:
    """Freeze a bounded complete query and save its explicit members and exclusions.

    Inputs: request ID, anchor and supported query. Output: persisted manifest.
    Effects: one native overlay write; retry reads the original manifest first so
    changed catalog membership cannot silently widen a committed selection.
    """
    scope = await _write_scope(mode)
    item = "u10:selection:" + str(body.selection_id)
    existing = await run_in_threadpool(repo.overlays, *scope, str(body.anchor_version), item)
    if existing:
        saved = _saved(existing[0])
        if saved.request != body or existing[0]["actor_subject_uid"] != actor.subject_uid:
            raise ProfferError("Selection ID already belongs to a different request", 409)
        return saved
    anchor = _pin(await run_in_threadpool(repo.source, *scope, str(body.anchor_version)))
    rows = await run_in_threadpool(repo.snapshot, *scope, body.query)
    if len(rows) > MAX_MEMBERS:
        raise ProfferError(f"More than {MAX_MEMBERS} sources match; narrow the query before saving", 413)
    by_id = {UUID(row["source_version_ref"]): _pin(row) for row in rows}
    if body.query.source_versions is not None and set(by_id) != set(body.query.source_versions):
        raise ProfferError("Explicit source selection is unavailable or no longer matches its filters", 409)
    if not set(body.excluded_versions).issubset(by_id):
        raise ProfferError("An exclusion does not belong to this query snapshot", 409)
    members = [pin for key, pin in by_id.items() if key not in body.excluded_versions]
    fields = {"selection_id": str(body.selection_id), "anchor_version": str(body.anchor_version),
              "request": body.model_dump(mode="json"), "members": [p.model_dump(mode="json") for p in members],
              "matched_count": len(rows)}
    key = hashlib.sha256(f"{actor.subject_uid}:{body.anchor_version}:{body.selection_id}".encode()).hexdigest()
    receipt = await _persist(body.anchor_version, item, fields, "", anchor, "u10-selection:" + key, actor)
    return SavedSelection(**fields, revision=receipt["correction_ref"], receipt_ref=receipt["receipt_ref"])


async def read_state(version: UUID, *, mode: MatterMode) -> ReviewState:
    """Read independent source marks/metadata and their exact current revisions.

    Inputs: registered source version. Output: editable state, provenance-based
    eligibility and native locator. Effects: SELECT only, no processing on open.
    """
    scope = _scope(mode)
    source = await run_in_threadpool(repo.source, *scope, str(version))
    rows = await run_in_threadpool(repo.overlays, *scope, str(version))
    if len(rows) > 200:
        raise ProfferError("Review state exceeds this editor's field bound", 413)
    fields = {row["field_key"].removeprefix("package:u10:"):
              {**row["corrected_value"]["fields"], "revision": row["correction_ref"],
               "receipt_ref": row["receipt_ref"]} for row in rows}
    eligible, reason = eligibility(source)
    return ReviewState(subject=_pin(source), fields=fields, evidence_candidate_eligible=eligible,
                       evidence_candidate_reason=reason)


async def apply_command(command: ReviewCommand, actor: ProfferDecisionActor, *, mode: MatterMode) -> CommandOutcome:
    """Apply one independent leave/set/clear edit through the native Go writer.

    Inputs: immutable command ID, source pin, expected revision and typed edits.
    Output: applied/unchanged/rejected/unknown with receipt when known. Effects:
    at most one append-only correction; exact replay reconciles a lost response.
    Pick per selected item; this never starts extraction, custody or transfer.
    """
    scope = await _write_scope(mode)
    source = await run_in_threadpool(repo.source, *scope, str(command.subject.source_version_ref))
    if _pin(source) != command.subject:
        return CommandOutcome(command_id=command.command_id, status="rejected", detail="Source pin changed; reopen the original version")
    if command.field == "evidence_candidate" and command.kind == "mark" and command.change.action == "set":
        eligible, reason = eligibility(source)
        if not eligible:
            return CommandOutcome(command_id=command.command_id, status="rejected", detail=reason)
    fields = {}
    if command.change.action != "leave":
        fields["value"] = command.change.value if command.change.action == "set" else (False if command.kind == "mark" else None)
        fields["cleared"] = command.change.action == "clear"
    if command.note.action != "leave":
        fields["note"] = command.note.value if command.note.action == "set" else None
    if not fields:
        return CommandOutcome(command_id=command.command_id, status="unchanged")
    item = f"u10:{command.kind}:{command.field}"
    # Actor+command key is stable across timeouts, but a changed body conflicts at
    # the native writer. Do not derive a new key from changed content on retry.
    key = hashlib.sha256(f"{actor.subject_uid}:{command.command_id}".encode()).hexdigest()
    try:
        receipt = await _persist(command.subject.source_version_ref, item, fields,
                                 str(command.expected_revision), command.subject, "u10-command:" + key, actor)
    except ProfferError as error:
        known = error.status_code in {400, 401, 403, 404, 409, 413, 422}
        return CommandOutcome(command_id=command.command_id, status="rejected" if known else "unknown",
                              detail=error.detail if known else "Save outcome is unknown. Retry this unchanged command to reconcile.")
    return CommandOutcome(command_id=command.command_id, status="applied",
                          revision=receipt["correction_ref"], receipt_ref=receipt["receipt_ref"])
