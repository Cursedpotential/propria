"""Authenticated BFF routes for immediate fixed-source preview and hashing.

Byline: Codex · GPT-5.6-Sol · 2026-08-30.
Byline: Claude Code · Opus 5.5 · 2026-09-25 (run source-context read-back).
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Header, HTTPException, Path, Query, Request
from fastapi.responses import StreamingResponse

from app.service.source_inspection import preview_source
from app.types.source_inspection import SourcePreviewResponse
from app.types.matter_mode import MatterMode
from app.runtime.operating_mode import OperatingMode
from app.service.proffer import ProfferError
from app.service.source_context import create_source_context, run_source_context
from app.service.source_inspection import (
    SourceInspectionError,
    inspect_source,
    read_source_version,
    open_source_content,
    preview_source,
    read_source_version,
    stream_source_content,
)
from app.types.matter_mode import MatterMode
from app.types.proffer import ProfferDecisionActor
from app.types.source_context import (
    ProfferRunSourceContext,
    SourceContextCreateRequest,
    SourceContextReceipt,
)
from app.types.source_inspection import (
    SourceInspectionRequest,
    SourceInspectionResponse,
    SourcePreviewResponse,
    SourceVersionResponse,
)

router = APIRouter(prefix="/api/proffer", tags=["proffer"])


@router.post("/source-version", response_model=SourceVersionResponse)
def source_version_endpoint(body: SourceInspectionRequest) -> SourceVersionResponse:
    """Return one selected source's exact provider version via metadata only.

    Inputs: source root/key and listing size/ETag. Output: pinned version and
    matching source reference. Effects: one B2 HEAD, no body read or processing.
    Choose this for context source registration instead of size-limited preview.
    """
    try:
        return read_source_version(body)
    except SourceInspectionError as error:
        raise _translate(error) from None


def _translate(error: SourceInspectionError) -> HTTPException:
    return HTTPException(status_code=error.status_code, detail=error.detail)


def _actor(request: Request) -> ProfferDecisionActor:
    subject_uid = str(getattr(request.state, "subject_uid", "")).strip()
    username = str(getattr(request.state, "principal", "")).strip()
    if not subject_uid or not username:
        raise HTTPException(status_code=401, detail="authenticated subject identity is unavailable")
    return ProfferDecisionActor(subject_uid=subject_uid, username=username)


@router.get("/source-inspection", response_model=SourcePreviewResponse)
def source_preview_endpoint(
    root_id: Annotated[str, Query(min_length=1, max_length=64)],
    key: Annotated[str, Query(min_length=1, max_length=1024)],
    source_ref: Annotated[str, Query(min_length=1, max_length=2048)],
    expected_byte_length: Annotated[int, Query(ge=0)],
    expected_etag: Annotated[str | None, Query(min_length=1, max_length=512)] = None,
    expected_provider_version_id: Annotated[str | None, Query(min_length=1, max_length=512)] = None,
    mode: Annotated[MatterMode, Query()] = "LIVE",
) -> SourcePreviewResponse:
    """Return read-only metadata and the existing stream URL for file selection.

    Inputs: selected root/key, listing identity and response mode label. Output:
    reader descriptor with no checksum claim. Effects: one HEAD and no body read.
    Use GET to preview; POST remains the explicit small-source checksum operation.
    """
    try:
        return preview_source(SourceInspectionRequest(
            root_id=root_id, key=key, source_ref=source_ref,
            expected_byte_length=expected_byte_length, expected_etag=expected_etag,
            expected_provider_version_id=expected_provider_version_id,
        ), mode=mode)
    except SourceInspectionError as error:
        raise _translate(error) from None


@router.post("/source-inspection", response_model=SourceInspectionResponse)
def source_inspection_endpoint(
    body: SourceInspectionRequest,
    mode: OperatingMode,
    root_id: Annotated[str, Query(min_length=1, max_length=64)],
):
    if body.root_id != root_id:
        raise HTTPException(status_code=409, detail="root_id in the source-inspection body must match the query")
    try:
        return inspect_source(body, mode=mode)
    except ProfferError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from None
    except SourceInspectionError as error:
        raise _translate(error) from None


@router.post("/source-contexts", response_model=SourceContextReceipt, status_code=201)
async def source_context_endpoint(
    body: SourceContextCreateRequest,
    request: Request,
    mode: OperatingMode,
):
    try:
        return await create_source_context(body, _actor(request), mode=mode)
    except ProfferError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from None


@router.get("/previews/{preview_handle}/source-context", response_model=ProfferRunSourceContext)
async def run_source_context_endpoint(
    preview_handle: Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{32,128}$")],
    mode: OperatingMode,
):
    """The run's registration facts and newest operator context (Review Actions panel)."""
    try:
        return await run_source_context(preview_handle, mode=mode)
    except ProfferError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from None


@router.get("/source-content")
def source_content_endpoint(
    root_id: Annotated[str, Query(min_length=1, max_length=64)],
    key: Annotated[str, Query(min_length=1, max_length=1024)],
    etag: Annotated[str, Query(min_length=1, max_length=512)],
    range_header: Annotated[str | None, Header(alias="Range")] = None,
    version_id: Annotated[str | None, Query(min_length=1, max_length=512)] = None,
    expected_byte_length: Annotated[int | None, Query(ge=0)] = None,
    download: Annotated[bool, Query()] = False,
):
    """Deliver original source bytes after validating the inspected identity and range.

    Inputs: allowlisted coordinates, ETag, optional version/length and Range.
    Output: unchanged bytes and verified headers. Effects: read-only HEAD/GET;
    choose for inline readers and original-file download without processing.
    """
    try:
        content = open_source_content(root_id, key, etag, range_header, version_id=version_id, expected_byte_length=expected_byte_length)
    except SourceInspectionError as error:
        raise _translate(error) from None
    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, no-store",
        "Content-Length": str(content.content_length),
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "ETag": content.etag,
        "X-Content-Type-Options": "nosniff",
    }
    if content.content_range:
        headers["Content-Range"] = content.content_range
    if content.provider_version_id:
        headers["X-Source-Version-Id"] = content.provider_version_id
    if download:
        headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(PurePosixPath(key).name, safe='')}"
    return StreamingResponse(
        stream_source_content(content),
        status_code=content.status_code,
        media_type=content.content_type,
        headers=headers,
    )
