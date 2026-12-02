"""SMS raw copy operations on the platform API: list backups and threads, copy chosen threads to a new run, read a run back.

Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21).
Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C, slice 2): the starter hop is gone. Each operation starts a
workflow on the worker with the platform API's Temporal client (server/temporal_bridge.py); the engine package
``modules/engine/smsraw`` (flow.go) owns the workflow names and the work. The contract is unchanged:
modules/Probata/probata/docs/contracts/sms-raw-copy.md.

SBV copies the chosen threads into new tables of SurrealDB ``analysis/raw`` named after the run, and attachments live in B2
beside the source file. Nothing here waits on a device, holder, P1 or review. Errors come back as ``{"error", "detail"}``.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from server.temporal_bridge import BridgeError, execute

# The workflow names defined in modules/engine/smsraw/flow.go.
QUERY_WORKFLOW = "sms_raw_query_workflow"
START_WORKFLOW = "sms_raw_start_workflow"
NOT_FOUND_TYPE = "SMSRawNotFound"
# How long the API waits for one read. Listing a backup's threads parses the file the first time (minutes).
READ_SECONDS = 1800.0
START_SECONDS = 180.0


class RunRequest(BaseModel):
    """Which backup and which threads to copy."""

    model_config = ConfigDict(extra="forbid")
    source_id: str = Field(min_length=1)
    thread_keys: list[str] = Field(min_length=1)


def _answer(value: Any) -> Any:
    """A workflow answer is the JSON the engine wrote; temporalio may hand it back as bytes, text or decoded."""
    if isinstance(value, (bytes, bytearray)):
        value = value.decode()
    if isinstance(value, str):
        return json.loads(value)
    return value


async def _run(workflow: str, argument: dict[str, Any], *, timeout: float) -> Any:
    """Run one SMS workflow to its answer; map its failure to the HTTP status."""
    try:
        return _answer(await execute(workflow, argument, f"sms-raw-{uuid.uuid4().hex}", timeout=timeout))
    except BridgeError as exc:
        if exc.error_type == NOT_FOUND_TYPE:
            raise HTTPException(404, exc.message) from None
        if exc.error_type == "SMSRawBadRequest":
            raise HTTPException(400, exc.message) from None
        raise HTTPException(exc.http_status, exc.message) from None


async def _read(op: str, **fields: Any) -> Any:
    return await _run(QUERY_WORKFLOW, {"op": op, **{k: v for k, v in fields.items() if v is not None}}, timeout=READ_SECONDS)


def register_sms_routes(app: FastAPI) -> None:
    """Mount /v1/sms/*; errors take the /v1 {error, detail} shape (server/api/errors.py)."""

    @app.get("/v1/sms/sources", tags=["sms"], summary="SMS backups in B2")
    async def list_sources() -> Any:
        """Backups: source_id, file_name, b2_address, size, message_count (null until the file's threads were listed once)."""
        return await _read("sources")

    @app.get("/v1/sms/sources/{source_id}/threads", tags=["sms"], summary="Threads of one backup")
    async def list_threads(source_id: str) -> Any:
        """Threads: thread_key, participants, names, sms, mms, first_date, last_date (unix seconds). The first call for a backup parses the file once."""
        return await _read("threads", source_id=source_id)

    @app.post("/v1/sms/runs", status_code=202, tags=["sms"], summary="Copy chosen threads to a new run (Send to Surreal)")
    async def start_run(body: RunRequest) -> Any:
        """Returns {run_id, status, counts, tables}. The copy runs on as workflow <run_id>; GET the run for status and final counts."""
        return await _run(START_WORKFLOW, body.model_dump(), timeout=START_SECONDS)

    @app.get("/v1/sms/runs", tags=["sms"], summary="Runs")
    async def list_runs(source_id: str | None = Query(default=None)) -> Any:
        """Runs, newest first: run_id, status, source, selected_threads, row_counts, created_at."""
        return await _read("runs", source_id=source_id)

    @app.get("/v1/sms/runs/{run_id}", tags=["sms"], summary="One run")
    async def get_run(run_id: str) -> Any:
        """The run row: status (running, completed, failed), error, source, selected_threads, threads, row_counts, tables, attachment_backend."""
        return await _read("run", run_id=run_id)

    @app.get("/v1/sms/runs/{run_id}/messages", tags=["sms"], summary="The run's raw rows")
    async def run_messages(run_id: str, cursor: int = Query(default=0, ge=0), limit: int = Query(default=200, ge=1, le=1000)) -> Any:
        """SBV's own message fields as stored, in index order; idx is the row's index. next_cursor is null on the last page."""
        return await _read("messages", run_id=run_id, cursor=cursor, limit=limit)

    @app.get("/v1/sms/runs/{run_id}/attachments", tags=["sms"], summary="The run's attachments")
    async def run_attachments(run_id: str) -> Any:
        """Attachment rows: index, message_index, file_name, mime_type, byte_count, link (the content URL)."""
        return await _read("attachments", run_id=run_id)

    @app.get("/v1/sms/runs/{run_id}/attachments/{index}/content", tags=["sms"], summary="One attachment's file",
             response_class=RedirectResponse, status_code=307)
    async def attachment_content(run_id: str, index: int) -> RedirectResponse:
        """A 307 to a time-limited B2 link that serves the file with its MIME type; img, video and downloads follow it."""
        answer = await _read("attachment_link", run_id=run_id, index=index)
        return RedirectResponse(answer["url"], status_code=307)
