"""SMS raw copy operations on the platform API: list backups and threads, copy chosen threads to a new run, read a run back.

Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21).

One operation each; the Workbench, agents and MCP all call these. The work runs in the engine (``/reference-import/sms/*`` on the
Proffer starter, ``PROFFER_STARTER_URL``): SBV copies the chosen threads into new tables of SurrealDB ``analysis/raw`` named after
the run, and attachments live in B2 beside the source file. Nothing here waits on a device, holder, P1 or review.
Errors come back as ``{"error", "detail"}``.
"""

from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field


class RunRequest(BaseModel):
    """Which backup and which threads to copy."""

    model_config = ConfigDict(extra="forbid")
    source_id: str = Field(min_length=1)
    thread_keys: list[str] = Field(min_length=1)


def _base() -> str:
    url = os.environ.get("PROFFER_STARTER_URL", "").strip().rstrip("/")
    if not url:
        raise HTTPException(503, "PROFFER_STARTER_URL is not set; the SMS raw copy cannot reach the engine")
    return url + "/reference-import/sms"


async def _call(method: str, path: str, *, json_body: Any = None, params: dict[str, Any] | None = None, timeout: float = 900.0) -> Any:
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.request(method, _base() + path, json=json_body, params=params)
    except httpx.HTTPError as error:
        raise HTTPException(502, f"engine unreachable: {error}") from error
    if response.status_code >= 400:
        try:
            detail = response.json().get("error") or response.text
        except ValueError:
            detail = response.text
        raise HTTPException(response.status_code, str(detail)[:500])
    return response.json()


def register_sms_routes(app: FastAPI) -> None:
    """Mount /v1/sms/* and the {error, detail} error shape for them."""

    @app.exception_handler(HTTPException)
    async def _http_error(request: Request, error: HTTPException):  # noqa: ANN202
        if not request.url.path.startswith("/v1/sms"):
            from fastapi.exception_handlers import http_exception_handler

            return await http_exception_handler(request, error)
        return JSONResponse({"error": "sms_raw_error", "detail": str(error.detail)}, status_code=error.status_code)

    @app.get("/v1/sms/sources", tags=["sms"], summary="SMS backups in B2")
    async def list_sources() -> Any:
        """Backups: source_id, file_name, b2_address, size, message_count (null until the file's threads were listed once)."""
        return await _call("GET", "/sources")

    @app.get("/v1/sms/sources/{source_id}/threads", tags=["sms"], summary="Threads of one backup")
    async def list_threads(source_id: str) -> Any:
        """Threads: thread_key, participants, names, sms, mms, first_date, last_date (unix seconds). The first call for a backup parses the file once."""
        return await _call("GET", f"/sources/{source_id}/threads", timeout=1800.0)

    @app.post("/v1/sms/runs", status_code=202, tags=["sms"], summary="Copy chosen threads to a new run (Send to Surreal)")
    async def start_run(body: RunRequest) -> Any:
        """Returns {run_id, status, counts, tables}. The copy runs in the background; GET the run for status and final counts."""
        return await _call("POST", "/runs", json_body=body.model_dump())

    @app.get("/v1/sms/runs", tags=["sms"], summary="Runs")
    async def list_runs(source_id: str | None = Query(default=None)) -> Any:
        """Runs, newest first: run_id, status, source, selected_threads, row_counts, created_at."""
        return await _call("GET", "/runs", params={"source_id": source_id} if source_id else None)

    @app.get("/v1/sms/runs/{run_id}", tags=["sms"], summary="One run")
    async def get_run(run_id: str) -> Any:
        """The run row: status (running, completed, failed), error, source, selected_threads, threads, row_counts, tables, attachment_backend."""
        return await _call("GET", f"/runs/{run_id}")

    @app.get("/v1/sms/runs/{run_id}/messages", tags=["sms"], summary="The run's raw rows")
    async def run_messages(run_id: str, cursor: int = Query(default=0, ge=0), limit: int = Query(default=200, ge=1, le=1000)) -> Any:
        """SBV's own message fields as stored, in index order; idx is the row's index. next_cursor is null on the last page."""
        return await _call("GET", f"/runs/{run_id}/messages", params={"cursor": cursor, "limit": limit})

    @app.get("/v1/sms/runs/{run_id}/attachments", tags=["sms"], summary="The run's attachments")
    async def run_attachments(run_id: str) -> Any:
        """Attachment rows: index, message_index, file_name, mime_type, byte_count, link (the content URL)."""
        return await _call("GET", f"/runs/{run_id}/attachments")

    @app.get("/v1/sms/runs/{run_id}/attachments/{index}/content", tags=["sms"], summary="One attachment's file")
    async def attachment_content(run_id: str, index: int) -> StreamingResponse:
        """The file stream, for img, video and downloads."""
        client = httpx.AsyncClient(timeout=300.0)
        try:
            request = client.build_request("GET", f"{_base()}/runs/{run_id}/attachments/{index}/content")
            upstream = await client.send(request, stream=True)
        except httpx.HTTPError as error:
            await client.aclose()
            raise HTTPException(502, f"engine unreachable: {error}") from error
        if upstream.status_code >= 400:
            await upstream.aclose()
            await client.aclose()
            raise HTTPException(upstream.status_code, "attachment not available")

        async def body():  # noqa: ANN202
            try:
                async for chunk in upstream.aiter_bytes():
                    yield chunk
            finally:
                await upstream.aclose()
                await client.aclose()

        headers = {k: v for k, v in upstream.headers.items() if k.lower() in {"content-type", "content-disposition"}}
        return StreamingResponse(body(), headers=headers)
