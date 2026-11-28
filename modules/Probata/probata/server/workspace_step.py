"""Serialize publication of exact actor workspace pointers on the Proffer host."""

import json
from pathlib import Path

from casebible_index.source_runtime import SourceBusyError, source_lock
from casebible_index.surrealfs_activity import prepare_unit_workspace_activity
from temporalio.exceptions import ApplicationError

LOCK_ROOT = Path("/data/proffer/derive-scratch/workspace-locks")


async def prepare_unit_workspace_step(request: dict) -> dict:
    """Hold a process-exit-safe lock until the existing projector verifies its writes."""
    projection = json.dumps([request["subject"], request["unit_id"], request["revision"]])
    try:
        with source_lock(LOCK_ROOT, projection):
            return await prepare_unit_workspace_activity(request)
    except SourceBusyError:
        raise ApplicationError("Workspace preparation is already active", type="WorkspaceBusy") from None
