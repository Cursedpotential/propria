"""Relay STEP 2 (process a package) to hosted Intake through the actor-bound BFF.

Inputs: authenticated browser requests. Outputs: the Intake JSON with its real status. Effects:
fixed-path hosted calls only. The browser never supplies a format, parser or template; the Go
orchestrator picks every one, so the only accepted body field is the idempotency key.
"""

import json
from urllib.parse import quote

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from app.runtime.intake_connection import connection

router = APIRouter(prefix="/api/intake/packages", tags=["package-processing"])
MAX_BODY_BYTES = 4 * 1024
DEV_BLOCKER = {
    "blocker": "dev_mode_canonical_mutation",
    "detail": (
        "Dev data isolation is not implemented, so Dev cannot write canonical context. "
        "Nothing was persisted or dispatched; switch to Live to process this package."
    ),
}


def _ref(value: str) -> str:
    """Validate and percent-encode one path identity before it joins an upstream path."""
    if not value.strip() or len(value) > 512:
        raise HTTPException(422, "Exact identity required")
    return quote(value, safe="")


async def _request_key(request: Request) -> str:
    """Read the JSON body and return its request_key, refusing every other field.

    Inputs: the POST body. Output: the key. Effects: none. A format, parser, template or
    member list in the body is a 422, not something to forward.
    """
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > MAX_BODY_BYTES:
            raise HTTPException(413, "Processing command exceeds its bound")
    try:
        body = json.loads(raw or b"null")
    except ValueError:
        raise HTTPException(422, "Body must be JSON {request_key}") from None
    key = body.get("request_key") if isinstance(body, dict) else None
    if not isinstance(key, str) or not key.strip() or len(key) > 512 or set(body) != {"request_key"}:
        raise HTTPException(422, "Body must be exactly {request_key}; the orchestrator picks parsers")
    return key


async def _relay(method: str, path: str, url: str, headers: dict, body: bytes | None = None) -> Response:
    """Send one request to hosted Intake and return its status and body unchanged."""
    if body is not None:
        headers["Content-Type"] = "application/json"
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            result = await client.request(method, url + path, headers=headers, content=body)
    except httpx.HTTPError:
        raise HTTPException(503, "Package processing service is unavailable") from None
    return Response(result.content, status_code=result.status_code,
                    media_type=result.headers.get("content-type", "application/json"),
                    headers={"Cache-Control": "no-store"})


@router.post("/{package_id}/process")
async def process_package(package_id: str, request: Request) -> Response:
    """Start or join processing of a package: detect, route, extract and verify every member.

    Inputs: package ID and body {request_key}; no format or parser. Output: upstream
    {workflow_id} (202). In Dev mode it fails first with 409 {blocker:
    dev_mode_canonical_mutation, detail}, before any persistence or dispatch. Effects: one
    hosted call with Idempotency-Key set to request_key; no model extraction. Choose it to
    process a registered package; poll the GET route for progress.
    """
    path = "/context/packages/" + _ref(package_id) + "/process"
    if request.query_params.get("mode", "LIVE") != "LIVE":
        return JSONResponse(DEV_BLOCKER, status_code=409, headers={"Cache-Control": "no-store"})
    key = await _request_key(request)
    url, headers = connection(request)
    if len(key) > 512:
        raise HTTPException(422, "request_key exceeds its bound")
    headers["Idempotency-Key"] = key
    return await _relay("POST", path, url, headers, json.dumps({"request_key": key}).encode())


@router.get("/{package_id}/process/{workflow_id}")
async def read_package_processing(package_id: str, workflow_id: str, request: Request) -> Response:
    """Read live or final progress of one package processing run.

    Inputs: package ID and the workflow ID from the start call. Output: upstream {package_id,
    state, temporal_status, pollers, members[]} or its 404. Effects: one hosted read; poll
    until state leaves running. pollers is the worker count on the workflow queue, or null when
    it could not be determined.
    """
    url, headers = connection(request)
    path = "/context/packages/" + _ref(package_id) + "/process/" + _ref(workflow_id)
    return await _relay("GET", path, url, headers)
