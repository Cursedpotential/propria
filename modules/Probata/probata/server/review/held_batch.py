"""P3 read: one package run's held Brain batch, every candidate mapped to its native turn and role.

Byline: Claude Code · Opus 5.5 · 2026-11-22 (task brainwire, MVP Phase 2: "Add the authenticated, package-scoped P3 read
in the existing Processing/Review surface"). Route: ``GET /api/review/runs/{workflow_id}/held-batch?batch_key=…``
(plan_routes.py). Deciding stays the existing ``candidate-decision`` route (routes.py) and the ``candidate_decision``
Update.

The batch's record comes from the run, never from the caller, and from a durable place first:

1. the decision store: once Matt's P3 decision on the batch is applied, its stored ``outcome`` (the run's
   DecisionResult) carries ``brain_batch``: the file, its source and plan pins and the exact Brain documents S3c
   recorded (parent ruling 2026-11-22: the read must not depend on Temporal's 30-day history);
2. before that decision, the open run's ``progress`` (an open run keeps its history): the member holding
   ``batch_key`` and its S3c receipt with the same recorded documents.

The plan is read by its exact ref and must carry the recorded stored revision and digest. Each recorded document is
read by its ID (``GET /v1/documents/{id}/held``; the filtered ``/v1/review/held`` listing is discovery only) and its
record locator and chunk are checked against the plan. Each candidate's code-point span (``span.cpStart``/``cpEnd``
over the submitted text, never the UTF-16 offsets) is mapped through the plan's submitted-text layout to the native
turns it covers. A candidate whose span covers a role that is not a person's (``brain_handoff.PERSON_ROLES``) is
marked ``generated``: those words are never a person's statement (COVERAGE S6). A candidate without an exact span has
``source: null`` and counts as role unproven. With a stored decision each candidate also says what Matt did with it
(kept, rejected, or still held). Read-only everywhere.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from typing import Any
from urllib.parse import quote

from fastapi import HTTPException

PAGE = 200  # one Brain held-candidate read (the Brain's own limit)
PAGE_CANDIDATES = 1000  # one browser page: whole documents until this many candidates are read
RECORD_KEYS = (
    "batch_key",
    "package_id",
    "file_key",
    "source_type",
    "occurrence_id",
    "version_id",
    "generation_id",
    "plan_ref",
    "plan_store_revision",
    "plan_digest",
    "candidate_count",
    "left_behind_count",
    "unsent_no_source_time_count",
    "documents",
)


def record_from_decision(row: dict[str, Any] | None, batch_key: str) -> dict[str, Any] | None:
    """The batch record an applied P3 decision stored (``outcome.brain_batch``), or None."""
    outcome = (row or {}).get("outcome")
    record = outcome.get("brain_batch") if isinstance(outcome, dict) else None
    if not isinstance(record, dict) or record.get("batch_key") != batch_key:
        return None
    return {key: record.get(key) for key in RECORD_KEYS}


def record_from_progress(progress: Any, batch_key: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """The batch record from an open run's progress, and the member's live state; 404 when no member holds it."""
    if not isinstance(progress, dict):
        raise HTTPException(503, "the run's progress answer is not readable")
    for member in progress.get("members") or []:
        if isinstance(member, dict) and member.get("batch_key") == batch_key:
            receipt = member.get("brain_documents") or {}
            record = {
                "batch_key": batch_key,
                "package_id": progress.get("package_id"),
                "file_key": member.get("file_key"),
                "source_type": member.get("source_type"),
                "occurrence_id": member.get("occurrence_id"),
                "version_id": member.get("version_id"),
                "generation_id": member.get("generation_id"),
                "plan_ref": member.get("plan_ref"),
                "plan_store_revision": member.get("plan_store_revision"),
                "plan_digest": member.get("plan_digest"),
                "candidate_count": member.get("held_candidates"),
                "left_behind_count": receipt.get("left_behind_count"),
                "unsent_no_source_time_count": receipt.get("unsent_no_source_time_count"),
                "documents": receipt.get("documents") or [],
            }
            state = {key: member.get(key) for key in ("stage", "pause", "revision", "decisions")}
            return record, state
    raise HTTPException(404, f"no held batch {batch_key} in this run")


def _pin(record: dict[str, Any], plan: dict[str, Any], platform_store: str) -> Any:
    from server.context_chunks.brain_handoff import BrainPlanPin

    # matter_id is the plan's own (the run's records do not carry it); every other pin is the run's.
    return BrainPlanPin(
        platform_store=platform_store,
        matter_id=str(plan.get("matter_id") or ""),
        package_id=str(record.get("package_id") or ""),
        file_key=str(record.get("file_key") or ""),
        occurrence_id=str(record.get("occurrence_id") or ""),
        version_id=str(record.get("version_id") or ""),
        generation_id=str(record.get("generation_id") or ""),
        plan_ref=str(record.get("plan_ref") or ""),
        plan_revision=int(record.get("plan_store_revision") or 0),
        plan_digest=str(record.get("plan_digest") or ""),
    )


def _source(layout: Any, span: Any) -> dict[str, Any] | None:
    """Where a candidate's span lands in the native turns, or None when it has no exact code-point span."""
    from server.context_chunks.brain_handoff import HandoffInputError, resolve_submitted_span

    if not isinstance(span, dict) or span.get("exact") is False:
        return None
    start, end = span.get("cpStart"), span.get("cpEnd")
    if type(start) is not int or type(end) is not int:
        return None
    try:
        resolved = resolve_submitted_span(layout, start, end)
    except HandoffInputError:
        return None
    return {
        "generated": resolved.generated,
        "mixed_roles": resolved.mixed_roles,
        "touches_label": resolved.touches_label,
        "roles": sorted({turn.role for turn in resolved.turns}),
        "turns": [
            {
                "ordinal": turn.ordinal,
                "native_id": turn.native_id,
                "message_id": turn.message_id,
                "role": turn.role,
                "turn_cp_start": turn.turn_cp_start,
                "turn_cp_end": turn.turn_cp_end,
            }
            for turn in resolved.turns
        ],
    }


