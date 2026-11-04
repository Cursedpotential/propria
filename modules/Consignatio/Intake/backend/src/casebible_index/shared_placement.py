"""Forward Intake permanent-placement operations to the shared Probata engine.

Inputs: exact catalog unit/member versions and operation IDs. Outputs: shared backend
records plus Sources resume context. Effects: plain HTTP on the private network, never local rename,
copy, deletion, moved counts or filesystem fallback. Choose for cataloged B2 placement;
ordinary explicitly local organization stays a separate capability.
"""

from __future__ import annotations

import os
import re
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Body, HTTPException, Request

router = APIRouter(prefix="/placement", tags=["shared-placement"])
_ID =r"[A-Za-z0-9_.:-]{1,256}"
_ALLOWED = {
    "GET": re.compile(rf"^/(units|operations|receipts)/{_ID}$"),
    "PATCH": re.compile(rf"^/units/{_ID}$"),
    "POST": re.compile(rf"^/(units|plans)$|^/operations/{_ID}/(execute|recover)$"),
}


def sources_resume_context(unit_id: str, operation_id: str) -> str:
    """Keep the same catalog unit and recoverable operation selected in Sources.

    Inputs: existing IDs. Output: relative Sources URL. Effects: none; no case ID is
    invented. Choose after any Intake-originated incomplete placement operation.
    """
    return "/sources?" + urlencode({"unit": unit_id, "operation": operation_id})


async def shared_placement_request(method: str, path: str, body: dict | None = None) -> dict:
    """Relay exactly one shared unit, plan, operation or receipt action.

    Inputs: allowlisted method/path and exact backend JSON. Output: unchanged shared
    record. Effects: bounded HTTP request only. Choose over a local move fallback;
    outages, conflicts and missing members remain failures, never false completion.
    """
    if method not in _ALLOWED or not _ALLOWED[method].fullmatch(path):
        raise HTTPException(422, "Unsupported shared placement operation")
    base = os.environ.get("PROFFER_PLACEMENT_URL", "").strip()
    if not base:
        raise HTTPException(503, "Shared placement service is not configured; no local source was moved")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.request(method, base.rstrip("/") + "/reference-import/placement" + path, **({"json": body} if body is not None else {}))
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
    effects: one relay. Choose for unit/plan/status/recover/receipt; use
    sources_resume_context to continue the identical operation in Sources.
    """
    return await shared_placement_request(request.method, "/" + resource_path, body)
