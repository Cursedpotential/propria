"""Run Container Studio approvals as a Temporal workflow from the Platform API.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S4 of E1; owner 2026-11-15 23:58 and 2026-11-16 00:22, C1)_

Owner, 2026-11-15 23:58: "Needs to be a temporal activity. That way it can be paused, it can wait, it can wait for me
for three days. And then it's tracked and traced and everything else. So just adopt the process that we have. But in
temporal."

The Go workflow ``ContainerStudioProposalWorkflow`` and its two Go Activities (``modules/engine/studioproposal``) run on
the Go proffer worker, on the workflow's own queue (``PROPRIA_WORKSPACE_WORKFLOW_QUEUE``). Since task steps (S4 option
B, Matt 2026-11-16 10:27-10:32: no HTTP hop) the Activities run the kit's ``ProposalRunner`` themselves, as child steps
of the Go worker (``server/studio/steps.py``); they no longer call this API. Nothing here writes a container or
package itself. (Activities moved from the retired Intake ``superindex`` worker to Go: task s4move; to child steps:
task steps; Claude Code · Opus 5.5 · 2026-11-16.)

- ``ProposalWorkflowService`` is what the kit's routes see as ``app.state.proposal_workflow``: ``start`` and ``decide``.
- ``register_internal_approvals`` keeps the two private routes the Activities called before task steps, so an Activity
  retried by a worker still on the older build lands; ``outcome_refs`` is the one trimming both paths use.
"""

from __future__ import annotations

import asyncio
import os
import re
from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse

WORKFLOW = "ContainerStudioProposalWorkflow"
UPDATE = "proposal_decision"
# How long Approve waits for the run to carry the decision out before answering 202 (the run continues and the
# proposal row shows the outcome when it lands).
DECIDE_WAIT_SECONDS = 90.0
# What the run passes back through Temporal: references only, never the command's payload.
OUTCOME_KEYS = ("state", "container_id", "membership_revision", "membership_revision_id", "receipt_id", "error",
                "idempotent", "placements", "placement")
# What each approved move carries back (``PlacementService.move_approved``): references only.
PLACEMENT_KEYS = ("state", "plan_id", "plan_digest", "workflow_id", "members", "bytes", "plan_state", "packages",
                  "message")


def workflow_id(proposal_id: str) -> str:
    """The proposal's workflow ID; one workflow per proposal. Pure."""
    return "container-studio-proposal-" + proposal_id


def outcome_refs(status: int, body: dict, proposal_id: str, decision_id: str) -> dict:
    """Keep only references from a carried-out decision, for Temporal history. Pure.

    Inputs: ``ProposalRunner.execute``'s status and body, and the two IDs. Output: ``{"status", "body"}`` with the
    OUTCOME_KEYS present in the body plus the proposal's state and the two IDs; never the command's payload. Used by
    the private execute route and by the Go worker's execute step (server/studio/steps.py; task steps, Claude Code ·
    Opus 5.5 · 2026-11-16), so both answer the same.
    """
    proposal = body.get("proposal") or {}
    refs = {k: body[k] for k in OUTCOME_KEYS if k in body}
    if isinstance(refs.get("placements"), dict):
        # The approved moves (2026-11-23): the Go workflow starts each ``reserved`` one as its child workflow.
        refs["placements"] = {cid: {k: v for k, v in (item or {}).items() if k in PLACEMENT_KEYS}
                              for cid, item in refs["placements"].items()}
    if isinstance(refs.get("placement"), dict):
        refs["placement"] = {k: v for k, v in refs["placement"].items() if k in PLACEMENT_KEYS}
    refs.update(state=proposal.get("state"), proposal_id=proposal_id, decision_id=decision_id)
    return {"status": status, "body": refs}


