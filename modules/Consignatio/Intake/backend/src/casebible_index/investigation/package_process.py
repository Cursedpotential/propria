"""Start and observe STEP 2 (process a package) through the Go PackageProcessWorkflow.

Inputs: service-authenticated actor/matter headers, a package ID (the unit ID in the Surreal unit
catalog) and a request key. Outputs: Go workflow refs and live per-member progress. Effects:
Temporal start/describe/query only. HTTP never reads original bytes, never accepts a format, parser
or template (the Go orchestrator picks every one), and never gates on admission or evidence.
"""

from __future__ import annotations

import os
from contextlib import suppress
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.api import require_context_service
from .unit_catalog import caller, identity
from .unit_process import read_unit_payload, temporal_client

WORKFLOW_PREFIX = "package-process-"
WORKFLOW_NAME = "PackageProcessWorkflow"
DEV_BLOCKER = {
    "blocker": "dev_mode_canonical_mutation",
    "detail": (
        "Dev data isolation is not implemented, so Dev cannot write canonical context. "
        "Nothing was persisted or dispatched; switch to Live to process this package."
    ),
}
router = APIRouter(
    prefix="/context/packages",
    tags=["package-processing"],
    dependencies=[Depends(require_context_service)],
)


class ProcessPackageCommand(BaseModel):
    """Accept only the idempotency key; any format, parser, template or member input is refused.

    Inputs: request key. Outputs: validated command. Effects: none. extra=forbid is the
    contract: the orchestrator, never the caller, chooses how every member is processed.
    """

    model_config = ConfigDict(extra="forbid")
    request_key: str = Field(min_length=1, max_length=512)


def workflow_id(package_id: str, request_key: str) -> str:
    """Name the processing workflow from the package and request key only.

    Inputs: package ID and request key. Output: workflow ID. Effects: none; the same pair joins
    the same run (USE_EXISTING) and a new request key starts a new run.
    """
    return WORKFLOW_PREFIX + identity([package_id, request_key])


def members_of(unit: dict) -> list[dict]:
    """List a unit's received members as the workflow consumes them.

    Inputs: the stored unit payload. Output: one dict per member with a received source:
    path, member_id, occurrence_id, version_id, b2_version, source_ref, source_kind. Effects:
    none. Members still missing their source are not listed; the unit keeps them as slots.
    """
    declaration = unit.get("declaration") or {}
    members = []
    for member in declaration.get("members", []):
        source = member.get("source")
        if not source:
            continue
        members.append(
            {
                "path": member["native_path"],
                "member_id": member["member_id"],
                "occurrence_id": source["occurrence_id"],
                "version_id": source["version_id"],
                "b2_version": source["provider_version_id"],
                "source_ref": source["source_ref"],
                "source_kind": source.get("source_kind", ""),
            }
        )
    return members


@activity.defn(name="package_resolve_members_activity")
async def resolve_members(request: dict) -> dict:
    """Resolve a package's members from the actor-bound unit catalog.

    Inputs: subject, matter_id and package_id. Output: {package_id, members[]} with each
    member's exact B2 pins. Effects: one keyed hosted read; no parsing, no writes. Choose it as
    the first step of PackageProcessWorkflow; it is the one place that knows how packages are
    stored, so the container/package model can change underneath without touching the workflow.
    """
    for key in ("subject", "matter_id", "package_id"):
        value = request.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > 512:
            raise ApplicationError("Exact package selection required", non_retryable=True)
    try:
        unit = await read_unit_payload(
            request["subject"], request["matter_id"], request["package_id"]
        )
    except HTTPException as exc:
        raise ApplicationError(str(exc.detail), non_retryable=exc.status_code < 500) from None
    return {"package_id": request["package_id"], "members": members_of(unit)}


ACTIVITIES = [resolve_members]


async def count_pollers(client) -> int | None:
    """Count workers polling the workflow task queue; None when it cannot be determined.

    Inputs: a connected Temporal client; the queue comes from PROPRIA_WORKSPACE_WORKFLOW_QUEUE.
    Output: the poller count, which may be a real 0, or None when the queue is unset or the
    lookup fails (never a fabricated 0). Effects: one DescribeTaskQueue call.
    """
    queue = os.environ.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "")
    if not queue:
        return None
    try:
        from temporalio.api.enums.v1 import TaskQueueType
        from temporalio.api.taskqueue.v1 import TaskQueue
        from temporalio.api.workflowservice.v1 import DescribeTaskQueueRequest

        response = await client.workflow_service.describe_task_queue(
            DescribeTaskQueueRequest(
                namespace=client.namespace,
                task_queue=TaskQueue(name=queue),
                task_queue_type=TaskQueueType.TASK_QUEUE_TYPE_WORKFLOW,
            )
        )
        return len(response.pollers)
    except Exception:  # lookup failure is reported as unknown, not as zero
        return None


