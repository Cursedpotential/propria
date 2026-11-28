"""Serve private package workspaces and original bytes behind existing Workbench auth.

Inputs: exact selections and middleware identity. Outputs: verified pointers or original
streams. Effects: backend reads/preparation; choose for Sources workspace open/retry.
"""

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from app.runtime.source_inspection import source_content_endpoint
from app.service.proffer_errors import ProfferError
from app.service.source_inspection import SourceInspectionError
from app.service.unit_workspace import workspace_original, workspace_request
from app.service.workspace_selection import resolve_workspace_selection
from app.types.workspace_selection import WorkspaceSelectionRequest

router = APIRouter(prefix="/workspaces", tags=["unit-workspaces"])


def _studio(request: Request):
    reader = getattr(request.app.state, "studio_processing_input", None)
    if reader is None:
        raise HTTPException(503, "Container Studio placement receipts are unavailable")
    return reader


def _subject(request: Request) -> str:
    """Return only the subject established by existing authentication middleware."""
    subject = getattr(request.state, "subject_uid", "")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(401, "Authenticated workspace subject is unavailable")
    return subject


@router.post("/selection")
async def selection_endpoint(
    request: Request,
    body: WorkspaceSelectionRequest,
):
    """Resolve selected source pins to existing package candidates under normal authentication.

    Inputs: source metadata and optional explicit choice. Outputs: exact workspace selection.
    Effects: provider/catalog reads only; POST carries structured pins and performs no mutation.
    """
    _subject(request)
    try:
        return await resolve_workspace_selection(_studio(request), body)
    except (SourceInspectionError, ProfferError) as error:
        raise HTTPException(error.status_code, error.detail) from None


@router.get("/units/{unit_id}/revisions/{revision}", summary="Reopen a prepared package workspace")
@router.post("/units/{unit_id}/revisions/{revision}", summary="Prepare a package workspace")
async def workspace_endpoint(
    request: Request,
    unit_id: str,
    revision: str,
    receipt_id: str,
):
    """Open/reopen with GET or explicitly prepare/retry pointers with POST.

    Inputs: exact selection; output: verified workspace. GET reads the saved workspace; POST may prepare it.
    Choose this path for package pointers; it does not extract or admit evidence.
    """
    try:
        return await workspace_request(
            _studio(request),
            _subject(request),
            unit_id,
            revision,
            receipt_id,
            publish=request.method == "POST",
        )
    except (SourceInspectionError, ProfferError) as error:
        raise HTTPException(error.status_code, error.detail) from None


@router.get("/units/{unit_id}/revisions/{revision}/original")
async def original_endpoint(
    request: Request,
    unit_id: str,
    revision: str,
    receipt_id: str,
    member_id: str,
    range_header: Annotated[str | None, Header(alias="Range")] = None,
    download: bool = False,
):
    """Return exact original bytes after fresh workspace, PG and provider verification.

    Inputs: package/member selection and optional range. Output: unchanged version-pinned
    bytes. Effects: authoritative reads and original GET; choose for preview or download.
    """
    try:
        source = await workspace_original(
            _studio(request),
            _subject(request),
            unit_id,
            revision,
            receipt_id,
            member_id,
        )
        return await run_in_threadpool(
            source_content_endpoint,
            root_id=source.root_id,
            key=source.key,
            etag=source.etag,
            range_header=range_header,
            version_id=source.provider_version_id,
            expected_byte_length=source.byte_length,
            download=download,
        )
    except (SourceInspectionError, ProfferError) as error:
        raise HTTPException(error.status_code, error.detail) from None
