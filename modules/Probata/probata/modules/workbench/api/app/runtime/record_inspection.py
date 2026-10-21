"""Expose retained-source comparison and anchored context for an imported record.

Inputs: existing source/record identifiers, bounded cursors and generation pins.
Outputs: readbacks; no parser, embedding, promotion, correction or calendar write.
Byline: ChatGPT, 2026-10-18.
"""
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, HTTPException, Path, Query
from app.service import imported, record_inspection as service

router = APIRouter(tags=["imported-record-inspection"])
SourceID = Annotated[str, Path(min_length=1, max_length=2048, pattern=r"^[A-Za-z0-9_-]+$")]


@router.get("/sources/{source_id}/unit/records/{record_id}/lineage")
async def lineage(source_id: SourceID, record_id: UUID,
                  generation_id: UUID | None = None, after_id: UUID | None = None,
                  limit: Annotated[int, Query(ge=1, le=50)] = 20):
    """Read raw parents and normalized fields for one source-authorized record.

    Inputs: source, record, optional generation/cursor and page size. Output: exact
    lineage and payload readback. SELECT only; choose for inspecting normalization.
    """
    try:
        return await service.lineage(source_id, str(record_id),
            generation_id=str(generation_id) if generation_id else None,
            after_id=str(after_id) if after_id else None, limit=limit)
    except imported.ImportedError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/sources/{source_id}/unit/records/{record_id}/context")
async def context(source_id: SourceID, record_id: UUID, pivot_id: UUID | None = None,
                  revision: Annotated[str | None, Query(pattern=r"^[0-9a-f]{64}$")] = None,
                  radius: Annotated[int, Query(ge=1, le=25)] = 6):
    """Open neighboring messages around a current or historical selected record.

    Inputs: source/record, optional pivot/revision and radius. Output: SBV-ready
    messages with exact source/generation scope. SELECT only, not a global search.
    """
    try:
        return await service.context(source_id, str(record_id),
            pivot_id=str(pivot_id) if pivot_id else None, revision=revision, radius=radius)
    except imported.ImportedError as error:
        raise HTTPException(error.status, error.message) from None
