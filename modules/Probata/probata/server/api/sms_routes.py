"""SMS raw copy operations on the platform API: list backups and threads, copy chosen threads to a new run, read a run back.

Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21).
Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C): backups come from B2. Runs, rows and attachment
files come from the configured analysis database.
Byline: Claude Code · Fable 5.2 · 2026-12-03 (Stele TASK-21; Matt 2026-12-02 19:01 "we use sql light as rthe cache",
2026-12-03 02:36): Process has the worker's SBV read a backup once into its SQLite cache and write the thread list to the
package's ``.PACK/threads.json``; the thread list is that file. No repair and no DuckDB in this flow. The copy puts every
selected thread into the run's one raw table. Names and bounds come from the worker's ``modules/engine/smsraw/names.json``.
Contract: modules/Probata/probata/docs/contracts/sms-raw-copy.md. Errors come back as ``{"error", "detail"}``.

Settings (Coolify shared variables): SURREAL_ANALYSIS_URL, SURREAL_ANALYSIS_USER, SURREAL_ANALYSIS_PASSWORD,
SURREAL_ANALYSIS_NS, SURREAL_ANALYSIS_DB; SOURCE_BUCKET,
SMSRAW_SOURCE_PREFIX, B2_S3_ENDPOINT, B2_REGION, B2_KEY_ID, B2_APPLICATION_KEY; SMSRAW_COPY_SECONDS.
"""

from __future__ import annotations

import base64
import json
import os
import re
import uuid
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote, urlparse

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from server.temporal_bridge import BridgeError, execute

NAMES = json.loads((Path(__file__).resolve().parents[2] / "modules" / "engine" / "smsraw" / "names.json").read_text())
RAW_TABLE = NAMES["raw_table"]
RAW_TABLES = {RAW_TABLE, *NAMES["holder_raw_tables"].values()}
HOLDER_BY_CELL = {"sms": "matt", "katrina_data": "katrina"}
RUN_ID = re.compile(r"^run_[0-9a-f]{12}$")
BACKUP_NAME = re.compile(r"(^|/)sms-[0-9]+\.xml$")


class RunRequest(BaseModel):
    """Which backup and threads to copy, and the Cell that receives attachments."""

    model_config = ConfigDict(extra="forbid")
    source_id: str = Field(min_length=1)
    thread_keys: list[str] = Field(min_length=1)
    cell_id: str = Field(pattern=r"^ctr_[0-9a-f]+$")


class ProcessRequest(BaseModel):
    """Optional phone lines belonging to the device that produced this backup."""

    model_config = ConfigDict(extra="forbid")
    own_lines: list[str]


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
            if _is_original_backup(key):
                items.append({"source_id": base64.urlsafe_b64encode(key.encode()).decode().rstrip("="),
                              "file_name": key.rsplit("/", 1)[-1], "b2_address": f"b2:{bucket}/{key}", "size": obj["Size"]})
    return sorted(items, key=lambda item: item["b2_address"])


def _is_original_backup(key: str) -> bool:
    parts = key.split("/")
    return bool(BACKUP_NAME.search(key)) and all(part not in {"", ".", "..", "repaired"} for part in parts)


def _source_key(source_id: str) -> str:
    """The B2 key behind a source_id (base64url of the key); anything that is not an SMS backup is not found."""
    try:
        key = base64.b64decode(source_id + "=" * (-len(source_id) % 4), altchars=b"-_", validate=True).decode()
    except ValueError:
        raise HTTPException(404, f"no source {source_id}") from None
    if not _is_original_backup(key) or not key.startswith(_setting("SMSRAW_SOURCE_PREFIX")):
        raise HTTPException(404, f"no source {source_id}")
    return key


