"""Provide one reference-only workspace Activity for the existing Go workflow.

Inputs: authenticated subject and exact unit/revision/receipt. Output: bounded readback.
Effects: immutable SurrealFS pointers only; credentials and originals never enter history.
"""

import os
from pathlib import Path

from temporalio import activity
from temporalio.exceptions import ApplicationError

from .projections.placement_unit_bridge import (
    ExistingIntakePlacementReader,
    PlacementAcceptedReader,
)
from .projections.surrealfs_service import access_workspace
from .projections.surrealfs_units import UnitProjectionError

WORKSPACE_ACTIVITY = "superindex_prepare_unit_workspace_activity"


@activity.defn(name=WORKSPACE_ACTIVITY)
async def prepare_unit_workspace_activity(request: dict) -> dict:
    """Prepare/retry one exact actor workspace and return only verified reference counts.

    Inputs: trusted workflow selection, with LIVE explicit. Output: exact IDs/count.
    Effects: PG reads and locked immutable pointer writes; choose independently of extraction.
    """
    from .surrealfs_api import subject_binding

    if request.get("mode") != "LIVE":
        raise ApplicationError(
            "workspace writes require LIVE or isolated Dev storage",
            type="WorkspaceSelection",
            non_retryable=True,
        )
    try:
        binding = subject_binding(request.get("subject", ""))
        result = await access_workspace(
            binding,
            PlacementAcceptedReader(ExistingIntakePlacementReader(), request["receipt_id"]),
            unit_id=request["unit_id"],
            revision=request["revision"],
            publish=True,
            lock_directory=Path(os.environ.get("PROPRIA_WORKSPACE_LOCK_DIR", "")),
        )
    except UnitProjectionError as error:
        raise ApplicationError(str(error), type="WorkspaceConflict", non_retryable=True) from None
    return {
        "unit_id": result["manifest"]["unit_id"],
        "revision": result["manifest"]["revision"],
        "receipt_id": result["manifest"]["pg_manifest_ref"],
        "files_verified": result["files_verified"],
    }
