"""Serve read-only exact-version native human package inspection.

Inputs: native human handle and bounded section cursor. Outputs: source-pinned
package pages. Effects: SELECT and existing engine GET only; no review or retry.
"""
from fastapi import APIRouter, HTTPException, Query, Request
from app.repo.imported_pg import ImportedError
from app.service import context_packages as service
from app.service.matter_mode import MatterModeError
from app.service.proffer_errors import ProfferError

router = APIRouter(prefix="/api/context", tags=["context-package-inspection"])


@router.get("/packages/{handle}")
async def package(handle: str, request: Request, section: str = Query(default="allmetadata", max_length=64),
                  cursor: str | None = Query(default=None, max_length=4096)):
    """Read one exact human source section without admitting or modifying the source.

    Inputs: real human handle, section and cursor. Output: bounded package DTO.
    Effects: existing scoped readers only; pick independently of unfinished review writers.
    """
    try:
        return await service.snapshot(handle, section, cursor, request)
    except (ImportedError, ProfferError, MatterModeError) as error:
        raise HTTPException(getattr(error, "status_code", getattr(error, "status", 503)),
                            getattr(error, "detail", getattr(error, "message", "Package reader unavailable"))) from None
