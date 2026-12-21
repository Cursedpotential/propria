"""The platform API's one Temporal client: connect, start, execute, query, signal, update, describe, cancel, list.

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C, slice 1). It replaces the Proffer starter's HTTP hop
(`/reference-import/start`, `/{id}/decision`, `/{id}/preview`): the platform API calls Temporal itself, and Go-only work
runs as workflows and Activities on the worker.

Settings (Coolify shared variables): TEMPORAL_ADDRESS, TEMPORAL_NAMESPACE, and the worker's queue
PROPRIA_WORKSPACE_WORKFLOW_QUEUE (bound to the shared TEMPORAL_TASK_QUEUE). Nothing here has a default address or queue.

Errors are one type, ``BridgeError(kind, message)``: ``unavailable`` (not configured, unreachable, timed out → 503),
``not_found`` (no such workflow → 404), ``rejected`` (an Update validator or Temporal refused the call → 409) and
``failed`` (the workflow ran and failed → 502). ``http_status`` maps a kind to its status.
"""

from __future__ import annotations

import asyncio
import os
from datetime import timedelta
from typing import Any

HTTP_STATUS = {"unavailable": 503, "not_found": 404, "rejected": 409, "failed": 502}

_clients: dict[tuple[str, str], Any] = {}
_lock = asyncio.Lock()


