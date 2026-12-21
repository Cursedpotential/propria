"""Open work on the engine, read straight from Temporal: GET /v1/activity and GET /v1/activity/{workflow_id}.

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C, slice 1). Every workflow the platform starts runs on the
worker's queue, so this is what is running, what failed, and why. Cancel is a decision and is added with the decision routes.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query, Request

from server.temporal_bridge import BridgeError, describe, list_executions, queue

STATUS_QUERY = {
    "completed": 'ExecutionStatus="Completed"',
    "running": 'ExecutionStatus="Running"',
    "failed": 'ExecutionStatus="Failed" OR ExecutionStatus="TimedOut" OR ExecutionStatus="Terminated"',
    "open_or_failed": 'ExecutionStatus="Running" OR ExecutionStatus="Failed" OR ExecutionStatus="TimedOut" '
                      'OR ExecutionStatus="Terminated"',
}


def register_activity_routes(app: FastAPI) -> None:
    """Mount the read-only activity routes."""

    @app.get("/v1/activity", tags=["activity"], summary="Open and failed work on the engine")
    async def list_activity(status: Literal["running", "failed", "completed", "open_or_failed"] = Query(default="open_or_failed"),
                            workflow_type: str | None = Query(default=None, max_length=200),
                            limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
        """Workflows on the worker's queue, newest first: ``{items:[{workflow_id, run_id, workflow_type, status, task_queue,
        started_at, closed_at}], truncated}``. ``status`` running, failed (also timed out and terminated) or both."""
        try:
            queues = sorted({q for q in (queue(), os.environ.get("PROPRIA_VAULT_WORKER_QUEUE")) if q})
            task_queues = " OR ".join(f'TaskQueue="{q}"' for q in queues)
            parts = [f"({task_queues})", f"({STATUS_QUERY[status]})"]
            if workflow_type:
                if '"' in workflow_type:
                    raise HTTPException(422, "workflow_type cannot contain a quote")
                parts.append(f'WorkflowType="{workflow_type}"')
            items, truncated = await list_executions(" AND ".join(parts), limit=limit)
        except BridgeError as exc:
            raise HTTPException(exc.http_status, exc.message) from None
        return {"items": items, "truncated": truncated}

    @app.get("/v1/activity/{workflow_id}", tags=["activity"], summary="One workflow's state and pending steps")
    async def get_activity(workflow_id: str, request: Request) -> dict[str, Any]:
        """The latest run: ``{workflow_id, run_id, workflow_type, status, task_queue, started_at, closed_at,
        pending_activities:[{activity_type, attempt, last_failure}]}``. 404 when Temporal has no such workflow."""
        try:
            result = await describe(workflow_id)
        except BridgeError as exc:
            raise HTTPException(exc.http_status, exc.message) from None
        if result["status"] == "completed" and result["workflow_type"] in (
                "ContainerPlacementWorkflow", "cell_vault_placement_workflow"):
            from server.api.cell_apply import operation_receipt
            from server.api.cell_routes import workspace

            receipt = await asyncio.to_thread(operation_receipt, workspace(request), workflow_id, completed=True)
            if receipt is not None:
                result["result"] = receipt
        from server.api.message_progress import add_receipt
        await add_receipt(result)
        return result