async def _placed_source(placement: Any, bucket: str, key: str) -> tuple[str, str, str, int]:
    """Resolve the exact key through the current committed Studio placement."""
    from propria_containerkit.listing import HOME_ROOT

    placement.store()
    base = f"{HOME_ROOT}/"
    if not key.startswith(base):
        raise HTTPException(409, "The SMS source has no Cell placement")
    home, _, relative = key.removeprefix(base).partition("/")
    if "/" not in relative:
        raise HTTPException(409, "The SMS source has no Package placement")
    roots = await run_in_threadpool(
        placement.workspace._query,
        "SELECT VALUE unit_id FROM cs_container WHERE record_kind = 'working' "
        "AND (payload.home_folder = $home OR ((payload.home_folder ?? '') = '' AND unit_id = $home));",
        {"home": home},
    )
    if len(roots) != 1:
        raise HTTPException(409, "The SMS source does not resolve to a unique stored Cell home")
    cell_id = roots[0]
    after = ""
    while True:
        status = await placement.placement_status(container_id=cell_id, after=after)
        if status["home"]["prefix"] != f"{base}{home}/":
            raise HTTPException(409, "The SMS source is outside the current Cell home")
        for member in status["files"]:
            location = member["location"]
            if (member["placed"] and member["package_id"] and location["bucket"] == bucket
                    and location["key"] == key and location["version"]):
                return cell_id, status["home"]["prefix"], location["version"], location["size"]
        after = status.get("next_cursor")
        if not after:
            raise HTTPException(409, "The SMS source has no current pinned Package placement")


def _bucket_url(cell_id: str, key: str) -> str:
    namespace = quote(_setting("SURREAL_ANALYSIS_NS"), safe="")
    database = quote(_setting("SURREAL_ANALYSIS_DB"), safe="")
    return f"{_analysis_url()}/ns/{namespace}/db/{database}/bucket/{quote(cell_id, safe='')}/{quote(key, safe='/')}"


async def _pinned(app: FastAPI, source_id: str) -> tuple[str, str, str, int]:
    """The Cell that holds a backup, its key inside that Cell's bucket, and the exact B2 version and size Studio placed."""
    key, bucket = _source_key(source_id), _setting("SOURCE_BUCKET")
    studio = getattr(app.state, "container_studio", None)
    placement = getattr(studio.app.state, "placement_service", None) if studio is not None else None
    if placement is None:
        raise HTTPException(503, "Studio placement is unavailable")
    cell_id, home_prefix, version, size = await _placed_source(placement, bucket, key)
    if not re.fullmatch(r"ctr_[0-9a-f]+", cell_id):
        raise HTTPException(409, "The SMS source has an invalid Cell bucket")
    database = (await _sql("INFO FOR DB;"))[0]
    definition = database.get("buckets", {}).get(cell_id, "")
    backend = f"global://{home_prefix.rstrip('/')}"
    if not re.search(rf"""\bBACKEND\s+(['"]){re.escape(backend)}\1(?:\s|$)""", definition):
        raise HTTPException(409, "The native Cell bucket does not match the stored Studio home")
    inside = key.removeprefix(home_prefix)
    # A repaired backup keeps its name: the package's repair record says which version of that name is the repaired
    # file, and that is the one every later step reads (Matt 2026-12-03 15:12: "the run should naturally use the
    # repaired copy"). Studio's own record still names the original version, which stays in B2.
    record = await _pack_json(cell_id, _pack_key(inside, "repair.json"))
    if record and record["original"]["version"] == version:
        return cell_id, inside, record["repaired"]["version"], record["repaired"]["size"]
    return cell_id, inside, version, size


def _pack_key(inside: str, name: str) -> str:
    return str(PurePosixPath(inside).parent / ".PACK" / name)


