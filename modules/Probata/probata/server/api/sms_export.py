"""Selected-message print exports: a temporary SQLite DB built from the platform's own message tables.

The reader (``/sbv/``, built from ``modules/forks/sbv/frontend``) selects messages; this module snapshots
them into one SQLite file the print view reads back, the owner can pack for later, and the flush removes:

- ``POST   /v1/sms/exports``            — snapshot selected message ids, or one thread with an optional date range.
- ``GET    /v1/sms/exports/{id}``       — the saved export (meta + items) for the print preview.
- ``GET    /v1/sms/exports/{id}/pack``  — download the SQLite file.
- ``DELETE /v1/sms/exports/{id}``       — flush the SQLite file.

Every message is read through the same helpers the reader uses (``sms_routes._message_item`` /
``_message_sql`` / ``_timeline_items``), so sender names, counterpart addresses, attachment hrefs,
annotations and source references are identical to what the timeline shows. Attachment bytes are NOT
copied: the saved hrefs point at the existing ``/v1/sms/tables/{table}/attachments/...`` routes, so the
preview and print render straight from the placed packages. Files live under ``SMS_EXPORT_DIR`` (default
``/data/sms-exports``, the same persistent-volume pattern as ``LANCDB_PATH``) and are swept after
``SMS_EXPORT_TTL_SECONDS``.

Byline: OpenCode · GLM 5.3 · 2026-12-22 (Stele TASK-21; owner 2026-12-22: snapshot to SQLite, print
from it, pack for later, flush).
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from server.api.sms_routes import (
    EXPORT_MESSAGE_COLUMNS,
    EXPORT_MESSAGE_TABLES,
    MESSAGE_TABLES,
    NORMALIZED_MESSAGE_TABLE,
    NORMALIZED_TIMELINE_COLUMNS,
    RAW_MESSAGE_COLUMNS,
    _message_filters,
    _message_item,
    _message_notes,
    _message_sql,
    _message_table,
    _raw_conversation_names,
    _timeline_items,
)

EXPORT_ID = re.compile(r"^[0-9a-f]{32}$")
MAX_MESSAGES = 5000
DEFAULT_TTL_SECONDS = 7 * 24 * 3600


class ExportRequest(BaseModel):
    """Either selected message ids, or one or more threads with an optional date range."""

    model_config = ConfigDict(extra="forbid")
    table: str = Field(min_length=1)
    ids: list[str] = Field(default_factory=list)
    thread: str | None = Field(default=None, min_length=1, max_length=768)
    threads: list[str] = Field(default_factory=list)
    start: datetime | None = None
    end: datetime | None = None
    title: str = Field(default="", max_length=200)
    notes: str = Field(default="", max_length=8000)


def _export_dir() -> Path:
    directory = Path(os.environ.get("SMS_EXPORT_DIR") or "/data/sms-exports")
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _export_ttl() -> int:
    try:
        return max(3600, int(os.environ.get("SMS_EXPORT_TTL_SECONDS") or DEFAULT_TTL_SECONDS))
    except ValueError:
        return DEFAULT_TTL_SECONDS


def _export_path(export_id: str) -> Path:
    if not EXPORT_ID.match(export_id):
        raise HTTPException(404, "Export not found")
    path = _export_dir() / f"{export_id}.db"
    if not path.is_file():
        raise HTTPException(404, "Export not found")
    return path


def _sweep_old_exports() -> None:
    cutoff = time.time() - _export_ttl()
    for path in _export_dir().glob("*.db"):
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
        except OSError:
            pass


def _record_list(ids: list[str], table: str) -> str:
    """One type::record() literal per id, the same escaping _message_timeline uses."""
    for record in ids:
        if not record.startswith(f"{table}:"):
            raise HTTPException(404, "Message not found")
    return "[" + ", ".join(f"type::record({json.dumps(record, ensure_ascii=False)})" for record in ids) + "]"


def _raw_columns(table: str) -> str:
    """The export-table or raw-SMS column set, matching message_table_messages."""
    return EXPORT_MESSAGE_COLUMNS if table in EXPORT_MESSAGE_TABLES else RAW_MESSAGE_COLUMNS


async def _selected_items(body: ExportRequest) -> list[dict[str, Any]]:
    """The selected messages in the reader's own item shape, chronological order."""
    normalized = _message_table(body.table)
    columns = _raw_columns(body.table)
    filters = _message_filters(body.table, body.start, body.end, "")
    all_thread_keys: list[str] = []
    if body.thread:
        all_thread_keys.append(body.thread)
    all_thread_keys.extend(body.threads)

    if body.ids:
        if all_thread_keys:
            raise HTTPException(422, "Choose selected messages or a thread, not both")
        if len(body.ids) > MAX_MESSAGES:
            raise HTTPException(422, f"Select at most {MAX_MESSAGES} messages")
        records = _record_list(body.ids, body.table)
        if normalized:
            rows, = await _message_sql(
                f"SELECT {NORMALIZED_TIMELINE_COLUMNS} FROM "
                f"(SELECT id, date FROM message WHERE id IN {records} ORDER BY date, id).id ORDER BY date, id;"
            )
            items = _timeline_items(rows)
        else:
            rows, = await _message_sql(
                f"SELECT {columns}, thread_key AS window_thread FROM {body.table} "
                f"WHERE id IN {records} ORDER BY date_sort, id;"
            )
            items = [_message_item(body.table, row.get("window_thread") or "", row, normalized=False)["message"]
                     for row in rows]
        if len(items) != len(set(body.ids)):
            raise HTTPException(404, "Message not found")
    elif all_thread_keys:
        all_items: list[dict[str, Any]] = []
        for thread_key in all_thread_keys:
            if normalized:
                if not thread_key.startswith("thread:"):
                    raise HTTPException(404, "Conversation not found")
                predicate = " AND ".join([f"thread = type::record({json.dumps(thread_key, ensure_ascii=False)})", *filters])
            else:
                predicate = " AND ".join([f"thread_key = {json.dumps(thread_key, ensure_ascii=False)}", *filters])
            if normalized:
                rows, count = await _message_sql(
                    f"SELECT {NORMALIZED_TIMELINE_COLUMNS} FROM "
                    f"(SELECT id, date FROM message WHERE {predicate} ORDER BY date, id LIMIT {MAX_MESSAGES + 1}).id "
                    "ORDER BY date, id;",
                    f"SELECT VALUE count() FROM message WHERE {predicate} GROUP ALL;",
                )
                if count and count[0] > MAX_MESSAGES:
                    raise HTTPException(422, f"Select at most {MAX_MESSAGES} messages per thread")
                items = _timeline_items(rows)
            else:
                rows, = await _message_sql(
                    f"SELECT {columns}, thread_key AS window_thread FROM {body.table} "
                    f"WHERE {predicate} ORDER BY date_sort, id LIMIT {MAX_MESSAGES + 1};"
                )
                if len(rows) > MAX_MESSAGES:
                    raise HTTPException(422, f"Select at most {MAX_MESSAGES} messages per thread")
                items = [_message_item(body.table, row.get("window_thread") or "", row, normalized=False)["message"]
                         for row in rows]
            all_items.extend(items)
        all_items.sort(key=lambda x: (x.get("date") or "", x.get("id") or ""))
        items = all_items
    else:
        raise HTTPException(422, "Select messages or a conversation to export")
    marks = await _message_notes([item["id"] for item in items])
    for item in items:
        if item["id"] in marks:
            item["annotation"] = marks[item["id"]]
    return items


