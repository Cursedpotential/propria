"""Case-independent Sources placement routes over the one shared engine service.

Inputs: catalog identity/member pins. Outputs: shared units, plans, operations and receipts.
Effects: authenticated backend operations only. Choose before deliberate case processing.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query

from app.service.placement import placement_request
from app.service.proffer_errors import ProfferError
from app.types.matter_mode import MatterMode
from app.types.placement_revisions import placement_browser_record
from app.types.placement import AdmissionRequest, PlanRequest, RegisterUnit, UnitEdit

router = APIRouter(prefix="/placement", tags=["placement"])
RecordID = Annotated[str, Path(pattern=r"^[A-Za-z0-9_.:-]{1,256}$")]


async def _relay(method: str, path: str, body=None, mode: MatterMode = "LIVE"):
    """Translate one typed engine call; inputs: path/body; output: shared JSON; effects: HTTP."""
    if mode == "DEV" and method in {"POST", "PATCH"}:
        raise HTTPException(409, "Development writes require an isolated data workspace; no canonical placement write was dispatched")
    try:
        record = await placement_request(method, path, body.model_dump(mode="json", exclude_none=True) if body else None, mode=mode)
        return placement_browser_record(path, record)
    except ValueError:
        raise HTTPException(502, "Placement response contains an invalid revision") from None
    except ProfferError as error:
        raise HTTPException(status_code=error.status_code, detail=error.payload or error.detail) from None


@router.post("/units", status_code=201)
async def register_unit(body: RegisterUnit, mode: Annotated[MatterMode, Query()] = "LIVE"):
    """Register a proposed acquisition unit; input: exact members; output: catalog unit; effects: catalog write."""
    return await _relay("POST", "/units", body, mode)


@router.get("/units/{unit_id}")
async def read_unit(unit_id: RecordID):
    """Read one catalog unit; input: identity; output: current revisions; effects: backend read; choose on reload."""
    return await _relay("GET", f"/units/{unit_id}")


@router.patch("/units/{unit_id}")
async def edit_unit(unit_id: RecordID, body: UnitEdit, mode: Annotated[MatterMode, Query()] = "LIVE"):
    """Edit selected facts with CAS; input: expected revision; output: unit; effects: catalog write, no relocation."""
    if unit_id != body.unit_id:
        raise HTTPException(409, "Selected unit and edit identity differ")
    return await _relay("PATCH", f"/units/{unit_id}", body, mode)


@router.post("/plans", status_code=201)
async def plan_placement(body: PlanRequest, mode: Annotated[MatterMode, Query()] = "LIVE"):
    """Freeze exact placement inputs; input: pins/replay ID; output: plan; effects: operation journal; choose before execute."""
    return await _relay("POST", "/plans", body, mode)


@router.get("/operations/{operation_id}")
async def read_operation(operation_id: RecordID):
    """Read recoverable member status; input: operation ID; output: journal; effects: read; choose after reload/outage."""
    return await _relay("GET", f"/operations/{operation_id}")


@router.post("/operations/{operation_id}/execute")
async def execute_placement(operation_id: RecordID, mode: Annotated[MatterMode, Query()] = "LIVE"):
    """Execute the reviewed plan; input: existing operation; output: status; effects: add-only placement; choose once planned."""
    return await _relay("POST", f"/operations/{operation_id}/execute", mode=mode)


@router.post("/operations/{operation_id}/recover")
async def recover_placement(operation_id: RecordID, mode: Annotated[MatterMode, Query()] = "LIVE"):
    """Reconcile the same operation; input: journal ID; output: status; effects: verified recovery; choose after interruption."""
    return await _relay("POST", f"/operations/{operation_id}/recover", mode=mode)


@router.get("/receipts/{receipt_id}")
async def read_receipt(receipt_id: RecordID):
    """Read completed proof; input: receipt ID; output: exact pins; effects: read; choose before explicit processing."""
    return await _relay("GET", f"/receipts/{receipt_id}")


@router.post("/admission")
async def admission(body: AdmissionRequest, mode: Annotated[MatterMode, Query()] = "LIVE"):
    """Verify processing eligibility; input: exact proof; output: admitted pins; effects: backend reads; grants no evidence status."""
    return await _relay("POST", "/admission", body, mode)
