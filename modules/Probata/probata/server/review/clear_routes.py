"""Matt's clear of a package run, and the go-live clean slate (task runclear).

Byline: Claude Code · Opus 5.5 · 2026-11-21. Matt, 2026-11-21 01:21: "Clear failed runs on each fail until we fucking
figure this out. Once we go live, then it needs to be a clean slate."

Routes (Platform API, behind the Workbench identity middleware; Matt only, by the review routes' owner check):

- ``POST /api/review/runs/{workflow_id}/clear``  ``{dry_run, reason}`` → the engine's ``package_run_clear_workflow``
  with ``allow_open`` true: unlike the agent's ``clear_run`` tool it may stop a run that is still waiting on Matt.
- ``POST /api/review/clean-slate``               ``{dry_run?, reason}`` → ``package_clean_slate_workflow``; a dry run
  unless ``dry_run`` is false.

Both start the Go workflow on ``PROPRIA_WORKSPACE_WORKFLOW_QUEUE`` (the proffer worker's queue) and wait up to
``RUN_CLEAR_WAIT_SECONDS`` (default 600) for its answer; after that they answer 202 with the workflow ID. The clear
itself, its gates and what it deletes are the engine's (modules/engine/packageprocess/clear.go).
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .routes import PREFIX, _check_workflow_id, authorize_decision

CLEAR_WORKFLOW = "package_run_clear_workflow"
CLEAN_SLATE_WORKFLOW = "package_clean_slate_workflow"
CLEAR_ID_PREFIX = "package-run-clear-"
CLEAN_SLATE_ID_PREFIX = "package-clean-slate-"


class ClearBody(BaseModel):
    """The clear request: ``dry_run`` is required, so a real clear is always asked for explicitly."""

    model_config = ConfigDict(extra="forbid")
    dry_run: bool
    reason: str = Field(min_length=1, max_length=1000)


class CleanSlateBody(BaseModel):
    """The clean slate request: a dry run unless ``dry_run`` is false."""

    model_config = ConfigDict(extra="forbid")
    dry_run: bool = True
    reason: str = Field(min_length=1, max_length=1000)


def clear_workflow_id(run_id: str, dry_run: bool) -> str:
    """The clear's workflow ID, as the engine names it (packageprocess.RunClearWorkflowID). Pure."""
    return CLEAR_ID_PREFIX + ("dry-" if dry_run else "") + run_id


def require_owner(request: Request, workflow_id: str, env: dict[str, str]) -> str:
    """Return Matt's subject, or raise 403 for anyone else (the dedicated test client too). Effects: none."""
    subject, _, is_test = authorize_decision(request, workflow_id, env)
    if is_test:
        raise HTTPException(403, "Only Matt clears a run or asks for the clean slate")
    return subject


async def start_and_wait(env: dict[str, str], name: str, body: dict[str, Any], workflow_id: str) -> JSONResponse:
    """Start one engine workflow (or join the one already running under that ID) and wait for its answer.

    Inputs: the environment (TEMPORAL_ADDRESS, TEMPORAL_NAMESPACE, PROPRIA_WORKSPACE_WORKFLOW_QUEUE,
    RUN_CLEAR_WAIT_SECONDS), the workflow name, its argument and ID. Output: 200 with the workflow's answer, 202 with
    the ID when it is still running after the wait, 503 when Temporal is not configured or unreachable, 502 when the
    workflow failed. Effects: one workflow start.
    """
    from temporalio.client import Client, WorkflowFailureError
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy

    address, queue = (env.get("TEMPORAL_ADDRESS") or "").strip(), (env.get("PROPRIA_WORKSPACE_WORKFLOW_QUEUE") or "").strip()
    if not address or not queue:
        raise HTTPException(503, "Set TEMPORAL_ADDRESS and PROPRIA_WORKSPACE_WORKFLOW_QUEUE so the clear reaches the engine")
    try:
        client = await Client.connect(address, namespace=env.get("TEMPORAL_NAMESPACE", "default"))
        handle = await client.start_workflow(name, body, id=workflow_id, task_queue=queue,
                                             id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
                                             id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE)
    except Exception as exc:  # connection and RPC errors come in several types
        raise HTTPException(503, f"The engine could not start {name}: {exc}") from None
    try:
        wait = float(env.get("RUN_CLEAR_WAIT_SECONDS") or 600)
    except ValueError:
        wait = 600.0
    try:
        answer = await asyncio.wait_for(handle.result(), timeout=wait)
    except asyncio.TimeoutError:
        return JSONResponse(status_code=202, content={"workflow_id": workflow_id, "state": "running"})
    except WorkflowFailureError as exc:
        return JSONResponse(status_code=502, content={"workflow_id": workflow_id, "error": str(exc.cause or exc)})
    return JSONResponse(status_code=200, content={"workflow_id": workflow_id, "answer": answer})


def register_clear_routes(app: FastAPI, *, env: Callable[[], dict[str, str]] = lambda: dict(os.environ)) -> None:
    """Add Matt's run clear and the clean slate to the Platform API. Register before the Workbench routes."""

    @app.post(PREFIX + "/runs/{workflow_id}/clear", tags=["review"])
    async def clear_run(workflow_id: str, request: Request) -> JSONResponse:
        """Clear what one package run left as draft; Matt only.

        Inputs: JSON ``{dry_run, reason}`` (``dry_run`` required). Output: the engine's ClearResult ``{workflow_id,
        package_id, run_status, outcome (dry_run, cleared, refused), reason, stopped, step: {tables, kept}, audit}``.
        Effects: one ``package_run_clear_workflow`` with ``allow_open`` true: a run still open (waiting on Matt) gets
        cancel_request and, if it does not close, terminate; then its unpublished drafts and receipt are deleted and
        one cs_audit line written. A dry run only counts. A completed run is refused.
        """
        _check_workflow_id(workflow_id)
        settings = env()
        subject = require_owner(request, workflow_id, settings)
        try:
            body = ClearBody.model_validate_json(await request.body())
        except ValidationError as exc:
            raise HTTPException(422, "Invalid clear: " + str(exc)) from None
        argument = {"workflow_id": workflow_id, "dry_run": body.dry_run, "allow_open": True, "actor": subject,
                    "reason": body.reason}
        return await start_and_wait(settings, CLEAR_WORKFLOW, argument, clear_workflow_id(workflow_id, body.dry_run))

    @app.post(PREFIX + "/clean-slate", tags=["review"])
    async def clean_slate(request: Request) -> JSONResponse:
        """The go-live clean slate over every package run; Matt only, a dry run unless ``dry_run`` is false.

        Inputs: JSON ``{dry_run?, reason}``. Output: the engine's CleanSlateResult ``{dry_run, open_runs, stopped,
        step: {tables, kept}}``. Effects: one ``package_clean_slate_workflow``; the real one stops every open package
        run and deletes every unpublished draft, orphaned chunk plan and receipt.
        """
        settings = env()
        subject = require_owner(request, "package-process-clean-slate", settings)
        try:
            body = CleanSlateBody.model_validate_json(await request.body())
        except ValidationError as exc:
            raise HTTPException(422, "Invalid clean slate: " + str(exc)) from None
        argument = {"dry_run": body.dry_run, "actor": subject, "reason": body.reason}
        workflow_id = CLEAN_SLATE_ID_PREFIX + ("dry-run" if body.dry_run else "go-live")
        return await start_and_wait(settings, CLEAN_SLATE_WORKFLOW, argument, workflow_id)


__all__ = ["ClearBody", "CleanSlateBody", "clear_workflow_id", "register_clear_routes", "require_owner"]
