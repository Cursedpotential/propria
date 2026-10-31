"""Configured matter identity for Platform API writes.

Byline: Claude Code · Opus 5.5 · 2026-10-31 -- replaces the authenticated starter round-trip.
"""

from __future__ import annotations

import os
from uuid import UUID

MATTER_ENV = "PROFFER_MATTER_ID"


def configured_matter_id(*, allow_empty: bool = False) -> str:
    """Return the configured matter UUID from PROFFER_MATTER_ID; raise ValueError when unset or invalid.

    Inputs: allow_empty for read-only callers that may run unconfigured. Outputs: canonical UUID string
    (or "" when allowed). Effects: environment read only; no network, no court-case requirement.
    """
    raw = os.environ.get(MATTER_ENV, "").strip()
    if allow_empty and not raw:
        return ""
    try:
        return str(UUID(raw))
    except (TypeError, ValueError):
        raise ValueError(f"{MATTER_ENV} must be set to the matter UUID") from None
