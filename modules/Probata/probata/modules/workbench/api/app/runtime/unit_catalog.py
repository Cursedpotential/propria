"""Read the hosted logical-unit projection through the existing actor-bound BFF.

Inputs: authenticated browser queries. Outputs: native catalog JSON. Effects: fixed
Intake reads only; credentials and server-selected matter never enter the browser.
"""

from urllib.parse import quote

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from app.runtime.intake_connection import connection

router = APIRouter(prefix="/api/unit-catalog", tags=["logical-units"])
MAX_COMMAND_BYTES = 512 * 1024
FILTERS = {"limit", "after", "source_kind", "platform", "medium", "device", "account", "category", "unit_id", "date_from", "date_to"}


@router.get("")
async def list_units(request: Request) -> Response:
    """Forward bounded read filters using the current trusted dataset actor/case binding.

    Inputs: same-origin authenticated query. Output: upstream JSON with real status.
    Effects: one fixed-origin hosted GET; use for logical categories after registration.
    """
    url, headers = connection(request)
    if any(k not in FILTERS | {"mode"} for k in request.query_params):
        raise HTTPException(422, "Unsupported logical-unit filter")
    if any(len(v) > 512 for _, v in request.query_params.multi_items()):
        raise HTTPException(422, "Logical-unit filter exceeds bound")
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            result = await client.get(url + "/context/unit-catalog", headers=headers,
                                      params=[(k, v) for k, v in request.query_params.multi_items() if k != "mode"])
        if len(result.content) > 4 * 1024 * 1024:
            raise HTTPException(502, "Logical-unit page exceeds response bound; select a narrower unit")
        return Response(result.content, status_code=result.status_code, media_type="application/json",
                        headers={"Cache-Control": "no-store"})
    except httpx.HTTPError:
        raise HTTPException(503, "Logical-unit catalog is unavailable") from None


async def _relay(request: Request, method: str, path: str, *, body: bytes | None = None) -> Response:
    """Send one fixed-path request to hosted Intake and return its status and body unchanged.

    Inputs: authenticated request, method, upstream path, optional JSON bytes. Output: the
    upstream response with its real status and error detail. Effects: one hosted call using
    the trusted actor/case headers; Idempotency-Key is forwarded by connection().
    """
    url, headers = connection(request)
    if body is not None:
        headers["Content-Type"] = "application/json"
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            result = await client.request(method, url + path, headers=headers, content=body)
    except httpx.HTTPError:
        raise HTTPException(503, "Logical-unit service is unavailable") from None
    return Response(result.content, status_code=result.status_code,
                    media_type=result.headers.get("content-type", "application/json"),
                    headers={"Cache-Control": "no-store"})


async def _bounded_body(request: Request) -> bytes:
    """Read the JSON command body, refusing anything over the metadata-only bound."""
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > MAX_COMMAND_BYTES:
            raise HTTPException(413, "Unit command exceeds its metadata bound")
    return bytes(raw)


def _ref(value: str) -> str:
    """Validate and percent-encode one path identity before it joins an upstream path."""
    if not value.strip() or len(value) > 512:
        raise HTTPException(422, "Exact identity required")
    return quote(value, safe="")


@router.post("/commands/register")
async def register_unit(request: Request) -> Response:
    """Register one whole logical unit through the Go-owned Intake workflow.

    Inputs: JSON declaration (<= 512 KiB) and optional Idempotency-Key. Output: upstream
    {status, workflow_id, request_fingerprint, unit_id} with its real status. Effects: one
    hosted call that starts registration; no extraction. Choose before processing a unit.
    """
    return await _relay(request, "POST", "/context/unit-catalog/commands/register",
                        body=await _bounded_body(request))


@router.get("/{unit_id}")
async def read_unit(unit_id: str, request: Request) -> Response:
    """Reopen one exact logical unit with its declaration, sources and metadata state.

    Inputs: unit ID. Output: upstream unit JSON or its 404. Effects: one hosted read.
    """
    return await _relay(request, "GET", "/context/unit-catalog/" + _ref(unit_id))


@router.post("/{unit_id}/process")
async def process_unit(unit_id: str, request: Request) -> Response:
    """Start or join extraction and verification of a registered unit's context.

    Inputs: unit ID and {request_key, mode, sources?} where sources are per-source format
    overrides. Output: upstream {workflow_id, unit_id, sources} or a 422 listing unresolved
    sources. Effects: one hosted call that starts the Go workflow; no model extraction.
    """
    return await _relay(request, "POST", "/context/unit-catalog/" + _ref(unit_id) + "/process",
                        body=await _bounded_body(request))


@router.get("/{unit_id}/process/{workflow_id}")
async def read_processing(unit_id: str, workflow_id: str, request: Request) -> Response:
    """Read live or final progress of one unit processing run.

    Inputs: unit ID and workflow ID from the start call. Output: upstream progress with
    temporal_status, or its 404. Effects: one hosted read; poll until state leaves running.
    """
    return await _relay(request, "GET", "/context/unit-catalog/" + _ref(unit_id)
                        + "/process/" + _ref(workflow_id))
