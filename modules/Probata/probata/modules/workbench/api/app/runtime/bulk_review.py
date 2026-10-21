"""Authenticated U10 review routes over the existing native correction ledger.

Inputs: reference-only typed requests and session actor. Outputs: exact saved
selections, state and per-command receipts. Effects: delegated bounded writes;
OperatingMode denies Dev before dispatch. Choose for review, never processing.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from app.repo.imported_pg import ImportedError
from app.runtime.operating_mode import OperatingMode
from app.service import bulk_review as service
from app.service.proffer_errors import ProfferError
from app.types.bulk_review import (
    CommandOutcome,
    ReviewCommand,
    ReviewState,
    SavedSelection,
    SaveSelection,
)
from app.types.proffer import ProfferDecisionActor

router = APIRouter(prefix="/bulk-review", tags=["review"])


def _actor(request: Request) -> ProfferDecisionActor:
    uid = str(getattr(request.state, "subject_uid", "")).strip()
    username = str(getattr(request.state, "principal", "")).strip()
    if not uid or not username:
        raise HTTPException(401, "Authenticated subject identity is unavailable")
    return ProfferDecisionActor(subject_uid=uid, username=username)


async def _call(call):
    try:
        return await call
    except ProfferError as error:
        raise HTTPException(error.status_code, error.detail) from None
    except ImportedError as error:
        raise HTTPException(error.status, error.message) from None


@router.post("/selections", response_model=SavedSelection)
async def save_selection(body: SaveSelection, request: Request, mode: OperatingMode):
    """Save complete bounded catalog membership; inputs query/actor, output receipt.

    Effects: one native correction; use a new selection ID only for a new intent.
    """
    return await _call(service.save_selection(body, _actor(request), mode=mode))


@router.get("/selections/{anchor}/{selection_id}", response_model=SavedSelection)
async def read_selection(anchor: UUID, selection_id: UUID, mode: OperatingMode):
    """Reopen exact saved members; inputs anchor/ID, output manifest; SELECT only."""
    return await _call(service.read_selection(anchor, selection_id, mode=mode))


@router.get("/sources/{version}", response_model=ReviewState)
async def read_state(version: UUID, mode: OperatingMode):
    """Read source review revisions; input version, output state; no processing."""
    return await _call(service.read_state(version, mode=mode))


@router.post("/commands", response_model=CommandOutcome)
async def apply_command(body: ReviewCommand, request: Request, mode: OperatingMode):
    """Apply one typed overlay; inputs pin/actor/revision, output truthful outcome.

    Effects: at most one native correction. Retry unchanged after unknown results.
    """
    return await _call(service.apply_command(body, _actor(request), mode=mode))
