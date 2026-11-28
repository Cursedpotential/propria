"""Expose authenticated actor-scoped workspace prepare, retry and cold readback.

Inputs: the caller's subject header. Outputs: exact source-backed pointers; effects: read or
immutable projection only.
Choose these routes for existing placement packages, never as context admission gates.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import stat
from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from .identity import Identity, caller
from .projections.surrealfs_runtime import SurrealWorkspaceBinding
from .projections.surrealfs_service import open_persisted_workspace
from .projections.surrealfs_units import UnitProjectionError, _revision, _unit_id

router = APIRouter(prefix="/workspaces", tags=["unit-workspaces"])


async def dispatch_workspace(
    subject: str, unit_id: str, revision: str, receipt_id: str, *, authority_kind: str | None = None,
) -> None:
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
    }
    if authority_kind is not None:
        request["authority_kind"] = authority_kind
    key = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    request["routing_version"] = 1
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
        raise HTTPException(
            503,
            f"Workspace credentials are unavailable: set {variable} to a regular, readable file "
            "holding 32 to 4096 characters",
        ) from None


def subject_binding(subject: str) -> SurrealWorkspaceBinding:
    """Bind a subject to its private actor home in the workspace database.

    Input: the caller's subject. Output: private DB binding. Effects: server-only secret read;
    an unset PROPRIA_WORKSPACE_* setting is reported by name when the binding is built.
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


async def open_or_prepare_workspace(
    subject: str, unit_id: str, revision: str, receipt_id: str | None, *, prepare: bool,
    accepted_unit: Mapping[str, Any] | None = None,
) -> dict:
    """Open a persisted workspace, or prepare/retry its immutable pointers first.

    Inputs: the authenticated subject, exact unit/revision, and (to prepare) the placement
    receipt_id. Output: readback. Effects: prepare starts or joins the Go workflow; open reads.
    Errors are HTTPException with the status to return. The Superindex route below and the
    Probata Platform API's Workbench /workspaces routes (one backend, plan D7) both call this.
    """
    try:
        binding = subject_binding(subject)
        _unit_id(unit_id)
        _revision(revision)
        if prepare:
            if not receipt_id:
                raise HTTPException(
                    422, "Preparing a workspace needs the receipt_id query parameter"
                )
            await dispatch_workspace(
                subject, unit_id, revision, receipt_id,
                authority_kind=accepted_unit.get("authority_kind") if accepted_unit else None,
            )
        return await open_persisted_workspace(binding, unit_id, revision, accepted_unit=accepted_unit)
    except UnitProjectionError as error:
        raise HTTPException(409, str(error)) from None
    except TimeoutError:
        raise HTTPException(409, "Workspace preparation is busy; retry the same revision") from None
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            503, f"Workspace service unavailable: {type(exc).__name__}: {exc}"
        ) from exc


@router.api_route("/units/{unit_id}/revisions/{revision}", methods=["GET", "POST"])
async def workspace_endpoint(
    unit_id: str,
    revision: str,
    request: Request,
    who: Annotated[Identity, Depends(caller)],
    receipt_id: Annotated[str | None, Query(pattern=r"^[A-Za-z0-9_.:-]{1,256}$")] = None,
) -> dict:
    """Open a persisted workspace (GET) or prepare/retry its immutable pointers (POST).

    Inputs: exact unit/revision and the caller subject; POST also needs the placement
    receipt_id, because preparing builds the pointers from that placement. Output: readback.
    Effects: GET reads the stored pointers and needs no receipt; POST adds derived pointers only.
    """
    return await open_or_prepare_workspace(
        who.subject, unit_id, revision, receipt_id, prepare=request.method == "POST"
    )
