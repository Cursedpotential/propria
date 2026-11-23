"""P3 read: one package run's held Brain batch, every candidate mapped to its native turn and role.

Byline: Claude Code · Opus 5.5 · 2026-11-22 (task brainwire, MVP Phase 2: "Add the authenticated, package-scoped P3 read
in the existing Processing/Review surface"). Route: ``GET /api/review/runs/{workflow_id}/held-batch?batch_key=…``
(plan_routes.py). Deciding stays the existing ``candidate-decision`` route (routes.py) and the ``candidate_decision``
Update.

Scope comes from the run, never from the caller: the run's ``progress`` names the file that holds ``batch_key``, its
package, source pins and approved plan pins. The plan is read by its exact ref and must carry the run's stored
revision and digest. The Brain is asked only for held documents of that package, occurrence, version and generation,
and only documents whose record locator is one of this plan's chunks are shown. Because the file is found in
``progress`` (not ``pending_reviews``), the batch stays readable after a partial decision: unticked items are still
held in the Brain.

Each candidate's code-point span (``span.cpStart``/``cpEnd`` over the submitted text; never the UTF-16 offsets) is
mapped back through the plan's submitted-text layout to the native turns it covers, with their role. A candidate
whose span lies in an assistant, system or tool turn is marked ``generated``: those words are never a person's
statement (COVERAGE S6, "zero assistant text credited to Matt"). Read-only everywhere.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any

from fastapi import HTTPException

MAX_CANDIDATES = 5000
PAGE = 200


def member_for_batch(progress: Any, batch_key: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """The run's progress and the member whose held batch is ``batch_key``; 404 when none, 409 when not an AI chat."""
    if not isinstance(progress, dict):
        raise HTTPException(503, "the run's progress answer is not readable")
    for member in progress.get("members") or []:
        if isinstance(member, dict) and member.get("batch_key") == batch_key:
            if member.get("source_type") != "ai_chat":
                raise HTTPException(409, "only an AI chat's batch goes to the Brain")
            return progress, member
    raise HTTPException(404, f"no held batch {batch_key} in this run")


def _pin(progress: dict[str, Any], member: dict[str, Any], plan: dict[str, Any], platform_store: str) -> Any:
    from server.context_chunks.brain_handoff import BrainPlanPin

    # matter_id is the plan's own (the run's progress does not carry it); every other pin is the run's.
    return BrainPlanPin(
        platform_store=platform_store,
        matter_id=str(plan.get("matter_id") or ""),
        package_id=str(progress.get("package_id") or ""),
        file_key=str(member.get("file_key") or ""),
        occurrence_id=str(member.get("occurrence_id") or ""),
        version_id=str(member.get("version_id") or ""),
        generation_id=str(member.get("generation_id") or ""),
        plan_ref=str(member.get("plan_ref") or ""),
        plan_revision=int(member.get("plan_store_revision") or 0),
        plan_digest=str(member.get("plan_digest") or ""),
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


def read_held_batch(
    progress: Any,
    workflow_id: str,
    batch_key: str,
    platform_store: str,
    opener: Callable[[str], AbstractContextManager[Any]],
    brain: Any,
) -> dict[str, Any]:
    """Read one held batch for P3. Inputs: the run's progress answer, the keys, the store opener and a Brain client.

    Output: the batch's file, pins, stage and decisions, and per held document its chunk and candidates, each with
    ``source`` (native turns, roles, ``generated``) or ``source: null`` when its span is not exact. Effects: one plan
    SELECT and Brain GETs. Raises HTTPException 404/409/503.
    """
    from server.context_chunks.brain_handoff import HandoffInputError, submitted_layout

    from .plan_routes import read_plan

    progress, member = member_for_batch(progress, batch_key)
    plan_ref = str(member.get("plan_ref") or "")
    plan, revision = read_plan(platform_store, plan_ref, opener)
    pin = _pin(progress, member, plan, platform_store)
    try:
        layout = submitted_layout(plan, revision, pin)
    except HandoffInputError as error:
        raise HTTPException(409, f"the stored plan does not match the run's pins: {error}") from None
    by_locator = {chunk.record_locator: chunk for chunk in layout}
    filters = {
        "package_id": pin.package_id,
        "occurrence_id": pin.occurrence_id,
        "version_id": pin.version_id,
        "generation_id": pin.generation_id,
    }
    documents: list[dict[str, Any]] = []
    total, truncated = 0, False
    for document in brain.held_documents(filters):
        meta = document.get("objectMeta") or {}
        chunk = by_locator.get(meta.get("record_locator"))
        if chunk is None or chunk.chunk_id != meta.get("chunk_id"):
            continue
        document_id = str(document.get("id"))
        candidates: list[dict[str, Any]] = []
        start: int | None = 0
        while start is not None and not truncated:
            page = brain.held_page(document_id, start, PAGE)
            for candidate in page.get("candidates") or []:
                if total >= MAX_CANDIDATES:
                    truncated = True
                    break
                candidates.append({**candidate, "source": _source(chunk, candidate.get("span"))})
                total += 1
            start = page.get("next")
        documents.append(
            {
                "document_id": document_id,
                "chunk_id": chunk.chunk_id,
                "conversation_id": chunk.conversation_id,
                "record_locator": chunk.record_locator,
                "occurred_from": chunk.occurred_from,
                "occurred_to": chunk.occurred_to,
                "held": (document.get("reviewHold") or {}).get("held"),
                "candidates": candidates,
            }
        )
    generated = sum(1 for d in documents for c in d["candidates"] if (c["source"] or {}).get("generated"))
    return {
        "workflow_id": workflow_id,
        "batch_key": batch_key,
        "package_id": pin.package_id,
        "file_key": pin.file_key,
        "occurrence_id": pin.occurrence_id,
        "version_id": pin.version_id,
        "generation_id": pin.generation_id,
        "plan_ref": pin.plan_ref,
        "plan_revision": revision,
        "stage": member.get("stage"),
        "pause": member.get("pause"),
        "revision": member.get("revision"),
        "decisions": member.get("decisions") or [],
        "held_candidates": member.get("held_candidates"),
        "brain_documents": member.get("brain_documents"),
        "candidate_count": total,
        "generated_count": generated,
        "truncated": truncated,
        "documents": documents,
    }
