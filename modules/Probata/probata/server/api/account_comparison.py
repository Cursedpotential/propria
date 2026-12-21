"""Source-pinned, unpublished comparison drafts for pending AI-chat accounts."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field

from server.analysis.chat_claim_runs import analysis_connection
from server.decider import Decider, require_decider
from server.studio.chat_passage_routes import ChatPlanPin, PassageCitation
from server.studio.chat_passage_source import ApprovedPlanPending, ChatPassageSource
from server.temporal.package_analysis_projection import _checked_query, record_id

Owner = Annotated[Decider, Depends(require_decider)]
CandidateId = Annotated[str, Path(pattern=r"^[0-9a-f]{64}$")]
Note = Annotated[str, Field(min_length=1, max_length=1200, pattern=r"\S")]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Finding(_Input):
    question: Note
    result: Literal["supported_with_limits", "challenged", "unresolved"]
    explanation: Note


class MessagePin(_Input):
    id: Annotated[str, Field(min_length=9, max_length=1024, pattern=r"^message:")]
    revision: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    version: Note
    relevance: Literal["comment", "date_anchor"]


class DraftInput(_Input):
    expected_revision: int = Field(ge=0)
    reported_time: Note
    event_time: Note
    findings: list[Finding] = Field(min_length=1, max_length=8)
    unresolved: list[Note] = Field(max_length=12)
    coverage: list[Note] = Field(min_length=1, max_length=12)
    original: MessagePin | None = None


class DraftSummary(BaseModel):
    revision: int
    reported_time: str
    event_time: str
    findings: list[Finding]
    unresolved: list[str]
    coverage: list[str]


class AccountWindow(BaseModel):
    state: Literal["verified", "unavailable"]
    source_version: str
    statement_time: datetime | str | None = None
    exact_text: str
    window: str | None = None


class OriginalTurn(BaseModel):
    label: str
    text: str
    selected: bool
    date: str | None = None


class OriginalWindow(BaseModel):
    title: str
    kind: Literal["sms"] = "sms"
    relevance: Literal["comment", "date_anchor"]
    source_version: str
    locator: str
    context: list[OriginalTurn]


class DraftDetail(DraftSummary):
    account: AccountWindow
    original: OriginalWindow | None = None
    original_unavailable: str | None = None


class DraftView(BaseModel):
    draft: DraftDetail | None = None


COMPARISON_PROJECTION = (
    "id, status, candidate_type, exact_text, source_role, payload.citation AS citation, "
    "payload.said_at AS said_at, payload.comparison_draft AS comparison"
)


def _load(candidate_id: str):
    with analysis_connection() as db:
        row = db.query(
            f"SELECT {COMPARISON_PROJECTION} FROM ONLY $id "
            "WHERE source_kind = 'ai_conversation' AND payload.citation != NONE",
            {"id": record_id("analysis_candidate", candidate_id)},
        ).first()
    if row is None:
        raise HTTPException(404, "AI-chat account unavailable")
    return row


def _save(candidate_id: str, body: DraftInput, citation: dict, actor: Decider):
    content = body.model_dump(mode="json", exclude={"expected_revision"}, exclude_none=True)
    saved = {**content, "revision": body.expected_revision + 1, "prepared_by": actor.principal or actor.subject}
    with analysis_connection() as db:
        _checked_query(db, """
            UPDATE ONLY $id SET payload.comparison_draft = $draft
              WHERE status IN ['pending', 'deferred'] AND payload.review_request = NONE
                AND payload.citation = $citation
                AND (payload.comparison_draft.revision ?? 0) = $expected;
        """, {"id": record_id("analysis_candidate", candidate_id), "draft": saved,
              "citation": citation, "expected": body.expected_revision})
    latest = _load(candidate_id).get("comparison")
    if latest != saved:
        raise HTTPException(409, "The account or draft changed. Refresh before saving.")
    return DraftSummary.model_validate(saved)


async def _read_original(pin: MessagePin) -> OriginalWindow:
    from server.api.sms_routes import message_context

    rows = await message_context(pin.id, 2, revision=pin.revision)
    selected = next(row for row in rows if row["id"] == pin.id)
    source = selected["source"]
    if source.get("version") != pin.version or not source.get("record"):
        raise HTTPException(409, "The independent original no longer matches its saved version.")
    return OriginalWindow(
        title=source.get("name") or "Original SMS",
        relevance=pin.relevance, source_version=pin.version, locator=source["record"],
        context=[OriginalTurn(label=row.get("sender") or row.get("direction") or "Unknown speaker",
                              text=row.get("body") or "", date=row.get("date"), selected=row["id"] == pin.id)
                 for row in rows],
    )


async def _account_window(sources: ChatPassageSource, row: dict) -> AccountWindow:
    citation = PassageCitation.model_validate(row["citation"])
    window = AccountWindow(state="unavailable", source_version=citation.version_id,
                           exact_text=row["exact_text"], statement_time=row.get("said_at"))
    try:
        approved = await sources.approved(citation.package_id, reopening=True,
                                          expected_pin=citation.model_dump(include=set(ChatPlanPin.model_fields)))
        conversation = await sources.conversation(approved, citation.chunk_id,
                                                  [span.model_dump() for span in citation.spans])
    except (ApprovedPlanPending, HTTPException, httpx.HTTPError):
        return window
    anchor = citation.spans[0]
    turn = next((turn for turn in conversation["turns"]
                 if turn["turn_id"] == anchor.turn_id and turn["conversation_id"] == anchor.conversation_id), None)
    if turn is None or turn["role"] != row["source_role"]:
        return window
    start = turn["text"].find(row["exact_text"])
    if start < 0:
        return window
    end = start + len(row["exact_text"])
    return window.model_copy(update={"state": "verified", "statement_time": turn.get("at") or window.statement_time,
                                     "window": turn["text"][max(0, start - 480):end + 480]})


def account_comparison_router(studio) -> APIRouter:
    router = APIRouter(prefix="/v1/review/candidates", tags=["chat-claim-review"])
    sources = ChatPassageSource(studio)

    @router.get("/{candidate_id}/comparison-draft", operation_id="readAccountComparisonDraft")
    async def compare(candidate_id: CandidateId, actor: Owner) -> DraftView:
        if actor.is_test:
            raise HTTPException(403, "The test caller cannot read real comparison drafts")
        row = await asyncio.to_thread(_load, candidate_id)
        content = row.get("comparison")
        if not content:
            return DraftView()
        try:
            account = await asyncio.wait_for(_account_window(sources, row), timeout=28)
        except TimeoutError:
            citation = PassageCitation.model_validate(row["citation"])
            account = AccountWindow(state="unavailable", source_version=citation.version_id,
                                    exact_text=row["exact_text"], statement_time=row.get("said_at"))
        original, stale = None, None
        if content.get("original"):
            try:
                original = await _read_original(MessagePin.model_validate(content["original"]))
            except (HTTPException, httpx.HTTPError):
                stale = "The saved original could not be verified. Recheck its exact source before deciding."
        return DraftView(draft=DraftDetail(
            **DraftSummary.model_validate(content).model_dump(), account=account,
            original=original, original_unavailable=stale,
        ))

    @router.put("/{candidate_id}/comparison-draft", operation_id="saveAccountComparisonDraft")
    async def save(candidate_id: CandidateId, body: DraftInput, actor: Owner) -> DraftSummary:
        if actor.is_test:
            raise HTTPException(403, "The test caller cannot save real comparison drafts")
        row = await asyncio.to_thread(_load, candidate_id)
        if (row["status"] not in {"pending", "deferred"}
                or row["candidate_type"] not in {"assertion", "recollection"}):
            raise HTTPException(409, "Choose a pending AI-chat account")
        if body.original is not None:
            await _read_original(body.original)
        return await asyncio.to_thread(_save, candidate_id, body, row["citation"], actor)

    return router
