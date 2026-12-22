"""Private Platform reads for approved, versioned chat passages."""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from server.analysis.chat_claim_snapshot import (
    CONVERSATION_RUN_PREFIX,
    SnapshotUnavailable,
    cache_enabled,
    read_snapshot,
)
from server.studio.chat_passage_source import ApprovedPlanPending, ChatPassageSource


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChatPlanPin(_Request):
    package_id: str
    occurrence_id: str
    version_id: str
    archive_member: str
    generation_id: str
    plan_ref: str
    plan_revision: int = Field(ge=1)
    plan_digest: str


class KnowledgeScope(_Request):
    person_id: str | None = None
    snapshot_id: str | None = None
    as_of: AwareDatetime | None = None
    event_start: AwareDatetime | None = None
    event_end: AwareDatetime | None = None

    @model_validator(mode="after")
    def valid(self):
        if bool(self.person_id) != bool(self.as_of) or (self.snapshot_id and not self.as_of):
            raise ValueError("An earlier knowledge view needs a person and an as-of timestamp")
        if self.event_start and self.event_end and self.event_start > self.event_end:
            raise ValueError("The event end precedes the start")
        return self


class SpanRef(_Request):
    conversation_id: str
    turn_id: str
    field_pointer: str
    start: int = Field(ge=0)
    end: int = Field(gt=0)


class PassageCitation(ChatPlanPin):
    chunk_id: str
    spans: list[SpanRef] = Field(min_length=1)
    scope: KnowledgeScope


class ChatSearchRequest(_Request):
    query: str = Field(min_length=1, max_length=8192, pattern=r"\S")
    limit: int = Field(default=10, ge=1, le=100)
    scope: KnowledgeScope = Field(default_factory=KnowledgeScope)


class ChatOpenRequest(_Request):
    citation: PassageCitation
    scope: KnowledgeScope = Field(default_factory=KnowledgeScope)


class ExtractionSnapshotRequest(ChatOpenRequest):
    run_id: str = Field(pattern=rf"^{CONVERSATION_RUN_PREFIX}[0-9a-f]{{64}}$")
    binding: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class ChatQuestion(_Request):
    instruction: str = Field(min_length=1, max_length=8192, pattern=r"\S")
    scope: KnowledgeScope = Field(default_factory=KnowledgeScope)


class ChatAnswer(BaseModel):
    output: str
    tools: list[str]
    citations: list[PassageCitation]


class ChatIndexCoverage(BaseModel):
    state: str
    expected: int
    completed: int
    failed: int
    excluded: int
    outstanding: int
    failures: dict[str, str] = Field(default_factory=dict)
    exclusions: dict[str, str] = Field(default_factory=dict)
    source: ChatPlanPin | None = None
    workflow_id: str | None = None


class ChatSourcePiece(SpanRef):
    model_config = ConfigDict(extra="allow")
    author: str = ""
    role: str = ""
    chunk_start: int
    chunk_end: int
    time: dict = Field(default_factory=dict)


class ChatPassageHit(BaseModel):
    chunk_id: str
    excerpt: str
    source_pieces: list[ChatSourcePiece]
    citation: PassageCitation
    contributions: dict[str, float]
    matched_windows: list[str] = Field(default_factory=list)


class ChatSearchResponse(BaseModel):
    coverage: ChatIndexCoverage
    hits: list[ChatPassageHit]


class RelationSource(BaseModel):
    text: str
    citation: PassageCitation


class ReviewedRelation(BaseModel):
    relation_id: str
    decision: str
    recorded_at: str
    subject: str
    subject_revision: int
    object: str
    object_revision: int
    basis: list[str]
    support: list[dict]
    subject_source: list[RelationSource]
    object_source: list[RelationSource]


class OpenedTurn(BaseModel):
    model_config = ConfigDict(extra="allow")
    conversation_id: str
    turn_id: str
    turn: int
    role: str
    text: str
    side: str | None = None


class OpenedPiece(OpenedTurn):
    author: str = ""
    field_pointer: str
    start: int
    end: int


class OriginalConversationTurn(OpenedTurn):
    author: str = ""
    at: str | None = None
    parent_id: str | None = None
    child_ids: list[str]
    content_type: str | None = None
    native_content: dict[str, Any] | None = None


class OriginalChatConversation(BaseModel):
    source: ChatPlanPin
    conversation_id: str
    title: str
    turns: list[OriginalConversationTurn]


