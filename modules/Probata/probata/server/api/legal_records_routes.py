"""Authenticated Platform API read-through for the existing Legal Work Desk."""

from __future__ import annotations

import hmac
import os
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from server.legal_records import Kind, LegalRecords, LegalRecordsUnavailable, Mode, read_legal_records

router = APIRouter(prefix="/v1/legal-context", tags=["legal context"])
_bearer = HTTPBearer(auto_error=False, scheme_name="LegalRecordsBearer")


def _require_legal_reader(
    auth: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> None:
    path = Path(os.environ.get("LEGAL_RECORDS_TOKEN_FILE", ""))
    try:
        if not path.is_absolute():
            raise OSError("Missing absolute credential path")
        with path.open("rb") as source:
            expected = source.read(4098).strip()
        if not 32 <= len(expected) <= 4096:
            raise OSError("Invalid credential length")
    except OSError:
        raise HTTPException(503, "Legal Records credentials unavailable") from None
    if auth is None or not hmac.compare_digest(auth.credentials.encode("utf-8"), expected):
        raise HTTPException(401, "Legal Records authentication required", headers={"WWW-Authenticate": "Bearer"})


@router.get("/records", dependencies=[Depends(_require_legal_reader)], summary="Read Probata records for Legal")
def records(
    response: Response,
    kind: Kind,
    mode: str = "LIVE",
    q: str = "",
    record_id: str = "",
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> LegalRecords:
    """Read registry entities or committed case context with source-linked revisions."""
    parsed_mode: Mode
    match mode.strip():
        case "" | "LIVE" | "REAL":
            parsed_mode = "LIVE"
        case "DEV" | "TEST":
            parsed_mode = "DEV"
        case _:
            raise HTTPException(422, "mode must be DEV or LIVE")
    search = q.strip()
    if len(search.encode("utf-8")) > 200:
        raise HTTPException(422, "q is at most 200 bytes")
    selector = None
    if record_id:
        try:
            selector = UUID(record_id)
            if not selector.int or str(selector) != record_id:
                raise ValueError
        except ValueError:
            raise HTTPException(422, "record_id must be a canonical non-nil UUID") from None
    try:
        result = read_legal_records(parsed_mode, kind, search, selector, limit)
    except LegalRecordsUnavailable as exc:
        raise HTTPException(503, str(exc)) from None
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return result


def register_legal_records_routes(app: FastAPI) -> None:
    """Include the existing Records contract on the sole Platform API."""
    app.include_router(router)
