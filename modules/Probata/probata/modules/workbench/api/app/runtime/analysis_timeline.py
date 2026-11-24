"""Workbench Timeline and Claims read route over the Analysis graph (MVP Phase 6).

    GET /api/timeline?view=events|claims|undated|places
        &from=&to=            date window; a bare date is midnight Eastern, ``to`` is exclusive
        &kind=event|claim|place   undated view only
        &axis=occurred|said   claims only: event time or statement time; the two are never merged
        &review=<state>       repeatable: candidate, source_checked, reviewed, rejected
        &container=&package=&conversation=   case/source scope
        &subject=<person key>&lane=believed|literal   place lanes only
        &limit=1..200&cursor= opaque page cursor returned by the previous page

Identity is the Workbench identity middleware every sibling route sits behind (``app.assembly``). Reads only.

Byline: Claude Code · Opus 5.5 · 2026-11-22 (timeline-20261122).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.service import analysis_timeline as service
from app.service.analysis_messages import read_messages

router = APIRouter(prefix="/api/timeline", tags=["timeline"])


@router.get("")
async def read_timeline(
    view: Annotated[str, Query(max_length=16)] = "events",
    kind: Annotated[str, Query(max_length=16)] = "event",
    axis: Annotated[str, Query(max_length=16)] = "occurred",
    from_: Annotated[str, Query(alias="from", max_length=40)] = "",
    to: Annotated[str, Query(max_length=40)] = "",
    review: Annotated[list[str] | None, Query(max_length=4)] = None,
    container: Annotated[str, Query(max_length=512)] = "",
    package: Annotated[str, Query(max_length=512)] = "",
    conversation: Annotated[str, Query(max_length=512)] = "",
    subject: Annotated[str, Query(max_length=160)] = "",
    lane: Annotated[str, Query(max_length=16)] = "",
    limit: Annotated[int, Query()] = service.DEFAULT_LIMIT,
    cursor: Annotated[str, Query(max_length=256)] = "",
):
    """Return one bounded page of typed events, attributed claims, undated items or place entries.

    Inputs: view, window, filters and cursor. Output: ``workbench-analysis-timeline/v1`` with source anchors, review
    state, conflicts and time precision kept as stored. Effects: one schema read and one statement on analysis/main.
    """
    try:
        request = service.build_request(view=view, kind=kind, axis=axis, start=from_, end=to, review=review,
                                        container=container, package=package, conversation=conversation,
                                        subject=subject, lane=lane, limit=limit, cursor=cursor)
        async with service.open_store() as store:
            return await service.read(request, store)
    except service.TimelineError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from None


@router.get("/messages")
async def read_message_page(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Return a chronological page of owner-selected messages with exact originals."""
    try:
        async with service.open_store() as store:
            return await read_messages(store, limit, offset)
    except service.TimelineError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from None
