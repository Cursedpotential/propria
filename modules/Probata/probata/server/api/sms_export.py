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

import csv
import html
import io
import json
import os
import re
import sqlite3
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from server.api.sms_routes import (
    EXPORT_MESSAGE_COLUMNS,
    EXPORT_MESSAGE_TABLES,
    MESSAGE_TABLES,
    NORMALIZED_SOURCES,
    RAW_MESSAGE_COLUMNS,
    _message_filters,
    _message_item,
    _message_notes,
    _message_sql,
    _message_table,
    _normalized_columns,
    _placement_service,
    _resolve_cell_original,
    _raw_conversation_names,
    _raw_caller_id_aliases,
    _raw_thread_keys,
    _blocked_caller_target,
    _attach_caller_alias_names,
    _timeline_items,
)

EXPORT_ID = re.compile(r"^[0-9a-f]{32}$")
MAX_MESSAGES = 5000
DEFAULT_TTL_SECONDS = 7 * 24 * 3600


class ExportGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    table: str = Field(min_length=1)
    ids: list[str] = Field(min_length=1)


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
    groups: list[ExportGroup] | None = None
    evidence: bool = False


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
                f"SELECT {_normalized_columns(body.table)} FROM "
                f"(SELECT id, date FROM {body.table} WHERE id IN {records} ORDER BY date, id).id ORDER BY date, id;"
            )
            items = _timeline_items(rows, body.table)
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
        aliases = await _raw_caller_id_aliases(body.table) if not normalized else {}
        seen_threads = set()
        for thread_key in all_thread_keys:
            canonical = aliases.get(thread_key, thread_key)
            if canonical in seen_threads:
                continue
            seen_threads.add(canonical)
            if normalized:
                if not thread_key.startswith(f"{NORMALIZED_SOURCES[body.table][0]}:"):
                    raise HTTPException(404, "Conversation not found")
                predicate = " AND ".join([f"thread = type::record({json.dumps(thread_key, ensure_ascii=False)})", *filters])
            else:
                equivalents = await _raw_thread_keys(body.table, thread_key, aliases=aliases)
                raw_predicate = (f"thread_key = {json.dumps(equivalents[0], ensure_ascii=False)}" if len(equivalents) == 1
                                 else f"thread_key IN {json.dumps(equivalents, ensure_ascii=False)}")
                predicate = " AND ".join([raw_predicate, *filters])
            if normalized:
                rows, count = await _message_sql(
                    f"SELECT {_normalized_columns(body.table)} FROM "
                    f"(SELECT id, date FROM {body.table} WHERE {predicate} ORDER BY date, id LIMIT {MAX_MESSAGES + 1}).id "
                    "ORDER BY date, id;",
                    f"SELECT VALUE count() FROM {body.table} WHERE {predicate} GROUP ALL;",
                )
                if count and count[0] > MAX_MESSAGES:
                    raise HTTPException(422, f"Select at most {MAX_MESSAGES} messages per thread")
                items = _timeline_items(rows, body.table)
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
    await _attach_caller_alias_names(body.table, items)
    marks = await _message_notes([item["id"] for item in items])
    for item in items:
        if item["id"] in marks:
            item["annotation"] = marks[item["id"]]
    return items


