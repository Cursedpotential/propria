# Byline: Claude Code · Sonnet (agent) · 2026-07-22 (C3: parse_dryrun added)
# Byline: Codex · GPT-5 · 2026-08-13 (durable report proxy)
# Byline: Codex · GPT-5 · 2026-08-16 (neutral ingest submission)
# Byline: Codex · GPT-5 · 2026-08-18 (conversation source-boundary forwarding)
# Byline: Codex · GPT-5 · 2026-08-29 (runtime-read Platform API bearer file)
# Byline amendment: Claude Code · Sonnet · 2026-11-29 (TASK-261: in-process Platform calls)
"""Read Platform run receipts and submit review and run-control actions, calling the Platform handlers in process."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

from app.repo.platform_ops import SpineError, call


class RunsError(Exception):
    """Raised when a run cannot be read or updated."""

    def __init__(self, detail: str, status_code: int = 502):
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def _call_runs(operation: Callable[[], Any]) -> Any:
    """Run one Platform operation in process, mapping its failure to RunsError."""
    try:
        return call(operation)
    except SpineError as error:
        raise RunsError(error.detail, error.status_code) from None


def get_run(run_id: str) -> dict:
    """Read one run with its ordered stages from the Platform ledger; 404 when unknown."""

    def read() -> dict:
        from fastapi import HTTPException

        from server.evidence.run_ledger import get_run as read_run

        run = read_run(run_id)
        if run is None:
            raise HTTPException(404, f"run {run_id!r} not found")
        return run

    return _call_runs(read)


async def create_review_action(run_id: str, payload: dict) -> dict:
    """Append an owner review decision to the run report."""
    from server.api.run_routes import RunReviewActionRequest, create_run_review_action

    return await asyncio.to_thread(
        _call_runs, lambda: create_run_review_action(run_id, RunReviewActionRequest.model_validate(payload))
    )


async def continue_run(run_id: str) -> dict:
    """Release a gated run through the Platform handler.

    Returns {run_id, status}. Raises RunsError(409, ...) if the run wasn't
    paused (the Platform's own detail, surfaced verbatim).
    """
    from server.api.run_routes import continue_run as platform_continue_run

    return await asyncio.to_thread(_call_runs, lambda: platform_continue_run(run_id))


async def abort_run(run_id: str) -> dict:
    """Stop a running or gated run through the Platform handler.

    Returns {run_id, status:'failed'}. Raises RunsError(409, ...) if the run
    is already terminal.
    """
    from server.api.run_routes import abort_run as platform_abort_run

    return await asyncio.to_thread(_call_runs, lambda: platform_abort_run(run_id))
