"""Private callbacks used by the existing SBV preview Activity."""

import json
import os
import socket

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from app.service import source_message_preview as preview
from app.service.proffer_errors import ProfferError
from server.api.vault_worker import require_worker


async def _worker_peer(request: Request) -> None:
    """Authenticate the vault worker or the existing direct Proffer worker."""
    if "authorization" in request.headers:
        require_worker(request)
        return
    host = os.environ.get("PROFFER_SOURCE_PREVIEW_WORKER_HOST", "").strip()
    if not host:
        raise HTTPException(503, "Message preview worker is not configured")
    try:
        addresses = await run_in_threadpool(socket.getaddrinfo, host, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
    except OSError:
        raise HTTPException(503, "Message preview worker is unavailable") from None
    if request.client is None or request.client.host not in {item[4][0] for item in addresses}:
        raise HTTPException(401, "Message preview callback requires the Proffer worker")


router = APIRouter(prefix=preview.CALLBACK_PATH, include_in_schema=False, dependencies=[Depends(_worker_peer)])


def _response(operation, *args):
    try:
        result = operation(*args)
    except ProfferError as exc:
        raise HTTPException(exc.status_code, exc.detail) from None
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


@router.get("/{page_id}/task")
async def task(page_id: str):
    return _response(preview.worker_task, page_id)


@router.post("/{page_id}/result")
async def result(page_id: str, request: Request):
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > preview.MAX_PAGE_BYTES:
            raise HTTPException(413, "Message preview result is too large")
        raw.extend(chunk)
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeError):
        raise HTTPException(400, "Invalid message preview result JSON") from None
    return _response(preview.worker_result, page_id, payload)
