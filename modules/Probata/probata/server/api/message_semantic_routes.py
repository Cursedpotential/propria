"""Private semantic message retrieval through the existing native Go runner."""

from __future__ import annotations

import json
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from server.decider import Decider, require_decider
from server import temporal_bridge

router = APIRouter(prefix="/v1/sms", tags=["sms"])


class MessageQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=2400, pattern=r"\S")
    source_table: (
        Literal["sms_raw", "katrina_sms_raw", "imessage_raw", "google_voice_raw", "textnow_raw", "facebook_raw"] | None
    ) = None
    thread: str | None = Field(default=None, min_length=1, max_length=512)


class MessageSourcePiece(BaseModel):
    message: str | None = None
    raw: str
    pin: str
    source_version: str = Field(min_length=1)
    date: str | None = None
    time_status: str | None = None
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    excerpt: str | None = Field(default=None, max_length=500)
    excerpt_truncated: bool = False


class MessageSemanticHit(BaseModel):
    thread: str
    source_table: str | None = None
    distance: float
    pieces: list[MessageSourcePiece]


class MessageSemanticCoverage(BaseModel):
    status: Literal["partial", "unknown", "empty"]
    scope: Literal["normalized", "raw"]
    source_table: str | None = None
    thread: str | None = None
    registered_records: int | None = Field(default=None, ge=0)
    indexed_passages: int | None = Field(default=None, ge=0)
    anchor_mentions: int | None = Field(default=None, ge=0)
    exact_count: Literal[False] = False


class MessageSemanticResult(BaseModel):
    hits: list[MessageSemanticHit]
    coverage: MessageSemanticCoverage


async def _search_worker(body: MessageQuery):
    # The API reader never receives writer credentials. Existing authenticated
    # Temporal dispatch and one-attempt registered activity account for tokens.
    return await temporal_bridge.execute(
        "SearchHumanMessagePassages",
        body.model_dump(exclude_none=True),
        f"human-message-search-{uuid.uuid4().hex}",
        timeout=70,
    )


@router.post("/semantic-search", operation_id="searchNormalizedMessagePassages")
async def search_messages(
    body: MessageQuery, actor: Annotated[Decider, Depends(require_decider)]
) -> MessageSemanticResult:
    """Return up to 20 compatible HNSW passages after current-source verification."""
    if actor.is_test:
        raise HTTPException(403, "The test caller cannot search real messages")
    try:
        results = await _search_worker(body)
    except temporal_bridge.BridgeError:
        raise HTTPException(503, "The message semantic index or model is not available") from None
    try:
        if isinstance(results, dict):
            coverage = MessageSemanticCoverage.model_validate(results["coverage"])
            items = results["hits"]
        else:
            coverage = MessageSemanticCoverage(
                status="unknown",
                scope="raw" if body.source_table else "normalized",
                source_table=body.source_table,
                thread=body.thread,
            )
            items = results
        hits = [
            MessageSemanticHit(
                thread=item["thread"],
                source_table=item.get("source_table"),
                distance=item["distance"],
                pieces=json.loads(item["pieces_json"]),
            )
            for item in items
        ]
        if coverage.source_table != body.source_table or coverage.thread != body.thread:
            raise ValueError("worker coverage scope mismatch")
        if any(
            hit.source_table != body.source_table or (body.thread is not None and hit.thread != body.thread)
            for hit in hits
        ):
            raise ValueError("worker hit scope mismatch")
    except (TypeError, KeyError, ValueError, ValidationError):
        raise HTTPException(502, "The message semantic result was invalid") from None
    return MessageSemanticResult(hits=hits, coverage=coverage)
