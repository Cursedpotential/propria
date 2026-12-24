"""Owner-triggered initial message sentiment on the existing workspace queue."""

from __future__ import annotations

import os
from datetime import timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field
from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError

from server import temporal_bridge
from server.api.task_routes import resolve_tasks
from server.analysis.message_discourse import DiscourseReceipt, pin_discourse_run
from server.analysis.message_sentiment import (
    RUN_PREFIX, WORKFLOW, MessageID, Receipt, Selection, SelectionError, read_selection,
)
from server.analysis.message_stretch_review import stage_message_stretch
from server.decider import Decider, require_decider
from server.case_management.service import CaseManagementError

Owner = Annotated[Decider, Depends(require_decider)]
RunID = Annotated[str, Path(pattern="^" + RUN_PREFIX + r"[0-9a-f]{64}$")]
router = APIRouter(prefix="/v1/sms/sentiment/runs", tags=["sms"])


class SentimentRun(BaseModel):
    run_id: str
    state: str
    receipt: Annotated[Receipt | DiscourseReceipt, Field(discriminator="recipe")] | None = None
    error: str | None = None


class StretchSourceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: MessageID
    revision: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    stretch_start: int | None = Field(default=None, ge=1, le=32)


class StretchReviewInput(StretchSourceInput):
    comparison_candidate: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class StandaloneStretchReviewInput(StretchSourceInput):
    matter_id: UUID
    approve_source_scope: Literal[True]


class StretchReviewReceipt(BaseModel):
    candidate_id: str


@router.get("/{run_id}", operation_id="getInitialMessageSentimentRun")
async def read_run(run_id: RunID, _actor: Owner) -> SentimentRun:
    try:
        run = await temporal_bridge.describe(run_id)
    except temporal_bridge.BridgeError as exc:
        raise HTTPException(404 if exc.kind == "not_found" else 503, "Sentiment run is unavailable.") from None
    if run.get("workflow_type") != WORKFLOW:
        raise HTTPException(404, "Sentiment run not found.")
    state = run["status"]
    if state == "completed":
        client = await temporal_bridge.connect()
        receipt = await client.get_workflow_handle(run_id).result()
        return SentimentRun(run_id=run_id, state=state, receipt=receipt)
    return SentimentRun(
        run_id=run_id, state=state,
        error=None if state == "running" else "The model did not produce a saved result. Retry the same selection.",
    )


@router.post("/{run_id}/review", operation_id="stageMessageStretchReview")
async def stage_review(run_id: RunID, body: StretchReviewInput | StandaloneStretchReviewInput, actor: Owner) -> StretchReviewReceipt:
    if actor.is_test:
        raise HTTPException(403, "The test caller cannot stage reviews of real messages")
    run = await read_run(run_id, actor)
    if not isinstance(run.receipt, DiscourseReceipt):
        raise HTTPException(409, "Complete the initial conversation analysis before staging a stretch")
    try:
        standalone = isinstance(body, StandaloneStretchReviewInput)
        candidate_id = await run_in_threadpool(
            stage_message_stretch, run.receipt, None if standalone else body.comparison_candidate,
            body.source_id, body.revision, stretch_start=body.stretch_start,
            matter_id=body.matter_id if standalone else None,
            approved_by=(actor.principal or actor.subject) if standalone else None,
        )
    except CaseManagementError as error:
        raise HTTPException(error.status_code, error.detail) from None
    except ValueError as error:
        raise HTTPException(409, str(error)) from None
    return StretchReviewReceipt(candidate_id=candidate_id)


@router.post("", status_code=202, operation_id="startInitialMessageSentimentRun")
async def start_run(body: Selection, actor: Owner, ontology_class_id: str | None = None,
                    rule_revision: str | None = None) -> SentimentRun:
    if len(body.message_ids) < 2:
        raise HTTPException(422, "Select at least two messages for conversation analysis.")
    _, routes = await resolve_tasks("sms-segmentation", "sms-decision")
    utility, decision = routes["sms-segmentation"], routes["sms-decision"]
    model = utility["model"]
    try:
        rows = await run_in_threadpool(read_selection, body)
    except SelectionError as exc:
        raise HTTPException(422, str(exc)) from None
    decision_model = decision["model"]
    snapshot = None
    if rule_revision and not ontology_class_id:
        raise HTTPException(422, "A rule revision requires a saved meaning")
    if ontology_class_id:
        from server.api.precision_search import load_search_class, rule_snapshot, _apply_deterministic_filters
        from server.api.sms_routes import _sql
        rule = await load_search_class(ontology_class_id)
        snapshot = rule_snapshot(rule)
        if rule_revision and rule_revision != snapshot["rule_revision"]:
            raise HTTPException(409, "Saved meaning changed. Review its current definition before extraction.")
        selected, = await _sql(
            "SELECT id, date, direction, sender AS sender_id, sender.name ?? sender.normalized_value AS sender, "
            "recipients AS recipient_ids, recipients.normalized_value AS recipients "
            "FROM $ids.map(|$id| type::record($id))",
            ids=[r["message_id"] for r in rows],
        )
        eligible = _apply_deterministic_filters(selected, rule.get("sender"), rule.get("recipient"),
                                                rule.get("date_from"), rule.get("date_to"))
        snapshot["targets"] = {row["id"]: row.get("direction") for row in eligible}
        if not snapshot["targets"]:
            raise HTTPException(422, "Selection has no targets in the scope of this saved meaning")
    pin = pin_discourse_run(rows, model, decision_model, snapshot, {
        "segmentation": utility["provider"], "decision": decision["provider"],
    })
    run_id = pin["run_id"]
    client = await temporal_bridge.connect()
    try:
        await client.start_workflow(
            WORKFLOW, pin, id=run_id, task_queue=os.environ["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
            execution_timeout=timedelta(minutes=12),
        )
    except WorkflowAlreadyStartedError:
        return await read_run(run_id, actor)
    return SentimentRun(run_id=run_id, state="running")
