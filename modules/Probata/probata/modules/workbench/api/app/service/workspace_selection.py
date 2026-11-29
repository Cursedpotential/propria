"""Validate an explicitly selected Studio workspace and original source version."""

from starlette.concurrency import run_in_threadpool

from app.repo.object_store_client import SOURCE_ROOTS
from app.service.source_inspection import SourceInspectionError, read_source_version
from app.service.unit_workspace import authorize_workspace_source
from app.types.workspace_selection import WorkspaceSelectionRequest


async def resolve_workspace_selection(reader, request: WorkspaceSelectionRequest) -> dict:
    """Read and check an existing Studio selection without registering the source."""
    if request.candidate is None:
        raise SourceInspectionError(422, "Select a placed Container Studio package")
    source = request.source
    version = await run_in_threadpool(read_source_version, source)
    root = SOURCE_ROOTS[source.root_id]
    pin = {
        "provider": root.scheme, "bucket": root.bucket, "key": root.key_prefix + source.key,
        "provider_version_id": version.provider_version_id,
    }
    selected = request.candidate
    snapshot = await authorize_workspace_source(reader, selected.unit_id, selected.revision, selected.receipt_id)
    members = [member for member in snapshot["members"] if member["member_id"] == selected.member_id]
    if len(members) != 1 or pin not in [*members[0]["originals"], members[0].get("received_source")]:
        raise SourceInspectionError(409, "Source membership changed; reload the workspace selection")
    selection = selected.model_dump()
    return {"status": "resolved", "source": {**pin, "version_id": pin["provider_version_id"]},
            "candidates": [selection], "truncated": False, "selection": selection}