async def _thread_names(table: str, items: list[dict[str, Any]]) -> dict[str, str]:
    """One contact label per thread id (normalized) or thread key (raw)."""
    if table == NORMALIZED_MESSAGE_TABLE:
        threads = sorted({item["thread"] for item in items if item.get("thread")})
        if not threads:
            return {}
        keys = ", ".join(f"type::record({json.dumps(thread, ensure_ascii=False)})" for thread in threads)
        rows, = await _message_sql(
            f"SELECT id, conversation_key, counterparts.name AS names FROM thread WHERE id IN [{keys}];"
        )
        return {
            row["id"]: ", ".join(dict.fromkeys(name for name in row.get("names") or [] if name))
            or row.get("conversation_key") or "Conversation"
            for row in rows
        }
    addresses = sorted({",".join(part for part in item["addresses"] if isinstance(part, str))
                         for item in items if item.get("addresses")})
    return await _raw_conversation_names(table, addresses) if addresses else {}


def _message_thread(item: dict[str, Any]) -> str | None:
    if item.get("thread"):
        return item["thread"]
    addresses = [part for part in (item.get("addresses") or []) if isinstance(part, str)]
    return ",".join(addresses) or None


def _write_export(path: Path, body: ExportRequest, items: list[dict[str, Any]], names: dict[str, str]) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);"
            "CREATE TABLE messages (seq INTEGER PRIMARY KEY, id TEXT NOT NULL, thread TEXT, date TEXT,"
            " direction TEXT, sender TEXT, contact_name TEXT, addresses TEXT, body TEXT, source TEXT,"
            " annotation TEXT, item_json TEXT NOT NULL);"
            "CREATE TABLE attachments (message_id TEXT NOT NULL, media_id TEXT, mime TEXT, name TEXT,"
            " streamable INTEGER, href TEXT);"
        )
        meta = {
            "export_id": path.stem,
            "created_at": datetime.now(UTC).isoformat(),
            "table": body.table,
            "table_label": MESSAGE_TABLES.get(body.table, (body.table, ""))[0],
            "title": body.title.strip() or "Selected messages",
            "notes": body.notes.strip(),
            "message_count": str(len(items)),
        }
        connection.executemany("INSERT INTO meta VALUES (?, ?);", meta.items())
        for seq, item in enumerate(items):
            thread = _message_thread(item)
            addresses = [part for part in (item.get("addresses") or []) if isinstance(part, str)]
            source = item.get("source") or {}
            connection.execute(
                "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (seq, item["id"], thread, item.get("date"), item.get("direction"), item.get("sender"),
                 names.get(thread or ""), json.dumps(addresses, ensure_ascii=False), item.get("body"),
                 json.dumps(source, ensure_ascii=False) if source else None,
                 json.dumps(item["annotation"], ensure_ascii=False) if item.get("annotation") else None,
                 json.dumps(item, ensure_ascii=False)),
            )
            for attachment in item.get("attachments") or []:
                connection.execute(
                    "INSERT INTO attachments VALUES (?, ?, ?, ?, ?, ?);",
                    (item["id"], attachment.get("media_id"), attachment.get("mime"),
                     attachment.get("original_name"), 1 if attachment.get("streamable") else 0,
                     attachment.get("href")),
                )
        connection.commit()
    finally:
        connection.close()


