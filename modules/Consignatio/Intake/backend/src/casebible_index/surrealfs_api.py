"""Expose authenticated actor-scoped workspace prepare, retry and cold readback.

Inputs: a dedicated trusted BFF credential and its authenticated subject header.
Outputs: exact source-backed pointers; effects: read or immutable projection only.
Choose these routes for existing placement packages, never as context admission gates.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import stat
from datetime import timedelta
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException, Query, Request

from .projections.placement_unit_bridge import (
    ExistingIntakePlacementReader,
    PlacementAcceptedReader,
)
from .projections.surrealfs_runtime import SurrealWorkspaceBinding
from .projections.surrealfs_service import access_workspace
from .projections.surrealfs_units import UnitProjectionError, _revision, _unit_id

router = APIRouter(prefix="/workspaces", tags=["unit-workspaces"])


async def dispatch_workspace(subject: str, unit_id: str, revision: str, receipt_id: str) -> None:
    """Start or join the exact Go-owned preparation workflow without putting bytes in history.

    Inputs: authenticated subject and package refs. Output: verified Activity completion.
    Effects: durable Temporal start; a disconnected HTTP caller does not cancel the workflow.
    Choose for prepare/retry. Missing workers/configuration fail, with no direct-write fallback.
    """
    from temporalio.client import Client
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy

    address = os.environ.get("TEMPORAL_ADDRESS", "")
    queue = os.environ.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "")
    if not address or not queue:
        raise HTTPException(503, "Workspace workflow worker is not configured")
    request = {
        "subject": subject,
        "unit_id": unit_id,
        "revision": revision,
        "receipt_id": receipt_id,
        "mode": "LIVE",
        "activity_task_queue": os.environ.get("TEMPORAL_TASK_QUEUE", "superindex"),
    }
    key = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    client = await asyncio.wait_for(
        Client.connect(address, namespace=os.environ.get("TEMPORAL_NAMESPACE", "default")),
        timeout=5,
    )
    handle = await client.start_workflow(
        "PrepareUnitWorkspaceWorkflow",
        request,
        id="unit-workspace-" + key,
        task_queue=queue,
        id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
        id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE,
        execution_timeout=timedelta(minutes=4),
        rpc_timeout=timedelta(seconds=5),
    )
    await asyncio.wait_for(handle.result(), timeout=40)


def workspace_secret(variable: str) -> str:
    """Read an explicit bounded mounted secret, failing closed without implicit credentials.

    Input: server-owned environment variable name. Output: secret; effects: bounded file read.
    Choose for workspace-only credentials; never accept a filename from a request.
    """
    path = Path(os.environ.get(variable, ""))
    try:
        info = path.lstat()
        if (
            not path.is_absolute()
            or not stat.S_ISREG(info.st_mode)
            or not 32 <= info.st_size <= 4098
        ):
            raise ValueError("invalid secret file")
        fd = os.open(
            path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        )
        with os.fdopen(fd, "rb") as stream:
            current = os.fstat(stream.fileno())
            if not stat.S_ISREG(current.st_mode) or (current.st_dev, current.st_ino) != (
                info.st_dev,
                info.st_ino,
            ):
                raise ValueError("secret file changed")
            data = stream.read(4099)
        if len(data) > 4098:
            raise ValueError("secret file grew")
        value = data.rstrip(b"\r\n").decode("utf-8")
        if not 32 <= len(value) <= 4096 or any(c.isspace() or ord(c) < 32 for c in value):
            raise ValueError("invalid secret")
        return value
    except (OSError, ValueError, UnicodeError):
        raise HTTPException(503, "Workspace credentials are unavailable") from None


def actor_binding(authorization: str, subject: str) -> SurrealWorkspaceBinding:
    """Authenticate the trusted BFF before deriving a private, opaque actor home.

    Inputs: dedicated bearer credential and BFF-verified subject. Output: server binding.
    Effects: reads mounted secrets; the digest names a workspace, never a case/person identity.
    """
    token = workspace_secret("PROPRIA_WORKSPACE_SERVICE_TOKEN_FILE")
    if not hmac.compare_digest(authorization.encode(), ("Bearer " + token).encode()):
        raise HTTPException(401, "Workspace service authentication required")
    return subject_binding(subject)


def subject_binding(subject: str) -> SurrealWorkspaceBinding:
    """Bind a subject already authenticated by the BFF or trusted Temporal workflow.

    Input: trusted subject. Output: private DB binding. Effects: server-only secret read.
    Choose inside the Activity; public routes must authenticate before calling this helper.
    """
    if not subject or len(subject) > 512 or any(ord(c) < 32 for c in subject):
        raise HTTPException(401, "Authenticated workspace subject is unavailable")
    actor = "subject_" + hashlib.sha256(subject.encode("utf-8")).hexdigest()
    return SurrealWorkspaceBinding(
        os.environ.get("PROPRIA_WORKSPACE_ENDPOINT", ""),
        os.environ.get("PROPRIA_WORKSPACE_NAMESPACE", ""),
        os.environ.get("PROPRIA_WORKSPACE_DATABASE", ""),
        actor,
        os.environ.get("PROPRIA_WORKSPACE_USERNAME", ""),
        workspace_secret("PROPRIA_WORKSPACE_PASSWORD_FILE"),
    )


@router.api_route("/units/{unit_id}/revisions/{revision}", methods=["GET", "POST"])
async def workspace_endpoint(
    unit_id: str,
    revision: str,
    request: Request,
    receipt_id: Annotated[str, Query(pattern=r"^[A-Za-z0-9_.:-]{1,256}$")],
    authorization: Annotated[str, Header()] = "",
    subject: Annotated[str, Header(alias="X-Propria-Subject")] = "",
    mode: Annotated[Literal["LIVE", "DEV"], Query()] = "LIVE",
) -> dict:
    """Open a persisted workspace or explicitly prepare/retry its immutable pointers.

    Inputs: exact unit/revision/receipt and authenticated BFF identity. Output: readback.
    Effects: GET reads; POST adds derived pointers only. DEV writes require isolated state.
    """
    try:
        binding = actor_binding(authorization, subject)
        _unit_id(unit_id)
        _revision(revision)
        publish = request.method == "POST"
        if publish and mode == "DEV":
            raise HTTPException(409, "Development workspace writes require isolated storage")
        if publish:
            await dispatch_workspace(subject, unit_id, revision, receipt_id)
        authority = PlacementAcceptedReader(ExistingIntakePlacementReader(mode), receipt_id)
        return await access_workspace(
            binding,
            authority,
            unit_id=unit_id,
            revision=revision,
        )
    except UnitProjectionError as error:
        raise HTTPException(409, str(error)) from None
    except TimeoutError:
        raise HTTPException(409, "Workspace preparation is busy; retry the same revision") from None
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            503, "Workspace service unavailable; preserve selection and retry"
        ) from None
