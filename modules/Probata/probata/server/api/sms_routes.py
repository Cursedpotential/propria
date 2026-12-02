"""SMS raw copy operations on the platform API: list backups and threads, copy chosen threads to a new run, read a run back.

Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21).
Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C): backups come from B2. Runs, rows and attachment
files come from the configured analysis database. The DuckDB ELT service recovers the B2 backup with lxml,
then reads its thread fields with Webbed. The API applies SBV's thread key (server/api/sms_threads.py). The copy uses
``sms_raw_start_workflow`` under the run id to parse only chosen threads. Names and bounds come from the worker's
``modules/engine/smsraw/names.json``.
Contract: modules/Probata/probata/docs/contracts/sms-raw-copy.md. Errors come back as ``{"error", "detail"}``.

Settings (Coolify shared variables): SURREAL_ANALYSIS_URL, SURREAL_ANALYSIS_USER, SURREAL_ANALYSIS_PASSWORD,
SURREAL_ANALYSIS_NS, SURREAL_ANALYSIS_DB; SOURCE_BUCKET,
SMSRAW_SOURCE_PREFIX, SMSRAW_OWN_LINES, B2_S3_ENDPOINT, B2_REGION, B2_KEY_ID, B2_APPLICATION_KEY; SMSRAW_COPY_SECONDS;
PROPRIA_DUCKDB_ELT_URL and PROPRIA_DUCKDB_ELT_TOKEN_FILE (duckdb-elt).
"""

from __future__ import annotations

import base64
import json
import os
import re
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

import httpx
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from server.api.sms_threads import thread_rows
from server.temporal_bridge import BridgeError, execute

NAMES = json.loads((Path(__file__).resolve().parents[2] / "modules" / "engine" / "smsraw" / "names.json").read_text())
RUN_ID = re.compile(r"^run_[0-9a-f]{12}$")
BACKUP_NAME = re.compile(r"(^|/)sms-[0-9]+\.xml$")


class RunRequest(BaseModel):
    """Which backup and threads to copy, and the Cell that receives attachments."""

    model_config = ConfigDict(extra="forbid")
    source_id: str = Field(min_length=1)
    thread_keys: list[str] = Field(min_length=1)
    cell_id: str = Field(pattern=r"^ctr_[0-9a-f]+$")


def _setting(name: str) -> str:
    value = (os.environ.get(name) or "").strip()
    if not value:
        raise HTTPException(503, f"{name} is not set on the platform API")
    return value


def _run_id(run_id: str) -> str:
    if not RUN_ID.match(run_id):
        raise HTTPException(404, f"no run {run_id}")
    return run_id


async def _sql(query: str) -> list[Any]:
    """Run SurrealQL against the configured analysis database over HTTP."""
    url = _analysis_url()
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{url}/sql", content=query,
                auth=(_setting("SURREAL_ANALYSIS_USER"), _setting("SURREAL_ANALYSIS_PASSWORD")),
                headers={"Accept": "application/json", "Surreal-NS": _setting("SURREAL_ANALYSIS_NS"),
                         "Surreal-DB": _setting("SURREAL_ANALYSIS_DB")})
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"SurrealDB analysis database unreachable: {exc}") from None
    try:
        statements = response.json()
    except ValueError:
        raise HTTPException(502, f"SurrealDB {response.status_code}: {response.text[:200]}") from None
    out = []
    for statement in statements:
        if statement.get("status") != "OK":
            raise HTTPException(502, f"SurrealDB: {str(statement.get('result'))[:300]}")
        out.append(statement.get("result"))
    return out


def _analysis_url() -> str:
    url = urlparse(_setting("SURREAL_ANALYSIS_URL"))
    scheme = {"ws": "http", "wss": "https"}.get(url.scheme, url.scheme)
    return f"{scheme}://{url.netloc}"


def _b2() -> Any:
    import boto3

    return boto3.client("s3", endpoint_url=_setting("B2_S3_ENDPOINT"), region_name=_setting("B2_REGION"),
                        aws_access_key_id=_setting("B2_KEY_ID"), aws_secret_access_key=_setting("B2_APPLICATION_KEY"))


def _sources() -> list[dict[str, Any]]:
    bucket, prefix = _setting("SOURCE_BUCKET"), _setting("SMSRAW_SOURCE_PREFIX")
    items = []
    for page in _b2().get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if BACKUP_NAME.search(key):
                items.append({"source_id": base64.urlsafe_b64encode(key.encode()).decode().rstrip("="),
                              "file_name": key.rsplit("/", 1)[-1], "b2_address": f"b2:{bucket}/{key}", "size": obj["Size"]})
    return sorted(items, key=lambda item: item["b2_address"])


