# Byline: Claude Code · Sonnet (agent) · 2026-07-22 (C3: corroboration flags)
"""Corroboration flags — requirements addendum 6. Calls the Platform's /v1/flags handlers in process.

A flag is an analysis-lane annotation ("this claim needs corroborating
evidence") — the story-to-evidence map for AI-chat material that's the
owner's account, not yet evidence. Flags are metadata; they never mutate
evidence. Thin passthrough, same posture as app/service/inspect.py.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from uuid import UUID

from app.repo.platform_ops import SpineError, call

__all__ = ["SpineError", "create_flag", "create_proffer_potential_promotion_flag", "list_flags", "update_flag"]
_PROFFER_DELEGATION_KEY_FILE = Path("/run/secrets/proffer-flag-delegation-key")


def create_flag(payload: dict) -> dict:
    """Create a flag through the Platform's POST /v1/flags handler.

    `payload` shape: `{target_kind, target_id, claim, claim_date_start?,
    claim_date_end?, evidence_wanted?, notes?}` — see
    app/types/inspect.py::FlagCreateRequest.
    """
    from server.api.inspect_routes import FlagCreate
    from server.api.inspect_routes import create_flag as platform_create_flag

    return call(lambda: platform_create_flag(FlagCreate.model_validate(payload)))


def create_proffer_potential_promotion_flag(payload: dict) -> dict:
    """Create a preview-bound annotation with atomic current-attempt validation."""
    try:
        key = _PROFFER_DELEGATION_KEY_FILE.read_bytes().strip()
    except OSError as error:
        raise SpineError("Proffer flag delegation is not configured", 503) from error
    if not 32 <= len(key) <= 4096:
        raise SpineError("Proffer flag delegation is not configured", 503)
    try:
        canonical_payload = {
            **payload,
            "target_id": str(UUID(str(payload["target_id"]))),
            "attempt_id": str(UUID(str(payload["attempt_id"]))),
        }
    except (KeyError, TypeError, ValueError) as error:
        raise SpineError("Proffer flag target or attempt is invalid", 422) from error
    canonical_request = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    signed_payload = {**canonical_payload, "idempotency_key": hashlib.sha256(canonical_request).hexdigest()}
    from server.api.inspect_routes import (
        ProfferPotentialPromotionFlagCreate,
    )
    from server.api.inspect_routes import (
        create_proffer_potential_promotion_flag as platform_create,
    )

    return call(lambda: platform_create(ProfferPotentialPromotionFlagCreate.model_validate(signed_payload)))


def list_proffer_potential_promotion_flags(preview_handle: str) -> list[dict]:
    """One bounded server snapshot; an overflow is an error, never a partial list."""
    from server.api.inspect_routes import list_proffer_potential_promotion_flags as platform_list

    result = call(lambda: platform_list(preview_handle=preview_handle))
    if not isinstance(result, dict) or not isinstance(result.get("flags"), list):
        raise SpineError("Proffer flag store returned an invalid list", 502)
    return result["flags"]


def list_flags(
    *, status: str | None = None, target_kind: str | None = None, target_id: str | None = None
) -> list[dict]:
    """List flags through the Platform's GET /v1/flags handler -> the flag list.

    Backs both the inline "flags on this record/run" views and the
    Evidence Queue page (grouped by evidence_wanted type).
    """
    from server.api.inspect_routes import list_flags as platform_list_flags

    result = call(
        lambda: platform_list_flags(
            status=status or None,
            target_kind=target_kind or None,
            target_id=target_id or None,
            limit=50,
            offset=0,
        )
    )
    return result if isinstance(result, list) else result.get("flags", [])


def update_flag(flag_id: str, patch: dict) -> dict:
    """Patch a flag through the Platform's PATCH /v1/flags/{id} handler — status transitions
    (open -> partial -> corroborated/unobtainable) + notes + linking a
    corroborating artifact once found. `patch` carries only explicitly-set
    keys — see app/types/inspect.py::FlagUpdateRequest.
    """
    from server.api.inspect_routes import FlagPatch
    from server.api.inspect_routes import patch_flag as platform_patch_flag

    return call(lambda: platform_patch_flag(str(flag_id), FlagPatch.model_validate(patch)))