async def _attach_original_evidence(app: FastAPI, items: list[dict[str, Any]]) -> None:
    """Capture original table rows and exact source pins; never substitute normalized text."""
    grouped: dict[str, set[str]] = {}
    for item in items:
        raw_id = (item.get("source") or {}).get("record") if item["id"].split(":", 1)[0] in NORMALIZED_SOURCES else item["id"]
        if not isinstance(raw_id, str) or ":" not in raw_id:
            raise HTTPException(409, "A selected message has no original raw record")
        table = raw_id.split(":", 1)[0]
        if _message_table(table):
            raise HTTPException(409, "A normalized record is not an original raw record")
        grouped.setdefault(table, set()).add(raw_id)
        item["raw_id"] = raw_id
    originals: dict[str, dict] = {}
    for table, ids in grouped.items():
        records = _record_list(list(ids), table)
        rows, = await _message_sql(
            f"SELECT *, source_b2_address ?? type::record('run', run).source_b2_address AS evidence_source_location, "
            f"source_b2_version_id ?? type::record('run', run).source_b2_version_id AS evidence_source_version, "
            f"type::record('run', run).cell_id AS evidence_cell_id FROM {table} WHERE id IN {records};"
        )
        originals.update({row["id"]: row for row in rows})
    placements: dict[tuple[str, str, str], tuple[dict, dict]] = {}
    for item in items:
        original = originals.get(item["raw_id"])
        if original is None:
            raise HTTPException(409, "A selected original raw record is unavailable")
        source = item.get("source") or {}
        location = original.get("evidence_source_location")
        version = original.get("evidence_source_version")
        if not location or not version or not original.get("evidence_cell_id"):
            raise HTTPException(409, "Selected original has no complete version-pinned Cell source reference")
        if (source.get("location") and source["location"] != location) or (source.get("version") and source["version"] != version):
            raise HTTPException(409, "Original source reference changed")
        cell = original["evidence_cell_id"]
        if source.get("cell_id") and source["cell_id"] != cell:
            raise HTTPException(409, "Original Cell reference changed")
        key = (cell, location, version)
        if key not in placements:
            placements[key] = await run_in_threadpool(
                _resolve_cell_original, _placement_service(app).workspace, cell, location, version
            )
        move, member = placements[key]
        item["source"] = source | {"record": item["raw_id"], "location": location, "version": version,
                                   "cell_id": cell, "package_id": move["package"],
                                   "membership_revision": move["membership_revision"],
                                   "member_operation": member["operation"], "placed_version": member["commit"],
                                   "sha256": member["sha256"]}
        item["raw_record"] = original


def _export_contact_name(item: dict[str, Any], names: dict[str, str]) -> str | None:
    """Retain the reader's explicit annotation/name and native sender before any thread label."""
    return ((item.get("annotation") or {}).get("display_name")
            or (item.get("annotation") or {}).get("contact_name")
            or item.get("contact_name") or item.get("sender")
            or names.get(_message_thread(item) or ""))


