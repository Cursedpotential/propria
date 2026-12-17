"""Tailnet Workbench read-only raw-message preview routes."""

import asyncio
from typing import Annotated
from fastapi import APIRouter, HTTPException, Path, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from app.service import source_message_preview as service
from app.service.proffer_errors import ProfferError
from app.service.source_inspection import SourceInspectionError
from app.types.source_message_preview import SourceMessagePreviewRequest, SourceMessagePreviewResponse
from app.types.proffer import ProfferDecisionActor
from app.types.source_roots import locate_source_ref
from app.repo.object_store_client import head_source_object

router = APIRouter(prefix="/source-preview", tags=["proffer"])


def _actor(request: Request) -> ProfferDecisionActor:
    """Forward the existing middleware identity for preview ownership correlation.

    Input: validated request state, never browser identity headers. Output: bounded
    actor. Effects: none; use for both preview routes without case or role checks.
    """
    try:
        return ProfferDecisionActor(
            subject_uid=getattr(request.state, "subject_uid", ""),
            username=getattr(request.state, "principal", ""),
        )
    except ValidationError:
        raise HTTPException(401, "authenticated subject identity is unavailable") from None


async def _connected(request: Request, operation):
    """Cancel a bounded upstream call when the browser disconnects.

    Inputs: HTTP request and preview coroutine. Output: typed JSON page/status.
    Effects: task cancellation only; pick for either preview route, no writes.
    """
    task = asyncio.create_task(operation)
    try:
        while not task.done():
            if await request.is_disconnected():
                raise HTTPException(499, "Preview request cancelled")
            await asyncio.wait({task}, timeout=0.25)
        result, status = await task
        return JSONResponse(result.model_dump(mode="json"), status_code=status,
                            headers={"Cache-Control": "no-store"})
    except (ProfferError, SourceInspectionError) as error:
        raise HTTPException(error.status_code, error.detail) from None
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


@router.post("", response_model=SourceMessagePreviewResponse)
async def start_message_preview(body: SourceMessagePreviewRequest, request: Request):
    """Open one bounded SMS message preview without starting processing.

    Inputs: allowlisted source listing pins and cursor. Output: ready page or
    pending handle. Effects: HEAD and Go read-preview operation only; pick when
    selecting an original SMS file before extraction, indexing or promotion.
    """
    actor = _actor(request)
    if body.source_ref.startswith("seafile://"):
        from server.api.sms_routes import saved_message_preview

        result = await saved_message_preview(request.app, body.source_ref, body)
        return JSONResponse(result, headers={"Cache-Control": "private, no-store"})
    return await _connected(request, service.start_page(body, actor))


@router.get("/locate")
async def locate_message_preview_source(request: Request, source_ref: Annotated[str, Query(min_length=1, max_length=2048)]):
    """Turn a stored object address into the pins a message preview takes (2026-11-25, Matt 00:04 "yea use sbv").

    Input: a member's ``b2://bucket/key`` address (the package tree's ``source_ref``). Output: ``root_id``, the
    root-relative ``key``, ``source_ref``, ``byte_length``, ``etag`` and ``provider_version_id`` from one HEAD, which
    is what ``POST /source-preview`` and the Workbench SBV message preview take. 404 when no configured root holds
    the address; 502 when the store cannot be read. Effects: one HEAD; nothing is read, copied or written.
    Declared before ``/{page_id}``, whose pattern also matches ``locate``.
    """
    if source_ref.startswith("seafile://"):
        from server.api.sms_routes import saved_message_preview

        return await saved_message_preview(request.app, source_ref)
    found = locate_source_ref(source_ref)
    if found is None:
        raise HTTPException(404, "No configured source root holds this address")
    root, key = found
    try:
        head = await run_in_threadpool(head_source_object, root.root_id, key)
    except (RuntimeError, ValueError):
        raise HTTPException(502, "The source could not be inspected") from None
    version = head.get("VersionId")
    return {"root_id": root.root_id, "key": key, "source_ref": root.source_ref(key),
            "byte_length": int(head["ContentLength"]), "etag": str(head["ETag"]),
            "provider_version_id": version if isinstance(version, str) and version.lower() != "null" else None}


@router.get("/{page_id}", response_model=SourceMessagePreviewResponse)
async def poll_message_preview(request: Request, page_id: Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,128}$")]):
    """Read a pending bounded message preview by its opaque handle.

    Input: page ID, never a URL. Output: ready/pending page or expiry. Effects:
    one fixed-route Go read, cancelled on disconnect; pick after a 202 response.
    """
    return await _connected(request, service.poll_page(page_id, _actor(request)))
