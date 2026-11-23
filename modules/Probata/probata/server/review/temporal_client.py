"""The one place the review API talks to Temporal: send a decision Update, read ``pending_reviews``.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 task S2, the review decision API)

The workflow side (task S1) registers three Updates on ``PackageProcessWorkflow`` — ``metadata_decision``,
``chunk_decision``, ``candidate_decision`` — each with a validator, and a ``pending_reviews`` query (E1 §2c). This
module sends the stored decision with its decision ID as the Temporal Update ID, so a resend inside the same run is
deduplicated by Temporal; the workflow is expected to dedupe on ``decision_id`` across continue-as-new.

Settings: TEMPORAL_ADDRESS, TEMPORAL_NAMESPACE (default ``default``), REVIEW_UPDATE_TIMEOUT_SECONDS (default 30; an
Update with no worker polling waits until this bound and then counts as a failed send).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, Protocol

WORKFLOW_TYPE = "PackageProcessWorkflow"
ANALYSIS_PUBLISH_WORKFLOW = "package_analysis_publish_workflow"
SELECTED_MESSAGES_WORKFLOW = "package_selected_messages_workflow"
PENDING_QUERY = "pending_reviews"
# The run's live progress (packageprocess.ProgressQuery); the P3 read finds a held batch's file there (task brainwire).
PROGRESS_QUERY = "progress"
DEFAULT_UPDATE_TIMEOUT_SECONDS = 30.0


class SendError(Exception):
    """A decision did not reach the run, or the run refused it.

    ``kind`` is ``rejected`` (the workflow's validator or handler refused it: stale revision, unknown key, an item
    not in the batch → HTTP 409), ``not_found`` (no such run or it has closed → 404) or ``unavailable`` (Temporal
    unreachable, not configured, or the bound elapsed → 503). Only ``rejected`` is final for this content.
    """

    def __init__(self, kind: str, message: str) -> None:
        """Keep the failure kind and the message to show the caller."""
        super().__init__(message)
        self.kind = kind
        self.message = message


@dataclass
class SendResult:
    """What the run answered: the Update's return value and the run ID that took it."""

    outcome: Any
    run_id: str | None = None


@dataclass
class PendingRun:
    """One run's ``pending_reviews`` answer."""

    workflow_id: str
    run_id: str | None
    pending: Any
    error: str | None = None
    # When Temporal started this run (ISO). A package can have several open runs; the Workbench picks the newest
    # (Claude Code · Sonnet 5.5 · 2026-11-23, Matt's "newest run wins").
    started_at: str | None = None


@dataclass
class PendingList:
    """Running package runs and what each is waiting on; ``truncated`` when more runs exist than were read."""

    runs: list[PendingRun] = field(default_factory=list)
    truncated: bool = False


class ReviewTemporal(Protocol):
    """What the review routes need from Temporal; tests pass a fake with the same methods."""

    async def send_decision(
        self, workflow_id: str, update_name: str, payload: dict[str, Any], update_id: str
    ) -> SendResult:
        """Send one decision Update and wait for the run's answer; raise SendError on failure."""
        ...

    async def pending(self, workflow_id: str) -> PendingRun:
        """Read one run's ``pending_reviews`` query; raise SendError(not_found|unavailable) on failure."""
        ...

    async def start_analysis_publication(self, decision_id: str, workflow_id: str) -> dict[str, str]:
        """Start or join S5 for one applied P3 decision."""
        ...

    async def analysis_publication_status(self, decision_id: str) -> dict[str, Any]:
        """Read the S5 workflow's current state and any completed publication receipt."""
        ...

    async def pending_all(self, limit: int) -> PendingList:
        """Read ``pending_reviews`` on up to ``limit`` running package runs."""
        ...

    async def progress(self, workflow_id: str) -> Any:
        """Read one run's ``progress`` query (open or closed run); raise SendError(not_found|unavailable)."""
        ...


def _timeout(env: dict[str, str]) -> float:
    """Read REVIEW_UPDATE_TIMEOUT_SECONDS (a positive number), else the default."""
    try:
        value = float(env.get("REVIEW_UPDATE_TIMEOUT_SECONDS") or DEFAULT_UPDATE_TIMEOUT_SECONDS)
    except ValueError:
        return DEFAULT_UPDATE_TIMEOUT_SECONDS
    return value if value > 0 else DEFAULT_UPDATE_TIMEOUT_SECONDS