def _source_key(source_id: str) -> str:
    """The B2 key behind a source_id (base64url of the key); anything that is not an SMS backup is not found."""
    try:
        key = base64.b64decode(source_id + "=" * (-len(source_id) % 4), altchars=b"-_", validate=True).decode()
    except ValueError:
        raise HTTPException(404, f"no source {source_id}") from None
    if not BACKUP_NAME.search(key) or not key.startswith(_setting("SMSRAW_SOURCE_PREFIX")):
        raise HTTPException(404, f"no source {source_id}")
    return key


async def _threads(source_id: str) -> list[dict[str, Any]]:
    """Group the recovered DuckDB thread rows by the SBV key used to copy threads."""
    key, bucket = _source_key(source_id), _setting("SOURCE_BUCKET")
    try:
        head = await run_in_threadpool(_b2().head_object, Bucket=bucket, Key=key)
    except ClientError as exc:
        if exc.response["ResponseMetadata"]["HTTPStatusCode"] == 404:
            raise HTTPException(404, f"no source {source_id}") from None
        raise HTTPException(502, "B2 could not read the SMS backup") from exc
    except BotoCoreError as exc:
        raise HTTPException(502, "B2 could not read the SMS backup") from exc
    try:
        token = Path(_setting("PROPRIA_DUCKDB_ELT_TOKEN_FILE")).read_text().strip()
    except OSError as exc:
        raise HTTPException(503, "duckdb-elt token file is unavailable") from exc
    headers = {"Authorization": f"Bearer {token}", "X-Propria-Template": "sms_xml_threads",
               "X-Propria-Source-Mode": "locator", "X-Propria-Source-Locator": f"b2://{bucket}/{key}",
               "X-Propria-Source-Size": str(head["ContentLength"])}
    groups, complete = [], None
    try:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("POST", _setting("PROPRIA_DUCKDB_ELT_URL").rstrip("/") + "/extract", headers=headers) as response:
                if response.status_code >= 400:
                    raise HTTPException(502, f"duckdb-elt {response.status_code}: {(await response.aread())[:300]!r}")
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    row = json.loads(line)
                    if "record" in row:
                        groups.append((json.loads(row["record"]["stored_bytes"]), json.loads(row["record"]["native_fields"])))
                    else:
                        complete = row
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"duckdb-elt unreachable: {exc}") from None
    except (ValueError, KeyError) as exc:
        raise HTTPException(502, "duckdb-elt returned an invalid SMS thread result") from exc
    if not complete or not complete.get("complete"):
        raise HTTPException(502, f"duckdb-elt did not finish the thread list: {complete}")
    own = {line.strip() for line in _setting("SMSRAW_OWN_LINES").split(",") if line.strip()}
    return thread_rows(groups, own)


async def _workflow(name: str, argument: Any, *extra: Any, timeout: float) -> Any:
    """Run one SMS workflow to its answer; an unknown source answers 404."""
    try:
        answer = await execute(name, argument, f"sms-raw-{uuid.uuid4().hex}", timeout=timeout, args=extra)
    except BridgeError as exc:
        if exc.error_type == NAMES["not_found_type"]:
            raise HTTPException(404, exc.message) from None
        raise HTTPException(exc.http_status, exc.message) from None
    if isinstance(answer, (bytes, bytearray)):
        answer = answer.decode()
    return json.loads(answer) if isinstance(answer, str) else answer


