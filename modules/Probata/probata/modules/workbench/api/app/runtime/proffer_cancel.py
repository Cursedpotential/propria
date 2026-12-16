"""POST /api/proffer/previews/{handle}/cancel: the operator cancels one run.

Byline: Claude Code · Opus 5.5 · 2026-09-28 (D05-C06).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request

from app.service.proffer_cancel import cancel
from app.service.proffer_errors import ProfferError
from app.service.actor_headers import decision_actor as _actor
from app.types.proffer_cancel import ProfferCancelRequest, ProfferCancelResponse
from app.types.matter_mode import LIVE

router = APIRouter(tags=["proffer"])

PreviewHandle = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{32,128}$")]


@router.post("/previews/{preview_handle}/cancel", response_model=ProfferCancelResponse, status_code=202)
async def cancel_endpoint(
    preview_handle: PreviewHandle,
    body: ProfferCancelRequest,
    request: Request,
):
    actor = _actor(request)
    try:
        return await cancel(preview_handle, body, actor, mode=LIVE)
    except ProfferError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from None
