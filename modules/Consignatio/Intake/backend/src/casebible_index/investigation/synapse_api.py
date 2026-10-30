"""Expose authenticated durable graph projection and source-pinned cold reads.

Inputs: existing BFF credential/subject plus exact refs. Outputs: workflow or graph.
Effects: explicit Temporal start or hosted reads; no alternative direct write path.
"""

import os
from contextlib import suppress
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .synapse import operation_key, read_snapshot
from .synapse_activity import graph_session

router = APIRouter(prefix="/context/synapse", tags=["synapse-context"])


class Selection(BaseModel):
    """Validate exact source refs without accepting credentials or arbitrary filesystem paths.

    Inputs: existing identities and operating mode. Outputs: validated selection.
    Effects: none; choose for both start and readback to prevent scope drift.
    """

    model_config = ConfigDict(extra="forbid")
    matter_id: str = Field(min_length=1, max_length=512)
    unit_id: str = Field(min_length=1, max_length=512)
    occurrence_id: str = Field(min_length=1, max_length=512)
    version_id: str = Field(min_length=1, max_length=512)
    generation_id: str = Field(min_length=1, max_length=512)
    mode: Literal["LIVE", "DEV"] = "LIVE"


def authenticated(selection: Selection, authorization: str, subject: str) -> dict:
    """Authenticate the existing BFF identity before constructing graph request refs.

    Inputs: credential, subject, selection. Output: trusted refs. Effects: mounted
    secret read; choose before Temporal start or any database read.
    """
    from ..surrealfs_api import actor_binding

    actor_binding(authorization, subject)
    request = selection.model_dump() | {"subject": subject}
    operation_key(request)
    return request


@router.post("/project")
async def start_projection(
    selection: Selection,
    authorization: Annotated[str, Header()] = "",
    subject: Annotated[str, Header(alias="X-Propria-Subject")] = "",
) -> dict:
    """Start or join Go-owned durable projection of one retained context generation.

    Inputs: authenticated exact refs. Output: stable workflow ID. Effects: Temporal
    start only; choose POST for execution and /read for cold-reopened graph payload.
    """
    from temporalio.client import Client
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
    from temporalio.exceptions import WorkflowAlreadyStartedError

    request = authenticated(selection, authorization, subject)
    if selection.mode != "LIVE":
        raise HTTPException(409, "DEV writes require isolated storage")
    address = os.environ.get("TEMPORAL_ADDRESS", "")
    queue = os.environ.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "")
    if not address or not queue:
        raise HTTPException(503, "Existing workflow worker is not configured")
    client = await Client.connect(
        address, namespace=os.environ.get("TEMPORAL_NAMESPACE", "default")
    )
    workflow_id = "synapse-context-" + operation_key(request)
    with suppress(WorkflowAlreadyStartedError):
        await client.start_workflow(
            "SynapseContextWorkflow",
            request,
            id=workflow_id,
            task_queue=queue,
            execution_timeout=timedelta(minutes=6),
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
            rpc_timeout=timedelta(seconds=5),
        )
    return {
        "status": "started_or_existing",
        "workflow_id": workflow_id,
        "operation_key": operation_key(request),
    }


@router.post("/read")
async def reopen_graph(
    selection: Selection,
    authorization: Annotated[str, Header()] = "",
    subject: Annotated[str, Header(alias="X-Propria-Subject")] = "",
) -> dict:
    """Read a persisted graph and native citation drilldowns without reprocessing.

    Inputs: authenticated exact refs. Output: actual hosted graph and digest receipt.
    Effects: reads only; choose on refresh/reconnect instead of repeating inference.
    """
    request = authenticated(selection, authorization, subject)
    try:
        async with graph_session(subject) as (_, fs, binding):
            graph, receipt = await read_snapshot(fs, binding, request)
            return {"receipt": receipt, "graph": graph}
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from None
