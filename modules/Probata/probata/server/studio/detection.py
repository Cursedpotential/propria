"""Start Container Studio's detections as Temporal workflows on the Go engine, and read their runs.

> _Byline: Claude Code · Opus 5.5 · 2026-11-20 (task smsflow)_

Matt: "You are fixing a process you are not processing. If something does not process correctly, you do not manually
process it. You fix the process and fucking run it again." A detection the Workbench or an agent asks for runs as a Go
workflow on the proffer worker (``modules/engine/studioproposal/detection.go``), whose Activity runs Container Studio
as a child step (``server/studio/steps.py``), not inside the HTTP request.

Modelled on ``server/studio/approvals.py`` (``ProposalWorkflowService``): the kit's routes see this service as
``app.state.detection_workflow``; it connects to the existing Temporal frontend (``TEMPORAL_ADDRESS``,
``TEMPORAL_NAMESPACE``) and starts on the workflow queue (``PROPRIA_WORKSPACE_WORKFLOW_QUEUE``). The read follows
``server/studio/placement.py`` (``PlacementService.status``: describe, never replay). Agents may start these flows
(owner 2026-11-16 11:13, "You should be able to start a flow"); a detection writes candidate rows only, so no identity
check is added here.

- ``POST /api/studio/api/sms/sets/propose`` → ``start_sms`` → ``ContainerStudioSmsProposeWorkflow``
- ``GET  /api/studio/api/sms/sets/jobs/{workflow_id}`` → ``status``
- ``POST /api/studio/api/candidates/rescan`` → ``start_rescan`` → ``ContainerStudioCandidatesRescanWorkflow``
- ``GET  /api/studio/api/candidates/rescan/{workflow_id}`` → ``status``
"""

from __future__ import annotations

import asyncio
import hashlib
import os
from datetime import timedelta
from typing import Any

from fastapi import FastAPI, HTTPException

SMS_WORKFLOW = "ContainerStudioSmsProposeWorkflow"
SMS_PREFIX = "container-studio-sms-propose-"
RESCAN_WORKFLOW = "ContainerStudioCandidatesRescanWorkflow"
RESCAN_PREFIX = "container-studio-candidates-rescan-"
PREFIXES = (SMS_PREFIX, RESCAN_PREFIX)


def sms_workflow_id(root_id: str, folder: str) -> str:
    """The workflow ID of one folder's SMS detection: the same folder gives the same ID, so a second start while one
    runs joins it. Pure."""
    digest = hashlib.sha256(f"{root_id}\0{folder}".encode()).hexdigest()[:32]
    return SMS_PREFIX + digest


def rescan_workflow_id(apply: bool, container_ids: list[str], unity: bool) -> str:
    """The workflow ID of one rescan request: the same request gives the same ID, so a second start while one runs
    joins it instead of running twice. Pure."""
    key = "\0".join([str(bool(apply)), str(bool(unity)), *sorted(container_ids)])
    return RESCAN_PREFIX + hashlib.sha256(key.encode()).hexdigest()[:32]


