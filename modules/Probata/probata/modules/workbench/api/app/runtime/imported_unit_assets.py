"""Read original unit files and message-linked attachments through existing stores.

Inputs: an imported unit, not an arbitrary bucket or URL. Outputs: paged original
files and original-reader descriptors. Read-only; no routine approval gates.
Byline: ChatGPT, 2026-10-18.
"""
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, HTTPException, Path, Query
from app.service import imported, imported_unit_assets as assets, imported_unit_files as originals

router = APIRouter(tags=["imported-unit-media"])
SourceID = Annotated[str, Path(min_length=1, max_length=2048, pattern=r"^[A-Za-z0-9_-]+$")]
ScopedID = Annotated[str | None, Query(max_length=2048, pattern=r"^[A-Za-z0-9_-]+$")]
Cursor = Annotated[str | None, Query(max_length=8192)]


@router.get("/sources/{source_id}/unit/files")
async def files(source_id: SourceID, folder: Annotated[str, Query(max_length=1024)] = "",
                cursor: Cursor = None, limit: Annotated[int, Query(ge=1, le=100)] = 60):
    """Browse original siblings and nested attachments including unimported files.

    Inputs: existing source and relative folder. Output: scoped listing. Reads only.
    """
    try:
        return await originals.files(source_id, folder, cursor, limit)
    except imported.ImportedError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/sources/{source_id}/unit/file-preview")
async def file_preview(source_id: SourceID, source_ref: Annotated[str, Query(min_length=1, max_length=2048)],
                       etag: Annotated[str | None, Query(max_length=512)] = None):
    """Open a listed original with its existing version-pinned source reader.

    Inputs: unit and listed original. Output: descriptor or file state. HEAD only.
    """
    try:
        return await originals.preview_file(source_id, source_ref, etag)
    except imported.ImportedError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/sources/{source_id}/unit/attachments")
async def gallery(source_id: SourceID, thread_id: ScopedID = None, member_id: ScopedID = None,
                  cursor: Cursor = None, limit: Annotated[int, Query(ge=1, le=100)] = 40):
    """Read retained attachment occurrences throughout the selected PG unit.

    Inputs: unit/member/thread and cursor. Output: source-linked gallery. Reads only.
    """
    try:
        return await assets.gallery(source_id, thread_id, member_id, cursor, limit)
    except imported.ImportedError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/sources/{source_id}/unit/records/{record_id}/attachments/{attachment_id}")
async def attachment(source_id: SourceID, record_id: UUID,
                     attachment_id: Annotated[str, Path(min_length=1, max_length=512, pattern=r"^[A-Za-z0-9_-]+$")]):
    """Open one original attachment from retained record-to-source lineage.

    Inputs: unit, record and occurrence IDs. Output: real source descriptor. HEAD only.
    """
    try:
        return await assets.preview(source_id, str(record_id), attachment_id)
    except imported.ImportedError as error:
        raise HTTPException(error.status, error.message) from None
