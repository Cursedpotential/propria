# Byline amendment: Codex · GPT-5 · 2026-08-18 (combined-change hygiene)
"""server/api/run_routes.py — REST surface for the operator-console run ledger.

  GET  /v1/runs                   — list recent runs (+ per-stage pairs).
  GET  /v1/runs/{run_id}          — full run detail (run row + ordered stages).
  GET  /v1/runs/{run_id}/report   — versioned run report.
  POST /v1/runs/{run_id}/review-actions — append a human review decision.
  POST /v1/runs/{run_id}/continue — release a supervised-mode gate.
  POST /v1/runs/{run_id}/abort    — abort a paused or running run.
  GET  /v1/health/deps            — PostgreSQL connectivity check with a 3 s timeout.

POST /v1/runs and POST /v1/runs/{run_id}/retry were removed on 2026-10-31: both always answered 409.
server/evidence/run_ledger.py is the write side; this module never touches the DB directly.
"""
# Byline: Claude Code · Sonnet (agent) · 2026-07-22
# Byline: Claude Code · Opus 5.5 · 2026-10-31 (start/retry routes, vector-store health check and knowledge plumbing removed)

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from server.evidence.run_ledger import (
    get_run,
    list_review_actions,
    list_runs,
    ping,
    record_review_action,
    set_gate,
)
from server.evidence.run_report import build_run_report

logger = logging.getLogger("evidence.runs")  # same logger name workflows.py/store.py use

# ADR-0053 (2026-08-13): five-lane vocabulary; relationship history is part
# of personal_history. AI-chat routing still cannot produce evidence.
# C2.6 requirement 4: per-check timeout for GET /v1/health/deps.
_HEALTH_DEPS_TIMEOUT_S = 3.0

_TERMINAL_STATUSES = {"completed", "failed"}


class RunReviewActionRequest(BaseModel):
    """Append-only operator decision attached to a run or stage."""

    model_config = ConfigDict(extra="forbid")

    action_type: str = Field(pattern="^(acknowledge|approve|override)$")
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    stage_seq: int | None = Field(default=None, ge=1)
    replacement: dict[str, Any] | None = None


def _trace_url(trace_id: str | None) -> str | None:
    template = os.getenv("LANGFUSE_TRACE_URL_TEMPLATE")
    if not trace_id or not template:
        return None
    try:
        return template.format(trace_id=trace_id)
    except (IndexError, KeyError, ValueError):
        logger.warning("LANGFUSE_TRACE_URL_TEMPLATE must contain a valid {trace_id} placeholder")
        return None


def _audit_report_read(run_id: str, report: dict[str, Any]) -> None:
    """Audit every report read with a content hash, never report contents."""
    from server.core.audit import record_read

    canonical = json.dumps(report, sort_keys=True, separators=(",", ":"), default=str)
    record_read(
        run_id,
        actor="workbench",
        ctx={},
        object_schema="ops.workflow_run_report",
        payload_hash=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    )