class OpenedChatPassage(BaseModel):
    source: ChatPlanPin
    pieces: list[OpenedPiece]
    neighbors: list[OpenedTurn]
    export_sha256: str
    matter_id: str
    container_id: str


_read_slots = asyncio.Semaphore(4)
_agent_slots = asyncio.Semaphore(2)
_snapshot_recovery = asyncio.Lock()


async def _saved_extraction_windows(run_id: str) -> list[dict]:
    from server.temporal_bridge import connect
    from temporalio.service import RPCError, RPCStatusCode

    client = await connect()
    history = client.get_workflow_handle(run_id).fetch_history_events(page_size=1, rpc_timeout=timedelta(seconds=15))
    try:
        event = await anext(history, None)
    except RPCError as exc:
        if exc.status == RPCStatusCode.NOT_FOUND:
            raise HTTPException(404, "The authorized conversation extraction is unavailable") from None
        raise
    if event is None or not event.HasField("workflow_execution_started_event_attributes"):
        raise HTTPException(409, "The authorized conversation extraction has no saved source selection")
    started = event.workflow_execution_started_event_attributes
    if started.workflow_type.name != "ExtractWholeChatClaims":
        raise HTTPException(409, "The selected workflow does not own a chat extraction snapshot")
    return [item["citation"] for item in json.loads(started.input.payloads[0].data)["windows"]]


async def _go(op: str, pin: dict, **fields) -> Any:
    data = json.dumps({"op": op, "pin": pin, **fields}, ensure_ascii=False).encode()
    async with (_agent_slots if op == "ask" else _read_slots):
        try:
            process = await asyncio.create_subprocess_exec(
                "/usr/local/bin/chat-history", stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            )
        except OSError:
            raise HTTPException(503, "The Chats retrieval runtime is unavailable") from None
        try:
            output, _ = await asyncio.wait_for(process.communicate(data), timeout=185)
        except TimeoutError:
            raise HTTPException(504, "The Chats read timed out") from None
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
    if process.returncode == 4:
        raise HTTPException(404, "That pinned span is unavailable in this knowledge view")
    if process.returncode == 5:
        raise HTTPException(502, "The Chats agent could not finish its model or source read")
    if process.returncode != 0:
        raise HTTPException(503, "The Chats index could not serve the pinned read")
    return json.loads(output)


def _workflow_id(pin: dict) -> str:
    # Includes the full immutable source and P2 revision, independent of dict insertion order.
    return "chat-index-" + hashlib.sha256(json.dumps(pin, sort_keys=True).encode()).hexdigest()


def _scope(scope: KnowledgeScope) -> dict:
    return scope.model_dump(mode="json", exclude_none=True)


def _pending():
    return ChatIndexCoverage(state="awaiting_p2", expected=0, completed=0, failed=0, excluded=0, outstanding=0)


async def _coverage(approved) -> ChatIndexCoverage:
    from server.temporal_bridge import connect
    from temporalio.client import WorkflowExecutionStatus
    from temporalio.service import RPCError, RPCStatusCode

    workflow_id = _workflow_id(approved.pin)
    failed = {}
    excluded = approved.exclusions
    try:
        client = await connect(dict(os.environ))
        handle = client.get_workflow_handle(workflow_id)
        info = await handle.describe(rpc_timeout=timedelta(seconds=5))
        if info.status == WorkflowExecutionStatus.COMPLETED:
            receipt = await handle.result(rpc_timeout=timedelta(seconds=5))
            failed = receipt.get("failures", {})
            excluded = receipt.get("exclusions", excluded)
    except RPCError as exc:
        if exc.status != RPCStatusCode.NOT_FOUND:
            raise HTTPException(503, "The indexing workflow status is unavailable") from None
        info = None
    result = await _go("coverage", approved.pin, expected=approved.chunk_ids, excluded=excluded, failed=failed)
    if info and info.status in {WorkflowExecutionStatus.FAILED, WorkflowExecutionStatus.TIMED_OUT,
                                WorkflowExecutionStatus.CANCELED, WorkflowExecutionStatus.TERMINATED} and result["outstanding"]:
        result["state"] = info.status.name.lower()
    return ChatIndexCoverage(**result, source=approved.pin, workflow_id=workflow_id if info else None)