class DetectionWorkflowService:
    """Start Container Studio detection workflows and read their runs (synchronous, for the kit's routes).

    Inputs: environment (``TEMPORAL_ADDRESS``, ``TEMPORAL_NAMESPACE``, ``PROPRIA_WORKSPACE_WORKFLOW_QUEUE``). Each call
    connects, does one thing and returns; the kit's route handlers run in worker threads, so ``asyncio.run`` is safe
    there. Errors are HTTPException: 503 naming the setting when Temporal is not configured or cannot be reached, 400
    for a workflow ID that is not one of these detections. Never falls back to running the detection in the request.
    """

    def __init__(self, env: dict[str, str]):
        self.env = env

    async def _client(self):
        """Connect to the existing Temporal frontend, or raise 503 naming the missing setting."""
        if not self.env.get("TEMPORAL_ADDRESS") or not self.env.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE"):
            raise HTTPException(503, "Set TEMPORAL_ADDRESS and PROPRIA_WORKSPACE_WORKFLOW_QUEUE on the Platform API "
                                     "so Container Studio detections run as Temporal workflows")
        try:
            from temporalio.client import Client
        except ImportError:
            raise HTTPException(503, "The temporalio package is not installed in this image") from None
        try:
            return await Client.connect(self.env["TEMPORAL_ADDRESS"],
                                        namespace=self.env.get("TEMPORAL_NAMESPACE", "default"))
        except Exception as exc:  # noqa: BLE001 - any connect failure is reported as 503, never hidden
            raise HTTPException(503, f"Temporal cannot be reached: {type(exc).__name__}: {exc}") from None

    async def _start(self, workflow: str, payload: dict[str, Any], workflow_id: str) -> dict[str, Any]:
        """Start the workflow, or join the run already going under the same ID (``USE_EXISTING``)."""
        from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy

        client = await self._client()
        try:
            handle = await client.start_workflow(
                workflow,
                payload,
                id=workflow_id,
                task_queue=self.env["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
                id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
                id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE,
                rpc_timeout=timedelta(seconds=10),
            )
        except Exception as exc:  # noqa: BLE001 - reported as 503 with the reason
            raise HTTPException(503, f"The workflow could not be started: {type(exc).__name__}: {exc}") from None
        return {"state": "started", "workflow": workflow, "workflow_id": handle.id, "run_id": handle.result_run_id}

    def start_sms(self, root_id: str, folder: str) -> dict[str, Any]:
        """Start ContainerStudioSmsProposeWorkflow for one folder of SMS backups.

        Inputs: a scan root ID and the folder under it. Output: ``{state, workflow, workflow_id, run_id, root_id,
        folder}``. Effects: one workflow start; the run writes candidate rows only (no container, no adoption, no
        move). Pick it over the in-process job wherever Temporal is configured.
        """
        started = asyncio.run(self._start(SMS_WORKFLOW, {"root_id": root_id, "folder": folder},
                                          sms_workflow_id(root_id, folder)))
        return started | {"root_id": root_id, "folder": folder}

    def start_rescan(self, apply: bool, container_ids: list[str], unity: bool) -> dict[str, Any]:
        """Start ContainerStudioCandidatesRescanWorkflow (the rescan that replaces the CLI command).

        Inputs: ``apply`` (False is a dry run), the candidate container IDs (empty: every candidate) and whether to
        look up unresolved sources in Unity. Output: ``{state, workflow, workflow_id, run_id, apply}``. Effects: one
        workflow start; the run replaces candidate rows only when ``apply``. Read the run with ``status``.
        """
        payload: dict[str, Any] = {"apply": bool(apply), "unity": bool(unity)}
        if container_ids:
            payload["container_ids"] = list(container_ids)
        started = asyncio.run(self._start(RESCAN_WORKFLOW, payload,
                                          rescan_workflow_id(apply, list(container_ids), unity)))
        return started | {"apply": bool(apply)}

    def status(self, workflow_id: str) -> dict[str, Any]:
        """Read one detection run: its state and, once it has ended, its result or error.

        Input: a workflow ID this service starts (``container-studio-sms-propose-…``,
        ``container-studio-candidates-rescan-…``); any other is 400. Output:
        ``{workflow_id, run_id, workflow, state, result | error}``, ``state`` being Temporal's status in lower case
        (``running``, ``completed``, ``failed``, ``timed_out``, ``terminated``, ``canceled``) or ``not_found``.
        Effects: one describe and, for an ended run, one result fetch; nothing is replayed or started.
        """
        if not workflow_id.startswith(PREFIXES) or len(workflow_id) > 200:
            raise HTTPException(400, "workflow_id must be a Container Studio detection run (" + ", ".join(PREFIXES)
                                + "…)")

        async def run() -> dict[str, Any]:
            """Describe the run and fetch its outcome when it has ended."""
            from temporalio.client import WorkflowFailureError
            from temporalio.service import RPCError, RPCStatusCode

            client = await self._client()
            handle = client.get_workflow_handle(workflow_id)
            try:
                description = await handle.describe(rpc_timeout=timedelta(seconds=10))
            except RPCError as exc:
                if exc.status == RPCStatusCode.NOT_FOUND:
                    return {"workflow_id": workflow_id, "state": "not_found"}
                raise HTTPException(503, f"Temporal refused the call: {exc.message}") from None
            state = description.status.name.lower() if description.status else "unknown"
            out: dict[str, Any] = {"workflow_id": workflow_id, "run_id": description.run_id,
                                   "workflow": description.workflow_type, "state": state}
            if state == "running":
                return out
            try:
                out["result"] = await handle.result(rpc_timeout=timedelta(seconds=10))
            except WorkflowFailureError as exc:
                cause = getattr(exc, "cause", None)
                out["error"] = str(getattr(cause, "message", None) or cause or exc)
            return out

        return asyncio.run(run())


def register_detection_workflow(studio_app: FastAPI, env: dict[str, str] | None = None) -> DetectionWorkflowService:
    """Give the mounted kit its Temporal detection service (``app.state.detection_workflow``).

    Inputs: the kit app and the environment (default ``os.environ``). Output: the service. Effects: none until a
    detection is started or read. A missing ``TEMPORAL_ADDRESS`` or queue is not hidden: starting answers 503 naming
    the setting.
    """
    service = DetectionWorkflowService(dict(os.environ) if env is None else env)
    studio_app.state.detection_workflow = service
    return service


__all__ = ["DetectionWorkflowService", "register_detection_workflow", "rescan_workflow_id", "sms_workflow_id"]
