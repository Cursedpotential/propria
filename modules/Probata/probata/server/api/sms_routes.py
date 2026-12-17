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
SMSRAW_SOURCE_PREFIX; SMSRAW_COPY_SECONDS.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, Literal, NamedTuple
from urllib.parse import quote

import httpx
from fastapi import FastAPI, HTTPException, Query, Request, Response
from server.api.sms_preview import add_previews, cached_sources, compare_preview
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from server.analysis.surreal_client import (
    AnalysisDBConfig,
    AnalysisDBConfigError,
    AnalysisDBQueryError,
    load_analysis_db_config,
    query_sdk_async,
)
from server.api.sms_drive_attachments import drive_attachment_response
from server.api.sms_native_attachments import companion_mime, companion_path, native_zip_attachment
from server.temporal_bridge import BridgeError, describe, execute

NAMES = json.loads((Path(__file__).resolve().parents[2] / "modules" / "engine" / "smsraw" / "names.json").read_text())
RAW_TABLE = NAMES["raw_table"]
RAW_TABLES = {RAW_TABLE, *NAMES["holder_raw_tables"].values()}
NORMALIZED_MESSAGE_TABLE = "message"
EXPORT_MESSAGE_TABLES = {
    "imessage_raw": "iMessage",
    "google_voice_raw": "Google Voice",
}
MESSAGE_TABLES = {
    RAW_TABLE: ("Matt's SMS", "raw"),
    **{table: (f"{holder.capitalize()}'s SMS", "raw") for holder, table in NAMES["holder_raw_tables"].items()},
    **{table: (label, "raw") for table, label in EXPORT_MESSAGE_TABLES.items()},
    NORMALIZED_MESSAGE_TABLE: ("Normalized messages", "normalized"),
}
RAW_MESSAGE_COLUMNS = (
    "id, date, <int>date AS date_sort, body, type, msg_box, element, address, addrs, "
    "(parts ?? []).map(|$part| {seq: $part.seq, ct: $part.ct, text: $part.text, path: $part.path, "
    "cl: $part.cl, name: $part.name, fn: $part.fn}) AS parts, "
    "type::record('run', run).cell_id AS cell_id, type::record('run', run).package_dir AS package_dir"
)
NATIVE_ATTACHMENT_COLUMNS = (
    "attachment_references, archive_member AS source_member, source_b2_address AS source_location, "
    "source_b2_version_id AS source_version, type::record('run', run).cell_id AS cell_id"
)
NORMALIZED_NATIVE_ATTACHMENT_COLUMNS = (
    "raw.attachment_references AS attachment_references, raw.archive_member AS source_member, "
    "raw.source_b2_address AS source_location, raw.source_b2_version_id AS source_version"
)
NORMALIZED_MESSAGE_COLUMNS = (
    "id, date, body, direction, sender.name ?? type::string(sender) AS sender, "
    "thread.counterparts AS addresses, attachments, type::record('run', raw.run).cell_id AS cell_id, "
    + NORMALIZED_NATIVE_ATTACHMENT_COLUMNS
)
NORMALIZED_TIMELINE_COLUMNS = (
    "id, date, body, direction, sender.name ?? sender.normalized_value ?? type::string(sender) AS sender, "
    "thread.counterparts AS addresses, attachments, raw.attachment_references AS attachment_references, "
    "type::record('run', raw.run).cell_id AS cell_id, "
    "platform, kind, device.line.normalized_value AS device_line, "
    "device.model_name ?? raw.device_name ?? device.native_key AS device_name, raw.address AS counterpart, "
    "raw AS source_record, raw.source_position ?? raw.source.pos ?? raw.ordinal AS source_position, "
    "raw.archive_member AS source_member, type::record('run', raw.run).source_file_name AS source_name, "
    "raw.source_b2_address ?? type::record('run', raw.run).source_b2_address AS source_location, "
    "raw.source_b2_version_id ?? type::record('run', raw.run).source_b2_version_id AS source_version"
)
EXPORT_MESSAGE_COLUMNS = (
    "id, date, date_local, date_sort, body, type, element, thread_key AS address, "
    + NATIVE_ATTACHMENT_COLUMNS
)
HOLDER_BY_CELL = {"sms": "matt", "katrina_data": "katrina"}
RUN_ID = re.compile(r"^run_[0-9a-f]{12}$")
BACKUP_NAME = re.compile(NAMES["backup_pattern"])


class RunRequest(BaseModel):
    """Which backup and threads to copy, and the Cell that receives attachments."""

    model_config = ConfigDict(extra="forbid")
    source_id: str = Field(min_length=1)
    thread_keys: list[str] = Field(default_factory=list, min_length=1)
    use_kept_threads: bool = False
    reviewed_version: str | None = None
    cell_id: str = Field(pattern=r"^ctr_[0-9a-f]+$")


