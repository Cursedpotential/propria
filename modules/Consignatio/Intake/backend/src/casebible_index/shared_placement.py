"""Forward Intake permanent-placement operations to the shared Probata engine.

Inputs: exact catalog unit/member versions and operation IDs. Outputs: shared backend
records plus Sources resume context. Effects: authenticated HTTP only, never local rename,
copy, deletion, moved counts or filesystem fallback. Choose for cataloged B2 placement;
ordinary explicitly local organization stays a separate capability.
"""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path
from secrets import compare_digest
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Body, Depends, HTTPException, Request

async def require_service_token(request: Request) -> None:
    """Reject a request that does not carry the shared Intake service bearer token.

    Inputs: the incoming request's Authorization header and the mounted token file named
    by PROFFER_PLACEMENT_SERVICE_TOKEN_FILE. Output: none; raises 401 on mismatch, 503 when
    the credential is unavailable. Effects: credential read, never returned to the client.
    Choose as a router dependency for every route that reaches shared placement or context.
    """
    expected = _service_headers(os.environ.get("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE", ""))["Authorization"]
    actual = request.headers.get("Authorization", "")
    if not compare_digest(actual.encode(), expected.encode()):
        raise HTTPException(401, "Service authentication required")


router = APIRouter(prefix="/placement", tags=["shared-placement"], dependencies=[Depends(require_service_token)])
_ID =r"[A-Za-z0-9_.:-]{1,256}"
_ALLOWED = {
    "GET": re.compile(rf"^/(units|operations|receipts)/{_ID}$"),
    "PATCH": re.compile(rf"^/units/{_ID}$"),
    "POST": re.compile(rf"^/(units|plans|admission)$|^/operations/{_ID}/(execute|recover)$"),
}


def sources_resume_context(unit_id: str, operation_id: str, mode: str = "LIVE") -> str:
    """Keep the same catalog unit and recoverable operation selected in Sources.

    Inputs: existing IDs. Output: relative Sources URL. Effects: none; no case ID is
    invented. Choose after any Intake-originated incomplete placement operation.
    """
    return "/sources?" + urlencode({"unit": unit_id, "operation": operation_id, "mode": mode})


def _service_headers(token_file: str) -> dict[str, str]:
    """Read a bounded mounted service credential without returning it to the renderer.

    Input: absolute token path. Output: server-only header. Effects: credential read;
    no source filesystem operations. Choose per backend request, never renderer storage.
    """
    path = Path(token_file)
    try:
        info = path.lstat()
        if not path.is_absolute() or not stat.S_ISREG(info.st_mode) or not 32 <= info.st_size <= 4098:
            raise ValueError("invalid token file")
        token = path.read_bytes().rstrip(b"\r\n").decode("utf-8")
        if not re.fullmatch(r"[A-Za-z0-9\-._~+/]{32,4096}={0,2}", token):
            raise ValueError("invalid service token")
    except (OSError, ValueError, UnicodeError):
        raise HTTPException(503, "Shared placement authentication unavailable; preserve local originals and retry service status") from None
    return {"Authorization": f"Bearer {token}"}


async def shared_placement_request(method: str, path: str, body: dict | None = None, *, mode: str = "LIVE") -> dict:
    """Relay exactly one shared unit, plan, operation, receipt or admission action.

    Inputs: allowlisted method/path and exact backend JSON. Output: unchanged shared
    record. Effects: bounded HTTP request only. Choose over a local move fallback;
    outages, conflicts and missing members remain failures, never false completion.
    """
    if method not in _ALLOWED or not _ALLOWED[method].fullmatch(path):
        raise HTTPException(422, "Unsupported shared placement operation")
    if mode not in {"LIVE", "DEV"}:
        raise HTTPException(422, "Placement operating mode must be LIVE or DEV")
    if mode == "DEV" and method in {"POST", "PATCH"}:
        raise HTTPException(409, "Development writes require an isolated data workspace; no canonical placement write was dispatched")
    base = os.environ.get("PROFFER_PLACEMENT_URL", "").strip()
    if not base:
        raise HTTPException(503, "Shared placement service is not configured; no local source was moved")
    headers = _service_headers(os.environ.get("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE", ""))
    headers["X-Propria-Operating-Mode"] = mode
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.request(method, base.rstrip("/") + "/reference-import/placement" + path, headers=headers, **({"json": body} if body is not None else {}))
    except httpx.HTTPError:
        raise HTTPException(503, "Shared placement service unavailable; retain the same unit/operation and retry or resume in Sources") from None
    try:
        payload = response.json()
    except ValueError:
        raise HTTPException(502, "Shared placement service returned invalid JSON; placement remains unverified") from None
    if response.status_code >= 400:
        raise HTTPException(response.status_code, payload)
    if not isinstance(payload, dict):
        raise HTTPException(502, "Shared placement service returned an invalid record")
    return payload


@router.api_route("/{resource_path:path}", methods=["GET", "POST", "PATCH"])
async def placement_endpoint(resource_path: str, request: Request, body: dict | None = Body(default=None)):
    """Expose shared placement to the native Intake client without interpreting completion.

    Inputs: whitelisted resource/action and exact JSON. Output: shared backend record;
    effects: one relay. Choose for unit/plan/status/recover/receipt/admission; use
    sources_resume_context to continue the identical operation in Sources.
    """
    query_mode = request.query_params.get("mode")
    header_mode = request.headers.get("X-Propria-Operating-Mode")
    if query_mode and header_mode and query_mode != header_mode:
        raise HTTPException(409, "Placement operating mode query/header mismatch")
    return await shared_placement_request(request.method, "/" + resource_path, body, mode=query_mode or header_mode or "LIVE")
