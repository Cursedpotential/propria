"""The one configured case identity for Workbench (Live only).

Byline: Codex · GPT-6.1-Sol · 2026-10-05.
Byline amendment: Claude Code · Opus 5.5 · 2026-10-31 (Dev removed: no mode argument, no preview-mode cache)

One approved matter and court-case pair is configured; nothing selects another.
"""

from __future__ import annotations

from uuid import UUID

from app.config import settings


class MatterModeError(Exception):
    """A case identity is missing, invalid or does not match; ``detail`` names what to fix."""

    def __init__(self, detail: str, status_code: int):
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def _configured_uuid(raw: str, *, identity: str, setting: str) -> UUID:
    """Parse one configured identifier, naming the setting to fix when it is blank, invalid or a placeholder."""
    label = f"canonical {identity} identity"
    if not raw.strip():
        raise MatterModeError(f"{label} is not configured; set {setting}", 503)
    try:
        value = UUID(raw.strip())
    except ValueError:
        raise MatterModeError(f"{label} configuration is invalid; {setting} must be a UUID", 503) from None
    if value.int == 0 or str(value).startswith(("deadbeef-", "cafebabe-")):
        raise MatterModeError(f"{label} cannot be a placeholder; fix {setting}", 503)
    return value


def configured_matter_id(_ignored: str | None = None) -> UUID:
    """Resolve the one configured matter ID (PROFFER_MATTER_ID, or the PROFFER_REAL_MATTER_ID rollout fallback).

    The optional argument is ignored; it exists only so the intake relay modules, deleted in the next step, still call it.
    """
    raw = settings.proffer_matter_id or settings.proffer_real_matter_id
    return _configured_uuid(raw, identity="matter", setting="PROFFER_MATTER_ID")


def configured_court_case_id(_ignored: str | None = None) -> UUID:
    """Resolve the one configured court-case ID, needed only by engine calls that still take it (Proffer, analysis)."""
    raw = settings.proffer_court_case_id or settings.proffer_real_court_case_id
    return _configured_uuid(raw, identity="court-case", setting="PROFFER_COURT_CASE_ID")


def require_matter(matter_id: UUID) -> UUID:
    """Return the configured matter ID, or raise a 409 when *matter_id* is a different matter."""
    configured = configured_matter_id()
    if matter_id != configured:
        raise MatterModeError("matter_id does not match the canonical case", 409)
    return configured


def require_scope(matter_id: UUID, court_case_id: UUID) -> tuple[UUID, UUID]:
    """Return the configured pair, or raise a 409 naming whichever of the two does not match."""
    configured_matter = require_matter(matter_id)
    configured_court_case = configured_court_case_id()
    if court_case_id != configured_court_case:
        raise MatterModeError("court_case_id does not match the canonical case", 409)
    return configured_matter, configured_court_case
