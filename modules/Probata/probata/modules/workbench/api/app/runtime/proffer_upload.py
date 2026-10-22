"""Upload and staged-acquisition routes for Proffer sources.

Split out of app/runtime/proffer.py on 2026-09-22 (that module was over the
300-line cap). Byline: Claude Code · Fable 5.1 · 2026-09-22.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Path, Query, Request
from fastapi.responses import StreamingResponse

from app.runtime.operating_mode import DEV_WRITE_DENIED
from app.types.matter_mode import MatterMode
from app.service.proffer import ProfferError, complete_upload_response, open_upload_stream
from app.types.proffer import ProfferUploadResponse

router = APIRouter(tags=["proffer"])


def _translate(error: ProfferError) -> HTTPException:
    return HTTPException(status_code=error.status_code, detail=error.detail)


@router.post("/upload", response_model=ProfferUploadResponse, response_model_exclude_none=True, status_code=201)
async def upload_endpoint(request: Request, mode: Annotated[MatterMode, Query()] = "LIVE"):
    """Retain original upload bytes without case scope; inputs: stream/policy; output: receipt; effects: landing upload only."""
    if mode == "DEV":
        raise HTTPException(409, DEV_WRITE_DENIED)
    try:
        client, response = await open_upload_stream(
            request.stream(),
            mode=mode,
            content_type=request.headers.get("content-type"),
            content_length=request.headers.get("content-length"),
        )
        return await complete_upload_response(client, response, mode=mode)
    except ProfferError as error:
        raise _translate(error) from None


@router.get("/upload-inspection")
async def upload_inspection_endpoint(
    sha256: Annotated[str, Query(pattern=r"^[0-9a-f]{64}$")],
    expected_byte_length: Annotated[int, Query(ge=0)],
    name: Annotated[str, Query(min_length=1, max_length=255)],
    mode: Annotated[MatterMode, Query()] = "LIVE",
):
    """Return metadata for one retained upload without reading its body.

    Inputs: digest, expected length, display name, and operating mode label.
    Output: bounded preview descriptor. Effects: authenticated starter HEAD only;
    this does not hash bytes, assert source identity, or authorize placement. Use
    the content route when the caller needs retained bytes.
    """
    from app.service.upload_inspection import inspect_retained_upload

    try:
        return await inspect_retained_upload(sha256, expected_byte_length, name, mode=mode)
    except ProfferError as error:
        raise _translate(error) from None


@router.get("/upload-content")
async def upload_content_endpoint(
    sha256: Annotated[str, Query(pattern=r"^[0-9a-f]{64}$")],
    expected_byte_length: Annotated[int, Query(ge=0)],
    name: Annotated[str, Query(min_length=1, max_length=255)],
    range_header: Annotated[str | None, Header(alias="Range")] = None,
):
    """Stream retained upload bytes through the same-origin bounded reader.

    Inputs: digest, expected length, display name, and optional single byte range.
    Output: a digest-pinned stream delivered in chunks of at most one MiB. Effects:
    authenticated starter GET; the upstream response closes on completion, error,
    or cancellation. Use inspection when only metadata is needed.
    """
    from app.service.upload_inspection import open_retained_upload_content, stream_retained_upload_content

    try:
        client, response, metadata = await open_retained_upload_content(
            sha256, expected_byte_length, name, range_header
        )
    except ProfferError as error:
        raise _translate(error) from None
    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, no-store",
        "Content-Length": str(metadata["content_length"]),
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "ETag": str(metadata["etag"]),
        "X-Content-Type-Options": "nosniff",
    }
    if metadata["content_range"]:
        headers["Content-Range"] = str(metadata["content_range"])

    async def body_stream():
        """Forward the validated response in bounded chunks and close on cancellation."""
        try:
            async for chunk in stream_retained_upload_content(response, int(metadata["content_length"])):
                yield chunk
        finally:
            await response.aclose()
            await client.aclose()

    return StreamingResponse(
        body_stream(),
        status_code=int(metadata["status_code"]),
        media_type=str(metadata["content_type"]),
        headers=headers,
    )


@router.post("/staged/{staged_id}/acquisition", response_model=ProfferUploadResponse, response_model_exclude_none=True, status_code=201)
async def staged_acquisition_endpoint(
    staged_id: Annotated[str, Path(pattern=r"^[a-f0-9]{64}$")],
    mode: Annotated[MatterMode, Query()] = "LIVE",
):
    if mode == "DEV":
        raise HTTPException(409, DEV_WRITE_DENIED)
    from app.service.proffer_staged import acquire_staged

    try:
        return await acquire_staged(staged_id, mode=mode)
    except ProfferError as error:
        raise _translate(error) from None