class NativeExportRequest(BaseModel):
    """Bind a reviewed direct conversation to one original Studio Package."""

    model_config = ConfigDict(extra="forbid")
    format: Literal["imessage_html", "google_voice_html"]
    thread_key: str = Field(pattern=r"^\+[1-9][0-9]{6,14}$")
    zone: str = ""
    expected_count: int = Field(gt=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    version: str = Field(min_length=1)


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


def _analysis_config() -> AnalysisDBConfig:
    try:
        return load_analysis_db_config()
    except AnalysisDBConfigError as exc:
        raise HTTPException(503, str(exc)) from None


async def _sql(*statements: str) -> list[Any]:
    """Read through the SDK while preserving SurrealDB's JSON representation for SMS clients."""
    cfg = _analysis_config()
    # The server's JSON encoder preserves record IDs and full timestamp precision as sent by /sql.
    query = "\n".join(f"RETURN encoding::json::encode(({statement.removesuffix(';')}));" for statement in statements)
    try:
        results = await query_sdk_async(query, config=cfg)
    except AnalysisDBQueryError as exc:
        raise HTTPException(502, str(exc)) from None
    return [json.loads(result) for result in results]


def _message_table(table: str) -> bool:
    """Allow only registered message tables and return whether the layout is normalized."""
    if table not in MESSAGE_TABLES:
        raise HTTPException(404, "Message table not found")
    return table == NORMALIZED_MESSAGE_TABLE


def _phone_registry_key(value: str) -> str:
    if not re.fullmatch(r"[+0-9 ().-]+", value.strip()):
        return ""
    digits = re.sub(r"[^0-9]", "", value)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits if len(digits) >= 7 else ""


def _saved_contact_name(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    label = value.strip()
    if label.casefold() in {"", "null", "none", "unknown", "(unknown)", "n/a"}:
        return ""
    return "" if re.fullmatch(r"[+0-9() /.-]+", label) else label


def _group_conversation_names(
    groups: dict[str, list[str]], registry: dict[str, set[tuple[str, str]]], own_numbers: set[str],
    xml_names: dict[str, str],
) -> dict[str, str]:
    owner_ids = {person for number in own_numbers for person, _ in registry.get(number, ())}
    if len(owner_ids) == 1:
        own_numbers.update(
            number for number, matches in registry.items()
            if len(matches) == 1 and next(iter(matches))[0] in owner_ids
        )

    fingerprints = {address: hashlib.sha256(address.encode()).hexdigest().upper() for address in groups}
    labels = {}
    for address, participants in groups.items():
        digest = fingerprints[address]
        length = 6
        while any(other.startswith(digest[:length]) for key, other in fingerprints.items() if key != address):
            length += 1
        members = []
        for participant in participants:
            number = _phone_registry_key(participant)
            if not participant or participant.casefold() == "self" or number in own_numbers:
                continue
            matches = registry.get(number, ())
            if number in xml_names:
                members.append(xml_names[number])
            elif len(matches) == 1:
                members.append(next(iter(matches))[1])
            else:
                members.append(f"…{number[-4:]}" if number else participant)
        people = ", ".join(members) or "Participants unavailable"
        labels[address] = f"Group {digest[:length]} ({people})"
    return labels


async def _raw_conversation_names(table: str, addresses: list[str]) -> dict[str, str]:
    if not addresses:
        return {}

    groups = {
        address: [part.strip() for part in re.split(r"[,~]", address)]
        for address in addresses if re.search(r"[,~]", address)
    }
    date_field = "date_sort" if table in EXPORT_MESSAGE_TABLES else "<int>date"
    labels, = await _sql(
        f"SELECT thread_key, contact_name, count() AS uses, math::max({date_field}) AS last_date "
        f"FROM {table} WHERE thread_key != NONE AND contact_name != NONE GROUP BY thread_key, contact_name;"
    )
    candidates: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    for row in labels:
        label = _saved_contact_name(row.get("contact_name"))
        if label and row["thread_key"] not in groups:
            candidates[row["thread_key"]].append((row["uses"], row.get("last_date") or 0, label))

    names = {
        key: min(values, key=lambda item: (-item[0], -item[1], item[2].casefold(), item[2]))[2]
        for key, values in candidates.items()
    }
    # A group MMS label can describe the sender alone. Match participants
    # against individual XML conversations in this holder's raw table.
    by_phone: dict[str, set[str]] = defaultdict(set)
    for key, name in names.items():
        if phone := _phone_registry_key(key):
            by_phone[phone].add(name)
    xml_names = {phone: next(iter(labels)) for phone, labels in by_phone.items() if len(labels) == 1}
    for address in addresses:
        if address not in groups and (phone := _phone_registry_key(address)) in xml_names:
            names.setdefault(address, xml_names[phone])
    missing = {
        address: [_phone_registry_key(part) for part in re.split(r"[,~]", address)]
        for address in addresses if address not in names and address not in groups
    }
    if not groups and not any(any(numbers) for numbers in missing.values()):
        return names

    contacts, = await _sql(
        "SELECT in.normalized_value AS phone, out AS person, out.name AS name FROM identifies WHERE in.kind = 'phone';"
    )
    registry: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for row in contacts:
        phone = _phone_registry_key(row.get("phone") or "")
        label = _saved_contact_name(row.get("name"))
        if phone and label:
            registry[phone].add((row["person"], label))

    for address, numbers in missing.items():
        matches = [next(iter(registry[number]))[1] for number in numbers if len(registry.get(number, ())) == 1]
        if matches:
            names[address] = ", ".join(dict.fromkeys(matches))
    if groups:
        runs, = await _sql(
            f"SELECT own_lines_used_for_key FROM run WHERE tables CONTAINS {json.dumps(table)};"
        )
        own_numbers = {
            phone for run in runs for line in (run.get("own_lines_used_for_key") or [])
            if isinstance(line, str) and (phone := _phone_registry_key(line))
        }
        names.update(_group_conversation_names(groups, registry, own_numbers, xml_names))
    return names


def _message_time(value: Any, *, milliseconds: bool) -> str | None:
    try:
        seconds = int(value) / (1000 if milliseconds else 1)
        return datetime.fromtimestamp(seconds, UTC).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _attachment_locator(row: dict[str, Any], part: dict[str, Any], *, normalized: bool) -> tuple[str, str] | None:
    cell, path = row.get("cell_id"), part.get("path")
    if not isinstance(cell, str) or not re.fullmatch(r"ctr_[0-9a-f]+", cell):
        return None
    if not isinstance(path, str) or not path or path.startswith("/") or "\\" in path or ".." in path.split("/"):
        return None
    if normalized:
        return cell, path
    package = row.get("package_dir")
    if not isinstance(package, str) or not package or not path.startswith("attachments/"):
        return None
    return cell, f"{package.rstrip('/')}/{path}"


def _attachment_part(part: dict[str, Any], *, normalized: bool) -> tuple[str, str]:
    mime = part.get("mime" if normalized else "ct") or "application/octet-stream"
    name = part.get("cl") or part.get("name") or part.get("fn") or PurePosixPath(part.get("path") or "").name
    return str(mime), str(name or "Attachment")


def _message_item(table: str, address: str, row: dict[str, Any], *, normalized: bool) -> dict[str, Any]:
    record = row["id"]
    key = base64.urlsafe_b64encode(record.encode()).decode().rstrip("=")
    parts = row.get("attachments" if normalized else "parts") or []
    attachments = []
    for index, part in enumerate(parts):
        mime, name = _attachment_part(part, normalized=normalized)
        if not normalized and not part.get("path") and (not part.get("ct") or mime.startswith("text/") or mime == "application/smil"):
            continue
        stored = bool(_attachment_locator(row, part, normalized=normalized))
        attachments.append({
            "media_id": f"{key}-{index}",
            "mime": mime,
            "original_name": name,
            "streamable": stored,
            **({"href": f"/v1/sms/tables/{table}/attachments/{key}/{index}"} if stored else {
                "storage_class": "an unverified storage path",
            }),
        })
    for index, reference in enumerate(row.get("attachment_references") or [], start=len(parts)):
        member = companion_path(row, reference)
        attachments.append({
            "media_id": f"{key}-{index}",
            "mime": companion_mime(member) if member else "application/octet-stream",
            "original_name": reference.get("display_text") or reference.get("uri_original") or "Attachment",
            "streamable": member is not None,
            **({"href": f"/v1/sms/tables/{table}/attachments/{key}/{index}"} if member else {
                "storage_class": "a source reference",
            }),
        })
    body, sender = row.get("body"), row.get("sender")
    if normalized:
        date, direction, addresses = row.get("date"), row.get("direction"), row.get("addresses") or []
    else:
        date = (row.get("date_local") if row.get("date_local") and row.get("date") is None
                else _message_time(row.get("date_sort", row.get("date")), milliseconds=True))
        mms = row.get("element") == "mms"
        box = row.get("msg_box" if mms else "type")
        direction = "received" if box == "1" else "sent" if box in ("2", "3", "4", "5", "6") else None
        addresses = address.split(",")
        if direction == "received":
            sender = next((item.get("address") for item in row.get("addrs") or [] if item.get("type") == "137"), None)
            sender = sender or row.get("address")
        if mms and not body:
            text_parts = [part["text"] for part in parts
                          if str(part.get("ct") or "").strip().lower().startswith("text/plain")
                          and isinstance(part.get("text"), str) and part["text"].strip().lower() not in ("", "null")]
            body = " ".join(text_parts) or None
    return {"type": "message", "message": {
        "id": record, "date": date, "body": body, "direction": direction, "sender": sender,
        "addresses": addresses, "attachments": attachments,
    }}


def _timeline_continuation(cursor: str) -> str:
    try:
        payload = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        date, record = json.loads(payload)
        if not isinstance(date, str) or datetime.fromisoformat(date).utcoffset() is None:
            raise ValueError
        if not isinstance(record, str) or not record.startswith(f"{NORMALIZED_MESSAGE_TABLE}:"):
            raise ValueError
    except (TypeError, ValueError):
        raise HTTPException(422, "Invalid message timeline cursor") from None
    timestamp = f"<datetime>{json.dumps(date)}"
    return (
        f"WHERE date >= {timestamp} "
        f"AND (date > {timestamp} OR id > type::record({json.dumps(record, ensure_ascii=False)}))"
    )


def _message_filters(table: str, start: datetime | None, end: datetime | None, q: str) -> list[str]:
    if any(t is not None and t.utcoffset() is None for t in (start, end)) or (start and end and start >= end):
        raise HTTPException(422, "Use increasing dates with time zones.")
    filters = []
    for bound, op in ((start, ">="), (end, "<")):
        if bound is None:
            continue
        if table == NORMALIZED_MESSAGE_TABLE:
            filters.append(f"date {op} <datetime>{json.dumps(bound.astimezone(UTC).isoformat())}")
        else:
            field = "date_sort" if table in EXPORT_MESSAGE_TABLES else "<int>date"
            filters.append(f"{field} {op} {int(bound.timestamp() * 1000)}")
    if q.strip():
        word = json.dumps(q.strip(), ensure_ascii=False)
        if table == NORMALIZED_MESSAGE_TABLE:
            filters.append(f"body @1@ {word}")
        else:
            filters.append(f"string::contains(string::lowercase(body ?? ''), string::lowercase({word}))")
    return filters


async def _message_timeline(cursor: str | None, limit: int, *, filters: list[str], offset: int | None) -> dict[str, Any]:
    selection = _timeline_continuation(cursor) if cursor else ""
    # Sort the small record projection before resolving its linked source and device fields.
    if filters:
        selection = "WHERE " + " AND ".join(filters)
    numbered = offset is not None or bool(filters)
    statements = [
        f"SELECT {NORMALIZED_TIMELINE_COLUMNS} FROM "
        f"(SELECT id, date FROM message {selection} ORDER BY date, id LIMIT {limit + 1} START {offset or 0}).id ORDER BY date, id;"
    ]
    if numbered:
        statements.append(f"SELECT VALUE count() FROM message {selection} GROUP ALL;")
    rows, *counts = await _sql(*statements)
    next_cursor = None
    if len(rows) > limit:
        boundary = rows[limit - 1]
        payload = json.dumps([boundary["date"], boundary["id"]], ensure_ascii=False).encode()
        next_cursor = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    items = []
    for row in rows[:limit]:
        message = _message_item(NORMALIZED_MESSAGE_TABLE, "", row, normalized=True)["message"]
        message.update(platform=row.get("platform"), kind=row.get("kind"), device_line=row.get("device_line"),
                       device_name=row.get("device_name"), counterpart=row.get("counterpart"))
        message["source"] = {
            field: row[f"source_{field}"] for field in ("name", "location", "version", "member", "position", "record")
            if row.get(f"source_{field}") is not None
        }
        items.append(message)
    if items:
        marks = await _message_notes([m["id"] for m in items])
        for message in items:
            if message["id"] in marks:
                message["annotation"] = marks[message["id"]]
    if numbered:
        return {"items": items, "total": counts[0][0] if counts[0] else 0,
                "next_offset": (offset or 0) + limit if next_cursor else None}
    return {"items": items, "next_cursor": next_cursor}


def _s3_source(scheme: str) -> Any:
    if scheme != "linode":
        raise HTTPException(409, "SMS S3 reads require the configured Linode source")
    import boto3
    from casebible_index.object_store import configured_credentials

    credentials = configured_credentials(scheme)
    return boto3.client("s3", endpoint_url=credentials.endpoint_url, region_name=credentials.region,
                        aws_access_key_id=credentials.access_key_id,
                        aws_secret_access_key=credentials.secret_access_key)


def _source_store() -> tuple[str, str]:
    from propria_containerkit.locations import primary_storage_bucket, primary_storage_scheme

    return primary_storage_scheme(), primary_storage_bucket()


def _source_address(key: str, scheme: str, bucket: str) -> str:
    return f"{scheme}:{bucket}/{key}"


def _source_item(location: dict) -> dict[str, Any]:
    key = location["key"]
    scheme, bucket = _placed_store(location)
    return {"source_id": base64.urlsafe_b64encode(key.encode()).decode().rstrip("="),
            "file_name": key.rsplit("/", 1)[-1], "b2_address": _source_address(key, scheme, bucket),
            "size": location["size"]}


def _placed_store(location: dict) -> tuple[str, str]:
    return location.get("storage_scheme") or "", location["bucket"]


def _configured_source_stores() -> set[tuple[str, str]]:
    from propria_containerkit.locations import upload_storage_bucket, upload_storage_scheme

    return {_source_store(), (upload_storage_scheme(), upload_storage_bucket())}


def _placement_service(app: FastAPI):
    studio = getattr(app.state, "container_studio", None)
    placement = getattr(studio.app.state, "placement_service", None) if studio is not None else None
    if placement is None:
        raise HTTPException(503, "Studio placement is unavailable")
    return placement


async def _placed_files(placement, cell_id: str):
    after = ""
    while True:
        status = await placement.placement_status(container_id=cell_id, after=after)
        complete = {p["package_id"]: p.get("processing_ready") is True
                    for p in status["packages"] if p["status"] == "placed"}
        for member in status["files"]:
            if member["package_id"] not in complete:
                continue
            location = member["location"]
            if member["placed"] and member["package_id"] and location.get("version"):
                yield status["home"]["prefix"], location, member["package_id"], complete[member["package_id"]]
        after = status.get("next_cursor")
        if not after:
            return


async def _sources(app: FastAPI, *, review: bool = False) -> list[dict[str, Any]]:
    """List the same committed Package placements that Process can resolve."""
    placement = _placement_service(app)
    placement.store()
    prefix = _setting("SMSRAW_SOURCE_PREFIX")
    stores = _configured_source_stores()
    cells = await run_in_threadpool(placement.workspace.list_created_containers)
    items = []
    for cell in cells:
        holder = HOLDER_BY_CELL.get(cell["label"])
        if review and holder != "matt":
            continue
        async for _, location, package_id, ready in _placed_files(placement, cell["unit_id"]):
            if review and not ready:
                continue
            key = location["key"]
            if key.startswith(prefix) and _is_original_backup(key) and _placed_store(location) in stores:
                items.append(_source_item(location) | {
                    "cell_id": cell["unit_id"], "cell_label": cell["label"], "holder": holder,
                    "package_id": package_id, "processing_ready": ready,
                })
    return sorted(items, key=lambda item: item["b2_address"])


def _is_original_backup(key: str) -> bool:
    parts = key.split("/")
    return bool(BACKUP_NAME.search(key)) and all(part not in {"", ".", "..", "repaired"} for part in parts)


def _source_key(source_id: str) -> str:
    """Decode a source_id as one SMS key inside the configured source prefix."""
    try:
        key = base64.b64decode(source_id + "=" * (-len(source_id) % 4), altchars=b"-_", validate=True).decode()
    except ValueError:
        raise HTTPException(404, f"no source {source_id}") from None
    if not _is_original_backup(key) or not key.startswith(_setting("SMSRAW_SOURCE_PREFIX")):
        raise HTTPException(404, f"no source {source_id}")
    return key


async def _verify_backup_package(placement, cell_id: str, package_id: str, key: str, original: dict) -> None:
    """Refuse processing when a sibling is absent or an old receipt points outside the Package."""
    cursor = ""
    matched = False
    revision = None
    while True:
        page = await placement.placement_status(package_id=package_id, verify="head", after=cursor, limit=500)
        if (page["container_id"] != cell_id or page["package_status"] != "placed"
                or not any(p["package_id"] == package_id and p.get("processing_ready") is True
                           for p in page["packages"])
                or (revision is not None and revision != page["membership_revision"])):
            raise HTTPException(409, "Package placement changed. Refresh Sources.")
        revision = page["membership_revision"]
        for member in page["files"]:
            verified = member.get("verified") or {}
            if not all(verified.get(k) for k in ("exists", "size_matches", "version_matches")):
                raise HTTPException(409, "Package needs source recovery")
            location = member.get("original_location", member["location"])
            if location["key"] == key:
                matched = location == original
            if _placed_store(location) != _placed_store(original):
                raise HTTPException(409, "Package files are split across storage providers")
        cursor = page.get("next_cursor")
        if not cursor:
            break
    if not matched:
        raise HTTPException(409, "Package original changed. Refresh Sources.")
    scheme, bucket = _placed_store(original)
    if scheme == "gdrive":
        from propria_containerkit.metadata_paths import PACKAGE_METADATA

        folder = key[len(page["home"]["prefix"]):].partition("/")[0]
        pack = f"{page['home']['prefix']}{folder}/{PACKAGE_METADATA}/"
        async with placement.object_store(scheme, bucket) as objects:
            await objects.verify_package_metadata(pack)


async def _placed_source(placement: Any, key: str) -> tuple[str, str, dict[str, Any]]:
    """Resolve the exact key through the current committed Studio placement."""
    from propria_containerkit.locations import primary_storage_home_prefix

    placement.store()
    base = primary_storage_home_prefix()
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
    async for prefix, location, package_id, ready in _placed_files(placement, cell_id):
        if prefix != f"{base}{home}/":
            raise HTTPException(409, "The SMS source is outside the current Cell home")
        if location["key"] == key:
            if not ready:
                raise HTTPException(409, "Cell move incomplete")
            await _verify_backup_package(placement, cell_id, package_id, key, location)
            return cell_id, prefix, location
    raise HTTPException(409, "The SMS source has no current pinned Package placement")


class PinnedBackup(NamedTuple):
    cell_id: str
    inside: str
    version: str
    size: int
    key: str
    scheme: str
    bucket: str
    read_key: str

    @property
    def address(self) -> str:
        return _source_address(self.key, self.scheme, self.bucket)

    @property
    def store(self) -> dict[str, str]:
        return {"scheme": self.scheme, "bucket": self.bucket}


async def _pinned(app: FastAPI, source_id: str) -> PinnedBackup:
    """Resolve the exact Studio placement and the Cell that holds the SMS artifacts."""
    from casebible_index.object_store import ObjectStoreError, configured_credentials, open_object_store

    key = _source_key(source_id)
    cell_id, home_prefix, location = await _placed_source(_placement_service(app), key)
    scheme, bucket = _placed_store(location)
    if (scheme, bucket) not in _configured_source_stores():
        raise HTTPException(409, "The placed SMS backup belongs to an inactive source store")
    version, size = location["version"], location["size"]
    if not re.fullmatch(r"ctr_[0-9a-f]+", cell_id):
        raise HTTPException(409, "The SMS source has an invalid Cell bucket")
    if scheme != "gdrive":
        database = (await _sql("INFO FOR DB;"))[0]
        definition = database.get("buckets", {}).get(cell_id, "")
        backend = f"global://{home_prefix.rstrip('/')}"
        if not re.search(rf"""\bBACKEND\s+(['"]){re.escape(backend)}\1(?:\s|$)""", definition):
            raise HTTPException(409, "The native Cell bucket does not match the stored Studio home")
    inside = key.removeprefix(home_prefix)
    # Studio continues to name the original. Processing follows the repair receipt for that exact original version.
    read_key = key
    original = PinnedBackup(cell_id, inside, version, size, key, scheme, bucket, key)
    record = await _pack_json(original, _pack_key(inside, "repair.json")) if scheme == "linode" else None
    if (scheme == "linode" and record and record.get("bucket") == bucket
            and record.get("storage_scheme") == scheme
            and record["original"] == {"key": key, "version": version, "size": size}):
        from server.tools.repair.sms_backup import repaired_sibling

        read_key = record["repaired"]["key"]
        if read_key not in (key, repaired_sibling(key)):
            raise HTTPException(409, "The repair receipt names a different file")
        version, size = record["repaired"]["version"], record["repaired"]["size"]
    if scheme == "gdrive" and not location.get("sha256"):
        raise HTTPException(409, "The backup needs a verified Google Drive placement")
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            store = open_object_store(configured_credentials(scheme), bucket, client, vault=True)
            head = await store.head_optional(read_key, version if scheme == "linode" else None)
    except (ObjectStoreError, httpx.HTTPError) as exc:
        raise HTTPException(502, "The configured source store could not verify the pinned SMS backup") from exc
    if head is None or head["version"] != version or head["size"] != size:
        raise HTTPException(409, "The pinned SMS version and size are unavailable in the configured source store")
    if scheme == "gdrive" and head["sha256"] != location["sha256"]:
        raise HTTPException(409, "The placed SMS backup does not match its Drive checksum")
    return PinnedBackup(cell_id, inside, version, size, key, scheme, bucket, read_key)


def _pack_key(inside: str, name: str) -> str:
    return str(PurePosixPath(inside).parent / ".PACK" / name)


async def _pack_json(pin: PinnedBackup, key: str, document: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Use the verified original's provider and Package for every metadata operation."""
    from casebible_index.object_store import ObjectStoreError, configured_credentials, open_object_store

    folder = PurePosixPath(pin.inside).parent / ".PACK"
    path = PurePosixPath(key)
    if path.parent != folder or ".." in path.parts or not pin.key.endswith("/" + pin.inside):
        raise HTTPException(409, "Metadata is outside this Package")
    target = pin.key.removesuffix(pin.inside) + str(path)
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            store = open_object_store(configured_credentials(pin.scheme), pin.bucket, client, vault=True)
            revision = None
            if document is not None:
                revision = await store.put_bytes(target, json.dumps(document, indent=1).encode(), "application/json")
            head = await store.head_optional(target)
            if not head and document is None:
                return None
            if not head or (document is not None and head["version"] != revision):
                raise HTTPException(409, "Package metadata changed during save")
            content = b"".join([part async for part in store.stream(target, version_id=head["version"])])
            value = json.loads(content)
            if not isinstance(value, dict) or (document is not None and value != document):
                raise HTTPException(502, "Package metadata could not be verified")
            return value
    except (ObjectStoreError, httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, f"Cannot open Package metadata for {path.name}") from exc


async def _lint(app: FastAPI, source_id: str) -> dict[str, Any]:
    """Lint one placed backup (its exact placed version) and store the result as <package>/.PACK/lint.json."""
    import time
    from contextlib import closing
    from datetime import datetime, timezone

    from botocore.exceptions import BotoCoreError, ClientError
    from casebible_index.gdrive_store import open_gdrive_pinned_file
    from casebible_index.object_store import ObjectStoreError, configured_credentials

    from server.tools.repair.sms_backup import lint_backup

    pin = await _pinned(app, source_id)

    def check() -> dict[str, Any]:
        if pin.scheme == "gdrive":
            with httpx.Client(timeout=60) as client:
                with open_gdrive_pinned_file(configured_credentials(pin.scheme), pin.version, pin.size, client) as source:
                    return lint_backup(source)
        with closing(_s3_source(pin.scheme)) as store:
            original = store.get_object(Bucket=pin.bucket, Key=pin.read_key, VersionId=pin.version)
            with closing(original["Body"]) as source:
                if original.get("VersionId") != pin.version or original["ContentLength"] != pin.size:
                    raise HTTPException(409, "The source read differs from the placed version of this backup")
                return lint_backup(source)

    started = time.monotonic()
    try:
        result = await run_in_threadpool(check)
    except (BotoCoreError, ClientError, ObjectStoreError, httpx.HTTPError, FileNotFoundError) as exc:
        raise HTTPException(502, "The configured source store could not read the backup") from exc
    document = {"schema": "propria.lint/v1", "file": PurePosixPath(pin.inside).name, "format": "smsbackuprestore-xml",
                "b2_address": _source_address(pin.read_key, pin.scheme, pin.bucket),
                "b2_version_id": pin.version, "size": pin.size,
                "checker": "lxml strict parse (libxml2), huge values allowed", "seconds": round(time.monotonic() - started, 1),
                "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")} | result
    return await _pack_json(pin, _pack_key(pin.inside, "lint.json"), document)


async def _stored_lint(app: FastAPI, source_id: str) -> dict[str, Any]:
    """The stored lint result of a backup; 409 when it has not been linted, or was linted at another file version."""
    pin = await _pinned(app, source_id)
    document = await _pack_json(pin, _pack_key(pin.inside, "lint.json"))
    if document is None:
        raise HTTPException(409, "This backup has not been linted yet: POST /v1/sms/sources/{source_id}/lint")
    if document.get("b2_version_id") != pin.version:
        raise HTTPException(409, "The stored lint result is for another version of this backup: lint it again")
    return document


async def _known_failed_lint(pin: PinnedBackup) -> bool:
    if pin.scheme != "linode":
        return False
    lint = await _pack_json(pin, _pack_key(pin.inside, "lint.json"))
    return bool(lint and lint.get("b2_version_id") == pin.version and lint.get("ok") is False)


async def _thread_index(pin: PinnedBackup) -> dict[str, Any] | None:
    """Read the grouping metadata only when it belongs to the current exact backup."""
    document = await _pack_json(pin, _pack_key(pin.inside, "threads.json"))
    source = f"{pin.address}@{pin.version}"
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


class MessageNote(BaseModel):
    message_id: str
    expected_revision: int = Field(ge=0)
    important: bool
    sentiment: Literal["", "positive", "negative", "neutral"]
    disputed: bool
    notes: str


async def _message_notes(ids: list[str]) -> dict[str, dict]:
    rows, = await _sql(
        "SELECT source_key, revision, important, sentiment, disputed, notes FROM context_source_annotation "
        f"WHERE source_key IN {json.dumps(ids, ensure_ascii=False)} ORDER BY revision;"
    )
    return {row.pop("source_key"): row for row in rows}


async def _message_note(message_id: str) -> dict:
    if not message_id.startswith("message:"):
        raise HTTPException(422, "Select a normalized message")
    rows, = await _sql(f"SELECT VALUE id FROM type::record({json.dumps(message_id, ensure_ascii=False)});")
    if rows != [message_id]:
        raise HTTPException(404, "Message not found")
    return (await _message_notes([message_id])).get(message_id, {
        "revision": 0, "important": False, "sentiment": "", "disputed": False, "notes": "",
    })


def register_sms_routes(app: FastAPI) -> None:
    """Mount /v1/sms/*; errors take the /v1 {error, detail} shape (server/api/errors.py)."""
    from server.api.sms_thread_decisions import register_sms_thread_decisions

    register_sms_thread_decisions(app, _sql)

    @app.post("/v1/sms/packages/{package_id}/process", tags=["sms"])
    async def process_native_export(package_id: str, body: NativeExportRequest, request: Request) -> Any:
        """Process one owner-reviewed, version-pinned native direct conversation."""
        from server.api.cell_routes import owner

        actor = owner(request).subject
        placement = _placement_service(app)
        status = await placement.placement_status(package_id=package_id, verify="head")
        files = status.get("files", [])
        if len(files) != 1 or status.get("next_cursor") or not files[0]["placed"]:
            raise HTTPException(409, "Select one placed native conversation export")
        if not any(p["package_id"] == package_id and p.get("processing_ready") is True
                   for p in status["packages"]):
            raise HTTPException(409, "Cell move incomplete")
        entry = files[0]
        cell_id = status["container_id"]
        head = await run_in_threadpool(placement.workspace.get_created_container, cell_id)
        holder = HOLDER_BY_CELL.get(head["label"]) if head else None
        if holder != "matt":
            raise HTTPException(409, "This review applies only to the owner's SMS Cell")
        location = entry["location"]
        scheme, bucket = _placed_store(location)
        verified = entry.get("verified") or {}
        if ((scheme, bucket) not in _configured_source_stores()
                or not all(verified.get(k) for k in ("exists", "version_matches", "size_matches"))
                or location["version"] != body.version
                or (location.get("sha256") and location["sha256"] != body.sha256)):
            raise HTTPException(409, "The original does not match the reviewed placement")
        filename = PurePosixPath(location["key"]).name
        peer = re.match(r"^\+[0-9]+(?= - |\.)", filename)
        if peer and peer.group() != body.thread_key:
            raise HTTPException(409, "The export names a different conversation")
        decisions, = await _sql("SELECT thread_key, decision FROM sms_thread_decision")
        if not any(d["thread_key"] == body.thread_key and d["decision"] == "keep" for d in decisions):
            raise HTTPException(409, "Review this conversation and save Keep before importing")
        payload = {
            "cell_id": cell_id, "source_id": _source_item(location)["source_id"],
            "source_b2_version_id": body.version, "source_size": location["size"],
            "source_store": {"scheme": scheme, "bucket": bucket}, "backup_holder": holder,
            "native": {**body.model_dump(exclude={"version"}), "actor": actor},
        }
        return await _workflow(NAMES["process_workflow"], payload, timeout=float(NAMES["process_seconds"]))

    @app.get("/v1/sms/sources", tags=["sms"], summary="SMS backups with a saved Package placement")
    async def list_sources() -> Any:
        """Backups: source_id, file_name, b2_address, size."""
        return {"items": await _sources(app)}

    @app.get("/v1/sms/review", tags=["sms"])
    async def review_sources(request: Request, response: Response) -> Any:
        """Offer only placed backups with an open review cache, newest first."""
        from server.api.cell_routes import owner
        owner(request)
        response.headers["Cache-Control"] = "private, no-store"
        cached = await run_in_threadpool(cached_sources, _setting("SMSRAW_CACHE_ROOT"))
        items = [item for item in await _sources(app, review=True) if item["b2_address"] in cached]
        return {"items": sorted(items, key=lambda item: item["file_name"], reverse=True)}

    async def reviewed_index(pin: PinnedBackup) -> dict:
        index = await _thread_index(pin)
        if index is None:
            raise HTTPException(409, "Process this exact backup version before reading its threads")
        workspace = app.state.container_studio.workspace
        head = await run_in_threadpool(workspace.get_created_container, pin.cell_id)
        if not head:
            raise HTTPException(409, "The backup's Cell no longer exists")
        holder = HOLDER_BY_CELL.get(head["label"])
        index["holder"] = holder
        if holder == "matt":
            rows, = await _sql("SELECT thread_key, decision FROM sms_thread_decision")
            decisions = {row["thread_key"]: row["decision"] for row in rows}
            index["keep_total"] = sum(value == "keep" for value in decisions.values())
            for thread in index["threads"]:
                thread["decision"] = decisions.get(thread["thread_key"], "review")
        return index

    @app.get("/v1/sms/sources/{source_id}/threads", tags=["sms"], summary="Threads of one backup")
    async def list_threads(source_id: str, request: Request, response: Response) -> Any:
        """Threads of a processed backup, largest first: thread_key, names, participants, messages, sms, mms, attachments, dates."""
        pin = await _pinned(app, source_id)
        index = await reviewed_index(pin)
        response.headers["Cache-Control"] = "private, no-store"
        if index.get("holder") == "matt":
            from server.api.cell_routes import owner
            owner(request)
            identities = await run_in_threadpool(add_previews, _setting("SMSRAW_CACHE_ROOT"), pin.key, index)
            if identities is not None:
                keys = [t["thread_key"] for t in index["threads"] if t["decision"] in ("review", "keep")]
                existing, = await _sql(
                    f"SELECT VALUE record::id(id) FROM {RAW_TABLE} WHERE thread_key IN {json.dumps(keys)}"
                )
                compare_preview(index, identities, set(existing))
        return {"items": index["threads"], "cell_id": pin.cell_id, "version": pin.version,
                "keep_total": index.get("keep_total"), "claimed_count": index.get("claimed_count"),
                "encountered_count": index.get("encountered_count")}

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
        """Keeps the verified original as .bak and publishes the strictly linted repair at the Package file's root path."""
        from contextlib import closing
        from datetime import datetime, timezone

        from botocore.exceptions import BotoCoreError, ClientError

        from server.tools.repair.sms_backup import (
            RepairCollision, RepairFailure, publish_root_repair, repair_beside,
        )

        selected = await _pinned(app, source_id)
        if selected.scheme != "linode":
            raise HTTPException(409, "SMS repair requires a Linode source")

        async def repair() -> dict:
            pin = await _pinned(app, source_id)
            record_key = _pack_key(pin.inside, "repair.json")
            record = await _pack_json(pin, record_key)
            recorded = bool(record and record["repaired"]["version"] == pin.version)
            if not recorded or pin.read_key != pin.key:
                cfg = _analysis_config()
                try:
                    with closing(_s3_source(pin.scheme)) as store:
                        if not recorded:
                            lint = await _stored_lint(app, source_id)
                            if lint["ok"]:
                                raise HTTPException(409, "This backup passed its lint; there is nothing to repair")
                            original = {"bucket": pin.bucket, "key": pin.key, "version": pin.version, "size": pin.size,
                                        "auth": cfg.basic_auth, "auth_headers": cfg.auth_headers}
                            relative_stage = _pack_key(pin.inside, "repairs/" + PurePosixPath(pin.inside).name)
                            stage = pin.key.removesuffix(pin.inside) + relative_stage
                            result = await repair_beside(store, **original, destination=stage,
                                                        upload_url=cfg.bucket_url(pin.cell_id, relative_stage))
                            problems = result["problems"]
                            record = {"schema": "propria.repair/v1", "file": PurePosixPath(pin.inside).name,
                                      "bucket": pin.bucket, "storage_scheme": pin.scheme,
                                      "repaired_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                      "lint_before": {key: lint[key] for key in ("error", "records_before_error", "checked_at")
                                                      if key in lint},
                                      "problem_count": len(problems) if problems is not None else None} | result
                        published = await run_in_threadpool(publish_root_repair, store, pin.bucket,
                                                            record["original"], record["repaired"])
                        stage_lint = published.pop("lint")
                        record.update(published)
                        recovered = record["repaired"]
                        record["lint_after"] = {"schema": "propria.lint/v1", "file": record["file"],
                                                "format": "smsbackuprestore-xml", "b2_address": pin.address,
                                                "size": recovered["size"], "b2_version_id": recovered["version"],
                                                "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                                "checker": "lxml strict parse (libxml2), exact repaired bytes"} | stage_lint
                except RepairCollision as exc:
                    raise HTTPException(409, str(exc)) from exc
                except (RepairFailure, BotoCoreError, ClientError, httpx.HTTPError) as exc:
                    raise HTTPException(502, f"The repair did not finish: {exc}") from exc
                await _pack_json(pin, record_key, record)
            if record["lint_after"]["ok"]:
                await _pack_json(pin, _pack_key(pin.inside, "lint.json"), record["lint_after"])
                index_key = _pack_key(pin.inside, "threads.json")
                index = await _pack_json(pin, index_key)
                if index and index.get("source") == f"{pin.address}@{record['recovery_stage']['version']}":
                    index["source"] = f"{pin.address}@{record['repaired']['version']}"
                    await _pack_json(pin, index_key, index)
            return record

        return await _placement_service(app)._locked("sms-repair:" + selected.address, repair)

    @app.post("/v1/sms/sources/{source_id}/process", tags=["sms"], summary="Process one backup: cache it and list its threads")
    async def process_source(source_id: str, body: ProcessRequest | None = None) -> Any:
        """Recover a known failed XML lint, then have SBV cache the exact version and write .PACK/threads.json."""
        pin = await _pinned(app, source_id)
        if body is None:
            index = await _thread_index(pin)
            lines = (index or {}).get("own_lines") or []
        else:
            lines = body.own_lines
        if pin.read_key != pin.key or await _known_failed_lint(pin):
            receipt = await repair_source(source_id)
            if not receipt["lint_after"]["ok"]:
                raise HTTPException(409, "The repaired backup did not pass its XML lint")
            pin = await _pinned(app, source_id)
        request = {"source_id": source_id, "cell_id": pin.cell_id, "source_b2_version_id": pin.version,
                   "source_size": pin.size, "own_lines": lines, "source_store": pin.store}
        if pin.read_key != pin.key:
            request["read_key"] = pin.read_key
        result = await _workflow(NAMES["process_workflow"], request,
                                 timeout=float(NAMES["process_seconds"]))
        index = await reviewed_index(pin)
        if index["holder"] == "matt":
            result["pending_review"] = undecided(index)
            if not result["pending_review"]:
                result["export"] = await submit_copy(RunRequest(
                    source_id=source_id, cell_id=pin.cell_id, reviewed_version=pin.version, use_kept_threads=True,
                ), pin, index)
        return result

    def undecided(index: dict) -> int:
        return sum(t["decision"] == "review" for t in index["threads"])

    @app.post("/v1/sms/runs", status_code=202, tags=["sms"], summary="Copy chosen threads to a new run (Send to Surreal)")
    async def start_run(body: RunRequest) -> Any:
        """Returns {run_id, status, counts, tables}. The copy runs on as workflow <run_id>; GET the run for status and final counts."""
        if body.use_kept_threads == bool(body.thread_keys):
            raise HTTPException(422, "Provide thread_keys or use_kept_threads, exactly one")
        pin = await _pinned(app, body.source_id)
        if body.reviewed_version is not None and body.reviewed_version != pin.version:
            raise HTTPException(409, "Backup changed. Reload and review the current version.")
        if body.cell_id != pin.cell_id:
            raise HTTPException(409, "The backup belongs to a different Cell")
        return await submit_copy(body, pin, await reviewed_index(pin))

    async def submit_copy(body: RunRequest, pin: PinnedBackup, index: dict) -> Any:
        if await _known_failed_lint(pin):
            raise HTTPException(409, "Process this backup's repair before copying threads")
        holder = index["holder"]
        if holder == "matt":
            pending = undecided(index)
            if pending:
                raise HTTPException(409, f"Review {pending} undecided threads in SMS before copy. SQLite retained.")
        if body.use_kept_threads and holder != "matt":
            raise HTTPException(409, "Saved Keep decisions apply only to Matt's SMS Cell")
        request = body.model_dump(exclude_unset=True, exclude={"reviewed_version"}) | {"source_b2_version_id": pin.version, "source_size": pin.size,
                                                         "own_lines": index.get("own_lines") or [],
                                                         "source_store": pin.store}
        if pin.read_key != pin.key:
            request["read_key"] = pin.read_key
        if holder:
            request["backup_holder"] = holder
        return await _workflow(NAMES["start_workflow"], request, int(_setting("SMSRAW_COPY_SECONDS")),
                               timeout=float(NAMES["prepare_seconds"]))

    @app.get("/v1/sms/annotation", tags=["sms"])
    async def read_note(request: Request, message_id: str) -> dict:
        from server.api.cell_routes import owner
        owner(request)
        return await _message_note(message_id)

    @app.patch("/v1/sms/annotation", tags=["sms"])
    async def save_note(request: Request, body: MessageNote) -> dict:
        from server.api.cell_routes import owner
        actor = owner(request)
        current = await _message_note(body.message_id)
        if current["revision"] != body.expected_revision:
            raise HTTPException(409, "This note changed. Reopen the message.")
        record = body.model_dump(exclude={"message_id", "expected_revision"})
        record.update(source_key=body.message_id, revision=body.expected_revision + 1, edited_by=actor.subject)
        try:
            await _sql("CREATE context_source_annotation CONTENT object::extend("
                       + json.dumps(record, ensure_ascii=False) + ", {edited_at: time::now()});")
        except HTTPException:
            if (await _message_note(body.message_id))["revision"] != body.expected_revision:
                raise HTTPException(409, "This note changed. Reopen the message.") from None
            raise
        return await _message_note(body.message_id)

    @app.get("/v1/sms/tables", tags=["sms"], summary="Available raw and normalized message tables")
    async def message_tables() -> dict:
        tables = (await _sql("INFO FOR DB;"))[0]["tables"]
        available = [
            (table, label, kind)
            for table, (label, kind) in MESSAGE_TABLES.items()
            if table in tables
        ]
        if not available:
            return {"items": []}
        counts = await _sql(*(f"SELECT VALUE count() FROM {table} GROUP ALL;" for table, _, _ in available))
        return {"items": [
            {"id": table, "label": label, "kind": kind, "total": count[0] if count else 0}
            for (table, label, kind), count in zip(available, counts, strict=True)
        ]}

    @app.get("/v1/sms/tables/{table}/conversations", tags=["sms"], summary="Conversations in one message table")
    async def message_table_conversations(table: str) -> dict:
        normalized = _message_table(table)
        if normalized:
            rows, threads = await _sql(
                "SELECT thread, count() AS message_count, math::max(time::unix(date)) AS last_date "
                "FROM message GROUP BY thread ORDER BY last_date DESC;",
                "SELECT id, conversation_key, counterparts.name AS names FROM thread;",
            )
            by_id = {thread["id"]: thread for thread in threads}
        else:
            date_field = "date_sort" if table in EXPORT_MESSAGE_TABLES else "<int>date"
            rows, = await _sql(
                f"SELECT thread_key AS address, count() AS message_count, math::max({date_field}) AS last_date FROM {table} "
                "WHERE thread_key != NONE GROUP BY thread_key ORDER BY last_date DESC;"
            )
            raw_names = await _raw_conversation_names(table, [row["address"] for row in rows])
        items = []
        for row in rows:
            if normalized:
                address = row["thread"]
                thread = by_id.get(address, {})
                contact = ", ".join(dict.fromkeys(name for name in thread.get("names", []) if name))
                contact = contact or thread.get("conversation_key") or "Conversation"
            else:
                address = row["address"]
                contact = raw_names.get(address)
            items.append({"address": address, "type": "message", "contact_name": contact,
                          "message_count": row["message_count"],
                          "last_date": _message_time(row.get("last_date"), milliseconds=not normalized)})
        return {"items": items}

    @app.get("/v1/sms/tables/{table}/messages", tags=["sms"], summary="Page of messages in one conversation")
    async def message_table_messages(
        table: str, address: str = Query(min_length=1, max_length=768),
        start: datetime | None = Query(default=None, alias="from"),
        end: datetime | None = Query(default=None, alias="to"), q: str = "",
        limit: int = Query(default=100, ge=1, le=400), offset: int = Query(default=0, ge=0),
    ) -> dict:
        normalized = _message_table(table)
        key = json.dumps(address, ensure_ascii=False)
        if normalized:
            if not address.startswith("thread:"):
                raise HTTPException(404, "Conversation not found")
            predicate, columns, order = f"thread = type::record({key})", NORMALIZED_MESSAGE_COLUMNS, "date, id"
        else:
            columns = EXPORT_MESSAGE_COLUMNS if table in EXPORT_MESSAGE_TABLES else RAW_MESSAGE_COLUMNS
            predicate, order = f"thread_key = {key}", "date_sort, id"
        predicate = " AND ".join([predicate, *_message_filters(table, start, end, q)])
        rows, count = await _sql(
            f"SELECT {columns} FROM {table} WHERE {predicate} ORDER BY {order} LIMIT {limit} START {offset};",
            f"SELECT VALUE count() FROM {table} WHERE {predicate} GROUP ALL;",
        )
        return {"total": count[0] if count else 0,
                "items": [_message_item(table, address, row, normalized=normalized) for row in rows]}

    @app.get("/v1/sms/tables/{table}/window", tags=["sms"], summary="Read saved messages in a time window")
    async def message_table_window(
        table: str, start: datetime | None = Query(default=None, alias="from"),
        end: datetime | None = Query(default=None, alias="to"),
        limit: int = Query(default=50, ge=1, le=200), offset: int | None = Query(default=None, ge=0), q: str = "",
        cursor: str | None = Query(default=None, min_length=1, max_length=8192, pattern=r"^[A-Za-z0-9_-]+$"),
    ) -> dict:
        """Read one table in [from, to), or page across the normalized timeline."""
        normalized = _message_table(table)
        filters = _message_filters(table, start, end, q)
        if cursor and (filters or offset is not None or not normalized):
            raise HTTPException(422, "Use a cursor only for the unfiltered timeline.")
        if normalized:
            return await _message_timeline(cursor, limit, filters=filters, offset=offset)
        if start is None or end is None:
            raise HTTPException(422, "Use both time bounds for a RAW window.")
        offset = offset or 0
        predicate = " AND ".join(filters)
        columns = EXPORT_MESSAGE_COLUMNS if table in EXPORT_MESSAGE_TABLES else RAW_MESSAGE_COLUMNS
        columns, order = f"{columns}, thread_key AS window_thread", "date_sort, id"
        rows = (await _sql(
            f"SELECT {columns} FROM {table} WHERE {predicate} ORDER BY {order} LIMIT {limit + 1} START {offset};"
        ))[0]
        return {
            "items": [
                _message_item(table, row.get("window_thread") or "", row, normalized=normalized)["message"]
                for row in rows[:limit]
            ],
            "next_offset": offset + limit if len(rows) > limit else None,
        }

    @app.get("/v1/sms/tables/{table}/attachments/{record_key}/{part_index}", tags=["sms"],
             summary="Open a stored attachment from one message")
    async def message_table_attachment(
        table: str, record_key: str, part_index: int, request: Request,
    ) -> StreamingResponse:
        normalized = _message_table(table)
        if len(record_key) > 1024 or not re.fullmatch(r"[A-Za-z0-9_-]+", record_key):
            raise HTTPException(404, "Attachment not found")
        try:
            record = base64.urlsafe_b64decode(record_key + "=" * (-len(record_key) % 4)).decode()
        except ValueError:
            raise HTTPException(404, "Attachment not found") from None
        if not record.startswith(f"{table}:") or part_index < 0:
            raise HTTPException(404, "Attachment not found")
        # Only the byte reader needs storage pins. Both views resolve them from
        # the originating RAW part, whose ordinal can differ after normalization.
        columns = ("attachments, raw.parts AS source_parts, type::record('run', raw.run).cell_id AS cell_id, "
                   "type::record('run', raw.run).package_dir AS package_dir" if normalized else
                   "parts, type::record('run', run).cell_id AS cell_id, type::record('run', run).package_dir AS package_dir")
        if normalized:
            columns += f", {NORMALIZED_NATIVE_ATTACHMENT_COLUMNS}"
        elif table in EXPORT_MESSAGE_TABLES:
            columns = NATIVE_ATTACHMENT_COLUMNS
        rows, = await _sql(f"SELECT {columns} FROM type::record({json.dumps(record, ensure_ascii=False)});")
        if not rows:
            raise HTTPException(404, "Attachment not found")
        row = rows[0]
        parts = row.get("attachments" if normalized else "parts") or []
        if part_index >= len(parts):
            references = row.get("attachment_references") or []
            index = part_index - len(parts)
            member = companion_path(row, references[index]) if index < len(references) else None
            if not member:
                raise HTTPException(404, "Attachment not found")
            return await native_zip_attachment(_placement_service(app), row, member, request.headers.get("range"))
        part = parts[part_index]
        locator = _attachment_locator(rows[0], part, normalized=normalized)
        if not locator:
            raise HTTPException(404, "Attachment not found")
        mime, name = _attachment_part(part, normalized=normalized)
        content_type = mime.split(";", 1)[0].strip().lower()
        inline = content_type.startswith(("image/", "audio/", "video/")) and content_type != "image/svg+xml"
        disposition = "inline" if inline else "attachment"
        source = part
        if normalized:
            source = next((item for item in rows[0].get("source_parts") or []
                           if _attachment_locator(rows[0], item, normalized=False) == locator), part)
        return await _stream_attachment(*locator, mime, name, "Attachment not found", source=source,
                                        disposition=disposition, range_header=request.headers.get("range"))

    @app.get("/v1/sms/runs", tags=["sms"], summary="Runs")
    async def list_runs(source_id: str | None = Query(default=None)) -> Any:
        """Runs, newest first: run_id, status, source, selected_threads, row_counts, created_at."""
        where = ""
        if source_id:
            key = _source_key(source_id)
            stores = _configured_source_stores()
            addresses = [_source_address(key, scheme, bucket) for scheme, bucket in sorted(stores)]
            where = f" WHERE source_b2_address IN {json.dumps(addresses)}"
        return {"items": (await _sql(f"SELECT * OMIT id FROM run{where} ORDER BY created_at DESC;"))[0]}

    @app.get("/v1/sms/runs/{run_id}", tags=["sms"], summary="One run")
    async def get_run(run_id: str) -> Any:
        """The run row: status (running, completed, failed), error, source, selected_threads, threads, row_counts, tables."""
        rows = (await _sql(f"SELECT * OMIT id FROM run WHERE run_id = {json.dumps(_run_id(run_id))};"))[0]
        # The child workflow has started by the time POST returns, but its first
        # Activity may still be creating the RAW run row.
        row = rows[0] if rows else None
        try:
            execution = await describe(run_id)
        except BridgeError as exc:
            if row is None:
                if exc.kind == "not_found":
                    raise HTTPException(404, f"no run {run_id}") from None
                raise HTTPException(exc.http_status, "Could not verify the SMS copy workflow") from None
            execution = {}
        if execution.get("workflow_type") != NAMES["copy_workflow"]:
            if row is None:
                raise HTTPException(404, f"no run {run_id}")
            workflow_status = "unverified"
        else:
            state = execution.get("status")
            if state in {"running", "completed"}:
                workflow_status = state
            elif state in {"failed", "canceled", "terminated", "timed_out"}:
                workflow_status = "failed"
            else:
                workflow_status = "unverified"
        # Preserve the RAW receipt's status. Workflow completion covers the
        # subsequent cache flush and any eligible normalization.
        return (row or {"run_id": run_id, "status": "running", "selected_threads": []}) | {
            "workflow_status": workflow_status,
            "cache_flushed_at": (row or {}).get("cache_flushed_at"),
        }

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

    async def _attachments(run_id: str, *, include_drive_pin: bool = False) -> list[dict[str, Any]]:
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
                              "link": f"{row.get('cell_id')}:/{row.get('package_dir') or ''}{part['path']}",
                              **({k: part[k] for k in ("drive_key", "drive_version_id") if k in part}
                                 if include_drive_pin else {})})
        return items

    @app.get("/v1/sms/runs/{run_id}/attachments", tags=["sms"], summary="The run's attachments")
    async def run_attachments(run_id: str) -> Any:
        """The run's attachments with where each file sits in the Cell (bucket:/key)."""
        return {"items": await _attachments(run_id)}

    @app.get("/v1/sms/runs/{run_id}/attachments/{index}/content", tags=["sms"], summary="One attachment's file")
    async def attachment_content(run_id: str, index: int, request: Request) -> StreamingResponse:
        """Stream the file from the storage backing its saved Cell and Package."""
        rows = [item for item in await _attachments(run_id, include_drive_pin=True) if item["index"] == index and item["link"]]
        if not rows:
            raise HTTPException(404, f"no attachment {index} in {run_id}")
        row = rows[0]
        bucket, _, key = row["link"].partition(":")
        return await _stream_attachment(bucket, key.lstrip("/"), row.get("mime_type"),
                                        str(row.get("file_name") or index), f"no attachment {index} in {run_id}",
                                        source=row, range_header=request.headers.get("range"))


