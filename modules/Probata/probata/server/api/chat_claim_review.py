"""Platform extraction and review for attributed AI-chat claims."""

from __future__ import annotations

import asyncio
import os
import re
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError

from server import temporal_bridge
from server.analysis.chat_claim_runs import PUBLISH_DECISION, RUN_PREFIX, WORKFLOW, analysis_connection, publication, run_key
from server.decider import Decider, require_decider
from server.studio.chat_passage_routes import ChatPlanPin, OpenedPiece, OpenedTurn, PassageCitation
from server.studio.chat_passage_source import ApprovedPlanPending, ChatPassageSource
from server.temporal.package_analysis_projection import _checked_query, datetime_value, record_id

Owner = Annotated[Decider, Depends(require_decider)]
CandidateKey = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Status = Literal["pending", "accepted", "edited", "deferred", "rejected"]
ACTION_STATUS = {"accept": "accepted", "edit": "edited", "defer": "deferred", "reject": "rejected"}
ACTION_VERDICT = {"accept": ("keep", "keep"), "edit": ("correct", "modify_to_keep"),
                  "defer": ("tick", "not_now"), "reject": ("reject", "drop")}
PROJECTION = ("id, extraction_run_id, package_id, candidate_type, status, statement, exact_text, "
              "payload.citation AS citation, published_target")


class ExtractionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    citation: PassageCitation


class ExtractionRun(BaseModel):
    extraction_run_id: str
    state: str
    candidates: int | None = None
    model_calls: Literal[0] = 0
    error: str | None = None


class ChatCandidate(BaseModel):
    id: CandidateKey
    extraction_run_id: str
    package_id: str
    candidate_type: Literal["assertion"]
    status: Status
    statement: str
    exact_text: str
    citation: PassageCitation
    published_target: str | None = None


class CandidatePage(BaseModel):
    items: list[ChatCandidate]


class CandidateDetail(ChatCandidate):
    pieces: list[OpenedPiece]
    neighbors: list[OpenedTurn]


class DecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_key: UUID
    action: Literal["accept", "edit", "defer", "reject"]
    edited: str | None = Field(default=None, min_length=1, max_length=1200, pattern=r"\S")
    note: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def edit_matches_action(self):
        if (self.action == "edit") != (self.edited is not None):
            raise ValueError("Edit requires a replacement proposition")
        return self


class DecisionReceipt(BaseModel):
    candidate_id: CandidateKey
    decision_id: str
    status: Status
    published_target: str | None = None


def _candidate(row: dict) -> ChatCandidate:
    return ChatCandidate(**{**row, "id": str(row["id"].id),
                            "published_target": str(row["published_target"]) if row.get("published_target") else None})


def _checked_id(value: str):
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise HTTPException(404, "Claim candidate not found")
    return record_id("analysis_candidate", value)


def _read_candidate(candidate_id: str) -> ChatCandidate:
    with analysis_connection() as db:
        row = db.query(f"SELECT {PROJECTION} FROM ONLY $candidate WHERE source_kind = 'ai_conversation'",
                       {"candidate": _checked_id(candidate_id)}).first()
    if not row:
        raise HTTPException(404, "Claim candidate not found")
    return _candidate(row)


def _list(extraction_run_id: str, status: Status | None, kind: str, limit: int) -> CandidatePage:
    sql = f"SELECT {PROJECTION} FROM analysis_candidate WHERE source_kind = 'ai_conversation' AND candidate_type = 'assertion'"
    filters = (("extraction_run_id", extraction_run_id), ("status", status), ("candidate_type", kind))
    values = {field: value for field, value in filters if value}
    sql += "".join(f" AND {field} = ${field}" for field in values) + " ORDER BY created_at DESC, id LIMIT $limit"
    with analysis_connection() as db:
        rows = db.query(sql, {**values, "limit": limit}).first()
    return CandidatePage(items=[_candidate(row) for row in rows])


def _decision_for_key(db, key: str):
    return next(iter(db.query("SELECT * FROM review_decision WHERE request_key = $key LIMIT 1", {"key": key}).first()), None)


def _decide(candidate_id: str, body: DecisionInput, actor: Decider) -> DecisionReceipt:
    candidate_ref = _checked_id(candidate_id)
    key = str(body.request_key)
    stamped = datetime.now(UTC)
    request_value = body.model_dump(mode="json", exclude={"request_key"}, exclude_none=True)
    with analysis_connection() as db:
        candidate = db.query("SELECT * FROM ONLY $candidate", {"candidate": candidate_ref}).first()
        if not candidate or candidate["source_kind"] != "ai_conversation" or candidate["candidate_type"] != "assertion":
            raise HTTPException(404, "Claim candidate not found")
        previous = _decision_for_key(db, key)
        status = ACTION_STATUS[body.action]
        verdict, disposition = ACTION_VERDICT[body.action]
        decision = record_id("review_decision", [candidate_ref, "disposition", datetime_value(stamped)])
        if not previous:
            if candidate["status"] not in {"pending", "deferred"}:
                raise HTTPException(409, "This candidate already has a final decision")
            action = {"target": candidate_ref, "target_field": "disposition", "verdict": verdict,
                      "candidate_disposition": disposition, "surface": "P3", "request_key": key,
                      "reason": body.note, "decided_value": {"v": request_value},
                      "decided_by": actor.principal or actor.subject, "decided_at": datetime_value(stamped)}
            target = {"claim": None, "revision": None, "snapshot": None, "claim_content": None,
                      "snapshot_content": None, "prior_revision": None, "prior_content": None}
            if body.action in {"accept", "edit"}:
                target = publication(candidate, candidate_id, stamped, decision, body.edited)
            _checked_query(db, PUBLISH_DECISION, {
                "candidate": candidate_ref, "decision": decision, "action": action, "status": status,
                "edit": {"statement": body.edited} if body.edited is not None else None,
                "revision_cause": "correction" if body.action == "edit" else "review", **target,
            })
            previous = _decision_for_key(db, key)
            candidate = db.query("SELECT * FROM ONLY $candidate", {"candidate": candidate_ref}).first()
        if (not previous or str(previous["target"]) != str(candidate_ref)
                or previous.get("decided_by") != (actor.principal or actor.subject)
                or (previous.get("decided_value") or {}).get("v") != request_value):
            raise HTTPException(409, "This request key belongs to a different decision")
        return DecisionReceipt(candidate_id=candidate_id, status=status, decision_id=str(previous["id"]),
                               published_target=str(candidate["published_target"])
                               if status in {"accepted", "edited"} and candidate.get("published_target") else None)