async def _pack_json(cell_id: str, key: str, document: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Read one of a package's .PACK JSON files (None when it is not there), or write it when a document is given."""
    auth = (_setting("SURREAL_ANALYSIS_USER"), _setting("SURREAL_ANALYSIS_PASSWORD"))
    try:
        async with httpx.AsyncClient(auth=auth, timeout=60) as client:
            if document is None:
                response = await client.get(_bucket_url(cell_id, key))
            else:
                response = await client.put(_bucket_url(cell_id, key), content=json.dumps(document, indent=1).encode(),
                                            headers={"Content-Type": "application/json"})
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"SurrealDB could not reach {key}") from exc
    if document is None and response.status_code == 404:
        return None
    if not response.is_success:
        raise HTTPException(502, f"SurrealDB {response.status_code} on {key}")
    return response.json() if document is None else document


async def _lint(app: FastAPI, source_id: str) -> dict[str, Any]:
    """Lint one placed backup (its exact placed version) and store the result as <package>/.PACK/lint.json."""
    import time
    from contextlib import closing
    from datetime import datetime, timezone

    from botocore.exceptions import BotoCoreError, ClientError

    from server.tools.repair.sms_backup import lint_backup

    cell_id, inside, version, size = await _pinned(app, source_id)
    key, bucket = _source_key(source_id), _setting("SOURCE_BUCKET")

    def check() -> dict[str, Any]:
        with closing(_b2()) as b2:
            original = b2.get_object(Bucket=bucket, Key=key, VersionId=version)
            with closing(original["Body"]) as source:
                if original.get("VersionId") != version or original["ContentLength"] != size:
                    raise HTTPException(409, "The B2 read differs from the placed version of this backup")
                return lint_backup(source)

    started = time.monotonic()
    try:
        result = await run_in_threadpool(check)
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(502, "B2 could not read the backup") from exc
    document = {"schema": "propria.lint/v1", "file": PurePosixPath(inside).name, "format": "smsbackuprestore-xml",
                "b2_address": f"b2:{bucket}/{key}", "b2_version_id": version, "size": size,
                "checker": "lxml strict parse (libxml2), huge values allowed", "seconds": round(time.monotonic() - started, 1),
                "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")} | result
    return await _pack_json(cell_id, _pack_key(inside, "lint.json"), document)


async def _stored_lint(app: FastAPI, source_id: str) -> dict[str, Any]:
    """The stored lint result of a backup; 409 when it has not been linted, or was linted at another file version."""
    cell_id, inside, version, _size = await _pinned(app, source_id)
    document = await _pack_json(cell_id, _pack_key(inside, "lint.json"))
    if document is None:
        raise HTTPException(409, "This backup has not been linted yet: POST /v1/sms/sources/{source_id}/lint")
    if document.get("b2_version_id") != version:
        raise HTTPException(409, "The stored lint result is for another version of this backup: lint it again")
    return document