class BridgeError(Exception):
    """A Temporal call that did not succeed; ``kind`` is one of HTTP_STATUS's keys."""

    def __init__(self, kind: str, message: str, error_type: str | None = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message
        # For ``failed``: the innermost ApplicationError type the worker raised (for example SMSRawNotFound).
        self.error_type = error_type

    @property
    def http_status(self) -> int:
        """The HTTP status this failure is reported with."""
        return HTTP_STATUS.get(self.kind, 502)


def _env(env: dict[str, str] | None) -> dict[str, str]:
    return dict(os.environ) if env is None else env


def queue(env: dict[str, str] | None = None) -> str:
    """The worker's task queue, or BridgeError(unavailable) naming the setting."""
    value = (_env(env).get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE") or "").strip()
    if not value:
        raise BridgeError("unavailable", "Set PROPRIA_WORKSPACE_WORKFLOW_QUEUE (the worker's task queue) on the platform API")
    return value


async def connect(env: dict[str, str] | None = None) -> Any:
    """Return the connected temporalio Client for TEMPORAL_ADDRESS/TEMPORAL_NAMESPACE, reusing one per process."""
    settings = _env(env)
    address = (settings.get("TEMPORAL_ADDRESS") or "").strip()
    namespace = (settings.get("TEMPORAL_NAMESPACE") or "default").strip()
    if not address:
        raise BridgeError("unavailable", "Set TEMPORAL_ADDRESS on the platform API so it can reach Temporal")
    key = (address, namespace)
    if key in _clients:
        return _clients[key]
    async with _lock:
        if key not in _clients:
            from temporalio.client import Client

            try:
                _clients[key] = await Client.connect(address, namespace=namespace)
            except Exception as exc:  # connection errors come in several types
                raise BridgeError("unavailable", f"Temporal at {address} is unreachable: {exc}") from None
    return _clients[key]


def _rpc(exc: Exception, what: str) -> BridgeError:
    """Map a temporalio RPCError (or anything else) to a BridgeError."""
    from temporalio.service import RPCError, RPCStatusCode

    if isinstance(exc, RPCError):
        if exc.status == RPCStatusCode.NOT_FOUND:
            return BridgeError("not_found", f"{what}: {exc.message}")
        if exc.status in (RPCStatusCode.FAILED_PRECONDITION, RPCStatusCode.INVALID_ARGUMENT, RPCStatusCode.ALREADY_EXISTS):
            return BridgeError("rejected", f"{what}: {exc.message}")
        return BridgeError("unavailable", f"{what}: Temporal error {exc.status.name}: {exc.message}")
    return BridgeError("unavailable", f"{what}: {exc}")


async def start(name: str, argument: Any, workflow_id: str, *, env: dict[str, str] | None = None,
                join_existing: bool = True, retry_failed_only: bool = True, args: tuple[Any, ...] = (), memo: dict | None = None) -> Any:
    """Start workflow ``name`` on the worker's queue under ``workflow_id``; return its handle.

    ``join_existing`` joins a run already open under that ID instead of failing; ``retry_failed_only`` allows reusing an
    ID only after a failed run (otherwise any closed run). ``args`` are further workflow arguments after ``argument``.
    Effects: one workflow start.
    """
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy

    client = await connect(env)
    try:
        return await client.start_workflow(
            name, args=[argument, *args], id=workflow_id, task_queue=queue(env), memo=memo,
            id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING if join_existing else WorkflowIDConflictPolicy.FAIL,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY if retry_failed_only
            else WorkflowIDReusePolicy.ALLOW_DUPLICATE,
        )
    except BridgeError:
        raise
    except Exception as exc:
        raise _rpc(exc, f"start {name}") from None


async def execute(name: str, argument: Any, workflow_id: str, *, timeout: float,
                  env: dict[str, str] | None = None, args: tuple[Any, ...] = ()) -> Any:
    """Start (or join) workflow ``name`` and wait up to ``timeout`` seconds for its result.

    A workflow that fails raises BridgeError(failed) with its cause; one still running after ``timeout`` raises
    BridgeError(unavailable). Effects: one workflow start, then a result wait.
    """
    handle = await start(name, argument, workflow_id, env=env, retry_failed_only=False, args=args)
    return await wait_for_result(handle, name, workflow_id, timeout, env)


async def wait_for_result(handle, name, workflow_id, timeout, env=None):
    from temporalio.client import WorkflowFailureError

    try:
        return await asyncio.wait_for(handle.result(), timeout=timeout)
    except asyncio.TimeoutError:
        raise BridgeError("unavailable", f"{name} {workflow_id} did not finish within {timeout:g}s (is the worker polling "
                                         f"{queue(env)}?)") from None
    except WorkflowFailureError as exc:
        raise BridgeError("failed", _cause(exc), _cause_type(exc)) from None


def _innermost(exc: BaseException) -> BaseException:
    while getattr(exc, "cause", None) is not None:
        exc = exc.cause  # type: ignore[assignment]
    return exc


def _cause(exc: BaseException) -> str:
    """The innermost failure message of a workflow or Activity failure."""
    inner = _innermost(exc)
    return str(getattr(inner, "message", None) or inner)


def _cause_type(exc: BaseException) -> str | None:
    """The innermost ApplicationError type, when there is one."""
    from temporalio.exceptions import ApplicationError

    found = None
    while exc is not None:
        if isinstance(exc, ApplicationError) and exc.type:
            found = exc.type
        exc = getattr(exc, "cause", None)  # type: ignore[assignment]
    return found


async def query(workflow_id: str, name: str, *args: Any, env: dict[str, str] | None = None, timeout: float = 30.0) -> Any:
    """Run query ``name`` on the workflow's latest run."""
    from temporalio.client import WorkflowQueryFailedError

    client = await connect(env)
    try:
        return await client.get_workflow_handle(workflow_id).query(name, *args, rpc_timeout=timedelta(seconds=timeout))
    except WorkflowQueryFailedError as exc:
        raise BridgeError("rejected", f"query {name} on {workflow_id}: {exc}") from None
    except Exception as exc:
        raise _rpc(exc, f"query {name} on {workflow_id}") from None


async def signal(workflow_id: str, name: str, argument: Any, *, env: dict[str, str] | None = None) -> None:
    """Send signal ``name`` with ``argument`` to the workflow's latest run."""
    client = await connect(env)
    try:
        await client.get_workflow_handle(workflow_id).signal(name, argument)
    except Exception as exc:
        raise _rpc(exc, f"signal {name} to {workflow_id}") from None


async def update(workflow_id: str, name: str, argument: Any, *, update_id: str | None = None,
                 env: dict[str, str] | None = None, timeout: float = 30.0) -> Any:
    """Send Update ``name`` and wait for its result; ``update_id`` deduplicates a resend inside one run."""
    from temporalio.client import WorkflowUpdateFailedError, WorkflowUpdateRPCTimeoutOrCancelledError, WorkflowUpdateStage

    client = await connect(env)
    bound = timedelta(seconds=timeout)
    try:
        handle = await client.get_workflow_handle(workflow_id).start_update(
            name, argument, id=update_id, wait_for_stage=WorkflowUpdateStage.COMPLETED, rpc_timeout=bound)
        return await handle.result(rpc_timeout=bound)
    except WorkflowUpdateFailedError as exc:
        raise BridgeError("rejected", _cause(exc)) from None
    except WorkflowUpdateRPCTimeoutOrCancelledError:
        raise BridgeError("unavailable", f"{workflow_id} did not answer {name} within {timeout:g}s") from None
    except Exception as exc:
        raise _rpc(exc, f"update {name} on {workflow_id}") from None


def _execution(info: Any) -> dict[str, Any]:
    """One workflow execution as the API returns it."""
    def iso(value: Any) -> str | None:
        return value.isoformat() if value else None

    return {
        "workflow_id": info.id,
        "run_id": info.run_id,
        "workflow_type": info.workflow_type,
        "status": info.status.name.lower() if info.status else None,
        "task_queue": info.task_queue,
        "started_at": iso(info.start_time),
        "closed_at": iso(info.close_time),
    }


async def describe(workflow_id: str, *, env: dict[str, str] | None = None) -> dict[str, Any]:
    """The workflow's latest run: status, times, and each pending Activity with its attempt and last failure."""
    client = await connect(env)
    try:
        detail = await client.get_workflow_handle(workflow_id).describe()
    except Exception as exc:
        raise _rpc(exc, f"describe {workflow_id}") from None
    out = _execution(detail)
    pending = []
    for activity in getattr(detail.raw_description, "pending_activities", []) or []:
        failure = activity.last_failure.message if activity.HasField("last_failure") else None
        pending.append({"activity_type": activity.activity_type.name, "attempt": activity.attempt, "last_failure": failure})
    out["pending_activities"] = pending
    return out


async def cancel(workflow_id: str, *, env: dict[str, str] | None = None) -> None:
    """Request cancellation of the workflow's latest run."""
    client = await connect(env)
    try:
        await client.get_workflow_handle(workflow_id).cancel()
    except Exception as exc:
        raise _rpc(exc, f"cancel {workflow_id}") from None


async def list_executions(visibility_query: str, *, limit: int, include_task: bool = False, env: dict[str, str] | None = None) -> tuple[list[dict[str, Any]], bool]:
    """Executions matching a Temporal visibility query, newest first; the flag says more matched than ``limit``."""
    client = await connect(env)
    items: list[dict[str, Any]] = []
    try:
        async for info in client.list_workflows(visibility_query, limit=limit + 1):
            if len(items) >= limit:
                return items, True
            item = _execution(info)
            if include_task:
                memo = await info.memo()
                item["task"] = {key: memo[key] for key in ("package", "format", "expected") if key in memo}
            items.append(item)
    except Exception as exc:
        raise _rpc(exc, "list workflows") from None
    return items, False