class ProposalWorkflowService:
    """Start a proposal's approval workflow and send Matt's stored decisions to it (synchronous, for the kit's routes).

    Inputs: environment (``TEMPORAL_ADDRESS``, ``TEMPORAL_NAMESPACE``, ``PROPRIA_WORKSPACE_WORKFLOW_QUEUE``). Each call
    connects, does one thing and returns; the kit's route handlers run in worker threads, so ``asyncio.run`` is safe
    there. Errors are the kit's ``MembershipError``: 503 when Temporal is not configured or cannot be reached, 409 when
    the workflow refuses the decision.
    """

    def __init__(self, env: dict[str, str]):
        self.env = env

    def _error(self, code: str, message: str, status: int):
        """A kit MembershipError (imported lazily: the kit is optional in this image)."""
        from propria_containerkit.membership import MembershipError

        return MembershipError(code, message, status)

    async def _client(self):
        """Connect to the existing Temporal frontend, or raise 503 naming the missing setting."""
        if not self.env.get("TEMPORAL_ADDRESS") or not self.env.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE"):
            raise self._error("workflow_not_configured", "Set TEMPORAL_ADDRESS and PROPRIA_WORKSPACE_WORKFLOW_QUEUE "
                              "on the Platform API so approvals run as a Temporal workflow", 503)
        try:
            from temporalio.client import Client
        except ImportError:
            raise self._error("workflow_unavailable", "The temporalio package is not installed in this image",
                              503) from None
        try:
            return await Client.connect(self.env["TEMPORAL_ADDRESS"],
                                        namespace=self.env.get("TEMPORAL_NAMESPACE", "default"))
        except Exception as exc:  # noqa: BLE001 - any connect failure is reported to Matt as 503, never hidden
            raise self._error("workflow_unavailable", f"Temporal cannot be reached: {type(exc).__name__}: {exc}",
                              503) from None

    async def _start(self, client, proposal_id: str) -> dict:
        """Start the workflow, or find the one already running (``USE_EXISTING``). No execution timeout: it waits."""
        from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy

        handle = await client.start_workflow(
            WORKFLOW,
            {"proposal_id": proposal_id},
            id=workflow_id(proposal_id),
            task_queue=self.env["PROPRIA_WORKSPACE_WORKFLOW_QUEUE"],
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
        return {"state": "started", "workflow_id": handle.id, "run_id": handle.result_run_id}

    def start(self, proposal_id: str) -> dict:
        """Start (or find) the proposal's approval workflow. Output: ``{state, workflow_id, run_id}``."""

        async def run():
            """Connect and start in one event loop."""
            try:
                return await self._start(await self._client(), proposal_id)
            except Exception as exc:
                if type(exc).__name__ == "MembershipError":
                    raise
                raise self._error("workflow_start_failed", f"{type(exc).__name__}: {exc}", 503) from None

        return asyncio.run(run())

    def decide(self, proposal_id: str, decision_id: str, action: str) -> dict:
        """Send one stored decision to the proposal's workflow and wait for the run to carry it out.

        Inputs: proposal ID, the stored decision's ID, ``action`` 'approve' or 'reject'. An approval starts the workflow
        first if it is missing (an older proposal, or Temporal was down when it was proposed); a rejection of a
        proposal that has no workflow answers ``{"status": 200, "body": {"state": "no_workflow"}}``. Output:
        ``{"status", "body"}`` from the run (references only), or ``{"status": 202, ...}`` when the run has not
        finished within ``DECIDE_WAIT_SECONDS``. Raises 409 when the workflow refuses the decision (another one is
        being carried out, or it is already decided), 503 when Temporal cannot be reached.
        """

        async def run():
            """Connect, make sure the workflow exists, send the Update and wait for its result."""
            client = await self._client()  # refuses first when Temporal is not configured
            from temporalio.client import WorkflowUpdateFailedError, WorkflowUpdateStage
            from temporalio.service import RPCError, RPCStatusCode

            try:
                if action == "approve":
                    await self._start(client, proposal_id)
                handle = client.get_workflow_handle(workflow_id(proposal_id))
                update = await handle.start_update(UPDATE, {"decision_id": decision_id, "action": action},
                                                   wait_for_stage=WorkflowUpdateStage.ACCEPTED)
                try:
                    outcome = await asyncio.wait_for(update.result(), timeout=DECIDE_WAIT_SECONDS)
                except TimeoutError:
                    return {"status": 202, "body": {"state": "approving", "message": "The run is carrying the "
                                                    "decision out; the proposal shows the outcome when it lands"}}
            except WorkflowUpdateFailedError as exc:
                cause = getattr(exc, "cause", None)
                raise self._error("decision_refused", f"The approval workflow refused the decision: "
                                  f"{getattr(cause, 'message', None) or exc}", 409) from None
            except RPCError as exc:
                if exc.status == RPCStatusCode.NOT_FOUND and action == "reject":
                    return {"status": 200, "body": {"state": "no_workflow"}}
                raise self._error("workflow_unavailable", f"Temporal refused the call: {exc.message}", 503) from None
            except Exception as exc:
                if type(exc).__name__ == "WorkflowAlreadyStartedError":
                    # The proposal's run has already closed (approved or rejected there); nothing is sent again.
                    raise self._error("decision_refused", "The approval workflow for this proposal has ended", 409) \
                        from None
                if type(exc).__name__ == "MembershipError":
                    raise
                raise self._error("workflow_unavailable", f"{type(exc).__name__}: {exc}", 503) from None
            return {"status": int(outcome.get("status") or 502), "body": dict(outcome.get("body") or {})}

        return asyncio.run(run())


    def run_state(self, proposal_id: str) -> dict:
        """What Temporal says the proposal's approval run is doing: the source of truth for progress and failures.

        Matt, 2026-11-23 09:00: "shouldn't all of that be handled [by] temporal? Isn't that the whole point of that?"
        A proposal stayed "Being carried out" while its execute Activity failed five times; Temporal held the attempts
        and the error all along. Output: ``{workflow_id, status, pending: [{activity, state, attempt, maximum_attempts,
        last_failure, last_started_at}], failure}``; ``status`` is the workflow status name, or ``not_found`` when no
        run exists. Read-only (one DescribeWorkflowExecution). 503 when Temporal is not configured or unreachable.
        Claude Code · Opus 5.5 · 2026-11-23.
        """

        async def run():
            """Connect and describe in one event loop."""
            from temporalio.service import RPCError, RPCStatusCode

            client = await self._client()
            wid = workflow_id(proposal_id)
            try:
                described = await client.get_workflow_handle(wid).describe()
            except RPCError as exc:
                if exc.status == RPCStatusCode.NOT_FOUND:
                    return {"workflow_id": wid, "status": "not_found", "pending": [], "failure": None}
                raise self._error("workflow_unavailable", f"Temporal refused the call: {exc.message}", 503) from None
            raw = described.raw_description
            pending = []
            for item in raw.pending_activities:
                failure = item.last_failure.message if item.HasField("last_failure") else None
                started = item.last_started_time.ToDatetime().isoformat() + "Z" if item.HasField("last_started_time")                     else None
                pending.append({"activity": item.activity_type.name,
                                "state": _enum_name(item.state, "PENDING_ACTIVITY_STATE_"),
                                "attempt": int(item.attempt), "maximum_attempts": int(item.maximum_attempts),
                                "last_failure": failure, "last_started_at": started})
            status = described.status.name if described.status is not None else None
            failure = None
            if status in ("FAILED", "TERMINATED", "TIMED_OUT", "CANCELED"):
                failure = f"The approval run ended {status.lower()}"
            return {"workflow_id": wid, "status": status, "pending": pending, "failure": failure}

        try:
            return asyncio.run(run())
        except Exception as exc:
            if type(exc).__name__ == "MembershipError":
                raise
            raise self._error("workflow_unavailable", f"{type(exc).__name__}: {exc}", 503) from None


def _enum_name(value: int, prefix: str) -> str:
    """The short name of a Temporal protobuf enum value (``PENDING_ACTIVITY_STATE_STARTED`` -> ``STARTED``)."""
    from temporalio.api.enums.v1 import PendingActivityState

    name = PendingActivityState.Name(value)
    return name[len(prefix):] if name.startswith(prefix) else name


def register_proposal_workflow(studio_app: FastAPI, env: dict[str, str] | None = None) -> ProposalWorkflowService:
    """Give the mounted kit its Temporal approval service (``app.state.proposal_workflow``).

    Inputs: the kit app and the environment (default ``os.environ``). Output: the service. Effects: none until a
    proposal is made or decided. A missing ``TEMPORAL_ADDRESS`` or queue is not hidden: proposing notes it on the
    proposal, and approving answers 503 naming the setting.
    """
    service = ProposalWorkflowService(dict(os.environ) if env is None else env)
    studio_app.state.proposal_workflow = service

    @studio_app.get("/api/proposals/{proposal_id}/run", tags=["proposals"])
    async def proposal_run(proposal_id: str):
        """The approval run's live Temporal state (``ProposalWorkflowService.run_state``): status, each pending
        Activity's attempt and last failure. Read-only. The page shows a failing approval from this, not from a
        status row (Matt 2026-11-23 09:00). Claude Code · Opus 5.5 · 2026-11-23."""
        from fastapi.concurrency import run_in_threadpool
        from fastapi.responses import JSONResponse
        from propria_containerkit.membership import MembershipError

        if not _PROPOSAL_ID.fullmatch(proposal_id):
            return JSONResponse({"error": {"code": "invalid_proposal", "message": "Unknown proposal ID"}}, 400)
        try:
            return await run_in_threadpool(service.run_state, proposal_id)
        except MembershipError as exc:
            return JSONResponse({"error": exc.error}, status_code=exc.status)

    return service


_PROPOSAL_ID = re.compile(r"prop_[0-9a-f]{32}")


def register_internal_approvals(app: FastAPI, studio: Any) -> None:
    """Add the two private routes the approval workflow's Activities call, on the existing private ``/v1`` surface.

    ``POST /v1/studio/proposals/{proposal_id}/decisions/{decision_id}/execute``: carry out Matt's stored decision once
    (``ProposalRunner.execute``). It runs only a decision already stored on the row by Matt's own approve call; the
    actor is the stored decision's, never the caller's, so a caller on this surface cannot approve anything itself.
    Output: 200 ``{"status", "body"}`` with the command's outcome as references (a failed command is an outcome, not an
    error), or the refusal's status (404 unknown decision, 403 not Matt's, 409 not an approval or already decided) and
    503 while the kit or its database is unavailable.

    ``POST /v1/studio/proposals/{proposal_id}/reminders``: count one 24-hour reminder; ``waiting`` False tells the
    workflow the proposal was decided elsewhere and it can end.
    """

    def runner():
        """The kit's ``ProposalRunner``, or None while the kit is not mounted."""
        return getattr(getattr(studio, "app", None) and studio.app.state, "proposal_runner", None)

    async def call(operation):
        """Run one kit call in a thread and map its refusals to HTTP statuses."""
        from fastapi import HTTPException

        if runner() is None:
            return JSONResponse({"error": {"code": "studio_unavailable", "message": studio.error or
                                           "Container Studio is not mounted"}}, status_code=503)
        try:
            return await asyncio.to_thread(operation)
        except HTTPException as exc:
            return JSONResponse({"error": {"code": "studio_unavailable", "message": str(exc.detail)}},
                                status_code=exc.status_code)
        except Exception as exc:
            if type(exc).__name__ == "MembershipError":
                return JSONResponse({"error": exc.error}, status_code=exc.status)  # type: ignore[attr-defined]
            raise

    @app.post("/v1/studio/proposals/{proposal_id}/decisions/{decision_id}/execute")
    async def execute(proposal_id: str, decision_id: str):
        """Carry out Matt's stored decision once and return its outcome as references (Activity callback)."""

        def run():
            """Execute, then keep only references for Temporal history."""
            status, body = runner().execute(proposal_id, decision_id)
            return outcome_refs(status, body, proposal_id, decision_id)

        return await call(run)

    @app.post("/v1/studio/proposals/{proposal_id}/reminders")
    async def reminders(proposal_id: str):
        """Count one 24-hour reminder on a waiting proposal (Activity callback)."""
        return await call(lambda: runner().remind(proposal_id))


__all__ = ["ProposalWorkflowService", "register_internal_approvals", "register_proposal_workflow", "workflow_id"]