def passage_router(studio) -> APIRouter:
    router = APIRouter(prefix="/v1/ai-chats", tags=["ai-chats"])
    sources = ChatPassageSource(studio)

    @router.get("/{package_id}/index-status", operation_id="getAiChatIndexStatus")
    async def status(package_id: str) -> ChatIndexCoverage:
        try:
            approved = await sources.approved(package_id)
        except ApprovedPlanPending:
            return _pending()
        return await _coverage(approved)

    @router.post("/{package_id}/passages/search", operation_id="searchAiChatPassages")
    async def search(package_id: str, body: ChatSearchRequest) -> ChatSearchResponse:
        try:
            approved = await sources.approved(package_id)
        except ApprovedPlanPending:
            return ChatSearchResponse(coverage=_pending(), hits=[])
        coverage = await _coverage(approved)
        hits = []
        if coverage.completed:
            for hit in await _go("search", approved.pin, query=body.query, limit=body.limit, scope=_scope(body.scope)):
                p = hit["passage"]
                if p["plan_pin"] != approved.pin or p["chunk_id"] not in approved.chunks or p["chunk_id"] in approved.exclusions:
                    raise HTTPException(409, "The search index does not match the approved Package")
                spans = [{key: piece[key] for key in SpanRef.model_fields} for piece in p["pieces"]]
                contributions = {key: hit[key] for key in ("keyword_rank", "semantic_rank", "window_rank", "score")
                                 if key in hit}
                contributions.update({f"concept_rank_{i}": rank for i, rank in enumerate(hit.get("concept_ranks", []), 1)})
                hits.append(ChatPassageHit(chunk_id=p["chunk_id"], excerpt=p["text"], source_pieces=p["pieces"],
                    citation=PassageCitation(**approved.pin, chunk_id=p["chunk_id"], spans=spans, scope=body.scope),
                    contributions=contributions, matched_windows=hit.get("matched_windows", [])))
        return ChatSearchResponse(coverage=coverage, hits=hits)

    async def checked(package_id: str, body: ChatOpenRequest, *, prepare_delivery: bool = True):
        citation = body.citation
        if package_id != citation.package_id or body.scope != citation.scope:
            raise HTTPException(409, "The citation belongs to a different Package or knowledge view")
        pin = citation.model_dump(include=set(ChatPlanPin.model_fields))
        approved = await sources.approved(package_id, expected_pin=pin, reopening=True,
                                          prepare_delivery=prepare_delivery)
        if citation.chunk_id not in approved.chunks or citation.chunk_id in approved.exclusions:
            raise HTTPException(404, "The chunk is outside this approved selection")
        selectors = [span.model_dump() for span in citation.spans]
        return approved, selectors

    @router.post("/{package_id}/passages/open", operation_id="openAiChatPassage")
    async def open_passage(package_id: str, body: ChatOpenRequest) -> OpenedChatPassage:
        approved, selectors = await checked(package_id, body)
        scope = _scope(body.scope)
        chunk_id = body.citation.chunk_id
        export_hash = hashlib.sha256()
        resolution = _go("resolve", approved.pin, chunk_id=chunk_id, selectors=selectors, scope=scope)
        if scope:
            original = await sources.reopen(approved, chunk_id, exact_pieces=await resolution,
                                            include_neighbors=False, export_hash=export_hash)
        else:
            # Both reads use the same checked pin. Compare their coordinates before returning anything.
            pieces, (rows, native) = await asyncio.gather(
                resolution, sources._materialize(approved, [approved.chunks[chunk_id]], export_hash=export_hash),
            )
            original = sources._reopen_materialized(approved, rows[0], native, pieces, include_neighbors=True)
        return OpenedChatPassage(
            source=approved.pin, pieces=original["pieces"], neighbors=original["neighbors"],
            export_sha256=export_hash.hexdigest(), matter_id=approved.registered.matter_id,
            container_id=approved.registered.metadata["container_id"],
        )

    @router.post("/{package_id}/passages/extraction-snapshot", status_code=204, response_model=None, include_in_schema=False)
    async def extraction_snapshot(package_id: str, body: ExtractionSnapshotRequest) -> None:
        if not cache_enabled():
            raise HTTPException(503, "The private extraction cache is unavailable")
        if _scope(body.scope) or _scope(body.citation.scope) or len(body.citation.spans) > 32:
            raise HTTPException(422, "Use a window from the current approved extraction")
        if body.binding is not None:
            approved, _ = await checked(package_id, body, prepare_delivery=False)
            if approved.extraction_binding != body.binding:
                raise HTTPException(409, "The chat source changed before extraction publication")
            return

        citation = body.citation.model_dump(mode="json", exclude_none=True)
        try:
            async with _snapshot_recovery:
                if await asyncio.to_thread(read_snapshot, body.run_id, citation) is not None:
                    return
                saved = await _saved_extraction_windows(body.run_id)
                if citation not in saved:
                    raise HTTPException(409, "The window is outside the saved conversation extraction")
                approved, _ = await checked(package_id, body)
                conversation_id = approved.chunks[citation["chunk_id"]]["conversation_id"]
                chunk_ids = dict.fromkeys(window["chunk_id"] for window in saved)
                chunks = []
                for chunk_id in chunk_ids:
                    chunk = approved.chunks.get(chunk_id)
                    if not chunk or chunk_id in approved.exclusions or chunk["conversation_id"] != conversation_id:
                        raise HTTPException(409, "The saved conversation differs from this approved selection")
                    chunks.append(chunk)
                for window in saved:
                    if (window.get("scope") or any(window.get(k) != value for k, value in approved.pin.items())
                            or any(span["conversation_id"] != conversation_id for span in window["spans"])):
                        raise HTTPException(409, "The saved window differs from this approved selection")
                export_hash = hashlib.sha256()
                rows, native = await sources._materialize(approved, chunks, export_hash=export_hash)
                await sources.cache_extraction_windows(approved, body.run_id, saved, rows, native, export_hash.hexdigest())
        except SnapshotUnavailable as exc:
            raise HTTPException(503, str(exc)) from None

    @router.post("/{package_id}/passages/conversation", operation_id="openAiChatPassageConversation",
                 summary="Read the full pinned original outside the historical evidence view",
                 response_model_exclude_none=True)
    async def conversation(package_id: str, body: ChatOpenRequest) -> OriginalChatConversation:
        approved, selectors = await checked(package_id, body)
        pieces = await _go("resolve", approved.pin, chunk_id=body.citation.chunk_id,
                           selectors=selectors, scope=_scope(body.scope))
        return OriginalChatConversation(**await sources.conversation(approved, body.citation.chunk_id, pieces))

    @router.post("/{package_id}/passages/relations", operation_id="getAiChatPassageRelations")
    async def relations(package_id: str, body: ChatOpenRequest) -> list[ReviewedRelation]:
        approved, selectors = await checked(package_id, body)
        edges = {}
        for selector in selectors:
            related = await _go("corrections", approved.pin, chunk_id=body.citation.chunk_id,
                                selectors=[selector], scope=_scope(body.scope), limit=10)
            for edge in related or ():
                for side in ("subject_source", "object_source"):
                    anchors = []
                    for evidence in edge[side]:
                        if evidence["plan"] != approved.pin or evidence["chunk_id"] not in approved.chunks:
                            raise HTTPException(409, "The related source differs from the approved Package")
                        span = evidence["span"]
                        selector = {k: span["piece"][k] for k in SpanRef.model_fields}
                        anchors.append(RelationSource(text=span["text"], citation=PassageCitation(
                            **approved.pin, chunk_id=evidence["chunk_id"], scope=body.scope, spans=[selector])))
                    edge[side] = anchors
                edges[edge["relation_id"]] = ReviewedRelation.model_validate(edge)
                if len(edges) == 10:
                    return list(edges.values())
        return list(edges.values())

    @router.post("/{package_id}/agent", operation_id="askAiChatHistory")
    async def ask(package_id: str, body: ChatQuestion) -> ChatAnswer:
        approved = await sources.approved(package_id)
        result = await _go("ask", approved.pin, instruction=body.instruction, scope=_scope(body.scope))
        return ChatAnswer.model_validate(result)

    @router.post("/{package_id}/index-input", include_in_schema=False)
    async def index_input(package_id: str, pin: ChatPlanPin):
        approved = await sources.approved(package_id, expected_pin=pin.model_dump())
        passages, exclusions = await sources.passages(approved)
        return {"pin": approved.pin, "expected": approved.chunk_ids, "excluded": exclusions, "passages": passages}

    @router.post("/{package_id}/index", status_code=202, operation_id="indexApprovedAiChatPassages")
    async def index(package_id: str) -> dict[str, str]:
        from server.temporal_bridge import connect
        from temporalio.common import WorkflowIDConflictPolicy
        approved = await sources.approved(package_id)
        workflow_id = _workflow_id(approved.pin)
        client = await connect(dict(os.environ))
        await client.start_workflow("IndexApprovedChatPassages", approved.pin, id=workflow_id,
            task_queue=os.environ["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING)
        return {"workflow_id": workflow_id}

    return router
