"""Serialize publication of exact actor workspace pointers on the Proffer host."""

import json
import os
from pathlib import Path
from urllib.parse import quote

import httpx
from casebible_index.projections.surrealfs_service import access_workspace
from casebible_index.projections.surrealfs_units import UnitProjectionError
from casebible_index.source_runtime import SourceBusyError, source_lock
from casebible_index.surrealfs_activity import prepare_unit_workspace_activity
from casebible_index.surrealfs_api import subject_binding
from temporalio.exceptions import ApplicationError

LOCK_ROOT = Path("/data/proffer/derive-scratch/workspace-locks")
STUDIO_AUTHORITY = "container_studio_placement_receipt"


class StudioWorkspaceReceipt:
    """Read the exact receipt through the Platform's existing private worker boundary."""

    def __init__(self, receipt_id: str):
        self.receipt_id = receipt_id
        self.snapshot = None

    async def read_accepted_unit(self, unit_id: str, revision: str) -> dict:
        if self.snapshot is not None:
            return self.snapshot
        base = os.environ.get("INTAKE_CONTEXT_BACKEND_URL", "").rstrip("/")
        if not base:
            raise ApplicationError("Studio placement source is not configured", non_retryable=True)
        url = f"{base}/v1/studio/packages/{quote(unit_id, safe='')}/workspace-snapshot"
        async with httpx.AsyncClient(timeout=20, trust_env=False) as client:
            response = await client.get(url, params={"revision": revision, "receipt_id": self.receipt_id})
        if 400 <= response.status_code < 500:
            raise ApplicationError("Studio placement receipt is unavailable or changed", non_retryable=True)
        response.raise_for_status()
        snapshot = response.json()
        if snapshot.get("authority_kind") != STUDIO_AUTHORITY or snapshot.get("studio_receipt_ref") != self.receipt_id:
            raise UnitProjectionError("Studio did not confirm the selected receipt")
        self.snapshot = snapshot
        return snapshot


async def prepare_unit_workspace_step(request: dict) -> dict:
    """Hold a process-exit-safe lock until the existing projector verifies its writes."""
    projection = json.dumps([request["subject"], request["unit_id"], request["revision"]])
    try:
        with source_lock(LOCK_ROOT, projection):
            authority = request.get("authority_kind")
            if authority is None:
                return await prepare_unit_workspace_activity(request)
            if authority != STUDIO_AUTHORITY:
                raise ApplicationError("Unknown workspace authority", non_retryable=True)
            result = await access_workspace(
                subject_binding(request["subject"]), StudioWorkspaceReceipt(request["receipt_id"]),
                unit_id=request["unit_id"], revision=request["revision"], publish=True,
            )
            manifest = result["manifest"]
            return {"unit_id": manifest["unit_id"], "revision": manifest["revision"],
                    "receipt_id": manifest["studio_receipt_ref"], "files_verified": result["files_verified"]}
    except SourceBusyError:
        raise ApplicationError("Workspace preparation is already active", type="WorkspaceBusy") from None
    except UnitProjectionError as error:
        raise ApplicationError(str(error), type="WorkspaceConflict", non_retryable=True) from None