def _read_export(path: Path) -> dict[str, Any]:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        meta = dict(connection.execute("SELECT key, value FROM meta;").fetchall())
        rows = connection.execute("SELECT item_json FROM messages ORDER BY seq;").fetchall()
        attachment_count, = connection.execute("SELECT count() FROM attachments;").fetchone()
    finally:
        connection.close()
    meta["attachment_count"] = attachment_count
    meta["items"] = [json.loads(row[0]) for row in rows]
    return meta


def register_sms_export_routes(app: FastAPI) -> None:
    @app.post("/v1/sms/exports", tags=["sms"], summary="Snapshot selected messages for printing")
    async def create_export(body: ExportRequest) -> dict:
        _sweep_old_exports()
        items = await _selected_items(body)
        if not items:
            raise HTTPException(422, "Nothing selected")
        names = await _thread_names(body.table, items)
        export_id = uuid.uuid4().hex
        path = _export_dir() / f"{export_id}.db"
        await run_in_threadpool(_write_export, path, body, items, names)
        return {"export_id": export_id,
                "message_count": len(items),
                "attachment_count": sum(len(item.get("attachments") or []) for item in items)}

    @app.get("/v1/sms/exports/{export_id}", tags=["sms"], summary="Read one saved export")
    async def read_export(export_id: str) -> dict:
        return _read_export(_export_path(export_id))

    @app.get("/v1/sms/exports/{export_id}/pack", tags=["sms"], summary="Download the export's SQLite file")
    async def pack_export(export_id: str) -> FileResponse:
        return FileResponse(_export_path(export_id), media_type="application/vnd.sqlite3",
                            headers={"Content-Disposition": f'attachment; filename="{export_id}.db"'})

    @app.delete("/v1/sms/exports/{export_id}", tags=["sms"], summary="Flush one saved export")
    async def flush_export(export_id: str) -> dict:
        path = _export_path(export_id)
        path.unlink()
        return {"flushed": export_id}