def register_sms_routes(app: FastAPI) -> None:
    """Mount /v1/sms/*; errors take the /v1 {error, detail} shape (server/api/errors.py)."""

    @app.get("/v1/sms/sources", tags=["sms"], summary="SMS backups in B2")
    async def list_sources() -> Any:
        """Backups: source_id, file_name, b2_address, size."""
        return {"items": await run_in_threadpool(_sources)}

    @app.get("/v1/sms/sources/{source_id}/threads", tags=["sms"], summary="Threads of one backup")
    async def list_threads(source_id: str) -> Any:
        """List SMS and MMS threads from a recovered B2 backup, largest first."""
        return {"items": await _threads(source_id)}

    @app.post("/v1/sms/runs", status_code=202, tags=["sms"], summary="Copy chosen threads to a new run (Send to Surreal)")
    async def start_run(body: RunRequest) -> Any:
        """Returns {run_id, status, counts, tables}. The copy runs on as workflow <run_id>; GET the run for status and final counts."""
        return await _workflow(NAMES["start_workflow"], body.model_dump(), int(_setting("SMSRAW_COPY_SECONDS")),
                               timeout=float(NAMES["prepare_seconds"]))

    @app.get("/v1/sms/runs", tags=["sms"], summary="Runs")
    async def list_runs(source_id: str | None = Query(default=None)) -> Any:
        """Runs, newest first: run_id, status, source, selected_threads, row_counts, created_at."""
        where = ""
        if source_id:
            key = base64.urlsafe_b64decode(source_id + "=" * (-len(source_id) % 4)).decode(errors="replace")
            where = f" WHERE source_b2_address = {json.dumps('b2:' + _setting('SOURCE_BUCKET') + '/' + key)}"
        return {"items": (await _sql(f"SELECT * OMIT id FROM run{where} ORDER BY created_at DESC;"))[0]}

    @app.get("/v1/sms/runs/{run_id}", tags=["sms"], summary="One run")
    async def get_run(run_id: str) -> Any:
        """The run row: status (running, completed, failed), error, source, selected_threads, threads, row_counts, tables."""
        rows = (await _sql(f"SELECT * OMIT id FROM run WHERE run_id = {json.dumps(_run_id(run_id))};"))[0]
        if not rows:
            raise HTTPException(404, f"no run {run_id}")
        return rows[0]

    @app.get("/v1/sms/runs/{run_id}/messages", tags=["sms"], summary="The run's raw rows")
    async def run_messages(run_id: str, cursor: int = Query(default=0, ge=0), limit: int = Query(default=200, ge=1, le=1000)) -> Any:
        """SBV's own message fields as stored, in index order; idx is the row's index. next_cursor is null on the last page."""
        rows = (await _sql(f"SELECT record::id(id) AS idx, * OMIT id FROM {_run_id(run_id)} "
                           f"WHERE record::id(id) > {cursor} ORDER BY idx LIMIT {limit};"))[0]
        return {"items": rows, "next_cursor": rows[-1]["idx"] if len(rows) == limit else None}

    async def _attachments(run_id: str) -> list[dict[str, Any]]:
        run = _run_id(run_id)
        return (await _sql(
            f"SELECT record::id(id) AS index, original_name AS file_name, mime_type, byte_count, bucket_file AS link, "
            f"(SELECT VALUE record::id(id) FROM {run}_import_records WHERE seq = $parent.record_seq LIMIT 1)[0] AS message_index "
            f"FROM {run}_import_attachments ORDER BY index;"))[0]

    @app.get("/v1/sms/runs/{run_id}/attachments", tags=["sms"], summary="The run's attachments")
    async def run_attachments(run_id: str) -> Any:
        """Attachment rows and their native Cell bucket file pointers."""
        return {"items": await _attachments(run_id)}

    @app.get("/v1/sms/runs/{run_id}/attachments/{index}/content", tags=["sms"], summary="One attachment's file")
    async def attachment_content(run_id: str, index: int) -> StreamingResponse:
        """Stream the attachment through its native Cell bucket file pointer."""
        run = _run_id(run_id)
        rows = (await _sql(
            f"SELECT original_name AS file_name, mime_type, "
            f"file::bucket(bucket_file) AS bucket, file::key(bucket_file) AS key "
            f"FROM {run}_import_attachments "
            f"WHERE id = type::record('{run}_import_attachments', {index}) AND bucket_file != NONE;"))[0]
        if not rows:
            raise HTTPException(404, f"no attachment {index} in {run_id}")
        row = rows[0]
        namespace = quote(_setting("SURREAL_ANALYSIS_NS"), safe="")
        database = quote(_setting("SURREAL_ANALYSIS_DB"), safe="")
        bucket = quote(row["bucket"], safe="")
        key = quote(row["key"].lstrip("/"), safe="/")
        url = f"{_analysis_url()}/ns/{namespace}/db/{database}/bucket/{bucket}/{key}"
        auth = (_setting("SURREAL_ANALYSIS_USER"), _setting("SURREAL_ANALYSIS_PASSWORD"))
        client = httpx.AsyncClient(auth=auth, timeout=None)
        try:
            response = await client.send(client.build_request("GET", url), stream=True)
        except httpx.HTTPError as exc:
            await client.aclose()
            raise HTTPException(502, "SurrealDB could not read the attachment") from exc
        if not response.is_success:
            await response.aclose()
            await client.aclose()
            if response.status_code == 404:
                raise HTTPException(404, f"no attachment {index} in {run_id}")
            raise HTTPException(502, "SurrealDB could not read the attachment")

        async def content():
            try:
                async for chunk in response.aiter_bytes():
                    yield chunk
            finally:
                await response.aclose()
                await client.aclose()

        return StreamingResponse(
            content(), media_type=row.get("mime_type") or "application/octet-stream",
            headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(str(row.get('file_name') or index))}"},
        )