async def _stream_attachment(
    cell: str, key: str, mime: str | None, name: str, missing: str, *,
    source: dict, disposition: str = "inline", range_header: str | None = None,
) -> StreamingResponse:
    if source.get("drive_version_id"):
        from server.api.sms_drive_attachments import native_drive_attachment_response

        return await native_drive_attachment_response(source, mime, name, disposition, range_header)
    headers = {
        "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(name)}",
        "X-Content-Type-Options": "nosniff",
    }
    recovered = await drive_attachment_response(cell, key, mime, headers, range_header)
    if recovered is not None:
        return recovered
    cfg = _analysis_config()
    url = cfg.bucket_url(cell, key)
    client = httpx.AsyncClient(auth=cfg.basic_auth, headers=cfg.auth_headers, timeout=None)
    try:
        response = await client.send(client.build_request("GET", url), stream=True)
    except httpx.HTTPError as exc:
        await client.aclose()
        raise HTTPException(502, "SurrealDB could not read the attachment") from exc
    if not response.is_success:
        await response.aclose()
        await client.aclose()
        if response.status_code == 404:
            raise HTTPException(404, missing)
        raise HTTPException(502, "SurrealDB could not read the attachment")

    async def content():
        try:
            async for chunk in response.aiter_bytes():
                yield chunk
        finally:
            await response.aclose()
            await client.aclose()

    return StreamingResponse(
        content(), media_type=mime or "application/octet-stream",
        headers=headers,
    )