async def _thread_index(source_id: str, cell_id: str, inside: str, version: str) -> dict[str, Any] | None:
    """Read the grouping metadata only when it belongs to the current exact backup."""
    document = await _pack_json(cell_id, _pack_key(inside, "threads.json"))
    source = f"b2:{_setting('SOURCE_BUCKET')}/{_source_key(source_id)}@{version}"
    if document is not None and document.get("source") == source:
        return document
    return None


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
        """Threads of a processed backup, largest first: thread_key, names, participants, messages, sms, mms, attachments, dates."""
        cell_id, inside, version, _size = await _pinned(app, source_id)
        index = await _thread_index(source_id, cell_id, inside, version)
        if index is None:
            raise HTTPException(409, "Process this exact backup version before reading its threads")
        return {"items": index["threads"]}

    @app.post("/v1/sms/sources/{source_id}/lint", tags=["sms"], summary="Lint one backup: is it well-formed XML")
    async def lint_source(source_id: str) -> Any:
        """One strict read of the placed backup. Stores and returns <package>/.PACK/lint.json: ok, or the first error with its line and column. Repairs nothing."""
        return await _lint(app, source_id)

    @app.get("/v1/sms/sources/{source_id}/lint", tags=["sms"], summary="The stored lint result of one backup")
    async def get_lint(source_id: str) -> Any:
        """The lint result stored with the package, for the backup's current placed version."""
        return await _stored_lint(app, source_id)

    @app.post("/v1/sms/sources/{source_id}/repair", tags=["sms"], summary="Repair one backup that failed its lint")
    async def repair_source(source_id: str) -> Any:
        """Only for a backup whose stored lint failed. Keeps the original beside it as <name>.bak, writes the repaired XML under the original name, lints it, and stores <package>/.PACK/repair.json: both versions and every problem the repair got past."""
        from contextlib import closing
        from datetime import datetime, timezone

        from botocore.exceptions import BotoCoreError, ClientError

        from server.tools.repair.sms_backup import RepairCollision, RepairFailure, repair_in_place

        cell_id, inside, version, size = await _pinned(app, source_id)
        key, bucket = _source_key(source_id), _setting("SOURCE_BUCKET")
        record_key = _pack_key(inside, "repair.json")
        record = await _pack_json(cell_id, record_key)
        if record and record["repaired"]["version"] == version:
            return record  # already repaired: the placed version is the repaired one
        lint = await _stored_lint(app, source_id)
        if lint["ok"]:
            raise HTTPException(409, "This backup passed its lint; there is nothing to repair")
        auth = (_setting("SURREAL_ANALYSIS_USER"), _setting("SURREAL_ANALYSIS_PASSWORD"))
        try:
            with closing(_b2()) as b2:
                result = await repair_in_place(b2, bucket=bucket, key=key, version=version, size=size,
                                               upload_url=_bucket_url(cell_id, inside), auth=auth)
        except RepairCollision as exc:
            raise HTTPException(409, str(exc)) from exc
        except (RepairFailure, BotoCoreError, ClientError, httpx.HTTPError) as exc:
            raise HTTPException(502, f"The repair did not finish: {exc}") from exc
        record = {"schema": "propria.repair/v1", "file": PurePosixPath(inside).name, "bucket": bucket,
                  "repaired_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "lint_before": {key_: lint[key_] for key_ in ("error", "records_before_error", "checked_at") if key_ in lint},
                  "problem_count": len(result["problems"])} | result
        await _pack_json(cell_id, record_key, record)
        record["lint_after"] = await _lint(app, source_id)  # the repaired file is now the placed version
        return await _pack_json(cell_id, record_key, record)

    @app.post("/v1/sms/sources/{source_id}/process", tags=["sms"], summary="Process one backup: cache it and list its threads")
    async def process_source(source_id: str, body: ProcessRequest | None = None) -> Any:
        """SBV reads the backup once into its cache and writes <package>/.PACK/threads.json. Returns {package, threads, thread_index}."""
        cell_id, inside, version, size = await _pinned(app, source_id)
        if body is None:
            index = await _thread_index(source_id, cell_id, inside, version)
            lines = (index or {}).get("own_lines") or []
        else:
            lines = body.own_lines
        request = {"source_id": source_id, "cell_id": cell_id, "source_b2_version_id": version,
                   "source_size": size, "own_lines": lines}
        return await _workflow(NAMES["process_workflow"], request,
                               timeout=float(NAMES["process_seconds"]))

    @app.post("/v1/sms/runs", status_code=202, tags=["sms"], summary="Copy chosen threads to a new run (Send to Surreal)")
    async def start_run(body: RunRequest) -> Any:
        """Returns {run_id, status, counts, tables}. The copy runs on as workflow <run_id>; GET the run for status and final counts."""
        cell_id, inside, version, size = await _pinned(app, body.source_id)
        if body.cell_id != cell_id:
            raise HTTPException(409, "The backup belongs to a different Cell")
        index = await _thread_index(body.source_id, cell_id, inside, version)
        if index is None:
            raise HTTPException(409, "Process this exact backup version before selecting threads to import")
        workspace = app.state.container_studio.workspace
        head = await run_in_threadpool(workspace.get_created_container, cell_id)
        if not head:
            raise HTTPException(409, "The backup's Cell no longer exists")
        request = body.model_dump() | {"source_b2_version_id": version, "source_size": size,
                                      "own_lines": index.get("own_lines") or []}
        holder = HOLDER_BY_CELL.get(head["label"])
        if holder:
            request["backup_holder"] = holder
        return await _workflow(NAMES["start_workflow"], request, int(_setting("SMSRAW_COPY_SECONDS")),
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

    async def run_raw_table(run_id: str) -> str:
        rows = (await _sql(f"SELECT tables FROM type::record('run', {json.dumps(run_id)});"))[0]
        tables = (rows[0].get("tables") if rows else None) or [RAW_TABLE]
        if not isinstance(tables, list) or len(tables) != 1 or not isinstance(tables[0], str) or tables[0] not in RAW_TABLES:
            raise HTTPException(409, "The SMS run has an unrecognized raw table")
        return tables[0]

    @app.get("/v1/sms/runs/{run_id}/messages", tags=["sms"], summary="The run's raw rows")
    async def run_messages(run_id: str, cursor: str = Query(default="", pattern=r"^[0-9a-f]*$"), limit: int = Query(default=200, ge=1, le=1000)) -> Any:
        """The run's raw rows with the original XML attributes, addresses and parts. next_cursor is null on the last page."""
        run = _run_id(run_id)
        table = await run_raw_table(run)
        rows = (await _sql(f"SELECT record::id(id) AS idx, * OMIT id FROM {table} "
                           f"WHERE runs CONTAINS {json.dumps(run)} AND record::id(id) > {json.dumps(cursor)} "
                           f"ORDER BY idx LIMIT {limit};"))[0]
        return {"items": rows, "next_cursor": rows[-1]["idx"] if len(rows) == limit else None}

    async def _attachments(run_id: str) -> list[dict[str, Any]]:
        """Every attachment of the run: the parts of its messages that carry a path; index counts them in message order from 1."""
        run = _run_id(run_id)
        table = await run_raw_table(run)
        # A picture sits in the package of the export that first brought its message (the row's `run`).
        rows = (await _sql(f"SELECT record::id(id) AS message, parts[WHERE path != NONE] AS files, "
                           f"type::record('run', run).cell_id AS cell_id, type::record('run', run).package_dir AS package_dir "
                           f"FROM {table} WHERE runs CONTAINS {json.dumps(run)} "
                           f"AND array::len(parts[WHERE path != NONE] ?? []) > 0 ORDER BY message;"))[0]
        items = []
        for row in rows:
            for part in row["files"]:
                items.append({"index": len(items) + 1, "message": row["message"],
                              "file_name": part.get("cl"), "mime_type": part.get("ct"), "byte_count": part.get("bytes"),
                              "path": part["path"],
                              "link": f"{row.get('cell_id')}:/{row.get('package_dir') or ''}{part['path']}"})
        return items

    @app.get("/v1/sms/runs/{run_id}/attachments", tags=["sms"], summary="The run's attachments")
    async def run_attachments(run_id: str) -> Any:
        """The run's attachments with where each file sits in the Cell (bucket:/key)."""
        return {"items": await _attachments(run_id)}

    @app.get("/v1/sms/runs/{run_id}/attachments/{index}/content", tags=["sms"], summary="One attachment's file")
    async def attachment_content(run_id: str, index: int) -> StreamingResponse:
        """Stream the attachment through its native Cell bucket file pointer."""
        rows = [item for item in await _attachments(run_id) if item["index"] == index and item["link"]]
        if not rows:
            raise HTTPException(404, f"no attachment {index} in {run_id}")
        row = rows[0]
        row["bucket"], _, row["key"] = row["link"].partition(":")
        url = _bucket_url(row["bucket"], row["key"].lstrip("/"))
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
