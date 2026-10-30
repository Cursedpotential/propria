"""Narrow the starter's duplicate-import refusal to the fields the operator UI shows.

Inputs: a `ProfferError` from the starter. Outputs: the earlier-import summary or None.
Effects: none. Used by `POST /api/proffer/start` to answer 409 with `already_imported`.
"""

from __future__ import annotations

from app.service.proffer_errors import ProfferError


def already_imported(error: ProfferError) -> dict | None:
    """The starter's duplicate-import refusal, narrowed to the fields the UI shows.

    Owner spec 2026-10-15: "this has already been imported -- view it?". Only a 409
    whose payload names an earlier import passes; every other error keeps the plain
    detail. Byline: Claude Code · Opus 5.5 · 2026-10-16
    """
    if error.status_code != 409 or not isinstance(error.payload, dict):
        return None
    earlier = error.payload.get("already_imported")
    if not isinstance(earlier, dict) or earlier.get("status") not in ("imported", "in_progress"):
        return None
    if not isinstance(earlier.get("source_key"), str):
        return None
    imported_at = earlier.get("imported_at")
    return {
        "status": earlier["status"],
        "source_key": earlier["source_key"],
        "imported_at": imported_at if isinstance(imported_at, str) else None,
    }