def correction_form() -> dict[str, list[str] | None]:
    """The P3 "Modify to keep" fields S5 publishes, with their allowed values (None = free text or a date).

    One definition: the kinds S5 has a writer for and the claim table's own stance and knowledge-basis values
    (package_analysis_projection), so the screen never restates them.
    """
    from server.temporal.package_analysis_projection import CLAIM_LABELS, KNOWLEDGE_BASES, STANCES

    return {"kind": sorted(CLAIM_LABELS | {"event"}), "said_by": None, "occurred_at": None,
            "stance": sorted(STANCES), "knowledge_basis": sorted(KNOWLEDGE_BASES), "certainty": None}

def _verdicts(decision: dict[str, Any] | None) -> tuple[set[str], set[str]]:
    payload = (decision or {}).get("payload")
    if not isinstance(payload, dict):
        return set(), set()
    return set(payload.get("ticked") or []), set(payload.get("rejected") or [])


def _detail(brain: Any, document_id: str, details: dict[str, Any]) -> dict[str, Any]:
    """The Brain document header and run ledger, read once per document."""
    if document_id not in details:
        details[document_id] = brain.get(f"/v1/documents/{quote(document_id, safe='')}") or {}
    return details[document_id]


def _held_rows(brain: Any, document_id: str, chunk: Any, details: dict[str, Any], *, audit: bool) -> Iterator[dict[str, Any]]:
    """Every candidate the Brain held for review on one recorded document, checked against its plan chunk.

    Before a P3 decision the held listing is read page by page (``GET /v1/documents/{id}/held``, with the quoted
    words). After a decision, committed and rejected candidates leave that listing, so the batch is read from the
    candidate audit view (``GET /v1/documents/{id}/candidates``) restricted to the rows the Brain held (``heldAt``),
    with their native ``status`` and ``commitRef``: the decided batch stays whole. Effects: Brain GETs only.
    """
    if audit:
        meta = _detail(brain, document_id, details).get("objectMeta") or {}
        rows = [row for row in (brain.get(f"/v1/documents/{quote(document_id, safe='')}/candidates") or {}).get(
            "candidates") or [] if row.get("heldAt")]
        pages: Iterator[tuple[dict[str, Any], list[dict[str, Any]]]] = iter([(meta, rows)])
    else:
        pages = _held_pages(brain, document_id)
    for index, (meta, rows) in enumerate(pages):
        if index == 0 and (meta.get("record_locator") != chunk.record_locator or meta.get("chunk_id") != chunk.chunk_id):
            raise HTTPException(409, f"Brain document {document_id} is not chunk {chunk.chunk_id} of this plan")
        yield from rows


def _held_pages(brain: Any, document_id: str) -> Iterator[tuple[dict[str, Any], list[dict[str, Any]]]]:
    start: int | None = 0
    while start is not None:
        page = brain.held_page(document_id, start, PAGE)
        yield page.get("objectMeta") or {}, page.get("candidates") or []
        start = page.get("next")


