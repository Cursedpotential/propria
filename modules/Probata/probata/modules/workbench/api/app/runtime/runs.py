# Byline: Claude Code · Sonnet (agent) · 2026-07-22 (C3: parse-dryrun endpoint)
# Byline: Codex · GPT-5 · 2026-08-13 (report and review-action endpoints)
# Byline: Codex · GPT-5 · 2026-08-18 (authenticated conversation intake)
"""Expose Workbench run receipts, review, and retired run entry points."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from app.service.runs import (
    RunsError,
    abort_run,
    continue_run,
    create_review_action,
    get_run,
    get_run_report,
    list_runs,
)
from app.types.runs import RunReviewActionRequest

router = APIRouter(prefix="/api", tags=["runs"])



@router.post("/runs")
async def create_run_endpoint(request: Request):
    raise HTTPException(status_code=410, detail="Legacy run creation is retired. Open New context import to use the Proffer engine flow; existing run receipts remain inspectable.")


@router.get("/runs")
async def list_runs_endpoint(
    request: Request,
    status: str | None = None,
    limit: Annotated[int | None, Query(ge=0, le=500)] = None,
) -> list[dict[str, Any]]:
    reader = getattr(request.app.state, "run_list_reader", None)
    if reader is not None:
        return await run_in_threadpool(reader, status=status or None, limit=limit or 50)
    try:
        return await list_runs(status=status, limit=limit)
    except RunsError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from None


@router.get("/runs/{run_id}")
async def get_run_endpoint(request: Request, run_id: str) -> dict[str, Any]:
    reader = getattr(request.app.state, "run_detail_reader", None)
    if reader is not None:
        run = await run_in_threadpool(reader, run_id)
        if run is None:
            raise HTTPException(404, f"run {run_id!r} not found")
        return run
    try:
        return await get_run(run_id)
    except RunsError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from None


@router.get("/runs/{run_id}/report")
async def get_run_report_endpoint(request: Request, run_id: str):
    reader = getattr(request.app.state, "run_report_reader", None)
    if reader is not None:
        report = await reader(run_id)
        if report is None:
            raise HTTPException(404, f"run {run_id!r} not found")
        return report
    try:
        return await get_run_report(run_id)
    except RunsError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from None


@router.post("/runs/{run_id}/review-actions", status_code=201)
async def create_review_action_endpoint(run_id: str, body: RunReviewActionRequest):
    try:
        return await create_review_action(run_id, body.model_dump())
    except RunsError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from None


@router.post("/runs/{run_id}/continue")
async def continue_run_endpoint(run_id: str):
    """Release a gated run past its current stage boundary. 409 if not paused."""
    try:
        return await continue_run(run_id)
    except RunsError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from None


@router.post("/runs/{run_id}/abort")
async def abort_run_endpoint(run_id: str):
    """Abort a running or gated run. 409 if the run is already terminal."""
    try:
        return await abort_run(run_id)
    except RunsError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from None


@router.post("/runs/{run_id}/retry")
async def retry_run_endpoint(run_id: str, request: Request):
    raise HTTPException(status_code=410, detail="Legacy retry is retired. Start a new context import from the original source through Proffer; this failed run remains unchanged.")


@router.post("/runs/parse-dryrun")
async def parse_dryrun_endpoint(request: Request):
    raise HTTPException(status_code=410, detail="Legacy Python parse preview is retired. Use New context import for the engine source preview and registered handler selection.")
