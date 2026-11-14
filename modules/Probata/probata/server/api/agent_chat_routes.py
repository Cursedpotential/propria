"""Authenticated Workbench Agent Chat routes; mount before the Workbench SPA catch-all."""

from __future__ import annotations

from typing import Any

import anyio
from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from server.agent_chat.protocol import ChatInputError
from server.agent_chat.service import configured_model, prepare_run, run_stream
from server.agent_chat.store import (
    ChatStoreError,
    SessionConflict,
    SessionNotFound,
    open_store,
    session_public,
)

router = APIRouter(prefix="/api/agent-chat", tags=["Agent Chat"])


class NewSession(BaseModel):
    """Optional conversation title and initial browser context; no implicit case identity."""

    title: str = Field(default="New conversation", max_length=200)
    context: dict[str, Any] = Field(default_factory=dict)


class RunInput(BaseModel):
    """Current AG-UI RunAgentInput; forwardedProps is allowlisted by the chat service."""

    model_config = ConfigDict(extra="allow")
    threadId: str = Field(min_length=1, max_length=128)
    runId: str = Field(min_length=1, max_length=128)
    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]] = Field(default_factory=list)
    context: list[dict[str, Any]] = Field(default_factory=list)
    state: dict[str, Any] = Field(default_factory=dict)
    forwardedProps: dict[str, Any] = Field(default_factory=dict)


def subject(request: Request) -> str:
    """Require immutable middleware identity; return subject UID, no fallback and no effects."""
    uid = getattr(request.state, "subject_uid", None)
    if not isinstance(uid, str) or not uid.strip():
        raise HTTPException(401, "Authenticated Workbench subject is required for Agent Chat")
    return uid


def route_error(error: Exception) -> HTTPException:
    """Map explicit chat errors to actionable HTTP responses; no effects."""
    if isinstance(error, SessionNotFound):
        return HTTPException(404, str(error))
    if isinstance(error, SessionConflict):
        return HTTPException(409, str(error))
    if isinstance(error, ChatInputError):
        return HTTPException(409, str(error))
    return HTTPException(503, str(error))


@router.get("/config")
async def config(request: Request) -> dict[str, str]:
    """Return the configured proxy model to an authenticated caller; no store/model I/O."""
    subject(request)
    return {"model": configured_model()}


@router.get("/sessions")
async def sessions(request: Request) -> dict[str, Any]:
    """List only this subject's conversations; effects: lazy store initialization and one read."""
    owner = subject(request)
    try:
        async with open_store() as store:
            return {"sessions": [session_public(row, detail=False) for row in await store.list(owner)]}
    except (ChatStoreError, SessionConflict, SessionNotFound) as error:
        raise route_error(error) from error


@router.post("/sessions", status_code=201)
async def create_session(body: NewSession, request: Request) -> dict[str, Any]:
    """Create and return a subject-owned empty chat; effects: one durable conversation write."""
    owner = subject(request)
    try:
        async with open_store() as store:
            return session_public(await store.create(owner, body.title, body.context))
    except (ChatStoreError, SessionConflict, SessionNotFound) as error:
        raise route_error(error) from error


@router.get("/sessions/{session_id}")
async def session_detail(session_id: str, request: Request) -> dict[str, Any]:
    """Read this subject's session as TanStack UIMessages; effects: one scoped store read."""
    owner = subject(request)
    try:
        async with open_store() as store:
            return session_public(await store.get(owner, session_id))
    except (ChatStoreError, SessionConflict, SessionNotFound) as error:
        raise route_error(error) from error


@router.post("/stream")
async def stream(body: RunInput, request: Request) -> StreamingResponse:
    """Claim/persist an owner-scoped AG-UI run and stream its proxy response.

    Inputs: AG-UI RunAgentInput with stored threadId and actual client tool results.
    Output: AG-UI SSE, including explicit run errors. Effects: durable chat writes
    and one proxy completion; browser tools and Temporal processing are not run here.
    """
    owner = subject(request)
    payload = body.model_dump()
    # Keep the store open for the response lifetime. Explicit close also covers a
    # client disconnect before the response generator enters its first iteration.
    context = open_store()
    try:
        store = await context.__aenter__()
        row = await prepare_run(store, owner, payload)
    except (ChatInputError, ChatStoreError, SessionConflict, SessionNotFound) as error:
        await context.__aexit__(None, None, None)
        raise route_error(error) from error

    async def events():
        """Yield the claimed run and close its database connection when SSE ends or disconnects."""
        iterator = run_stream(store, row, body.tools)
        try:
            async for event in iterator:
                yield event
        finally:
            with anyio.CancelScope(shield=True):
                await iterator.aclose()
                await context.__aexit__(None, None, None)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )


def register_agent_chat(app: FastAPI) -> None:
    """Mount authenticated chat routes before the SPA; no startup store/model calls."""
    app.include_router(router)
