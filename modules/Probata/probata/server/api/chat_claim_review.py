"""Platform extraction and review for attributed AI-chat claims."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from temporalio.client import WorkflowFailureError
from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError

from server import temporal_bridge
from server.analysis import human_message_review as human_review
from server.analysis.chat_claim_runs import RECIPE, RUN_PREFIX, SEMANTIC, WORKFLOW, analysis_connection, key, run_key
from server.analysis.chat_claim_snapshot import CONVERSATION_RUN_PREFIX, SnapshotUnavailable, cache_enabled
from server.analysis.chat_person_matches import exclamations, normalized
from server.analysis.claim_assessment import DecisionInput, assessment_revision, read_assessment, review_command
from server.analysis.message_discourse import Stretch
from server.analysis.message_sentiment import Selection
from server.analysis.message_stretch_review import KIND, SOURCE_KIND, verify_message_stretch
from server.case_management.service import CaseManagementError
from server.decider import Decider, require_decider
from server.studio.chat_passage_routes import ChatPlanPin, OpenedPiece, OpenedTurn, PassageCitation
from server.studio.chat_passage_source import ApprovedPlanPending, ChatPassageSource
from server.temporal.package_analysis_projection import record_id

Owner = Annotated[Decider, Depends(require_decider)]


CandidateKey = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Status = Literal["pending", "accepted", "edited", "deferred", "rejected"]
REVIEWABLE = (
    "((source_kind = 'ai_conversation' AND payload.citation != NONE) OR "
    "(source_kind = 'human_messaging' AND payload.message_pins != NONE AND "
    "(candidate_type = 'behavior_observation' OR (candidate_type IN ['assertion','event_candidate'] "
    "AND payload.typed_preview != NONE))))"
)
PROJECTION = ("id, extraction_run_id, package_id, source_kind, candidate_type, status, statement, exact_text, "
              "payload.citation AS citation, published_target, source_role, payload.reading AS reading, "
              "payload.pass_number AS pass_number, payload.mentions AS mentions, payload.account_id AS account_id, "
              "payload.semantic[0].form AS form, payload.semantic[0].occurrence_year AS occurrence_year")


class HumanPreviewInput(Selection):
    matter_id: UUID
    approve_source_scope: Literal[True]


class HumanPreviewStage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preview_ids: list[CandidateKey] = Field(min_length=1, max_length=100)
    approve_source_scope: Literal[True]


async def _human_preview_receipt(run_id: str):
    if not re.fullmatch(re.escape(human_review.RUN_PREFIX) + "[a-f0-9]{64}", run_id):
        raise HTTPException(404, "Human reading preview not found")
    try:
        execution = await temporal_bridge.describe(run_id)
    except temporal_bridge.BridgeError as error:
        raise HTTPException(404 if error.kind == "not_found" else 503, "Human reading preview unavailable") from None
    if execution.get("workflow_type") != human_review.WORKFLOW:
        raise HTTPException(404, "Human reading preview not found")
    state = execution["status"]
    if state == "completed":
        client = await temporal_bridge.connect()
        return state, await client.get_workflow_handle(run_id).result()
    return state, None


async def _baseline(run_id: str, citation: dict, *, replay: bool = False) -> dict:
    """Freeze only verified offsets and controlled codes. Prior text stays in the source."""
    import json

    if not re.fullmatch(re.escape(RUN_PREFIX) + "[a-f0-9]{64}", run_id):
        raise HTTPException(422, "Choose an extraction run as the baseline")
    try:
        client = await temporal_bridge.connect()
        history = await client.get_workflow_handle(run_id).fetch_history()
        initial = history.events[0].workflow_execution_started_event_attributes
        original = json.loads(initial.input.payloads[0].data)
        if initial.workflow_type.name != WORKFLOW:
            raise HTTPException(409, "Select a chat extraction workflow")
        if not replay and original["citation"] != citation:
            raise HTTPException(409, "The baseline must use this exact original selection and scope")
        if not history.events[-1].HasField("workflow_execution_completed_event_attributes"):
            raise HTTPException(409, "The baseline has not completed successfully")
        if replay:
            old = original["citation"]
            def scope(cit):
                return ({k: v for k, v in cit.items() if k not in ("chunk_id", "spans")},
                        {s["conversation_id"] for s in cit["spans"]})
            saved = original.get("settings") or {}
            if (scope(old) != scope(citation) or not saved.get("passes") or not saved.get("fresh")
                    or saved.get("baseline") or original["recipe"] != SEMANTIC):
                raise HTTPException(409, "Use a completed fresh run in this same approved conversation")
            return saved
        readings, issues = [], []
        for event in history.events:
            if event.HasField("activity_task_completed_event_attributes"):
                payload = event.activity_task_completed_event_attributes.result.payloads[0]
                result = json.loads(payload.data)
                state = result.get("semantic", {})
                if "units" in result:
                    readings = list(state.get("metadata", []))
                    issues = list(state.get("issues", []))
                elif "extra" in result:
                    readings.extend(state.get("metadata", []))
                    issues.extend(state.get("issues", []))
        return {"run_id": run_id, "issues": issues, "readings": [
            {k: item[k] for k in ("unit", "form", "checks") if k in item} for item in readings]}
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(409, "Could not read the original extraction receipt") from error


async def _extraction_settings(mode_id: str | None, fresh: bool) -> dict:
    from server.api.chat_model_settings import load_settings
    saved = await load_settings()
    selected = saved.active_mode if mode_id is None else mode_id
    mode = next((item for item in saved.modes if item.id == selected), None)
    if mode is None:
        raise HTTPException(409, "Select a saved extraction mode")
    from server.core.chat_pass_config import resolve_pass
    try:
        steps = [resolve_pass(step) for step in mode.passes if step.enabled]
    except (ValueError, OSError) as exc:
        raise HTTPException(409, "Check the selected extraction prompt and variables") from exc
    names = {step["task"] for step in steps}
    if names - saved.tasks.keys():
        raise HTTPException(409, "Choose and save the models for all enabled passes")
    for step in steps:
        # Temporal's Go worker serializes whole numbers without a decimal.
        if step["timeout_seconds"].is_integer():
            step["timeout_seconds"] = int(step["timeout_seconds"])
        for name, value in step["parameters"].items():
            if isinstance(value, float) and value.is_integer():
                step["parameters"][name] = int(value)
    return {"exclamations": exclamations(), "revision": saved.revision, "active_mode": selected, "passes": steps,
                "tasks": {k: saved.tasks[k].model_dump(mode="json") for k in sorted(names)},
                "fresh": fresh}

class ExtractionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    citation: PassageCitation
    semantic: bool = False
    fresh: bool = False
    baseline_run_id: str | None = None
    replay_settings_from: str | None = None
    mode_id: str | None = None


class ConversationExtractionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    citation: PassageCitation
    mode_id: str | None = None
    expected_run_id: str | None = None
    include_assistant_case_material: bool = False


class ConversationExtractionRun(BaseModel):
    extraction_run_id: str
    state: str
    windows: int = 0
    completed: int = 0
    failed: int = 0
    candidates: int = 0
    model_calls: int = 0
    error: str | None = None


class ExtractionRun(BaseModel):
    extraction_run_id: str
    state: str
    baseline_run_id: str | None = None
    candidates: int | None = None
    model_calls: int = Field(default=0, ge=0)
    additions: int = 0
    omissions: list[str] = Field(default_factory=list)
    first_candidate_id: CandidateKey | None = None
    reused: int = 0
    passes: list[dict] = Field(default_factory=list)
    mode_id: str | None = None
    settings_revision: int | None = None
    error: str | None = None


class ChatMention(BaseModel):
    person_ids: list[str] = Field(default_factory=list)
    label: str
    text: str
    start: int
    end: int


class ReviewCandidate(BaseModel):
    id: CandidateKey
    extraction_run_id: str
    status: Status
    statement: str
    exact_text: str
    published_target: str | None = None


class ChatCandidate(ReviewCandidate):
    package_id: str
    candidate_type: Literal[
        "assertion", "event_candidate", "question", "recollection", "interpretation", "lead",
        "theory", "strategy", "condition", "assessment", "draft_work", "draft_revision", "event_reconciliation",
    ]
    source_role: str
    reading: str | None = None
    form: str | None = None
    occurrence_year: int | None = None
    pass_number: int | None = None
    mentions: list[ChatMention] | None = None

    @model_validator(mode="after")
    def apply_vocabulary(self):
        for mention in self.mentions or []:
            if normalized(mention.text) in exclamations():
                mention.label = "EXCLAMATION"
                mention.person_ids = []
        return self

    account_id: CandidateKey | None = None
    citation: PassageCitation


class MessageStretchCandidate(ReviewCandidate):
    source_kind: Literal["human_messaging"] = "human_messaging"
    candidate_type: Literal["behavior_observation", "assertion", "event_candidate"]


class CandidatePage(BaseModel):
    items: list[ChatCandidate | MessageStretchCandidate]


class ConversationCandidatePage(BaseModel):
    items: list[ChatCandidate | MessageStretchCandidate]
    next_offset: int | None = None


class CandidateDetail(ChatCandidate):
    pieces: list[OpenedPiece]
    neighbors: list[OpenedTurn]
    semantic: list[dict] = Field(default_factory=list)
    model_settings: dict | None = None
    sentiment: list[dict] = Field(default_factory=list)


class CoveredReading(BaseModel):
    id: CandidateKey
    reading: str
    pass_number: int
    start: int
    end: int
    status: Status


class CoveredTurn(BaseModel):
    turn: int
    role: str
    text: str
    candidates: list[CoveredReading] = Field(default_factory=list)


class ConversationCoverage(BaseModel):
    turns: list[CoveredTurn]


def _conversation_readings(citation: PassageCitation, conversation: str):
    with analysis_connection() as db:
        return db.query(
            "SELECT id, status, exact_text, source_role, candidate_type, payload.reading AS reading, "
            "payload.pass_number AS pass_number, context_anchors[0] AS anchor FROM analysis_candidate "
            "WHERE source_kind = 'ai_conversation' AND package_id = $package "
            "AND payload.citation.occurrence_id = $occ AND payload.citation.version_id = $version "
            "AND payload.citation.generation_id = $generation AND payload.citation.plan_digest = $digest "
            "AND context_anchors[0].conversation_id = $conversation",
            {"package": citation.package_id, "occ": citation.occurrence_id, "version": citation.version_id,
             "generation": citation.generation_id, "digest": citation.plan_digest, "conversation": conversation},
        ).first()


def _reading_detail(candidate_id: str) -> dict:
    with analysis_connection() as db:
        row = db.query("SELECT payload.sentiment AS sentiment, payload.semantic AS semantic, payload.model_settings AS model_settings, "
                       "payload.semantic_runs AS reviews FROM ONLY $id",
                       {"id": _checked_id(candidate_id)}).first() or {}
    for review in row.get("reviews") or []:
        if review.get("semantic"):
            row.update(review)
        elif review.get("sentiment"):
            row["sentiment"] = review["sentiment"]
    return row


class MessageStretchTurn(BaseModel):
    source_id: str
    raw_id: str
    revision: str
    source_version: str
    date: datetime
    speaker: str | None = None
    direction: str
    body: str
    cp_start: int
    cp_end: int


class MessageStretchDetail(MessageStretchCandidate):
    selected_id: str
    turns: list[MessageStretchTurn]
    analysis: Stretch | None = None
    typed_preview: dict | None = None
    segmentation_model: str
    decision_model: str
    input_cutoff: datetime
    published_revision: int | None = None


class DecisionReceipt(BaseModel):
    candidate_id: CandidateKey
    decision_id: str
    status: Status
    published_target: str | None = None


def _candidate(row: dict) -> ChatCandidate | MessageStretchCandidate:
    model = MessageStretchCandidate if row.get("source_kind") == SOURCE_KIND or row["candidate_type"] == KIND else ChatCandidate
    return model(**{**row, "id": str(row["id"].id),
                            "published_target": str(row["published_target"]) if row.get("published_target") else None})


def _checked_id(value: str):
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise HTTPException(404, "Claim candidate not found")
    return record_id("analysis_candidate", value)


def _read_candidate(candidate_id: str) -> ChatCandidate | MessageStretchCandidate:
    with analysis_connection() as db:
        row = db.query(f"SELECT {PROJECTION} FROM ONLY $candidate WHERE {REVIEWABLE}",
                       {"candidate": _checked_id(candidate_id)}).first()
    if not row:
        raise HTTPException(404, "Claim candidate not found")
    return _candidate(row)


def _list(extraction_run_id: str, status: Status | None, kind: str, limit: int) -> CandidatePage:
    sql = f"SELECT {PROJECTION} FROM analysis_candidate WHERE {REVIEWABLE}"
    filters = (("extraction_run_id", extraction_run_id), ("status", status), ("candidate_type", kind))
    values = {field: value for field, value in filters if value}
    sql += "".join(f" AND {field} = ${field}" for field in values) + " ORDER BY created_at DESC, id LIMIT $limit"
    with analysis_connection() as db:
        rows = db.query(sql, {**values, "limit": limit}).first()
    return CandidatePage(items=[_candidate(row) for row in rows])


def _message_detail(candidate: MessageStretchCandidate) -> MessageStretchDetail:
    with analysis_connection() as db:
        row = db.query(f"SELECT * FROM ONLY $id WHERE {REVIEWABLE}", {"id": _checked_id(candidate.id)}).first()
        if not row:
            raise HTTPException(404, "Message stretch is unavailable")
        published = None
        if row.get("published_target"):
            published = db.query("SELECT rev, described_conduct, kept FROM ONLY $id", {"id": row["published_target"]}).first()
            if not published or published["kept"] != row["decision"]:
                raise HTTPException(409, "Published observation no longer matches its review")
    try:
        normalized = verify_message_stretch(row)
    except ValueError as error:
        raise HTTPException(409, str(error)) from None
    turns = [MessageStretchTurn(**turn, cp_start=anchor["cp_start"], cp_end=anchor["cp_end"])
             for turn, anchor in zip(normalized, row["anchors"], strict=True)]
    return MessageStretchDetail(**{**_candidate(row).model_dump(),
                                   "statement": published["described_conduct"] if published else row["statement"]},
                                turns=turns, published_revision=published["rev"] if published else None,
                                **{field: row["payload"][field] for field in (
                                    "selected_id", "analysis", "input_cutoff", "segmentation_model", "decision_model",
                                )})


def _typed_message_detail(candidate: MessageStretchCandidate) -> MessageStretchDetail:
    with analysis_connection() as db:
        row = db.query(f"SELECT * FROM ONLY $id WHERE {REVIEWABLE}", {"id": _checked_id(candidate.id)}).first()
        if not row:
            raise HTTPException(404, "Typed human message reading is unavailable")
        published = None
        if row.get("published_target"):
            published = db.query("SELECT rev, proposition, description, quote, kept FROM ONLY $id",
                                 {"id": row["published_target"]}).first()
            if (not published or published["kept"] != row["decision"]
                    or (row["candidate_type"] == "assertion" and published.get("quote") != row["exact_text"])):
                raise HTTPException(409, "Published reading no longer matches its review")
    try:
        turns = human_review.verify_typed_message(row)
    except ValueError as error:
        raise HTTPException(409, str(error)) from None
    preview = row["payload"]["typed_preview"]
    anchor = preview["anchor"]
    opened = [MessageStretchTurn(**turn, cp_start=anchor["cp_start"] if turn["source_id"] == anchor["source_id"] else 0,
                                 cp_end=anchor["cp_end"] if turn["source_id"] == anchor["source_id"] else len(turn["body"] or ""))
              for turn in turns]
    statement = (published.get("proposition") or published.get("description")) if published else row["statement"]
    return MessageStretchDetail(**{**_candidate(row).model_dump(), "statement": statement},
                                selected_id=anchor["source_id"], turns=opened, typed_preview=preview,
                                segmentation_model=row["provenance"]["model_name"], decision_model="",
                                input_cutoff=turns[-1]["date"], published_revision=published["rev"] if published else None)


class ClaimTime(BaseModel):
    precision: Literal["exact", "day", "month", "year", "season", "range", "relative", "unknown"]
    start: datetime | None = None
    end: datetime | None = None
    basis: str | None = None
    relative_anchor: str | None = None
    relative_offset: str | None = None
    stated_words: str | None = None
    tz_name: str | None = None
    tz_offset_min: int | None = None
    tz_source: str | None = None


class ContextMessage(BaseModel):
    source_id: str
    body: str
    date: datetime
    direction: str | None = None
    speaker: str | None = None
    thread_id: str
    raw_id: str
    revision: str


class ClaimAssessment(BaseModel):
    workflow_id: str
    state: Literal["available", "running", "failed", "ready"]
    stage: str
    attempt: int | None = None
    card_id: str | None = None
    rev: int | None = None
    proposition: str | None = None
    assessment: str | None = None
    reasoning: str | None = None
    said_at: datetime | None = None
    occurred: ClaimTime | None = None
    occurred_stated: ClaimTime | None = None
    knowledge_as_of: datetime | None = None
    discovered_at: datetime | None = None
    missing: list[str] = Field(default_factory=list)
    limits: list[str] = Field(default_factory=list)
    messages: list[ContextMessage] = Field(default_factory=list)
    scanned: int | None = None
    recipe: str | None = None
    model_calls: Literal[0] = 0


class AssessmentContextTurn(BaseModel):
    id: str
    date: datetime
    body: str | None = None
    sender: str | None = None
    direction: str | None = None
    source_version: str | None = None


class AssessmentMessageContext(BaseModel):
    selected_id: str
    items: list[AssessmentContextTurn]


async def _start_review(workflow_id: str, request: str):
    client = await temporal_bridge.connect()
    try:
        return await client.start_workflow(
            "ReviewClaimAndAssess", request, id=workflow_id,
            task_queue=os.environ.get("PROFFER_INTERACTIVE_QUEUE") or os.environ["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    except WorkflowAlreadyStartedError as error:
        return client.get_workflow_handle(workflow_id, run_id=error.run_id)


def _assessment_state(candidate_id: str):
    _checked_id(candidate_id)
    try:
        with analysis_connection() as db:
            revision = assessment_revision(db, candidate_id)
            return revision, read_assessment(db, candidate_id, rev=revision)
    except ValueError as error:
        raise HTTPException(409, str(error)) from None


def _saved(candidate_id: str):
    return _assessment_state(candidate_id)[1]


def _review_command(candidate_id, body, actor, stage):
    _checked_id(candidate_id)
    try:
        return review_command(candidate_id, body, actor.principal or actor.subject, stage=stage)
    except ValueError as error:
        raise HTTPException(409, str(error)) from None


def _conversation_windows(rows: list[dict], pin: dict, *, include_assistant: bool = False) -> list[dict]:
    """Select each approved source character once across overlapping chunks."""
    seen: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)
    allowed_roles = {"human", "user", "assistant"} if include_assistant else {"human", "user"}
    windows = []
    for row in rows:
        spans = []
        for piece in row["pieces"]:
            if piece["role"] not in allowed_roles:
                continue
            turn = (piece["turn_id"], piece["field_pointer"])
            start, end = piece["start"], piece["end"]
            uncovered = []
            for lo, hi in sorted(seen[turn]):
                if hi <= start:
                    continue
                if lo >= end:
                    break
                if start < lo:
                    uncovered.append((start, lo))
                start = max(start, hi)
                if start >= end:
                    break
            if start < end:
                uncovered.append((start, end))
            for start, end in uncovered:
                spans.append({
                    "conversation_id": piece["conversation_id"],
                    "turn_id": turn[0],
                    "field_pointer": turn[1],
                    "start": start,
                    "end": end,
                })
            seen[turn].extend(uncovered)
        for index in range(0, len(spans), 32):
            windows.append({**pin, "chunk_id": row["chunk_id"], "spans": spans[index:index + 32], "scope": {}})
    return windows


def _conversation_candidates(run_ids: list[str], offset: int, limit: int) -> ConversationCandidatePage:
    if not run_ids:
        return ConversationCandidatePage(items=[])
    with analysis_connection() as db:
        rows = db.query(
            f"SELECT {PROJECTION}, created_at FROM analysis_candidate WHERE {REVIEWABLE} "
            "AND extraction_run_id IN $runs ORDER BY created_at ASC, id ASC LIMIT $limit START $offset",
            {"runs": run_ids, "limit": limit + 1, "offset": offset},
        ).first()
    return ConversationCandidatePage(
        items=[_candidate(row) for row in rows[:limit]],
        next_offset=offset + limit if len(rows) > limit else None,
    )


async def _submit_conversation(run_id: str, selections: list[dict], settings: dict) -> bool:
    """Send approved references to the Go agent. A retry uses the same pinned run."""
    path = os.environ.get("PROPRIA_STUDIO_SOCKET_PATH")
    if not path:
        raise HTTPException(503, "The Go worker connection is unavailable")
    settings = {**settings, "conversation_run": run_id}
    task = {
        "run_id": run_id, "recipe": SEMANTIC, "settings": settings,
        "selections": [{"citation": c, "run_id": run_key(c, SEMANTIC, settings)} for c in selections],
    }
    request = json.dumps({"operation": "extract_whole_chat", "task": task},
                         ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
    if len(request) > 2 << 20:
        raise HTTPException(413, "The approved conversation exceeds the worker request limit")
    try:
        async with asyncio.timeout(15):
            reader, writer = await asyncio.open_unix_connection(path)
            try:
                writer.write(request)
                await writer.drain()
                reply = json.loads(await reader.readline())
            finally:
                writer.close()
                await writer.wait_closed()
    except (OSError, TimeoutError, ValueError):
        raise HTTPException(503, "Could not reach the Go chat agent. Retry the same selection.") from None
    result = reply.get("data") if isinstance(reply, dict) else None
    if (not isinstance(result, dict) or result.get("run_id") != run_id
            or result.get("windows") != len(selections) or type(result.get("existing")) is not bool):
        raise HTTPException(503, "The Go chat agent did not confirm the extraction")
    return result["existing"]


async def _include_recovered_windows(client, progress: dict) -> dict:
    """Keep the terminal parent immutable and include exact successful retries in source order."""
    if not progress.get("failed"):
        return progress
    from temporalio.service import RPCError, RPCStatusCode

    updated = dict(progress, children=list(progress["children"]))
    for index, child in enumerate(progress["children"]):
        if child["status"] != "failed":
            continue
        identity = child["run_id"]
        if identity != child.get("workflow_id") or not identity.startswith(RUN_PREFIX):
            continue
        handle = client.get_workflow_handle(identity)
        try:
            state = await handle.describe(rpc_timeout=timedelta(seconds=5))
            if state.workflow_type != WORKFLOW or state.status.name != "COMPLETED":
                continue
            receipt = await client.get_workflow_handle(identity, run_id=state.run_id).result()
        except RPCError as error:
            if error.status == RPCStatusCode.NOT_FOUND:
                continue
            raise HTTPException(503, "Window recovery status is temporarily unavailable") from None
        if receipt.get("extraction_run_id") != identity:
            continue
        updated["children"][index] = dict(child, status="completed", error=None)
        updated["completed"] += 1
        updated["failed"] -= 1
        for field in ("candidates", "model_calls"):
            updated[field] += receipt[field] - child.get(field, 0)
    return updated


async def _conversation_progress(run_id: str) -> tuple[ConversationExtractionRun, list[str]]:
    if not re.fullmatch(re.escape(CONVERSATION_RUN_PREFIX) + r"[0-9a-f]{64}", run_id):
        raise HTTPException(404, "Chat conversation extraction not found")
    try:
        state = (await temporal_bridge.describe(run_id))["status"]
        if state == "completed":
            client = await temporal_bridge.connect()
            progress = await client.get_workflow_handle(run_id).result()
            progress = await _include_recovered_windows(client, progress)
        elif state == "running":
            progress = await temporal_bridge.query(run_id, "progress", timeout=10)
        else:
            return ConversationExtractionRun(
                extraction_run_id=run_id, state="failed", error="The conversation extraction did not complete.",
            ), []
    except temporal_bridge.BridgeError as error:
        if error.kind == "not_found":
            raise HTTPException(404, "Chat conversation extraction not found") from None
        raise HTTPException(503, "Conversation extraction progress is temporarily unavailable") from None
    completed = [child["run_id"] for child in progress["children"] if child["status"] == "completed"]
    return ConversationExtractionRun(
        extraction_run_id=run_id,
        state=state,
        windows=progress["total"],
        completed=progress["completed"],
        failed=progress["failed"],
        candidates=progress["candidates"],
        model_calls=progress["model_calls"],
    ), completed


def chat_claim_router(studio) -> APIRouter:
    router = APIRouter(prefix="/v1", tags=["chat-claim-review"])
    sources = ChatPassageSource(studio)

    async def approved_source(citation: PassageCitation, *, reopening: bool = False):
        if citation.scope.model_dump(exclude_none=True) or len(citation.spans) > 32:
            raise HTTPException(422, "Choose up to 32 spans in the current approved chat")
        pin = citation.model_dump(include=set(ChatPlanPin.model_fields))
        try:
            source = await sources.approved(citation.package_id, expected_pin=pin, reopening=reopening)
        except ApprovedPlanPending:
            raise HTTPException(409, "This chat has no matching approved passage plan") from None
        if citation.chunk_id not in source.chunks or citation.chunk_id in source.exclusions:
            raise HTTPException(404, "This passage is outside the approved plan")
        return source

    @router.post("/extraction/conversations", status_code=202, operation_id="startChatConversationExtraction")
    async def start_conversation(body: ConversationExtractionInput, _actor: Owner) -> ConversationExtractionRun:
        source = await approved_source(body.citation, reopening=True)
        conversation_id = source.chunks[body.citation.chunk_id]["conversation_id"]
        if any(span.conversation_id != conversation_id for span in body.citation.spans):
            raise HTTPException(422, "Select a passage from one approved conversation")
        pin = body.citation.model_dump(include=set(ChatPlanPin.model_fields))
        settings = await _extraction_settings(body.mode_id, fresh=True)
        if body.include_assistant_case_material:
            settings["include_assistant_case_material"] = True
        chunks = [chunk for chunk_id, chunk in source.chunks.items()
                  if chunk["conversation_id"] == conversation_id and chunk_id not in source.exclusions]
        export_hash = hashlib.sha256() if cache_enabled() else None
        rows, native = await sources._materialize(source, chunks, export_hash=export_hash)
        selections = _conversation_windows(rows, pin, include_assistant=body.include_assistant_case_material)
        if not selections:
            raise HTTPException(409, "The approved conversation has no human passages to extract")
        run_id = CONVERSATION_RUN_PREFIX + key([conversation_id, selections, settings])
        if body.expected_run_id is not None:
            # Reopening a saved analysis must never turn into a new paid task.
            if body.expected_run_id != run_id:
                raise HTTPException(409, "The saved selection or extraction settings changed. No work started.")
            return (await _conversation_progress(run_id))[0]
        if export_hash is not None:
            try:
                await sources.cache_extraction_windows(source, run_id, selections, rows, native, export_hash.hexdigest())
            except SnapshotUnavailable as exc:
                raise HTTPException(503, str(exc)) from None
        if await _submit_conversation(run_id, selections, settings):
            return (await _conversation_progress(run_id))[0]
        return ConversationExtractionRun(extraction_run_id=run_id, state="running", windows=len(selections))

    @router.get("/extraction/conversations/{run_id}", operation_id="getChatConversationExtraction")
    async def conversation_status(run_id: str, _actor: Owner) -> ConversationExtractionRun:
        return (await _conversation_progress(run_id))[0]

    @router.get("/extraction/conversations/{run_id}/candidates", operation_id="listChatConversationCandidates")
    async def conversation_candidates(
        run_id: str, _actor: Owner, offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ) -> ConversationCandidatePage:
        _, children = await _conversation_progress(run_id)
        return await asyncio.to_thread(_conversation_candidates, children, offset, limit)

    @router.post("/extraction/runs", status_code=202, operation_id="startApprovedChatClaimExtraction")
    async def start_extraction(body: ExtractionInput, _actor: Owner) -> ExtractionRun:
        if body.baseline_run_id and not (body.semantic and body.fresh):
            raise HTTPException(422, "Run a fresh semantic comparison to use a baseline")
        await approved_source(body.citation)
        citation = body.citation.model_dump(mode="json", exclude_none=True)
        recipe = SEMANTIC if body.semantic else RECIPE
        settings = None
        if body.replay_settings_from:
            if not body.semantic or not body.fresh or body.mode_id or body.baseline_run_id:
                raise HTTPException(422, "Use fresh semantic extraction with the original settings only")
            settings = await _baseline(body.replay_settings_from, citation, replay=True)
            from server.api.chat_model_settings import load_settings
            saved = await load_settings()
            if any(k not in saved.tasks or saved.tasks[k].model_dump(mode="json") != task
                   for k, task in settings["tasks"].items()):
                raise HTTPException(409, "The original model selection is no longer enabled")
        elif body.semantic:
            settings = await _extraction_settings(body.mode_id, body.fresh)
        elif body.fresh or body.mode_id is not None:
            raise HTTPException(422, "Select semantic extraction to use a mode or fresh comparison")
        if body.baseline_run_id:
            settings["baseline"] = await _baseline(body.baseline_run_id, citation)
        run_id = run_key(citation, recipe, settings)
        client = await temporal_bridge.connect()
        try:
            await client.start_workflow(
                WORKFLOW, {"citation": citation, "run_id": run_id, "recipe": recipe,
                           **({"settings": settings, "pass_ids": [s["id"] for s in settings["passes"]]} if settings else {})}, id=run_id,
                task_queue=os.environ.get("PROFFER_PROCESSING_QUEUE") or os.environ["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
                id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
                id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
                execution_timeout=timedelta(minutes=15 + (4 * len(settings["passes"]) if settings else 0)),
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

    @router.post("/review/human-message-previews", status_code=202, operation_id="startHumanMessagePreview")
    async def start_human_preview(body: HumanPreviewInput, actor: Owner):
        if actor.is_test:
            raise HTTPException(403, "The test caller cannot extract real message sources")
        settings = await _extraction_settings(None, False)
        tasks = settings["tasks"]
        if not {"extraction", "omission", "classification", "attribution"} <= tasks.keys():
            raise HTTPException(409, "Choose a complete extraction mode before previewing human readings")
        try:
            request = await asyncio.to_thread(human_review.prepare_preview, body.message_ids, body.matter_id,
                                              actor.principal or actor.subject, tasks)
        except CaseManagementError as error:
            raise HTTPException(error.status_code, error.detail) from None
        except ValueError as error:
            raise HTTPException(409, str(error)) from None
        client = await temporal_bridge.connect()
        try:
            await client.start_workflow(human_review.WORKFLOW, request, id=request["run_id"],
                                        task_queue=os.environ["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
                                        id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
                                        id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
                                        execution_timeout=timedelta(minutes=14))
        except WorkflowAlreadyStartedError:
            pass
        return {"run_id": request["run_id"], "state": "running"}

    @router.get("/review/human-message-previews/{run_id}", operation_id="readHumanMessagePreview")
    async def read_human_preview(run_id: str, actor: Owner):
        if actor.is_test:
            raise HTTPException(403, "The test caller cannot read real message sources")
        state, receipt = await _human_preview_receipt(run_id)
        try:
            preview = await asyncio.to_thread(human_review.reopen_preview, receipt) if receipt else None
        except ValueError as error:
            raise HTTPException(409, str(error)) from None
        return {"run_id": run_id, "state": state, "preview": preview}

    @router.post("/review/human-message-previews/{run_id}/stage", operation_id="stageHumanMessageCandidates")
    async def stage_human_candidates(run_id: str, body: HumanPreviewStage, actor: Owner):
        if actor.is_test:
            raise HTTPException(403, "The test caller cannot stage real message candidates")
        _, receipt = await _human_preview_receipt(run_id)
        if receipt is None:
            raise HTTPException(409, "Complete the human reading preview first")
        try:
            candidates = await asyncio.to_thread(human_review.stage_preview, receipt, body.preview_ids,
                                                 actor.principal or actor.subject)
        except CaseManagementError as error:
            raise HTTPException(error.status_code, error.detail) from None
        except ValueError as error:
            raise HTTPException(409, str(error)) from None
        return {"candidate_ids": candidates, "status": "pending"}

    @router.get("/review/queue", operation_id="listChatClaimReviewQueue")
    def queue(_actor: Owner, limit: Annotated[int, Query(ge=1, le=100)] = 30) -> CandidatePage:
        return _list("", "pending", "", limit)

    @router.get("/review/candidates", operation_id="listChatClaimCandidates")
    def candidates(_actor: Owner, extraction_run_id: str = "", status: Status | None = None, type: str = "",
                   limit: Annotated[int, Query(ge=1, le=100)] = 30) -> CandidatePage:
        return _list(extraction_run_id, status, type, limit)

    @router.get("/review/candidates/{candidate_id}", operation_id="readChatClaimCandidate")
    async def candidate(candidate_id: str, _actor: Owner) -> CandidateDetail | MessageStretchDetail:
        row = await asyncio.to_thread(_read_candidate, candidate_id)
        if isinstance(row, MessageStretchCandidate):
            detail = _message_detail if row.candidate_type == KIND else _typed_message_detail
            return await asyncio.to_thread(detail, row)
        source = await approved_source(row.citation, reopening=True)
        original, meta = await asyncio.gather(
            sources.reopen(source, row.citation.chunk_id, exact_pieces=[
                span.model_dump() for span in row.citation.spans], include_neighbors=True),
            asyncio.to_thread(_reading_detail, candidate_id),
        )
        if ([(p["text"], p["role"]) for p in original["pieces"]] != [(row.exact_text, row.source_role)]):
            raise HTTPException(409, "The saved candidate no longer matches its exact source")
        return CandidateDetail(**row.model_dump(), pieces=original["pieces"], neighbors=original["neighbors"],
                               sentiment=meta.get("sentiment") or [],
                               semantic=meta.get("semantic") or [], model_settings=meta.get("model_settings"))

    @router.get("/review/candidates/{candidate_id}/conversation-coverage",
                operation_id="getChatConversationCoverage")
    async def coverage(candidate_id: str, _actor: Owner) -> ConversationCoverage:
        item = await asyncio.to_thread(_read_candidate, candidate_id)
        if not isinstance(item, ChatCandidate):
            raise HTTPException(422, "Select a chat reading")
        cit = item.citation
        source = await approved_source(cit, reopening=True)
        original = await sources.conversation(source, cit.chunk_id, [span.model_dump() for span in cit.spans])
        turns = {t["turn_id"]: CoveredTurn(**t) for t in original["turns"]}
        rows = await asyncio.to_thread(_conversation_readings, cit, original["conversation_id"])
        for row in rows:
            anchor = row["anchor"]
            turn = turns.get(anchor["turn"])
            a, b = anchor["cp_start"], anchor["cp_end"]
            if (not turn or turn.role != row["source_role"] or not 0 <= a < b <= len(turn.text)
                    or turn.text[a:b] != row["exact_text"]):
                raise HTTPException(409, "An existing reading no longer matches its pinned turn")
            turn.candidates.append(CoveredReading(id=str(row["id"].id), start=a, end=b, status=row["status"],
                reading=row.get("reading") or row["candidate_type"], pass_number=row.get("pass_number") or 1))
        for turn in turns.values():
            turn.candidates.sort(key=lambda x: (x.start, x.end, x.pass_number, x.id))
        return ConversationCoverage(turns=list(turns.values()))

    @router.post("/review/candidates/{candidate_id}/decision", operation_id="decideChatClaimCandidate")
    async def decide(candidate_id: str, body: DecisionInput, actor: Owner) -> DecisionReceipt:
        if actor.is_test:
            raise HTTPException(403, "The test caller cannot decide real chat claims")
        if body.action in {"accept", "edit"}:
            await candidate(candidate_id, actor)
        receipt = await asyncio.to_thread(_review_command, candidate_id, body, actor, True)
        if receipt:
            return DecisionReceipt(**receipt)
        handle = await _start_review(
            f"claim-decision-{candidate_id}-{body.request_key}", f"decision/{candidate_id}/{body.request_key}",
        )
        try:
            await asyncio.wait_for(handle.result(), timeout=20)
        except TimeoutError:
            raise HTTPException(503, "Decision queued. Reopen the claim or retry the same decision.") from None
        except WorkflowFailureError:
            raise HTTPException(503, "Decision workflow failed. Retry the same decision.") from None
        receipt = await asyncio.to_thread(_review_command, candidate_id, body, actor, False)
        if receipt:
            return DecisionReceipt(**receipt)
        raise HTTPException(409, "Decision receipt missing. Reopen the claim or retry the same decision.")

    @router.get("/review/candidates/{candidate_id}/assessment", operation_id="readClaimAssessment")
    async def assessment(candidate_id: str, _actor: Owner) -> ClaimAssessment:
        revision, saved = await asyncio.to_thread(_assessment_state, candidate_id)
        workflow_id = f"claim-assessment-{candidate_id}-{revision}"
        if saved:
            return ClaimAssessment(**saved)
        try:
            run = await temporal_bridge.describe(workflow_id)
        except temporal_bridge.BridgeError as error:
            if error.kind == "not_found":
                return ClaimAssessment(workflow_id=workflow_id, state="available", stage="Ready")
            raise HTTPException(503, "Assessment status unavailable") from None
        if run["status"] == "running":
            pending = run.get("pending_activities") or [{}]
            try:
                stage = await temporal_bridge.query(workflow_id, "stage", timeout=3)
            except temporal_bridge.BridgeError:
                stage = "Waiting for worker"
            return ClaimAssessment(workflow_id=workflow_id, state="running", stage=stage,
                                   attempt=pending[0].get("attempt"))
        saved = await asyncio.to_thread(_saved, candidate_id)
        if saved:
            return ClaimAssessment(**saved)
        return ClaimAssessment(workflow_id=workflow_id, state="failed", stage="Assessment interrupted")

    @router.get(
        "/review/candidates/{candidate_id}/assessment/message-context", operation_id="readClaimAssessmentMessageContext",
    )
    async def assessment_message_context(
        candidate_id: str, _actor: Owner,
        source_id: Annotated[str, Query(min_length=9, max_length=1024, pattern=r"^message:")],
        revision: Annotated[str, Query(pattern=r"^[0-9a-f]{64}$")],
    ) -> AssessmentMessageContext:
        from server.api.sms_routes import message_context

        saved = await asyncio.to_thread(_saved, candidate_id)
        message = next((row for row in (saved or {}).get("messages", []) if row["source_id"] == source_id), None)
        if not message:
            raise HTTPException(404, "Message is not linked to this assessment")
        if message["revision"] != revision:
            raise HTTPException(409, "Message revision changed. Reopen the assessment.")
        rows = await message_context(source_id, 2)
        anchor = next(row for row in rows if row["id"] == source_id)
        selected = ContextMessage.model_validate(message)
        turns = [AssessmentContextTurn(**row, source_version=row["source"].get("version")) for row in rows]
        current = next(turn for turn in turns if turn.id == source_id)
        if (anchor["thread"] != selected.thread_id or anchor["source"].get("record") != selected.raw_id
                or current.date != selected.date
                or current.body != selected.body or current.direction != selected.direction):
            raise HTTPException(409, "Message changed while opening its thread. Reopen the assessment.")
        return AssessmentMessageContext(selected_id=source_id, items=turns)

    @router.post("/review/candidates/{candidate_id}/assessment", operation_id="startClaimAssessment", status_code=202)
    async def assess(candidate_id: str, actor: Owner) -> ClaimAssessment:
        if actor.is_test:
            raise HTTPException(403, "The test caller cannot assess real chat claims")
        current = await assessment(candidate_id, actor)
        if current.state in {"running", "ready"}:
            return current
        revision = current.workflow_id.rsplit("-", 1)[-1]
        await _start_review(current.workflow_id, f"assessment/{candidate_id}/{revision}")
        return ClaimAssessment(workflow_id=current.workflow_id, state="running", stage="Checking review")

    from server.api.chat_model_settings import chat_model_settings_router
    from server.api.chat_person_review import register_person_review

    register_person_review(router, candidate)
    router.include_router(chat_model_settings_router(studio))
    return router
