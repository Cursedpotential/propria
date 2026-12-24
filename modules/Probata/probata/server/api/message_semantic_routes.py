"""Private semantic message retrieval through the existing native Go runner."""
from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from server.decider import Decider, require_decider
from server.api.chat_history_runner import call_chat_history as _go

router = APIRouter(prefix="/v1/sms", tags=["sms"])


class MessageQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=2400, pattern=r"\S")


class MessageSourcePiece(BaseModel):
    message: str
    raw: str
    pin: str
    start: int = Field(ge=0)
    end: int = Field(gt=0)


class MessageSemanticHit(BaseModel):
    thread: str
    distance: float
    pieces: list[MessageSourcePiece]


class MessageSemanticResult(BaseModel):
    hits: list[MessageSemanticHit]


@router.post("/semantic-search", operation_id="searchNormalizedMessagePassages")
async def search_messages(body: MessageQuery, actor: Annotated[Decider, Depends(require_decider)]) -> MessageSemanticResult:
    """Return up to 20 compatible HNSW passages after current-source verification."""
    if actor.is_test:
        raise HTTPException(403, "The test caller cannot search real messages")
    try:
        results = await _go("message-search", {}, query=body.query)
    except HTTPException as exc:
        if exc.status_code == 503:
            raise HTTPException(503, "The message semantic index or model is not available") from None
        raise
    try:
        hits = [
            MessageSemanticHit(
                thread=item["thread"],
                distance=item["distance"],
                pieces=json.loads(item["pieces_json"]),
            )
            for item in results
        ]
    except (TypeError, KeyError, ValueError, ValidationError):
        raise HTTPException(502, "The message semantic result was invalid") from None
    return MessageSemanticResult(hits=hits)