@router.post("/{package_id}/process", status_code=202)
async def start_processing(
    request: Request,
    package_id: Annotated[str, Path(min_length=1, max_length=512)],
    command: ProcessPackageCommand,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    mode: str = "LIVE",
):
    """Start or join STEP 2 for a package: detect, route, extract and verify every member.

    Inputs: package ID, body {request_key} and the optional Idempotency-Key header (must equal
    request_key). No format, parser or member input is accepted (422). In Dev mode the call
    fails before any read, persistence or dispatch with 409 {blocker: dev_mode_canonical_mutation,
    detail}. Output: {workflow_id}. Effects: one durable Temporal start (USE_EXISTING); no model
    extraction, admission or evidence step. Choose it for a registered package; poll
    GET .../process/{workflow_id} for progress.
    """
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
    from temporalio.exceptions import WorkflowAlreadyStartedError

    if mode != "LIVE":
        return JSONResponse(DEV_BLOCKER, status_code=409)
    if idempotency_key is not None and idempotency_key != command.request_key:
        raise HTTPException(422, "Idempotency-Key must equal request_key")
    subject, matter = caller(request)
    unit = await read_unit_payload(subject, matter, package_id)
    if not members_of(unit):
        raise HTTPException(422, "Package has no received members to process")
    client = await temporal_client()
    wf_id = workflow_id(package_id, command.request_key)
    payload = {
        "mode": "LIVE",
        "subject": subject,
        "matter_id": matter,
        "request_key": command.request_key,
        "package_id": package_id,
        "activity_task_queue": os.environ.get("TEMPORAL_TASK_QUEUE", "superindex"),
    }
    with suppress(WorkflowAlreadyStartedError):
        # No execution timeout: members stream files of any size.
        await client.start_workflow(
            WORKFLOW_NAME,
            payload,
            id=wf_id,
            task_queue=os.environ["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    return JSONResponse({"workflow_id": wf_id}, status_code=202)


@router.get("/{package_id}/process/{workflow_id}")
async def read_processing(
    request: Request,
    package_id: Annotated[str, Path(min_length=1, max_length=512)],
    workflow_id: Annotated[str, Path(min_length=1, max_length=256)],
) -> dict:
    """Report live or final progress of one package processing run.

    Inputs: package ID and the workflow ID from the start call. Output: {package_id, state
    (running | completed | completed_with_issues | failed), temporal_status, pollers, members[]}
    where each member has path, b2_version, detected_format, route, step and, when known,
    record_count, generation_id, native_count and error; pollers is the live count of workers on
    the workflow task queue, or null when unknown. Effects: one describe, one `progress` query
    (it works on closed runs too) and one DescribeTaskQueue; 404 when the workflow is unknown or
    belongs to another package.
    """
    from temporalio.client import WorkflowExecutionStatus
    from temporalio.service import RPCError, RPCStatusCode

    subject, matter = caller(request)
    if not workflow_id.startswith(WORKFLOW_PREFIX):
        raise HTTPException(404, "Processing workflow is unavailable")
    await read_unit_payload(subject, matter, package_id)
    client = await temporal_client()
    handle = client.get_workflow_handle(workflow_id)
    try:
        status = (await handle.describe()).status
    except RPCError as exc:
        if exc.status == RPCStatusCode.NOT_FOUND:
            raise HTTPException(404, "Processing workflow is unavailable") from None
        raise HTTPException(503, "Workflow service is unavailable") from None
    pollers = await count_pollers(client)
    try:
        progress = await handle.query("progress")
    except RPCError as exc:
        raise HTTPException(503, "Workflow service is unavailable") from exc
    except Exception as exc:  # a closed run whose history cannot be replayed for the query
        cause = getattr(exc, "cause", None) or exc
        return {
            "package_id": package_id,
            "state": "failed",
            "temporal_status": status.name,
            "pollers": pollers,
            "members": [],
            "error": str(cause)[:500],
        }
    if progress.get("package_id") != package_id:
        raise HTTPException(404, "Processing workflow is unavailable")
    if progress.get("state") == "running" and status != WorkflowExecutionStatus.RUNNING:
        progress = {
            **progress,
            "state": "failed",
        }  # closed without finishing: never show it running
    return {**progress, "temporal_status": status.name, "pollers": pollers}
