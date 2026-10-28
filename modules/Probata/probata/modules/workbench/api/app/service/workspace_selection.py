"""Resolve the selected source's exact version to an existing finalized workspace.

Inputs: authenticated source selection. Outputs: missing/ambiguous/resolved references.
Effects: provider HEAD and catalog reads only; original preview remains independent.
"""

from urllib.parse import urlencode

from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.repo.object_store_client import SOURCE_ROOTS
from app.service.placement import placement_request
from app.service.source_inspection import SourceInspectionError, read_source_version
from app.service.unit_workspace import authorize_workspace_source
from app.types.placement_revisions import placement_browser_record
from app.types.workspace_selection import WorkspaceCandidate, WorkspaceSelectionRequest


async def resolve_workspace_selection(request: WorkspaceSelectionRequest, *, mode: str) -> dict:
    """Find exact existing package occurrences without registering or processing the source.

    Inputs: source pins and optional explicit candidate. Outputs: qualified selection.
    Effects: HEAD, read-only lookup and fresh unit/receipt reads; choose before workspace open.
    """
    source = request.source
    version = await run_in_threadpool(read_source_version, source)
    root = SOURCE_ROOTS[source.root_id]
    pin = {"provider": root.scheme, "bucket": root.bucket, "key": root.key_prefix + source.key,
           "version_id": version.provider_version_id}
    result = await placement_request("GET", "/selection?" + urlencode(pin), mode=mode)
    try:
        if not isinstance(result, dict) or type(result.get("truncated")) is not bool or not isinstance(result.get("candidates"), list) or len(result["candidates"]) > 33:
            raise ValueError("invalid candidates")
        candidates = [WorkspaceCandidate.model_validate(item).model_dump() for item in result["candidates"]]
        if any(int(item["revision"]) > 2**63 - 1 for item in candidates):
            raise ValueError("invalid revision")
    except (ValueError, ValidationError):
        raise SourceInspectionError(502, "Catalog returned an invalid workspace selection") from None
    response = {"source": pin, "candidates": candidates, "truncated": result["truncated"]}
    selected = request.candidate.model_dump() if request.candidate else None
    if selected and selected not in candidates:
        raise SourceInspectionError(409, "Source membership changed; reload the workspace selection")
    if not candidates:
        return {**response, "status": "unmapped"}
    if selected is None:
        if len(candidates) != 1 or result["truncated"]:
            return {**response, "status": "ambiguous"}
        selected = candidates[0]
    unit, receipt = await authorize_workspace_source(selected["unit_id"], selected["revision"], selected["receipt_id"], mode=mode)
    member_id = selected["member_id"]
    final_member = next((item for item in receipt["members"] if item["member_id"] == member_id), None)
    received_member = next((item for item in unit["members"] if item["member_id"] == member_id), None)
    if final_member is None or (final_member.get("location") != pin and (received_member is None or received_member.get("source") != pin)):
        raise SourceInspectionError(409, "Source membership changed; reload the workspace selection")
    return {**response, "status": "resolved", "selection": selected,
            "unit": placement_browser_record("/units/" + selected["unit_id"], unit),
            "receipt": placement_browser_record("/receipts/" + selected["receipt_id"], receipt)}
