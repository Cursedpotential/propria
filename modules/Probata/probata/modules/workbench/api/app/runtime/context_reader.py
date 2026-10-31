"""Read the selected canonical Intake source through the existing authenticated service.

Inputs: exact unit, occurrence, version and generation coordinates. Outputs: native
metadata, records or original bytes. Effects: fixed-service reads only; no parsing,
registration, copied dataset payloads or historical fallbacks.
"""

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from starlette.background import BackgroundTask

from app.runtime.intake_connection import connection

router = APIRouter(prefix="/api/context-reader", tags=["context-reader"])
OPERATIONS = {"source", "generation", "records", "original"}
FILTERS = {"unit_id", "occurrence_id", "version_id", "generation_id", "after_ordinal", "limit"}


@router.get("/{operation}")
async def read_context(operation: str, request: Request) -> Response:
    """Read one actor-authorized canonical selection without changing its identities.

    Inputs: allowed read operation and exact source coordinates. Outputs: upstream
    JSON or version-pinned original stream. Effects: existing Intake HTTP only;
    choose for every shared SBV/RAGFlow source reader, regardless of message platform.
    """
    if operation not in OPERATIONS:
        raise HTTPException(404, "Unknown canonical reader operation")
    if any(key not in FILTERS | {"mode"} for key in request.query_params):
        raise HTTPException(422, "Unsupported canonical reader coordinate")
    if any(len(value) > 2048 for _, value in request.query_params.multi_items()):
        raise HTTPException(422, "Canonical reader coordinate exceeds its bound")
    origin, headers = connection(request)
    params = [(key, value) for key, value in request.query_params.multi_items() if key != "mode"]
    if operation != "original":
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                result = await client.get(origin + "/context/reader/" + operation, headers=headers, params=params)
            return Response(result.content, status_code=result.status_code, media_type="application/json",
                            headers={"Cache-Control": "private, no-store"})
        except httpx.HTTPError:
            raise HTTPException(503, "Canonical Intake reader is unavailable") from None
    if request.headers.get("Range"):
        headers["Range"] = request.headers["Range"]
    client = httpx.AsyncClient(timeout=60)
    try:
        result = await client.send(client.build_request("GET", origin + "/context/reader/original",
                                                        headers=headers, params=params), stream=True)
    except httpx.HTTPError:
        await client.aclose()
        raise HTTPException(503, "Canonical original reader is unavailable") from None

    async def close():
        """Close the pinned original response and HTTP connection after completion or cancellation."""
        await result.aclose()
        await client.aclose()

    allowed = {key: value for key, value in result.headers.items()
               if key.lower() in {"content-type", "content-length", "content-range", "content-disposition",
                                  "accept-ranges", "etag", "x-amz-version-id"}}
    allowed.update({"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
                    "Content-Security-Policy": "default-src 'none'; sandbox"})
    return StreamingResponse(result.aiter_bytes(1024 * 1024), status_code=result.status_code,
                             headers=allowed, background=BackgroundTask(close))