def register_run_routes(app: FastAPI) -> None:
    """Register the run-ledger read and review REST surface on the FastAPI app.

    The multipart start and retry routes were removed on 2026-10-31 (they always returned 409);
    ingestion is context-first and owned by the Go engine.
    """

    async def _check_pg() -> dict[str, Any]:
        """GET /v1/health/deps' pg check — SELECT 1 via run_ledger's engine,
        time-boxed to `_HEALTH_DEPS_TIMEOUT_S` (a slow/blocked DB should not
        hang the health endpoint itself)."""
        try:
            await asyncio.wait_for(asyncio.to_thread(ping), timeout=_HEALTH_DEPS_TIMEOUT_S)
            return {"status": "ok"}
        except Exception as exc:
            return {"status": "error", "error": str(exc)[:300]}

    @app.get("/v1/health/deps")
    async def health_deps() -> dict[str, Any]:
        """Return the PostgreSQL health check and the check time; the only dependency this API requires."""
        return {"pg": await _check_pg(), "checked_at": datetime.now(timezone.utc).isoformat()}

    @app.get("/v1/runs")
    async def get_runs(
        status: str | None = Query(None),
        limit: int = Query(50, ge=1, le=500),
    ) -> list[dict[str, Any]]:
        """List recent runs (most recent first), each with its per-stage
        name/status pairs. Each run dict now also carries gate_state,
        parent_run_id, and custody_tier (C2)."""
        return list_runs(limit=limit, status=status)

    @app.get("/v1/runs/{run_id}")
    async def get_run_detail(run_id: str) -> dict[str, Any]:
        """Full run detail: the run row + its ordered stages (typed output
        included), or 404 if run_id is unknown. Now also carries gate_state,
        parent_run_id, and custody_tier (C2)."""
        run = get_run(run_id)
        if run is None:
            raise HTTPException(404, f"run {run_id!r} not found")
        return run

    @app.get("/v1/runs/{run_id}/report")
    async def get_run_report(run_id: str) -> dict[str, Any]:
        """Versioned report: every stage, disposition, reason, and review action."""
        run = get_run(run_id)
        if run is None:
            raise HTTPException(404, f"run {run_id!r} not found")
        report = build_run_report(run, list_review_actions(run_id), trace_url=_trace_url(run.get("trace_id")))
        _audit_report_read(run_id, report)
        return report

    @app.post("/v1/runs/{run_id}/review-actions", status_code=201)
    async def create_run_review_action(run_id: str, body: RunReviewActionRequest) -> dict[str, Any]:
        """Record a human decision without rewriting the underlying outcome."""
        run = get_run(run_id)
        if run is None:
            raise HTTPException(404, f"run {run_id!r} not found")
        if body.stage_seq is not None and not any(s["seq"] == body.stage_seq for s in run["stages"]):
            raise HTTPException(422, f"run {run_id!r} has no stage seq={body.stage_seq}")
        action = record_review_action(
            run_id,
            body.action_type,
            body.reason,
            actor="owner",
            stage_seq=body.stage_seq,
            replacement=body.replacement,
        )
        return action

    @app.post("/v1/runs/{run_id}/continue")
    async def continue_run(run_id: str) -> dict[str, Any]:
        """Release a supervised-mode gate: 200 {run_id, status:'running'}.

        409 if the run is not currently paused (nothing to release) — includes
        runs that were never gated (mode='auto') and terminal runs."""
        run = get_run(run_id)
        if run is None:
            raise HTTPException(404, f"run {run_id!r} not found")
        if run["status"] != "paused":
            raise HTTPException(409, f"run {run_id!r} is {run['status']!r}, not paused — nothing to continue")
        # Write BOTH columns now so the response is truthful the instant it
        # returns; the run's own background poll loop (workflows.py's
        # `_wrap_step_for_run_control`) will independently notice
        # gate_state='released' within ~2s and clear it back to None as it
        # resumes — a harmless, idempotent second write.
        set_gate(run_id, "released", status="running")
        record_review_action(run_id, "continue", "Owner released the supervised workflow gate.")
        return {"run_id": run_id, "status": "running"}

    @app.post("/v1/runs/{run_id}/abort")
    async def abort_run(run_id: str) -> dict[str, Any]:
        """Abort a paused or running run: 200 {run_id, status:'failed'}.

        409 on a terminal run (completed/failed already — nothing to abort).

        LIMITATION (by design, matches the C2 task spec): this endpoint only
        ever sets gate_state='abort' — it never calls finish_run itself. For
        a PAUSED run, the run's own background gate-poll loop is already
        awake roughly every 2s and will observe the flag almost immediately.
        For a RUNNING run, the abort is honored at "the next gate/stage
        boundary" (server/evidence/workflows.py's
        `_wrap_step_for_run_control`) — i.e. once the in-flight stage's
        executor returns, NOT preemptively mid-stage. If that run is in
        'auto' mode and its currently-executing stage happens to be the
        workflow's LAST stage, the abort can still race a run that finishes
        on its own in the meantime (the abort flag would then sit unused on
        an already-terminal row). The 200 response below reports the
        *intended* outcome of this call, not a synchronously-verified one —
        poll GET /v1/runs/{run_id} to observe the actual terminal state."""
        run = get_run(run_id)
        if run is None:
            raise HTTPException(404, f"run {run_id!r} not found")
        status = run["status"]
        if status in _TERMINAL_STATUSES:
            raise HTTPException(409, f"run {run_id!r} is {status!r} (terminal) — cannot abort")
        set_gate(run_id, "abort")
        record_review_action(run_id, "abort", "Owner requested abort at the next safe stage boundary.")
        return {"run_id": run_id, "status": "failed"}