def chat_claim_router(studio) -> APIRouter:
    router = APIRouter(prefix="/v1", tags=["chat-claim-review"])
    sources = ChatPassageSource(studio)

    async def approved_source(citation: PassageCitation):
        if citation.scope.model_dump(exclude_none=True) or len(citation.spans) > 32:
            raise HTTPException(422, "Choose up to 32 spans in the current approved chat")
        pin = citation.model_dump(include=set(ChatPlanPin.model_fields))
        try:
            source = await sources.approved(citation.package_id, expected_pin=pin)
        except ApprovedPlanPending:
            raise HTTPException(409, "This chat has no matching approved passage plan") from None
        if citation.chunk_id not in source.chunks or citation.chunk_id in source.exclusions:
            raise HTTPException(404, "This passage is outside the approved plan")
        return source

    @router.post("/extraction/runs", status_code=202, operation_id="startApprovedChatClaimExtraction")
    async def start_extraction(body: ExtractionInput, _actor: Owner) -> ExtractionRun:
        await approved_source(body.citation)
        citation = body.citation.model_dump(mode="json", exclude_none=True)
        run_id = run_key(citation)
        client = await temporal_bridge.connect()
        try:
            await client.start_workflow(
                WORKFLOW, {"citation": citation, "run_id": run_id}, id=run_id,
                task_queue=os.environ["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
                id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
                id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
                execution_timeout=timedelta(minutes=15),
            )
        except WorkflowAlreadyStartedError:
            return await run_status(run_id, _actor)
        return ExtractionRun(extraction_run_id=run_id, state="running")

    @router.get("/extraction/runs/{run_id}", operation_id="getApprovedChatClaimExtraction")
    async def run_status(run_id: str, _actor: Owner) -> ExtractionRun:
        if not run_id.startswith(RUN_PREFIX) or not re.fullmatch(r"[0-9a-f]{64}", run_id.removeprefix(RUN_PREFIX)):
            raise HTTPException(404, "Chat extraction run not found")
        try:
            run = await temporal_bridge.describe(run_id)
        except temporal_bridge.BridgeError as error:
            raise HTTPException(404 if error.kind == "not_found" else 503, "Chat extraction run is unavailable") from None
        state = run["status"]
        if state == "completed":
            client = await temporal_bridge.connect()
            receipt = await client.get_workflow_handle(run_id).result()
            return ExtractionRun(state=state, **receipt)
        return ExtractionRun(extraction_run_id=run_id, state=state,
                             error=None if state == "running" else "Chat extraction did not complete. Retry the same passage.")

    @router.get("/review/queue", operation_id="listChatClaimReviewQueue")
    def queue(_actor: Owner, limit: Annotated[int, Query(ge=1, le=100)] = 30) -> CandidatePage:
        return _list("", "pending", "", limit)

    @router.get("/review/candidates", operation_id="listChatClaimCandidates")
    def candidates(_actor: Owner, extraction_run_id: str = "", status: Status | None = None, type: str = "",
                   limit: Annotated[int, Query(ge=1, le=100)] = 30) -> CandidatePage:
        return _list(extraction_run_id, status, type, limit)

    @router.get("/review/candidates/{candidate_id}", operation_id="readChatClaimCandidate")
    async def candidate(candidate_id: str, _actor: Owner) -> CandidateDetail:
        row = await asyncio.to_thread(_read_candidate, candidate_id)
        source = await approved_source(row.citation)
        original = await sources.reopen(source, row.citation.chunk_id, exact_pieces=[
            span.model_dump() for span in row.citation.spans], include_neighbors=True)
        if [piece["text"] for piece in original["pieces"]] != [row.exact_text]:
            raise HTTPException(409, "The saved candidate no longer matches its exact source")
        return CandidateDetail(**row.model_dump(), pieces=original["pieces"], neighbors=original["neighbors"])

    @router.post("/review/candidates/{candidate_id}/decision", operation_id="decideChatClaimCandidate")
    async def decide(candidate_id: str, body: DecisionInput, actor: Owner) -> DecisionReceipt:
        if actor.is_test:
            raise HTTPException(403, "The test caller cannot decide real chat claims")
        if body.action in {"accept", "edit"}:
            await candidate(candidate_id, actor)
        return await asyncio.to_thread(_decide, candidate_id, body, actor)

    return router
