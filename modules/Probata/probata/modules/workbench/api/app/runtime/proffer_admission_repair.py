"""Admission-repair routes: start an independently tracked Temporal repair and read its status.

Inputs: preview handle or workflow ID, the authenticated Workbench actor and an idempotency key.
Outputs: durable workflow/run/status references. Effects: forwarding to the Go engine only.
Mounted under `/api/proffer` by `app.runtime.proffer`.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request

from app.service.actor_headers import decision_actor as _decision_actor
from app.service.proffer_admission_repair import repair_status, start_repair
from app.service.proffer_errors import ProfferError
from app.types.proffer_admission_repair import AdmissionRepairRequest

router = APIRouter()


def _translate(error: ProfferError) -> HTTPException:
    """Map a Proffer boundary error to the HTTP error carrying its status and detail."""
    return HTTPException(status_code=error.status_code, detail=error.detail)


@router.post("/previews/{preview_handle}/admission-repair", status_code=202)
async def admission_repair_endpoint(preview_handle: str, body: AdmissionRepairRequest, request: Request,
    key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=200)]):
    """Start an independently tracked Temporal repair using the actual Workbench owner identity.

    Inputs: explicit current LIVE request and existing source/case. Output: durable
    workflow/run/status references. Effects: forwarding only; historical mode is never inferred.
    """
    actor = _decision_actor(request)
    try:
        return await start_repair(preview_handle, body, actor, key)
    except ProfferError as error:
        raise _translate(error) from None


@router.get("/admission-repairs/{workflow_id}")
async def admission_repair_status_endpoint(workflow_id: str, request: Request):
    """Read actual Temporal repair failure or receipt through the existing owner status boundary.

    Inputs: returned attempt ID and actual actor. Output: real business status/reason.
    Effects: read only; use for existing in-app job notifications and recovery progress.
    """
    actor = _decision_actor(request)
    try:
        return await repair_status(workflow_id, actor)
    except ProfferError as error:
        raise _translate(error) from None