async def _thread_names(table: str, items: list[dict[str, Any]]) -> dict[str, str]:
    """One contact label per thread id (normalized) or thread key (raw)."""
    if table in NORMALIZED_SOURCES:
        threads = sorted({item["thread"] for item in items if item.get("thread")})
        if not threads:
            return {}
        keys = ", ".join(f"type::record({json.dumps(thread, ensure_ascii=False)})" for thread in threads)
        rows, = await _message_sql(
            f"SELECT id, conversation_key, counterparts.name AS names FROM {NORMALIZED_SOURCES[table][0]} WHERE id IN [{keys}];"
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


def _source_identity(item: dict[str, Any]) -> str:
    """Collapse only an explicit allowlisted raw-record identity, never content."""
    record = item["id"]
    if record.split(":", 1)[0] in NORMALIZED_SOURCES:
        raw = (item.get("source") or {}).get("record")
        if isinstance(raw, str) and ":" in raw:
            table = raw.split(":", 1)[0]
            if table in MESSAGE_TABLES and table not in NORMALIZED_SOURCES:
                return raw
    return record


def _deduplicate_selection(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        grouped.setdefault(_source_identity(item), []).append(item)
    selected = []
    for members in grouped.values():
        for field in ("location", "version"):
            values = {(item.get("source") or {}).get(field) for item in members}
            if len(values - {None, ""}) > 1:
                raise HTTPException(409, "Selected records disagree on their original source")
        # Prefer the normalized projection for display, retaining every selected
        # record ID and any independently stored annotation revision.
        representative = min(members, key=lambda item: (
            item["id"].split(":", 1)[0] not in NORMALIZED_SOURCES, item["id"]))
        item = dict(representative)
        if len(members) > 1:
            item["selected_record_ids"] = list(dict.fromkeys(row["id"] for row in members))
            item["selected_annotations"] = {row["id"]: row["annotation"] for row in members if row.get("annotation")}
        selected.append(item)
    selected.sort(key=lambda item: (item.get("date") or "", item["id"]))
    return selected


def _write_export(path: Path, body: ExportRequest, items: list[dict[str, Any]], names: dict[str, str], duplicates_removed: int = 0) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.executescript(
            "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);"
            "CREATE TABLE messages (seq INTEGER PRIMARY KEY, id TEXT NOT NULL, thread TEXT, date TEXT,"
            " direction TEXT, sender TEXT, contact_name TEXT, addresses TEXT, body TEXT, source TEXT,"
            " annotation TEXT, item_json TEXT NOT NULL);"
            "CREATE TABLE original_records (message_id TEXT PRIMARY KEY, raw_id TEXT NOT NULL, raw_json TEXT NOT NULL, source_json TEXT NOT NULL);"
            "CREATE TABLE attachments (message_id TEXT NOT NULL, media_id TEXT, mime TEXT, name TEXT,"
            " streamable INTEGER, href TEXT);"
        )
        meta = {
            "export_id": path.stem,
            "created_at": datetime.now(UTC).isoformat(),
            "table": body.table if not body.groups else "mixed",
            "evidence": str(body.evidence).lower(),
            "table_label": MESSAGE_TABLES.get(body.table, (body.table, ""))[0],
            "title": body.title.strip() or "Selected messages",
            "notes": body.notes.strip(),
            "message_count": str(len(items)),
            "duplicates_removed": str(duplicates_removed),
            "attachment_bytes": "not copied; attachment references only",
        }
        connection.executemany("INSERT INTO meta VALUES (?, ?);", meta.items())
        for seq, item in enumerate(items):
            thread = _message_thread(item)
            addresses = [part for part in (item.get("addresses") or []) if isinstance(part, str)]
            source = item.get("source") or {}
            connection.execute(
                "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                (seq, item["id"], thread, item.get("date"), item.get("direction"), item.get("sender"),
                 item.get("contact_name") or names.get(thread or ""), json.dumps(addresses, ensure_ascii=False), item.get("body"),
                 json.dumps(source, ensure_ascii=False) if source else None,
                 json.dumps(item["annotation"], ensure_ascii=False) if item.get("annotation") else None,
                 json.dumps(item, ensure_ascii=False)),
            )
            if item.get("raw_record") is not None:
                connection.execute("INSERT INTO original_records VALUES (?, ?, ?, ?);", (item["id"], item["raw_id"], json.dumps(item["raw_record"], ensure_ascii=False), json.dumps(source, ensure_ascii=False)))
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


_DOWNLOAD_COLUMNS = ("id", "raw_id", "table", "date", "direction", "sender", "contact_name",
                     "platform", "device_name", "device_line", "addresses", "body", "source",
                     "annotation", "attachments", "selected_record_ids", "selected_annotations", "raw_record")


def _export_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _eastern_print_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        instant = datetime.fromisoformat(value)
        # A saved local wall time has no zone to convert; preserve its wall time.
        return instant.astimezone(ZoneInfo("America/New_York")) if instant.tzinfo else instant
    except ValueError:
        return None


def _html_message_time(value: Any) -> str:
    """Present civil time to minute precision; keep the exact stored value in the attribute."""
    local = _eastern_print_time(value)
    if local is None:
        return "Unknown timestamp"
    display = f"{local:%a} {local.month}/{local.day}/{local.year} {local.hour % 12 or 12}:{local:%M %p}"
    return f'<time datetime="{html.escape(value)}">{display}</time>'


def _print_phone(value: Any) -> str:
    if suppressed := _blocked_caller_target(value):
        return suppressed[2:]
    if not isinstance(value, str) or not re.fullmatch(r"\+?[0-9 ().-]+", value.strip()):
        return ""
    value = value.strip()
    digits = re.sub(r"[^0-9]", "", value)
    # Only presentation of valid NANP numbers changes. Raw/JSON/CSV/SQLite
    # and evidence retain the exact source dial string.
    if (len(digits) == 11 and digits.startswith("1")) or (len(digits) == 10 and not value.startswith("+")):
        local = digits[-10:]
        if re.fullmatch(r"[2-9][0-9]{2}[2-9][0-9]{6}", local):
            return local
    if value.startswith("+"):
        return value if 7 <= len(digits) <= 15 else ""
    return value if len(digits) == 10 or (len(digits) == 11 and digits.startswith("1")) else ""


def _print_label(value: Any) -> str:
    """A display label, not a record reference, path, hash or account number."""
    if not isinstance(value, str) or not value.strip():
        return ""
    value = value.strip()
    if value.casefold() in {"null", "none", "unknown", "(unknown)", "n/a"}:
        return ""
    if (re.search(r"[a-f0-9]{24,}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", value, re.I)
            or re.search(r"\b[a-z_][a-z0-9_]*:", value, re.I)
            or "/" in value or "\\" in value
            or not any(char.isalpha() for char in value)):
        return ""
    return value


def _print_party(name: Any, *numbers: Any) -> str:
    label = _print_label(name)
    phones = list(dict.fromkeys(phone for number in numbers if (phone := _print_phone(number))))
    if label and phones:
        return f"{label} ({', '.join(phones)})"
    return label or ", ".join(phones) or "Unknown"


def _standard_html_metadata(item: dict[str, Any]) -> tuple[str, list[tuple[str, str]]]:
    annotation = item.get("annotation") or {}
    peer_name = next((label for value in (
        annotation.get("display_name"), annotation.get("contact_name"), item.get("contact_name"),
        item.get("native_contact_name")
    ) if (label := _print_label(value))), "")
    table = item.get("table")
    platform = _print_label(item.get("platform")) or EXPORT_MESSAGE_TABLES.get(table)
    if not platform and table in MESSAGE_TABLES and table not in NORMALIZED_SOURCES:
        platform = "SMS"
    raw_table = str((item.get("source") or {}).get("record", "")).partition(":")[0]
    phone_conversation = ("facebook_raw" not in {table, raw_table}
                          and str(platform).lower().replace("_", " ") not in {"facebook", "facebook messenger", "messenger"})
    address_values = [address.get("normalized_value") if isinstance(address, dict) else address
                      for address in item.get("addresses") or []]
    if not peer_name:
        peer_name = ", ".join(dict.fromkeys(label for address in item.get("addresses") or []
                              if isinstance(address, dict) and (label := _print_label(address.get("name")))))
    peer_numbers = [item.get("counterpart"), *address_values] if phone_conversation else []
    explicit_recipients = item.get("recipients") or []
    sender_name = _print_label(item.get("sender"))
    sender_number = item.get("sender_number")
    device_line = item.get("device_line")
    device_name = _print_label(item.get("device_name"))
    direction = {"received": "Received", "sent": "Sent", "inbound": "Received",
                 "outbound": "Sent"}.get(item.get("direction"))
    if direction == "Received":
        # An actual sender takes precedence over a possibly multi-party thread label.
        from_party = _print_party(sender_name or peer_name, sender_number,
                                  item.get("sender") if phone_conversation else None,
                                  *([] if sender_number or sender_name else peer_numbers))
        to_party = _print_party(device_name, device_line, *explicit_recipients)
        name = peer_name or sender_name or "Unknown contact"
    elif direction == "Sent":
        # Sender and the thread peer are different roles; never infer the former
        # from a generic contact_name fallback.
        if sender_name and sender_name == peer_name and not annotation.get("display_name") and not annotation.get("contact_name"):
            # Snapshot contact fallback can be the native sender; this is not a recipient.
            peer_name = ""
        from_party = _print_party(sender_name or device_name, sender_number, device_line)
        to_party = _print_party(peer_name, *(explicit_recipients or peer_numbers))
        name = peer_name or "Unknown contact"
    else:
        from_party = _print_party(sender_name, sender_number)
        to_party = _print_party("", *explicit_recipients)
        name = peer_name or sender_name or "Unknown contact"
    details = [("From", from_party), ("To", to_party)]
    if direction:
        details.append(("Direction", direction))
    if platform:
        details.append(("Platform", platform))
    if attachments := item.get("attachments"):
        count = len(attachments)
        details.append(("Attachments", f"{count} attachment" + ("s" if count != 1 else "")))
    return name, details


def _download_content(path: Path, format: Literal["html", "csv", "json"]) -> tuple[str, str]:
    snapshot = _read_export(path)
    if format == "json":
        return json.dumps(snapshot, ensure_ascii=False, indent=2), "application/json"
    if format == "csv":
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(_DOWNLOAD_COLUMNS)
        for item in snapshot["items"]:
            row = [_export_text(item.get(key)) for key in _DOWNLOAD_COLUMNS]
            # Neutralize spreadsheet-formula prefixes. JSON and SQLite preserve
            # the exact unmodified values for source recovery and evidence.
            writer.writerow("'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text for text in row)
        return buffer.getvalue(), "text/csv"
    escape = lambda value: html.escape(_export_text(value))
    rows = []
    for item in snapshot["items"]:
        if snapshot.get("evidence") == "true":
            name = item.get("contact_name") or item.get("sender") or ""
            details = "".join(f"<dt>{escape(key)}</dt><dd>{escape(item.get(key))}</dd>"
                              for key in _DOWNLOAD_COLUMNS if key not in {"body", "contact_name", "raw_record"}
                              and item.get(key) is not None)
            if item.get("raw_record") is not None:
                details += f"<dt>Original raw record</dt><dd>{escape(item['raw_record'])}</dd>"
        else:
            name, fields = _standard_html_metadata(item)
            details = "".join(f"<dt>{escape(key)}</dt><dd>{escape(value)}</dd>" for key, value in fields)
        alignment = ({"received": "received", "inbound": "received", "sent": "sent", "outbound": "sent"}
                     .get(item.get("direction"), "") if snapshot.get("evidence") != "true" else "")
        rows.append(f'<article class="{alignment}"><h2>{escape(name)} · {_html_message_time(item.get("date"))}</h2>'
                    f"<p>{escape(item.get('body'))}</p><dl>{details}</dl></article>")
    title = escape(snapshot.get("title"))
    notes = escape(snapshot.get("notes"))
    attachment_notice = escape(snapshot.get("attachment_bytes", "Attachment references only; bytes not copied"))
    dates = sorted((local.date() for item in snapshot["items"]
                    if (local := _eastern_print_time(item.get("date"))) is not None))
    date_span = ""
    if dates:
        def civil_date(value):
            return f"{value:%a} {value.month}/{value.day}/{value.year}"
        date_span = civil_date(dates[0])
        if dates[-1] != dates[0]:
            date_span += f" through {civil_date(dates[-1])}"
    count = len(snapshot["items"])
    header = escape(f"{count} message" + ("s" if count != 1 else "") + (f" · {date_span}" if date_span else ""))

    page = ("<!doctype html><html lang='en'><meta charset='utf-8'>"
            f"<title>{title}</title><style>body{{font:16px system-ui;max-width:64rem;margin:2rem auto;padding:0 1rem}}"
            "body{color:#111;background:#fff}article{border:1px solid #aaa;padding:0.75rem;margin:0.8rem 0;break-inside:avoid;border-radius:0.5rem}"
            "article.sent{margin-left:auto;max-width:85%;background:#eee}article.received{margin-right:auto;max-width:85%;background:#fff}"
            "h2{font-size:1rem;margin:0 0 0.5rem}dl{display:grid;grid-template-columns:max-content 1fr;gap:0.1rem 0.75rem}dd{margin:0}"
            "@media print{body{margin:0;padding:0}article{background:#fff!important}article.sent{border-color:#555}}"
            "p,dd{white-space:pre-wrap;overflow-wrap:anywhere}dt{font-weight:600}</style>"
            f"<main><header><h1>{title}</h1><p>{header}</p></header><p>{notes}</p><p>{attachment_notice}</p>{''.join(rows)}</main></html>")
    return page, "text/html"


def register_sms_export_routes(app: FastAPI) -> None:
    @app.post("/v1/sms/exports", tags=["sms"], summary="Snapshot selected messages for printing")
    async def create_export(body: ExportRequest) -> dict:
        _sweep_old_exports()
        names: dict[str, str] = {}
        if body.groups:
            if body.ids or body.thread or body.threads or body.start or body.end:
                raise HTTPException(422, "Choose grouped record selection or single-table selection")
            if sum(len(group.ids) for group in body.groups) > MAX_MESSAGES:
                raise HTTPException(422, f"Select at most {MAX_MESSAGES} messages")
            items = []
            for group in body.groups:
                part = await _selected_items(ExportRequest(table=group.table, ids=group.ids))
                group_names = await _thread_names(group.table, part)
                for item in part:
                    item["table"] = group.table
                    item["contact_name"] = _export_contact_name(item, group_names)
                names.update(group_names)
                items.extend(part)
            requested_count = sum(len(group.ids) for group in body.groups)
        else:
            items = await _selected_items(body)
            names = await _thread_names(body.table, items)
            for item in items:
                item["table"] = body.table
                item["contact_name"] = _export_contact_name(item, names)
            requested_count = len(body.ids) if body.ids else len(items)
        if not items:
            raise HTTPException(422, "Nothing selected")
        items = _deduplicate_selection(items)
        duplicates_removed = requested_count - len(items)
        if body.evidence:
            await _attach_original_evidence(app, items)
        export_id = uuid.uuid4().hex
        path = _export_dir() / f"{export_id}.db"
        await run_in_threadpool(_write_export, path, body, items, names, duplicates_removed)
        return {"export_id": export_id,
                "message_count": len(items),
                "duplicates_removed": duplicates_removed,
                "attachment_count": sum(len(item.get("attachments") or []) for item in items)}

    @app.get("/v1/sms/exports/{export_id}", tags=["sms"], summary="Read one saved export")
    async def read_export(export_id: str) -> dict:
        return _read_export(_export_path(export_id))

    @app.get("/v1/sms/exports/{export_id}/pack", tags=["sms"], summary="Download the export's SQLite file")
    async def pack_export(export_id: str) -> FileResponse:
        return FileResponse(_export_path(export_id), media_type="application/vnd.sqlite3",
                            headers={"Content-Disposition": f'attachment; filename="{export_id}.db"'})

    @app.get("/v1/sms/exports/{export_id}/download", tags=["sms"], summary="Download the saved message snapshot")
    async def download_export(export_id: str, format: Literal["html", "csv", "json", "sqlite"] = "sqlite") -> Response:
        path = _export_path(export_id)
        extension = "db" if format == "sqlite" else format
        headers = {"Content-Disposition": f'attachment; filename="{export_id}.{extension}"',
                   "Cache-Control": "private, no-store"}
        if format == "sqlite":
            return FileResponse(path, media_type="application/vnd.sqlite3", headers=headers)
        content, media_type = await run_in_threadpool(_download_content, path, format)
        return Response(content, media_type=media_type, headers=headers)

    @app.delete("/v1/sms/exports/{export_id}", tags=["sms"], summary="Flush one saved export")
    async def flush_export(export_id: str) -> dict:
        path = _export_path(export_id)
        path.unlink()
        return {"flushed": export_id}
