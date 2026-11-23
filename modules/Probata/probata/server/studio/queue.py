"""The processing queue's Temporal schedule: Matt's on/off switch and his run-now, for the kit's queue routes.

> _Byline: Claude Code · Opus 5.5 · 2026-11-20 (task queuebuild)_

Matt, 2026-11-20 16:42-16:45: the engine agent checks for packages he approved and queued, and processes them; "on
demand or 15 min"; a "disable/enable switch so we dont waste compiute", off by default; each run starts a batch "till
pause, so i have a batch of approvals". The loop is the Go workflow ``agent_processing_queue_workflow`` on the proffer
worker (``modules/engine/agent/queue.go``), started by the Temporal schedule ``agent-processing-queue`` every 15
minutes. This service is the only code that creates or switches that schedule:

- ``ensure``: create the schedule if it does not exist, PAUSED (off by default); never changes an existing one.
- ``enable`` / ``disable``: Temporal's own unpause / pause with a note naming Matt. A paused schedule starts nothing.
- ``run_now``: Temporal's trigger with overlap SKIP, which runs whether the schedule is paused or not and never while
  another run of it is going.
- ``status``: describe only.

The kit's routes (``membership_api.py``, ``/api/processing-queue/...``) check Matt's identity before ``enable``,
``disable`` and ``run_now``; this service adds no identity check of its own (same arrangement as
``server/studio/detection.py``). Modelled on ``DetectionWorkflowService``: ``TEMPORAL_ADDRESS``, ``TEMPORAL_NAMESPACE``
and ``PROPRIA_WORKSPACE_WORKFLOW_QUEUE`` (the proffer worker's queue). The names below must equal the Go constants
``agent.QueueScheduleID``, ``agent.QueueWorkflowName`` and ``agent.QueueWorkflowIDPrefix``
(``TestQueueNamesMatchThePlatformAPI`` reads this file).
"""

from __future__ import annotations

import asyncio
import os
from datetime import timedelta
from typing import Any

from fastapi import FastAPI, HTTPException

SCHEDULE_ID = "agent-processing-queue"
WORKFLOW = "agent_processing_queue_workflow"
# Temporal appends the scheduled time to this ID for each run the schedule starts.
WORKFLOW_ID_PREFIX = "agent-processing-queue-run"
EVERY = timedelta(minutes=15)
# Same request-key prefix as QueueRequestKeyPrefix in the Go queue; see TestQueueNamesMatchThePlatformAPI.
QUEUE_REQUEST_KEY_PREFIX = "processing-queue:"


def queue_workflow_id(package_id: str, queued_at: str) -> str:
    """Name this queue mark's run using the existing package-process identity, without starting or querying it."""
    from casebible_index.investigation.package_process import workflow_id

    return workflow_id(package_id, QUEUE_REQUEST_KEY_PREFIX + queued_at)