class TemporalReviewClient:
    """The production ``ReviewTemporal``: one temporalio client per call, against the configured namespace."""

    def __init__(self, env: dict[str, str] | None = None, client: Any = None) -> None:
        """Keep the settings; ``client`` is an already connected temporalio Client (the test environment's)."""
        self.env = dict(os.environ) if env is None else env
        self._client = client
        self.timeout = _timeout(self.env)

    async def _connect(self) -> Any:
        """Return the given client or connect with TEMPORAL_ADDRESS; SendError(unavailable) names what to fix."""
        if self._client is not None:
            return self._client
        from temporalio.client import Client

        address = (self.env.get("TEMPORAL_ADDRESS") or "").strip()
        if not address:
            raise SendError("unavailable", "Set TEMPORAL_ADDRESS so review decisions can reach the package run")
        try:
            return await Client.connect(address, namespace=self.env.get("TEMPORAL_NAMESPACE", "default"))
        except Exception as exc:  # connection errors come in several types (RuntimeError, RPCError)
            raise SendError("unavailable", f"Temporal at {address} is unreachable: {exc}") from None

    async def send_decision(
        self, workflow_id: str, update_name: str, payload: dict[str, Any], update_id: str
    ) -> SendResult:
        """Send one decision as a Temporal Update and wait for its result.

        Inputs: the run's workflow ID, the Update name, the payload built from the stored row, and the decision ID
        (used as the Update ID). Output: SendResult(outcome, run_id). Effects: one Update on the run's latest
        execution. Raises SendError: ``rejected`` when the validator or handler refuses it, ``not_found`` when the
        run does not exist or has closed, ``unavailable`` on a connection failure or when the bound elapses.
        """
        from temporalio.client import (
            WorkflowUpdateFailedError,
            WorkflowUpdateRPCTimeoutOrCancelledError,
            WorkflowUpdateStage,
        )
        from temporalio.service import RPCError, RPCStatusCode

        client = await self._connect()
        handle = client.get_workflow_handle(workflow_id)
        bound = timedelta(seconds=self.timeout)
        try:
            update = await handle.start_update(
                update_name, payload, id=update_id, wait_for_stage=WorkflowUpdateStage.COMPLETED, rpc_timeout=bound
            )
            outcome = await update.result(rpc_timeout=bound)
        except WorkflowUpdateFailedError as exc:
            cause = getattr(exc, "cause", None)
            raise SendError("rejected", str(getattr(cause, "message", None) or cause or exc)) from None
        except WorkflowUpdateRPCTimeoutOrCancelledError:
            raise SendError(
                "unavailable", f"the run did not answer within {self.timeout:g}s (is a worker polling its queue?)"
            ) from None
        except RPCError as exc:
            if exc.status == RPCStatusCode.NOT_FOUND:
                raise SendError("not_found", f"no running package run {workflow_id}: {exc.message}") from None
            if exc.status in (RPCStatusCode.FAILED_PRECONDITION, RPCStatusCode.INVALID_ARGUMENT):
                raise SendError("rejected", f"Temporal refused the Update: {exc.message}") from None
            raise SendError("unavailable", f"Temporal error {exc.status.name}: {exc.message}") from None
        return SendResult(outcome=outcome, run_id=update.workflow_run_id)

    async def start_analysis_publication(self, decision_id: str, workflow_id: str) -> dict[str, str]:
        """Start on the package worker. A resend reuses the job or retries a failed execution."""
        return await self.start_package_analysis_workflow(
            ANALYSIS_PUBLISH_WORKFLOW,
            f"package-analysis-publish-{decision_id}",
            {"decision_id": decision_id, "workflow_id": workflow_id},
        )

    async def start_package_analysis_workflow(
        self, workflow_name: str, publication_id: str, argument: Any
    ) -> dict[str, str]:
        """Start an approved publication on the existing package worker."""
        from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy
        from temporalio.exceptions import WorkflowAlreadyStartedError

        queue = (self.env.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE") or "").strip()
        if not queue:
            raise SendError("unavailable", "The package worker's task queue is not configured")
        client = await self._connect()
        timeout = timedelta(seconds=self.timeout)
        try:
            await client.start_workflow(
                workflow_name,
                argument,
                id=publication_id,
                task_queue=queue,
                id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
                id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
                rpc_timeout=timeout,
            )
        except WorkflowAlreadyStartedError:
            try:
                status = await client.get_workflow_handle(publication_id).describe(rpc_timeout=timeout)
            except Exception:
                raise SendError("unavailable", "The existing Analysis publication could not be read") from None
            return {"workflow_id": publication_id, "state": status.status.name.lower()}
        except Exception:
            raise SendError("unavailable", "The Analysis publication could not be started on the package worker") from None
        return {"workflow_id": publication_id, "state": "scheduled"}

    async def analysis_publication_status(self, decision_id: str) -> dict[str, Any]:
        from temporalio.client import WorkflowExecutionStatus
        from temporalio.service import RPCError, RPCStatusCode

        client = await self._connect()
        publication_id = f"package-analysis-publish-{decision_id}"
        handle = client.get_workflow_handle(publication_id)
        timeout = timedelta(seconds=self.timeout)
        try:
            detail = await handle.describe(rpc_timeout=timeout)
        except RPCError as exc:
            if exc.status == RPCStatusCode.NOT_FOUND:
                return {"workflow_id": publication_id, "state": "not_scheduled"}
            raise SendError("unavailable", "The Analysis publication status is unavailable") from None
        result: dict[str, Any] = {"workflow_id": publication_id, "state": detail.status.name.lower()}
        if detail.status == WorkflowExecutionStatus.COMPLETED:
            result["receipt"] = await handle.result(rpc_timeout=timeout)
        return result

    async def _query(self, workflow_id: str, name: str) -> Any:
        """Run one query on a package run. Raises SendError(not_found) when the run is unknown, else (unavailable)."""
        from temporalio.client import WorkflowQueryFailedError
        from temporalio.service import RPCError, RPCStatusCode

        client = await self._connect()
        handle = client.get_workflow_handle(workflow_id)
        try:
            return await handle.query(name, rpc_timeout=timedelta(seconds=self.timeout))
        except WorkflowQueryFailedError as exc:
            raise SendError("unavailable", f"{name} failed on {workflow_id}: {exc}") from None
        except RPCError as exc:
            if exc.status == RPCStatusCode.NOT_FOUND:
                raise SendError("not_found", f"no package run {workflow_id}: {exc.message}") from None
            raise SendError("unavailable", f"Temporal error {exc.status.name}: {exc.message}") from None

    async def pending(self, workflow_id: str) -> PendingRun:
        """Read one run's ``pending_reviews`` query.

        Inputs: workflow ID. Output: PendingRun with the query's answer as the workflow returns it. Effects: one
        query. Raises SendError(not_found) when the run is unknown, SendError(unavailable) otherwise.
        """
        answer = await self._query(workflow_id, PENDING_QUERY)
        return PendingRun(workflow_id=workflow_id, run_id=None, pending=answer)

    async def progress(self, workflow_id: str) -> Any:
        """Read one run's ``progress`` query: its members with stages, pins and held batch keys (task brainwire).

        Inputs: workflow ID. Output: the Progress answer as the workflow returns it (a closed run still answers while
        Temporal keeps its history). Effects: one query. Raises SendError as ``pending``.
        """
        return await self._query(workflow_id, PROGRESS_QUERY)

    async def pending_all(self, limit: int) -> PendingList:
        """List running ``PackageProcessWorkflow`` runs (newest first, up to ``limit``) and query each.

        Inputs: the most runs to read. Output: PendingList; a run whose query fails carries its error instead of an
        answer, and ``truncated`` says more runs were running than were read. Effects: one visibility list plus
        one query per run.
        """
        client = await self._connect()
        query = f'WorkflowType="{WORKFLOW_TYPE}" AND ExecutionStatus="Running"'
        result = PendingList()
        try:
            async for execution in client.list_workflows(query, limit=limit + 1):
                if len(result.runs) >= limit:
                    result.truncated = True
                    break
                started = execution.start_time.isoformat() if getattr(execution, "start_time", None) else None
                try:
                    answer = await client.get_workflow_handle(execution.id, run_id=execution.run_id).query(
                        PENDING_QUERY, rpc_timeout=timedelta(seconds=self.timeout)
                    )
                    result.runs.append(PendingRun(execution.id, execution.run_id, answer, started_at=started))
                except Exception as exc:  # one run's failure is reported on that run, not the whole list
                    result.runs.append(PendingRun(execution.id, execution.run_id, None, error=str(exc), started_at=started))
        except SendError:
            raise
        except Exception as exc:
            raise SendError("unavailable", f"listing running package runs failed: {exc}") from None
        return result