def read_held_batch(
    record: dict[str, Any],
    workflow_id: str,
    platform_store: str,
    opener: Callable[[str], AbstractContextManager[Any]],
    brain: Any,
    *,
    decision: dict[str, Any] | None = None,
    state: dict[str, Any] | None = None,
    after_document: int = -1,
    candidate_budget: int | None = None,
) -> dict[str, Any]:
    """Read one held batch for P3 from its recorded documents, whole, or one page of whole documents.

    Inputs: the batch record (``record_from_decision`` or ``record_from_progress``), the run, the store and a Brain
    client; the applied P3 decision row when there is one; the run's live member state when read from progress; the
    page cursor ``after_document`` (index of the last recorded document already read, -1 to start) and
    ``candidate_budget`` (stop after the document that reaches it; None reads every remaining document).
    Output: the record's pins and counts, the decision (ID, ticked, rejected) or live state, and per recorded document
    its chunk and held candidates, each with ``source`` and, after a decision, ``p3`` (kept, rejected or held);
    ``next_after_document`` is the cursor for the next page, or None when the last recorded document was read.
    Effects: one plan SELECT, one Brain GET per page and one run-provenance GET per document with candidates.
    Raises HTTPException 409 (not an AI chat, plan or
    document off the record's pins) or 404/503 from the plan read.
    """
    from server.context_chunks.brain_handoff import HandoffInputError, submitted_layout

    from .plan_routes import read_plan

    if record.get("source_type") != "ai_chat":
        raise HTTPException(409, "only an AI chat's batch goes to the Brain")
    plan, revision = read_plan(platform_store, str(record.get("plan_ref") or ""), opener)
    pin = _pin(record, plan, platform_store)
    try:
        layout = submitted_layout(plan, revision, pin)
    except HandoffInputError as error:
        raise HTTPException(409, f"the stored plan does not match the run's pins: {error}") from None
    chunks = {chunk.chunk_id: chunk for chunk in layout}
    ticked, rejected = _verdicts(decision)
    documents: list[dict[str, Any]] = []
    total = generated = unproven = 0
    recorded = record.get("documents") or []
    next_after: int | None = None
    details: dict[str, Any] = {}
    for index, pair in enumerate(recorded):
        if index <= after_document:
            continue
        if candidate_budget is not None and total >= candidate_budget:
            next_after = index - 1
            break
        if not isinstance(pair, list) or len(pair) != 2 or pair[0] not in chunks:
            raise HTTPException(409, f"recorded document {pair!r} is not one of this plan's chunks")
        chunk, document_id = chunks[pair[0]], str(pair[1])
        candidates: list[dict[str, Any]] = []
        runs_by_id: dict[str, Any] | None = None
        for candidate in _held_rows(brain, document_id, chunk, details, audit=decision is not None):
            run_id = candidate.get("runId")
            if isinstance(run_id, str) and run_id and runs_by_id is None:
                detail = _detail(brain, document_id, details)
                if detail.get("id") != document_id:
                    raise HTTPException(409, "Brain extraction runs do not belong to the selected document")
                runs_by_id = {run["runId"]: run for run in detail.get("runs") or [] if run.get("runId")}
            source = _source(chunk, candidate.get("span"))
            generated += 1 if source and source["generated"] else 0
            unproven += 1 if source is None else 0
            entry = {**candidate, "source": source}
            run = runs_by_id.get(run_id) if runs_by_id is not None and isinstance(run_id, str) else None
            if run and all(isinstance(run.get(key), str) and run[key] for key in ("packId", "packVersion")):
                entry["extraction_pack"] = {"id": run["packId"], "version": run["packVersion"]}
            if decision is not None:
                cid = candidate.get("id")
                entry["p3"] = "kept" if cid in ticked else "rejected" if cid in rejected else "held"
            candidates.append(entry)
            total += 1
        documents.append(
            {
                "document_id": document_id,
                "chunk_id": chunk.chunk_id,
                "conversation_id": chunk.conversation_id,
                "record_locator": chunk.record_locator,
                "occurred_from": chunk.occurred_from,
                "occurred_to": chunk.occurred_to,
                "candidates": candidates,
            }
        )
    answer: dict[str, Any] = {
        "workflow_id": workflow_id,
        **{key: record.get(key) for key in RECORD_KEYS if key != "documents"},
        "plan_revision": revision,
        "record_source": "decision_store" if decision is not None else "run_progress",
        "candidates_read": total,
        "generated_count": generated,
        "role_unproven_count": unproven,
        "document_count": len(recorded),
        "after_document": after_document,
        "next_after_document": next_after,
        "correction_form": correction_form(),
        "documents": documents,
    }
    if decision is not None:
        answer["decision"] = {
            "decision_id": decision.get("decision_id"),
            "revision": decision.get("revision"),
            "applied_at": str(decision.get("applied_at") or ""),
            "ticked": sorted(ticked),
            "rejected": sorted(rejected),
        }
    if state is not None:
        answer["run"] = state
    return answer