class QueueScheduleService:
    """Create, switch, trigger and read the processing queue's Temporal schedule (synchronous, for the kit's routes).

    Inputs: the environment. Each call connects, does one thing and returns. Errors are HTTPException: 503 naming the
    setting when Temporal is not configured or cannot be reached, 404 when the schedule does not exist yet and the
    call needs it. Never runs the queue in the request.
    """

    def __init__(self, env: dict[str, str]):
        self.env = env

    async def _client(self):
        """Connect to the existing Temporal frontend, or raise 503 naming the missing setting."""
        if not self.env.get("TEMPORAL_ADDRESS") or not self.env.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE"):
            raise HTTPException(503, "Set TEMPORAL_ADDRESS and PROPRIA_WORKSPACE_WORKFLOW_QUEUE on the Platform API "
                                     "so the processing queue runs as a Temporal schedule")
        try:
            from temporalio.client import Client
        except ImportError:
            raise HTTPException(503, "The temporalio package is not installed in this image") from None
        try:
            return await Client.connect(self.env["TEMPORAL_ADDRESS"],
                                        namespace=self.env.get("TEMPORAL_NAMESPACE", "default"))
        except Exception as exc:  # noqa: BLE001 - any connect failure is reported as 503, never hidden
            raise HTTPException(503, f"Temporal cannot be reached: {type(exc).__name__}: {exc}") from None

    def schedule(self):
        """The schedule definition: every 15 minutes, overlap SKIP, created paused (off by default). Pure."""
        from temporalio.client import (
            Schedule,
            ScheduleActionStartWorkflow,
            ScheduleIntervalSpec,
            ScheduleOverlapPolicy,
            SchedulePolicy,
            ScheduleSpec,
            ScheduleState,
        )

        return Schedule(
            action=ScheduleActionStartWorkflow(WORKFLOW, {}, id=WORKFLOW_ID_PREFIX,
                                               task_queue=self.env["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"]),
            spec=ScheduleSpec(intervals=[ScheduleIntervalSpec(every=EVERY)]),
            policy=SchedulePolicy(overlap=ScheduleOverlapPolicy.SKIP),
            state=ScheduleState(paused=True, note="created switched off; Matt switches it on"),
        )

    async def _ensure(self, client) -> bool:
        """Create the schedule paused unless it exists. Output: True when this call created it."""
        from temporalio.client import ScheduleAlreadyRunningError

        try:
            await client.create_schedule(SCHEDULE_ID, self.schedule(), rpc_timeout=timedelta(seconds=10))
            return True
        except ScheduleAlreadyRunningError:
            return False
        except Exception as exc:  # noqa: BLE001 - reported as 503 with the reason
            raise HTTPException(503, f"The queue schedule could not be created: {type(exc).__name__}: {exc}") from None

    async def _describe(self, client) -> dict[str, Any]:
        """Describe the schedule: switch state, next and recent runs, the run going now. 404 when it does not exist."""
        from temporalio.service import RPCError, RPCStatusCode

        try:
            description = await client.get_schedule_handle(SCHEDULE_ID).describe(rpc_timeout=timedelta(seconds=10))
        except RPCError as exc:
            if exc.status == RPCStatusCode.NOT_FOUND:
                raise HTTPException(404, "The processing queue schedule does not exist yet; queueing a package or "
                                         "switching it on creates it") from None
            raise HTTPException(503, f"Temporal refused the call: {exc.message}") from None
        state, info = description.schedule.state, description.info
        recent = []
        for a in info.recent_actions[-5:]:
            workflow_id = getattr(a.action, "workflow_id", None)
            outcome = await self._outcome(client, workflow_id, getattr(a.action, "first_execution_run_id", None))
            recent.append({"workflow_id": workflow_id, "scheduled_at": a.scheduled_at.isoformat(),
                           "started_at": a.started_at.isoformat()} | outcome)
        return {"schedule_id": SCHEDULE_ID, "exists": True, "enabled": not state.paused, "note": state.note,
                "every_minutes": int(EVERY.total_seconds() // 60),
                "next_runs": [t.isoformat() for t in info.next_action_times[:3]],
                "recent_runs": recent,
                "running": [getattr(a, "workflow_id", None) for a in info.running_actions]}

    async def _outcome(self, client, workflow_id: str | None, run_id: str | None) -> dict[str, Any]:
        """How one recent queue run ended: ``{status, error}``; ``error`` is the failure text when it failed.

        Matt, 2026-11-23: "Queue trigger accepted" showed even when the queue workflow then failed, because the
        schedule description carried no outcome. Each recent run is described (its Temporal status) and, when it did
        not complete, its failure message is read from its result. A run that cannot be read says so in ``error``
        rather than being left out. Claude Code · Sonnet 5.5 · 2026-11-23.
        """
        if not workflow_id:
            return {"status": None, "error": None}
        try:
            handle = client.get_workflow_handle(workflow_id, run_id=run_id)
            described = await handle.describe(rpc_timeout=timedelta(seconds=10))
            status = described.status.name if described.status else None
        except Exception as exc:  # noqa: BLE001 - shown to Matt, never hidden
            return {"status": None, "error": f"The run's status could not be read: {type(exc).__name__}: {exc}"}
        if status in (None, "RUNNING", "COMPLETED", "CONTINUED_AS_NEW"):
            return {"status": status, "error": None}
        try:
            await handle.result(rpc_timeout=timedelta(seconds=10))
            return {"status": status, "error": None}
        except Exception as exc:  # noqa: BLE001 - the failure text is the point
            cause = getattr(exc, "cause", None)
            return {"status": status, "error": str(getattr(cause, "message", None) or cause or exc) or status}

    def ensure(self) -> dict[str, Any]:
        """Create the schedule switched off if it does not exist; then read it.

        Output: the ``status`` answer plus ``created``. Effects: at most one schedule create (paused). Called when Matt
        queues a package, so the switch exists before he looks for it.
        """
        async def run() -> dict[str, Any]:
            """Create if missing, then describe."""
            client = await self._client()
            created = await self._ensure(client)
            return await self._describe(client) | {"created": created}

        return asyncio.run(run())

    def status(self) -> dict[str, Any]:
        """Read the switch: ``{schedule_id, exists, enabled, every_minutes, next_runs, recent_runs, running, note}``.

        Effects: one describe. A schedule that does not exist yet answers ``{exists: false, enabled: false}``.
        """
        async def run() -> dict[str, Any]:
            """Describe, reporting a missing schedule as switched off."""
            client = await self._client()
            try:
                return await self._describe(client)
            except HTTPException as exc:
                if exc.status_code == 404:
                    return {"schedule_id": SCHEDULE_ID, "exists": False, "enabled": False}
                raise

        return asyncio.run(run())

    def _switch(self, on: bool, subject: str) -> dict[str, Any]:
        """Unpause (on) or pause (off) the schedule, creating it first when needed. Output: the new status."""
        async def run() -> dict[str, Any]:
            """Ensure, switch with a note naming Matt, then describe."""
            client = await self._client()
            await self._ensure(client)
            handle = client.get_schedule_handle(SCHEDULE_ID)
            note = f"switched {'on' if on else 'off'} by {subject}"
            try:
                await (handle.unpause(note=note) if on else handle.pause(note=note))
            except Exception as exc:  # noqa: BLE001 - reported as 503 with the reason
                raise HTTPException(503, f"The queue schedule could not be switched: {type(exc).__name__}: "
                                         f"{exc}") from None
            return await self._describe(client)

        return asyncio.run(run())

    def enable(self, subject: str) -> dict[str, Any]:
        """Switch the 15-minute run on (Temporal unpause). Input: Matt's subject (checked by the route).

        Output: the status. Effects: create the schedule if missing, then one unpause.
        """
        return self._switch(True, subject)

    def disable(self, subject: str) -> dict[str, Any]:
        """Switch the 15-minute run off (Temporal pause). Input: Matt's subject (checked by the route).

        Output: the status. Effects: create the schedule (paused) if missing, then one pause.
        """
        return self._switch(False, subject)

    def run_now(self, subject: str) -> dict[str, Any]:
        """Run the queue once now, on or off. Input: Matt's subject (checked by the route).

        Output: ``{triggered: true, by, schedule}``. Effects: create the schedule (paused) if missing, then one trigger
        with overlap SKIP: a queue run already going is not doubled.
        """
        async def run() -> dict[str, Any]:
            """Ensure, trigger with overlap SKIP, then describe."""
            from temporalio.client import ScheduleOverlapPolicy

            client = await self._client()
            await self._ensure(client)
            try:
                await client.get_schedule_handle(SCHEDULE_ID).trigger(overlap=ScheduleOverlapPolicy.SKIP)
            except Exception as exc:  # noqa: BLE001 - reported as 503 with the reason
                raise HTTPException(503, f"The queue run could not be started: {type(exc).__name__}: {exc}") from None
            return {"triggered": True, "by": subject, "schedule": await self._describe(client)}

        return asyncio.run(run())


def register_queue_schedule(studio_app: FastAPI, env: dict[str, str] | None = None) -> QueueScheduleService:
    """Give the mounted kit its processing-queue schedule service (``app.state.processing_queue_schedule``).

    Inputs: the kit app and the environment (default ``os.environ``). Output: the service. Effects: none until a
    route calls it.
    """
    service = QueueScheduleService(dict(os.environ) if env is None else env)
    studio_app.state.processing_queue_schedule = service
    studio_app.state.processing_queue_workflow_id = queue_workflow_id
    return service


__all__ = ["EVERY", "SCHEDULE_ID", "WORKFLOW", "WORKFLOW_ID_PREFIX", "QueueScheduleService", "register_queue_schedule"]
