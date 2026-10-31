"""Authenticated pass-through to the engine's repair workflow builder routes.

Byline: Claude Code · Opus 5.5 · 2026-09-26.

The engine owns the tool registry, the signature table, the fail-closed
validator and the Temporal `RepairPlanWorkflow` (`modules/engine/repairplan`;
routes in `modules/engine/runtimeapi/repair_plan_http.go`). This module is a thin
pass-through through the same client as every other Proffer route
(`app.service.proffer`). There is one operating mode (Live); an engine echo of
any other mode on an old run is read as Live.
"""

from __future__ import annotations

from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.service import proffer
from app.service.proffer_errors import ProfferError
from app.types.matter_mode import LIVE, MatterMode
from app.types.proffer_repair_plan import (
    RepairPlan,
    RepairProposeRequest,
    RepairProposeResponse,
    RepairRunRefused,
    RepairRunResponse,
    RepairRunStatus,
    RepairToolsResponse,
    RepairValidateResponse,
)

_Model = TypeVar("_Model", bound=BaseModel)


class RepairRunRefusedError(ProfferError):
    """The engine refused to start the plan (422). Carries its full checklist."""

    def __init__(self, refused: RepairRunRefused):
        super().__init__(refused.detail, 422)
        self.refused = refused


def _engine_body(model: RepairPlan | RepairProposeRequest) -> dict[str, Any]:
    return model.model_dump(mode="json")


def _passthrough(response: httpx.Response, model: type[_Model], label: str, mode: MatterMode) -> _Model:
    payload = proffer._mode_payload(proffer._json_payload(response, label), label, mode)
    return proffer._validated(model, payload, label)


async def tools(*, mode: MatterMode = LIVE) -> RepairToolsResponse:
    """Every repair-capable Activity, for the step picker."""
    proffer._require_mode_configuration(mode)
    response = await proffer._request("GET", "/reference-import/repair/tools")
    return _passthrough(response, RepairToolsResponse, "repair tool list", mode)


async def propose(request: RepairProposeRequest, *, mode: MatterMode = LIVE) -> RepairProposeResponse:
    """The signature table's candidate plans for one Review run's source."""
    response = await proffer._request("POST", "/reference-import/repair/propose", json=_engine_body(request))
    return _passthrough(response, RepairProposeResponse, "repair proposals", mode)


async def validate(plan: RepairPlan, *, mode: MatterMode = LIVE) -> RepairValidateResponse:
    """Every named check against the plan; the engine fails closed."""
    response = await proffer._request("POST", "/reference-import/repair/validate", json=_engine_body(plan))
    return _passthrough(response, RepairValidateResponse, "repair plan validation", mode)


def _refusal(error: ProfferError) -> RepairRunRefusedError:
    body = error.payload if isinstance(error.payload, dict) else {}
    try:
        refused = RepairRunRefused.model_validate({"detail": error.detail, "checks": body.get("checks")})
    except ValidationError:
        # The refusal and its detail are the contract; a malformed checklist is dropped, not invented.
        refused = RepairRunRefused(detail=error.detail)
    return RepairRunRefusedError(refused)


async def run(plan: RepairPlan, *, mode: MatterMode = LIVE) -> RepairRunResponse:
    """Start the plan on Temporal, only when the engine's own validation passes."""
    try:
        response = await proffer._request("POST", "/reference-import/repair/run", json=_engine_body(plan))
    except ProfferError as error:
        if error.status_code == 422:
            raise _refusal(error) from None
        raise
    result = _passthrough(response, RepairRunResponse, "repair run", mode)
    return result


async def run_status(workflow_id: str, *, mode: MatterMode = LIVE) -> RepairRunStatus:
    """One run's per-step progress, receipts and re-entry."""
    response = await proffer._request("GET", f"/reference-import/repair/runs/{workflow_id}")
    payload = proffer._json_payload(response, "repair run status")
    if not isinstance(payload, dict):
        raise ProfferError("Proffer starter returned an invalid repair run status", 502)
    if payload.get("workflow_id") != workflow_id:
        raise ProfferError("Proffer repair run status correlation failed", 502)
    return proffer._validated(RepairRunStatus, {**payload, "matter_mode": mode}, "repair run status")
