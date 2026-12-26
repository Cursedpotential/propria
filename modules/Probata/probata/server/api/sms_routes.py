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

import asyncio
import base64
import hashlib
import json
import os
import re
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, Literal
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Query, Request, Response
from server.studio.sms_source import HOLDER_BY_CELL, PinnedBackup, resolve as resolve_sms
from fastapi.responses import RedirectResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from server.analysis.surreal_client import (
    AnalysisDBConfig,
    AnalysisDBConfigError,
    AnalysisDBQueryError,
    load_analysis_db_config,
    query_sdk_async,
)
from server.api.sms_native_attachments import companion_mime, companion_path, native_zip_attachment
from server.api.sms_xml_attachments import indexed_part, read_run_xml_parts, xml_part_response
from server.temporal_bridge import BridgeError, describe, execute

NAMES = json.loads((Path(__file__).resolve().parents[2] / "modules" / "engine" / "smsraw" / "names.json").read_text())
RAW_TABLE = NAMES["raw_table"]
RAW_TABLES = {RAW_TABLE, *NAMES["holder_raw_tables"].values()}
NORMALIZED_MESSAGE_TABLE = "message"
KATRINA_NORMALIZED_TABLE = "katrina_message"
NORMALIZED_SOURCES = {
    NORMALIZED_MESSAGE_TABLE: ("thread", "message_body"),
    KATRINA_NORMALIZED_TABLE: ("katrina_thread", "katrina_message_body"),
}
EXPORT_MESSAGE_TABLES = {
    "imessage_raw": "iMessage",
    "google_voice_raw": "Google Voice",
    "textnow_raw": "TextNow",
    "facebook_raw": "Facebook Messenger",
}
MESSAGE_TABLES = {
    RAW_TABLE: ("Matt's SMS", "raw"),
    **{table: (f"{holder.capitalize()}'s SMS", "raw") for holder, table in NAMES["holder_raw_tables"].items()},
    **{table: (label, "raw") for table, label in EXPORT_MESSAGE_TABLES.items()},
    NORMALIZED_MESSAGE_TABLE: ("Normalized messages", "normalized"),
    KATRINA_NORMALIZED_TABLE: ("Katrina Device (Normalized)", "normalized"),
}
RAW_MESSAGE_COLUMNS = (
    "id, date, <int>date AS date_sort, body, type, msg_box, element, address, addrs, "
    "(parts ?? []).map(|$part| {seq: $part.seq, ct: $part.ct, text: $part.text, path: $part.path, "
    "cl: $part.cl, name: $part.name, fn: $part.fn}) AS parts, "
    "type::record('run', run).cell_id AS cell_id, type::record('run', run).package_dir AS package_dir, "
    "contact_name, sender_name, sender_number, platform, device_name, device_line, direction, source_position, "
    "type::record('run', run).source_file_name AS source_name, "
    "type::record('run', run).source_b2_address AS source_location, "
    "type::record('run', run).source_b2_version_id AS source_version"
)
NATIVE_ATTACHMENT_COLUMNS = (
    "attachment_references, archive_member AS source_member, source_b2_address AS source_location, "
    "source_b2_version_id AS source_version, type::record('run', run).cell_id AS cell_id, "
    "type::record('run', run).source_file_name AS source_name, source_position"
)
NORMALIZED_NATIVE_ATTACHMENT_COLUMNS = (
    "raw.attachment_references AS attachment_references, raw.archive_member AS source_member, "
    "raw.source_b2_address AS source_location, raw.source_b2_version_id AS source_version"
)
NORMALIZED_MESSAGE_COLUMNS = (
    "id, date, body, direction, sender.name ?? sender.canonical_name ?? type::string(sender) AS sender, "
    "thread.counterparts AS addresses, raw AS xml_parent, attachments, type::record('run', raw.run).cell_id AS cell_id, "
    + NORMALIZED_NATIVE_ATTACHMENT_COLUMNS
)
NORMALIZED_TIMELINE_COLUMNS = (
    "thread, recipients.normalized_value AS recipients, recipients AS recipient_ids, sender AS sender_id, "
    "(recipients ?? []).map(|$party| $party.name ?? $party.canonical_name ?? $party.normalized_value ?? type::string($party)) AS recipient_names, "
    "id, date, body, direction, sender.name ?? sender.canonical_name ?? sender.normalized_value ?? type::string(sender) AS sender, "
    "thread.counterparts AS addresses, attachments, raw.attachment_references AS attachment_references, "
    "type::record('run', raw.run).cell_id AS cell_id, "
    "platform, kind, device.line.normalized_value AS device_line, "
    "device.model_name ?? raw.device_name ?? device.native_key AS device_name, "
    "raw.address ?? raw.metadata.telephone ?? raw.thread_key AS counterpart, "
    "raw.sender_number ?? (IF direction = 'received' { "
    "((raw.addrs ?? []).filter(|$a: any| $a.type = '137'))[0].address ?? raw.metadata.telephone ?? raw.address "
    "} ELSE { NONE }) AS sender_number, "
    "raw.contact_name AS native_contact_name, thread.counterparts.name AS counterpart_names, "
    "raw AS source_record, raw.source_position ?? raw.source.pos ?? raw.ordinal AS source_position, "
    "raw.archive_member AS source_member, type::record('run', raw.run).source_file_name AS source_name, "
    "raw.source_b2_address ?? type::record('run', raw.run).source_b2_address AS source_location, "
    "raw.source_b2_version_id ?? type::record('run', raw.run).source_b2_version_id AS source_version"
)


def _normalized_columns(table: str) -> str:
    if table == KATRINA_NORMALIZED_TABLE:
        return (NORMALIZED_TIMELINE_COLUMNS
                .replace("sender.name ?? sender.canonical_name ?? sender.normalized_value ?? type::string(sender) AS sender",
                         "(IF sender = NONE { NONE } ELSE { sender.name ?? sender.canonical_name ?? sender.normalized_value ?? type::string(sender) }) AS sender")
                .replace("type::record('run', raw.run).cell_id AS cell_id", "source_cell AS cell_id")
                .replace("type::record('run', raw.run).source_file_name AS source_name", "source_run.source_file_name AS source_name")
                .replace("raw.source_b2_address ?? type::record('run', raw.run).source_b2_address AS source_location", "raw.source_b2_address ?? source_run.source_b2_address AS source_location")
                .replace("raw.source_b2_version_id ?? type::record('run', raw.run).source_b2_version_id AS source_version", "source_version")
                + ", source_kind, source_time_status, source_time, screenshot, "
                "(direction = 'received' AND sender = source_holder AND recipients CONTAINSNOT source_holder) "
                "AS holder_direction_uncertain")
    return NORMALIZED_TIMELINE_COLUMNS
EXPORT_MESSAGE_COLUMNS = (
    "id, date, date_local, date_sort, body, type, element, thread_key AS address, "
    "sender, sender_name, sender_number, contact_name, direction, platform, device_name, device_line, "
    + NATIVE_ATTACHMENT_COLUMNS
)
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


_WHOLE_NATIVE_FORMATS = frozenset({"google_fi_history_csv", "google_fi_records_tsv", "google_photos_comments_json"})


class NativeExportRequest(BaseModel):
    """Bind a reviewed native source to one original Studio Package."""

    model_config = ConfigDict(extra="forbid")
    format: Literal["imessage_html", "google_voice_html", "textnow_html",
                    "google_fi_history_csv", "google_fi_records_tsv", "google_photos_comments_json"]
    thread_key: str = Field(default="", pattern=r"^(?:\+[1-9][0-9]{6,14})?$")
    zone: str = ""
    expected_count: int = Field(gt=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    version: str = Field(min_length=1)
    archive_member_operation: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")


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


async def _sql(*statements: str, **variables: Any) -> list[Any]:
    """Read through the SDK while preserving SurrealDB's JSON representation for SMS clients."""
    cfg = _analysis_config()
    # The server's JSON encoder preserves record IDs and full timestamp precision as sent by /sql.
    query = "\n".join(f"RETURN encoding::json::encode(({statement.removesuffix(';')}));" for statement in statements)
    try:
        results = await query_sdk_async(query, config=cfg, variables=variables)
    except AnalysisDBQueryError as exc:
        raise HTTPException(502, str(exc)) from None
    return [json.loads(result) for result in results]


def _message_table(table: str) -> bool:
    """Allow only registered message tables and return whether the layout is normalized."""
    if table not in MESSAGE_TABLES:
        raise HTTPException(404, "Message table not found")
    return table in NORMALIZED_SOURCES


def _nanp_e164(value: str) -> str | None:
    if not re.fullmatch(r"[+0-9 ().-]+", value.strip()):
        return None
    digits = re.sub(r"[^0-9]", "", value)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return "+1" + digits if re.fullmatch(r"[2-9][0-9]{2}[2-9][0-9]{6}", digits) else None


def _blocked_caller_target(value: Any) -> str | None:
    """Only literal *67 plus a valid NANP destination is caller-ID suppression."""
    if not isinstance(value, str) or not value.strip().startswith("*67"):
        return None
    return _nanp_e164(value.strip()[3:].strip())


def _legacy_blocked_keys(canonical: str) -> set[str]:
    number = canonical[2:]
    return {"67" + number, "671" + number, "*67" + number, "*671" + number, "*67+" + canonical[1:]}


async def _raw_caller_id_aliases(table: str, address: str | None = None) -> dict[str, str]:
    """Join legacy key aliases only when original dial strings prove every row."""
    if table not in RAW_TABLES:
        return {}
    params = {}
    scope = ""
    if address is not None:
        canonical = _nanp_e164(address) or _blocked_caller_target(address)
        if canonical is None and re.fullmatch(r"67[0-9]{10,11}", address):
            canonical = _nanp_e164(address[2:])
        if canonical is None:
            return {}
        scope = " AND thread_key IN $candidates"
        params["candidates"] = sorted(_legacy_blocked_keys(canonical))
    evidence, = await _sql(
        f"SELECT thread_key, address, count() AS n FROM {table} WHERE thread_key != NONE "
        f"AND string::starts_with(address ?? '', '*67'){scope} GROUP BY thread_key, address;",
        **params,
    )
    proofs: dict[str, tuple[str, int]] = {}
    conflicting = set()
    for row in evidence:
        key, target = row["thread_key"], _blocked_caller_target(row.get("address"))
        if not target or key not in _legacy_blocked_keys(target):
            conflicting.add(key)
            continue
        previous, count = proofs.get(key, (target, 0))
        if previous != target:
            conflicting.add(key)
        proofs[key] = (target, count + row["n"])
    candidates = sorted(set(proofs) - conflicting)
    if not candidates:
        return {}
    totals, = await _sql(
        f"SELECT thread_key, count() AS n FROM {table} WHERE thread_key IN $keys GROUP BY thread_key;",
        keys=candidates,
    )
    return {row["thread_key"]: proofs[row["thread_key"]][0] for row in totals
            if row["n"] == proofs[row["thread_key"]][1]}


async def _raw_thread_keys(table: str, address: str, *, aliases: dict[str, str] | None = None) -> list[str]:
    if aliases is None:
        aliases = await _raw_caller_id_aliases(table, address)
    canonical = aliases.get(address, address)
    return [canonical, *sorted(key for key, target in aliases.items() if target == canonical and key != canonical)]


def _collapse_raw_conversations(rows: list[dict], aliases: dict[str, str]) -> list[dict]:
    grouped = {}
    for row in rows:
        address = row["address"]
        key = aliases.get(address, address)
        item = grouped.setdefault(key, {"address": key, "message_count": 0, "last_date": None, "aliases": []})
        item["message_count"] += row["message_count"]
        if row.get("last_date") is not None and (item["last_date"] is None or row["last_date"] > item["last_date"]):
            item["last_date"] = row["last_date"]
        if key != address:
            item["aliases"].append(address)
    return sorted(grouped.values(), key=lambda item: (-(item["last_date"] or 0), item["address"]))


def _phone_registry_key(value: str) -> str:
    if suppressed := _blocked_caller_target(value):
        return suppressed[2:]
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


async def _contact_registry(numbers: set[str] | None = None) -> dict[str, set[tuple[str, str]]]:
    scope = " AND in.normalized_value IN $numbers" if numbers is not None else ""
    contacts, = await _sql(
        "SELECT in.normalized_value AS phone, out AS person, out.name AS name FROM identifies WHERE in.kind = 'phone'" + scope + ";",
        **({"numbers": sorted(numbers)} if numbers is not None else {}),
    )
    registry: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for row in contacts:
        phone = _phone_registry_key(row.get("phone") or "")
        label = _saved_contact_name(row.get("name"))
        if phone and label:
            registry[phone].add((row["person"], label))
    return registry


async def _attach_caller_alias_names(table: str, items: list[dict]) -> None:
    """Resolve the exact dial-to-canonical identity without changing native labels."""
    if table not in RAW_TABLES:
        return
    targets = [(item, target) for item in items
               if (target := _blocked_caller_target(item.get("original_address"))) and target in (item.get("addresses") or [])]
    if not targets:
        return
    registry = await _contact_registry({target for _, target in targets})
    for item, target in targets:
        matches = registry.get(target[2:], ())
        if len(matches) == 1:
            item["native_contact_name"] = item.get("contact_name")
            item["contact_name"] = next(iter(matches))[1]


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

    registry = await _contact_registry()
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


async def _message_sql(*statements, window=None, packed_page: bool = False):
    """Read a bounded page and its verified import references via the JS SDK."""
    from server.analysis.message_sdk import read_message_sdk

    queries = (*statements,
        "SELECT run_id, tables, xml_media.parts AS files FROM run WHERE status = 'completed' "
        "AND xml_media.version != NONE AND xml_media.version = source_b2_version_id "
        "AND xml_media.size = source_file_size;",
    )
    try:
        rows, *rest, imports = await read_message_sdk(queries, _analysis_config(), window=window)
    except AnalysisDBQueryError as exc:
        raise HTTPException(502, str(exc)) from None
    except asyncio.TimeoutError:
        raise HTTPException(504, "Message database read timed out") from None
    if packed_page:
        if len(rows) != 1 or not isinstance(rows[0], dict):
            raise HTTPException(502, "Message database page was invalid")
        page = rows[0]
        rows, total = page.get("rows"), page.get("total")
        if not isinstance(rows, list) or type(total) is not int or total < len(rows):
            raise HTTPException(502, "Message database page was invalid")
        rest = [[total]]
    by_record = {}
    for receipt in imports:
        table, = receipt["tables"]
        run = _run_id(receipt["run_id"])
        for file in receipt["files"]:
            key = (table, file["message"])
            by_record.setdefault(key, {}).setdefault((file["sha256"], file["path"]), (run, file))
    for row in rows:
        record = row.get("source_record") or row.get("xml_parent") or row.get("id", "")
        table, _, key = record.partition(":")
        row["xml_files"] = list(by_record.get((table, key.strip("\u27e8\u27e9")), {}).values())
    return [rows, *rest]


def _raw_source_href(table: str, record_key: str, source: dict) -> str | None:
    if not source.get("version") or not source.get("location"):
        return None
    return f"/v1/sms/tables/{table}/raw-records/{record_key}/original?" + urlencode(
        {"version": source["version"], "location": source["location"]}
    )


def _resolve_cell_original(workspace, cell: str, location: str, version: str) -> tuple[dict, dict]:
    """Resolve an exact current placement or a byte-verified prior identity, not a guessed path."""
    from propria_containerkit.preview import PinnedPreviewUnavailable
    from server.studio.cell_vault import CellVault
    from server.studio.placement import vault_location

    vault = CellVault(workspace, cell)
    matches = []
    for package, candidate in vault.moves.items():
        for member in candidate.get("members", []):
            if member.get("role") != "original" or not member.get("association_ids"):
                continue
            current = vault_location(candidate, member)
            previous = (vault.verified.get(member["operation"]) or {}).get("source") or {}
            for ref in (current, previous):
                if not all(ref.get(key) for key in ("storage_scheme", "bucket", "key", "version")):
                    continue
                address = f"{ref['storage_scheme']}:{ref['bucket']}/{ref['key']}"
                if (location, version) == (address, ref["version"]) and (
                    ref.get("sha256"), ref.get("size")
                ) == (member.get("sha256"), member.get("size")):
                    try:
                        move = vault.require_completed(package)
                    except PinnedPreviewUnavailable as exc:
                        raise HTTPException(exc.status, str(exc)) from exc
                    matches.append((move, member))
                    break
    if len(matches) != 1:
        raise HTTPException(409, "Original source and version do not resolve to a unique completed Cell member")
    return matches[0]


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
    for run, file in row.get("xml_files", []):
        index = file["index"]
        attachments.append({
            "media_id": f"{key}-{run}-{index}", "mime": file["mime_type"],
            "original_name": file["file_name"], "streamable": True,
            "href": f"/v1/sms/runs/{run}/attachments/{index}/content",
        })
    body, sender = row.get("body"), row.get("sender")
    if normalized:
        date, direction, addresses = row.get("date"), row.get("direction"), row.get("addresses") or []
    else:
        date = (row.get("date_local") if row.get("date_local") and row.get("date") is None
                else _message_time(row.get("date_sort", row.get("date")), milliseconds=True))
        mms = row.get("element") == "mms"
        box = row.get("msg_box" if mms else "type")
        native_direction = row.get("direction")
        direction = {"inbound": "received", "outbound": "sent", "received": "received", "sent": "sent"}.get(native_direction)
        if direction is None:
            direction = "received" if box == "1" else "sent" if box in ("2", "3", "4", "5", "6") else None
        if table in RAW_TABLES and (target := _blocked_caller_target(row.get("address"))) and address in _legacy_blocked_keys(target):
            address = target
        addresses = address.split(",")
        if direction == "received":
            sender = next((item.get("address") for item in row.get("addrs") or [] if item.get("type") == "137"), None)
            sender = sender or row.get("sender_number") or row.get("address")
        elif not sender:
            sender = row.get("sender_number") or row.get("sender_name")
        if mms and not body:
            text_parts = [part["text"] for part in parts
                          if str(part.get("ct") or "").strip().lower().startswith("text/plain")
                          and isinstance(part.get("text"), str) and part["text"].strip().lower() not in ("", "null")]
            body = " ".join(text_parts) or None
    message = {
        "id": record, "date": date, "body": body, "direction": direction, "sender": sender,
        "addresses": addresses, "attachments": attachments,
    }
    if isinstance(row.get("lexical_score"), (int, float)):
        message["lexical_score"] = row["lexical_score"]
    if not normalized:
        message["contact_name"] = row.get("contact_name") or row.get("sender_name")
        if table in RAW_TABLES and isinstance(row.get("address"), str):
            message["original_address"] = row["address"]
        for field in ("sender_number", "platform", "device_name", "device_line"):
            if row.get(field) is not None:
                message[field] = row[field]
        message["source"] = {
            "record": record, "raw_href": f"/v1/sms/tables/{table}/raw-records/{key}",
            **{field: row[f"source_{field}"] for field in ("name", "location", "version", "member", "position")
               if row.get(f"source_{field}") is not None},
        }
        href = _raw_source_href(table, key, message["source"])
        if href:
            message["source"]["href"] = href
    return {"type": "message", "message": message}


def _timeline_continuation(cursor: str, table: str = NORMALIZED_MESSAGE_TABLE) -> str:
    try:
        payload = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        date, record = json.loads(payload)
        if not isinstance(date, str) or datetime.fromisoformat(date).utcoffset() is None:
            raise ValueError
        if not isinstance(record, str) or not record.startswith(f"{table}:"):
            raise ValueError
    except (TypeError, ValueError):
        raise HTTPException(422, "Invalid message timeline cursor") from None
    timestamp = f"<datetime>{json.dumps(date)}"
    return (
        f"WHERE date >= {timestamp} "
        f"AND (date > {timestamp} OR id > type::record({json.dumps(record, ensure_ascii=False)}))"
    )


SearchMode = Literal["standard", "literal", "fuzzy"]

_PLAIN_MMS_TEXT = (
    "array::join(parts[WHERE type::is_string(text) AND text != '' AND "
    "string::lowercase(text) != 'null' AND "
    "string::starts_with(string::lowercase(ct ?? ''), 'text/plain')].text ?? [], ' ')"
)


def _plain_mms_match(word: str) -> str:
    return f"search::analyze('case_text', {_PLAIN_MMS_TEXT}) CONTAINSALL search::analyze('case_text', {word})"


def _indexed_fuzzy_word(q: str) -> bool:
    # Bound the number of MATCHES terms, not the number of matching records.
    # Other input retains the exact same typo search through the native scan.
    return re.fullmatch(r"[A-Za-z0-9]{3,12}", q.strip()) is not None


def _regex_literal(text: str) -> str:
    # Rust regex uses \x{...}; escaping all punctuation avoids interpreting
    # user-supplied regex operators, separators, quotes or control characters.
    return "".join(c if c.isalnum() or c == "_" else rf"\x{{{ord(c):x}}}" for c in text)


def _fuzzy_word_pattern(word: str) -> str:
    if len(word) < 3:
        return _regex_literal(word)
    alternatives = [_regex_literal(word)]
    for i in range(len(word)):
        # Substitution or deletion.
        alternatives.append(_regex_literal(word[:i]) + r"\w?" + _regex_literal(word[i + 1:]))
    for i in range(len(word) + 1):
        alternatives.append(_regex_literal(word[:i]) + r"\w" + _regex_literal(word[i:]))
    for i in range(len(word) - 1):
        alternatives.append(_regex_literal(word[:i] + word[i + 1] + word[i] + word[i + 2:]))
    return "(?:" + "|".join(dict.fromkeys(alternatives)) + ")"


def _fuzzy_pattern(q: str) -> str:
    # Keep the ASCII candidate alphabet and native regex exactly equivalent.
    # Unicode terms and phrases use native Unicode word boundaries and edits.
    if re.fullmatch(r"[A-Za-z0-9]+", q):
        return r"(?i)\b(?-u:" + _fuzzy_word_pattern(q) + r")\b"
    pieces = re.findall(r"\w+|\s+|[^\w\s]+", q)
    pattern = "".join(
        _fuzzy_word_pattern(piece) if re.match(r"\w", piece)
        else r"\W+" if piece.isspace() else _regex_literal(piece)
        for piece in pieces
    )
    return "(?i)" + (r"\b" if re.match(r"\w", q) else "") + pattern + (r"\b" if re.search(r"\w$", q) else "")


def _fuzzy_variants(word: str) -> tuple[str, ...]:
    word = word.lower()
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789_"
    terms = {word}
    for i in range(len(word)):
        terms.add(word[:i] + word[i + 1:])
        terms.update(word[:i] + c + word[i + 1:] for c in alphabet)
    for i in range(len(word) + 1):
        terms.update(word[:i] + c + word[i:] for c in alphabet)
    for i in range(len(word) - 1):
        terms.add(word[:i] + word[i + 1] + word[i] + word[i + 2:])
    return tuple(sorted(terms))


def _balanced_or(terms: list[str]) -> str:
    if len(terms) == 1:
        return terms[0]
    middle = len(terms) // 2
    return f"({_balanced_or(terms[:middle])} OR {_balanced_or(terms[middle:])})"


def _fuzzy_predicate(table: str, text: str, q: str, *, indexed: bool) -> str:
    regex = json.dumps(_fuzzy_pattern(q), ensure_ascii=False)
    exact = f"string::matches({text}, <regex>{regex})"
    if not indexed or not _indexed_fuzzy_word(q):
        return exact
    # The existing case_text index is a candidate superset: its stem/ASCII
    # analyzer may find extra rows, including non-plain MMS parts. The exact
    # regex applied to body + plain text parts rejects those false positives.
    fields = ("body", "parts.text") if table in RAW_TABLES else ("body",)
    candidates = _balanced_or([
        f"{field} @@ {json.dumps(variant)}" for field in fields for variant in _fuzzy_variants(q)
    ])
    return f"({candidates}) AND {exact}"


async def _search_backend(table: str, q: str, mode: SearchMode) -> str | None:
    if not q.strip():
        return None
    if mode == "literal" or (mode == "fuzzy" and not _indexed_fuzzy_word(q)):
        return mode
    if table == NORMALIZED_MESSAGE_TABLE and mode == "standard":
        return "bm25"
    # CONCURRENTLY adds the definition before its build is ready. Do not
    # switch to MATCHES until the actual configured database confirms readiness.
    names = [NORMALIZED_SOURCES[table][1]] if table in NORMALIZED_SOURCES else [f"{table}_body_fts"]
    if table in RAW_TABLES:
        names.append(f"{table}_parts_fts")
    fallback = "fuzzy" if mode == "fuzzy" else "literal_fallback"
    info, = await _sql(f"INFO FOR TABLE {table};")
    if not set(names).issubset(info.get("indexes", {})):
        return fallback
    states = await _sql(*(f"INFO FOR INDEX {name} ON {table};" for name in names))
    if not all(state.get("building", {}).get("status") == "ready" for state in states):
        return fallback
    return "fuzzy_indexed" if mode == "fuzzy" else "bm25"


def _lexical_score(table: str, q: str, backend: str | None) -> str | None:
    if backend != "bm25":
        return None
    if table in RAW_TABLES:
        word = json.dumps(q.strip(), ensure_ascii=False)
        # The index also contains metadata parts. They cannot contribute to
        # the score unless the visible plain-text parts match the analyzed terms.
        return (f"math::max([search::score(1), IF {_plain_mms_match(word)} "
                "{ search::score(2) } ELSE { 0 }])")
    return "search::score(1)"


def _search_order(sort: str, date: str, score: str | None) -> str:
    if sort == "relevance":
        if score is None:
            raise HTTPException(422, "Relevance sorting requires an indexed standard text search.")
        return f"lexical_score DESC, {date}, id"
    return _workspace_sort(sort, date)


def _message_filters(table: str, start: datetime | None, end: datetime | None, q: str,
                     mode: SearchMode = "standard", *, indexed: bool = True) -> list[str]:
    if any(t is not None and t.utcoffset() is None for t in (start, end)) or (start and end and start >= end):
        raise HTTPException(422, "Use increasing dates with time zones.")
    filters = []
    for bound, op in ((start, ">="), (end, "<")):
        if bound is None:
            continue
        if table in NORMALIZED_SOURCES:
            filters.append(f"date {op} <datetime>{json.dumps(bound.astimezone(UTC).isoformat())}")
        else:
            field = "date_sort" if table in EXPORT_MESSAGE_TABLES else "<int>date"
            filters.append(f"{field} {op} {int(bound.timestamp() * 1000)}")
    if q.strip():
        word = json.dumps(q.strip(), ensure_ascii=False)
        text = f"string::concat(body ?? '', ' ', {_PLAIN_MMS_TEXT})" if table in RAW_TABLES else "body ?? ''"
        if mode == "fuzzy":
            filters.append(_fuzzy_predicate(table, text, q.strip(), indexed=indexed))
        elif mode == "standard" and indexed:
            predicate = f"body @1@ {word}"
            if table in RAW_TABLES:
                predicate = f"({predicate} OR (parts.text @2@ {word} AND {_plain_mms_match(word)}))"
            filters.append(predicate)
        else:
            filters.append(f"string::contains(string::lowercase({text}), string::lowercase({word}))")
    return filters


_CONTACT_FACET_FIELDS = {
    True: ("sender.name", "sender.canonical_name", "sender.normalized_value", "raw.address",
           "thread.counterparts.name", "thread.counterparts.normalized_value"),
    False: ("contact_name", "sender_name", "sender_number", "thread_key"),
}
_DEVICE_FACET_FIELDS = {
    True: ("device.model_name", "raw.device_name", "device.native_key", "device.line.normalized_value"),
    False: ("device_name", "device_line"),
}


def _facet_values(value: Any, *, address: bool = False) -> list[str]:
    if isinstance(value, list):
        return [part for item in value for part in _facet_values(item, address=address)]
    if not isinstance(value, str):
        return []
    parts = re.split(r"[,~]", value) if address else [value]
    result = []
    for part in parts:
        part = part.strip()
        if (not part or len(part) > 256 or part.casefold() in {"none", "null", "unknown", "(unknown)", "n/a"}
                or re.search(r"[0-9a-f]{24,}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", part, re.I)
                or re.match(r"^[a-z_][a-z0-9_]*:", part, re.I)):
            continue
        if address:
            digits = re.sub(r"[^0-9]", "", part)
            is_phone = bool(re.fullmatch(r"\+?[0-9 ().-]+", part)) and (
                (part.startswith("+") and 7 <= len(digits) <= 15)
                or len(digits) == 10 or (len(digits) == 11 and digits.startswith("1"))
            )
            if not is_phone and not re.fullmatch(r"[^\s@]+@[^\s@]+", part):
                continue
        elif re.fullmatch(r"[0-9]{16,}", part):
            continue
        result.append(part)
    return result


async def _workspace_facets(table: str, dimension: str, q: str, limit: int, address: str | None) -> dict:
    """Grouped, bounded read of the same persisted fields the message filters use."""
    normalized = _message_table(table)
    if dimension == "platform" and not normalized:
        raise HTTPException(422, "Platform is available on the normalized message table only.")
    scope = []
    variables = {"facet_limit": limit + 1, "facet_search": q.strip().lower()}
    if address:
        if normalized and not address.startswith(f"{NORMALIZED_SOURCES[table][0]}:"):
            raise HTTPException(404, "Conversation not found")
        if normalized:
            scope.append("thread = type::record($facet_address)")
            variables["facet_address"] = address
        else:
            keys = await _raw_thread_keys(table, address)
            if len(keys) == 1:
                scope.append("thread_key = $facet_address")
                variables["facet_address"] = keys[0]
            else:
                scope.append("thread_key IN $facet_addresses")
                variables["facet_addresses"] = keys
    if dimension == "direction":
        values = ("received", "sent")
        statements = []
        for value in values:
            predicate = " AND ".join([*scope, *_workspace_filters(table, "", "", "", value)])
            statements.append(f"SELECT VALUE id FROM {table} WHERE {predicate} LIMIT 1;")
        rows = await _sql(*statements, **variables)
        options = [{"value": value, "label": value.title()} for value, found in zip(values, rows, strict=True)
                   if found and (not q.strip() or q.strip().lower() in value)]
        return {"items": options[:limit], "has_more": len(options) > limit}
    fields = (_CONTACT_FACET_FIELDS[normalized] if dimension == "contact" else
              _DEVICE_FACET_FIELDS[normalized] if dimension == "device" else ("platform",))
    # A Facebook conversation key is a platform account/thread ID, not a
    # phone number. It is not a human contact label.
    if dimension == "contact" and table == "facebook_raw":
        fields = tuple(field for field in fields if field != "thread_key")
    statements = []
    for field in fields:
        filters = [*scope, f"{field} != NONE"]
        if q.strip():
            filters.append(f"string::contains(string::lowercase(type::string({field} ?? '')), $facet_search)")
        statements.append(f"SELECT {field} AS value, count() AS n FROM {table} WHERE "
                          + " AND ".join(filters)
                          + f" GROUP BY {field} ORDER BY n DESC LIMIT $facet_limit;")
    results = await _sql(*statements, **variables)
    found: dict[str, tuple[str, int]] = {}
    for field, rows in zip(fields, results, strict=True):
        # Address-bearing fields may contain native group keys; expose only
        # literal phone/email values already accepted by the search predicate.
        is_address = field in {"sender.normalized_value", "raw.address", "thread.counterparts.normalized_value",
                               "sender_number", "thread_key", "device.line.normalized_value", "device_line"}
        for row in rows:
            for value in _facet_values(row.get("value"), address=is_address):
                key = value.casefold()
                if q.strip() and q.strip().casefold() not in key:
                    continue
                old = found.get(key)
                count = row.get("n") or 0
                if old is None or count > old[1]:
                    found[key] = (value, count)
    ordered = sorted(found.values(), key=lambda entry: (-entry[1], entry[0].casefold()))
    return {"items": [{"value": value, "label": value} for value, _ in ordered[:limit]],
            "has_more": len(ordered) > limit or any(len(rows) > limit for rows in results)}


def _workspace_filters(table: str, contact: str, platform: str, device: str, direction: str) -> list[str]:
    """Filters run against the saved collection before paging, never on a loaded page."""
    normalized = table in NORMALIZED_SOURCES
    native_export = table in EXPORT_MESSAGE_TABLES
    filters = []
    def contains(field: str, value: str) -> str:
        return f"string::contains(string::lowercase(type::string({field} ?? '')), string::lowercase({json.dumps(value, ensure_ascii=False)}))"
    if contact.strip():
        fields = _CONTACT_FACET_FIELDS[normalized]
        filters.append("(" + " OR ".join(contains(field, contact.strip()) for field in fields) + ")")
    if platform.strip():
        if normalized:
            filters.append(contains("platform", platform.strip()))
        elif not native_export and platform.strip().lower() in ("sms", "mms"):
            filters.append(f"element = {json.dumps(platform.strip().lower())}")
        else:
            filters.append(contains("platform", platform.strip()))
    if device.strip():
        fields = _DEVICE_FACET_FIELDS[normalized]
        filters.append("(" + " OR ".join(contains(field, device.strip()) for field in fields) + ")")
    if direction:
        if direction not in ("sent", "received"):
            raise HTTPException(422, "Direction must be sent or received.")
        if normalized:
            filters.append(f"direction = {json.dumps(direction)}")
        elif native_export:
            native = "outbound" if direction == "sent" else "inbound"
            filters.append(f"direction IN {json.dumps([direction, native])}")
        else:
            boxes = ["2", "3", "4", "5", "6"] if direction == "sent" else ["1"]
            filters.append(f"((element = 'mms' AND msg_box IN {json.dumps(boxes)}) OR (element != 'mms' AND type IN {json.dumps(boxes)}))")
    return filters


def _workspace_sort(sort: str, date: str) -> str:
    if sort in ("asc", "date", "date_asc"):
        return f"{date}, id"
    if sort in ("desc", "date_desc"):
        return f"{date} DESC, id DESC"
    raise HTTPException(422, "Sort by date ascending or descending.")


def _timeline_items(rows: list[dict], table: str = NORMALIZED_MESSAGE_TABLE) -> list[dict]:
    items = []
    for row in rows:
        message = _message_item(table, "", row, normalized=True)["message"]
        message.update(thread=row.get("thread"), recipients=row.get("recipients") or [],
                       recipient_names=row.get("recipient_names") or [],
                       recipient_ids=row.get("recipient_ids") or [], sender_id=row.get("sender_id"),
                       platform=row.get("platform"), kind=row.get("kind"), device_line=row.get("device_line"),
                       device_name=row.get("device_name"), counterpart=row.get("counterpart"),
                       sender_number=row.get("sender_number"))
        # Canonical linked names are separate from the original native label
        # and address; a sent message must not show the device owner as peer.
        peer_names = ", ".join(dict.fromkeys(name for name in row.get("counterpart_names") or [] if name))
        message["contact_name"] = peer_names or row.get("native_contact_name")
        message["native_contact_name"] = row.get("native_contact_name")
        message["source"] = {
            field: row[f"source_{field}"] for field in ("name", "location", "version", "member", "position", "record")
            if row.get(f"source_{field}") is not None
        }
        if table == KATRINA_NORMALIZED_TABLE:
            message["source"].update({"cell_id": row.get("cell_id"), "kind": row.get("source_kind")})
            message.update(source_time_status=row.get("source_time_status"), source_time=row.get("source_time"),
                           screenshot=row.get("screenshot"), holder_direction_uncertain=row.get("holder_direction_uncertain"))
        raw_id = message["source"].get("record")
        if isinstance(raw_id, str) and ":" in raw_id:
            raw_table = raw_id.split(":", 1)[0]
            if raw_table in MESSAGE_TABLES and raw_table not in NORMALIZED_SOURCES:
                raw_key = base64.urlsafe_b64encode(raw_id.encode()).decode().rstrip("=")
                message["source"]["raw_href"] = f"/v1/sms/tables/{raw_table}/raw-records/{raw_key}"
                href = _raw_source_href(raw_table, raw_key, message["source"])
                if href:
                    message["source"]["href"] = href
        items.append(message)
    return items


async def message_context(anchor: str, radius: int, *, revision: str | None = None) -> list[dict]:
    """Resolve both sides using the reader's exact (date, id) order."""
    table = anchor.split(":", 1)[0]
    if table not in NORMALIZED_SOURCES or not anchor.startswith(f"{table}:") or not 1 <= radius <= 10:
        raise HTTPException(422, "Expected a message anchor and a valid radius")
    if revision is not None and table != NORMALIZED_MESSAGE_TABLE:
        raise HTTPException(422, "Revision-pinned analysis is not enabled for this message source")
    predicate = ""
    if revision is not None:
        from server.analysis.message_revisions import MESSAGE_PIN

        predicate = f" WHERE raw.id != NONE AND {MESSAGE_PIN} = $revision"
    query = f"""
LET $hit = SELECT * FROM ONLY type::record($anchor){predicate};
IF $hit = NONE OR $hit.thread = NONE {{ RETURN '[]'; }};
 LET $before = SELECT id, date FROM {table} WHERE thread = $hit.thread AND (date < $hit.date OR (date = $hit.date AND id < $hit.id)) ORDER BY date DESC, id DESC LIMIT $radius;
 LET $after = SELECT id, date FROM {table} WHERE thread = $hit.thread AND (date > $hit.date OR (date = $hit.date AND id > $hit.id)) ORDER BY date, id LIMIT $radius;
 RETURN encoding::json::encode((SELECT {_normalized_columns(table)} FROM array::concat($before.id, [$hit.id], $after.id) ORDER BY date, id));
"""
    result = await query_sdk_async(query, config=_analysis_config(),
                                   variables={"anchor": anchor, "radius": radius, "revision": revision})
    rows = json.loads(result[-1])
    hit = next((r for r in rows if r["id"] == anchor), None)
    if not hit or not hit.get("thread") or any(r.get("thread") != hit["thread"] for r in rows):
        detail = "Message revision changed or its thread is unavailable" if revision is not None else "Exact message context unavailable"
        raise HTTPException(409 if revision is not None else 404, detail)
    return _timeline_items(rows, table)


def _single_scan_page(table: str, columns: str, selection: str, order: str, offset: int, limit: int) -> str:
    """Reuse one ordered matching-ID scan for its exact total and bounded page."""
    date = ("date" if table in NORMALIZED_SOURCES else "date_sort" if table in EXPORT_MESSAGE_TABLES
            else "<int>date AS date_sort")
    # Explicit half-open range avoids array::slice's version-dependent numeric
    # third-argument interpretation; the exact offset, limit and count agree.
    return (
        f"SELECT array::len(ids) AS total, (SELECT {columns} FROM "
        f"array::slice($parent.ids, {offset}..{offset + limit}) ORDER BY {order}) AS rows "
        f"FROM [{{ids: (SELECT id, {date} FROM {table} {selection} ORDER BY {order}).id}}];"
    )


async def _message_timeline(cursor: str | None, limit: int, *, filters: list[str], offset: int | None,
                             sort: str = "asc", score: str | None = None, fuzzy: bool = False,
                             table: str = NORMALIZED_MESSAGE_TABLE) -> dict[str, Any]:
    if table not in NORMALIZED_SOURCES:
        raise HTTPException(404, "Normalized message table not found")
    columns = _normalized_columns(table)
    order = _search_order(sort, "date", score)
    selection = _timeline_continuation(cursor, table) if cursor else ""
    # Sort the small record projection before resolving its linked source and device fields.
    if filters:
        selection = "WHERE " + " AND ".join(filters)
    numbered = offset is not None or bool(filters) or (table == KATRINA_NORMALIZED_TABLE and cursor is None)
    # The standard full timeline uses a typed, server-side Surqlize page of
    # record IDs. Filtered/cursor views retain the existing indexed SQL
    # predicates; both paths use the official JavaScript SDK connection.
    sdk_window = None
    if fuzzy:
        statements = [_single_scan_page(table, columns,
                                        selection, order, offset or 0, limit + 1)]
    elif sort == "relevance":
        # The score is meaningful only in the query whose MATCHES predicate
        # produced it. Keep that projection and a stable date/id tie-break.
        statements = [f"SELECT {columns}, {score} AS lexical_score "
                      f"FROM {table} {selection} ORDER BY {order} LIMIT {limit + 1} START {offset or 0};"]
    elif not selection:
        sdk_window = {"offset": offset or 0, "limit": limit + 1, "descending": sort in ("desc", "date_desc")}
        if table != NORMALIZED_MESSAGE_TABLE:
            sdk_window["table"] = table
        source = "$sdk_window_ids"
        statements = [f"SELECT {columns} FROM {source} ORDER BY {order};"]
    else:
        source = f"(SELECT id, date FROM {table} {selection} ORDER BY {order} LIMIT {limit + 1} START {offset or 0}).id"
        statements = [f"SELECT {columns} FROM {source} ORDER BY {order};"]
    if numbered and not fuzzy:
        statements.append(f"SELECT VALUE count() FROM {table} {selection} GROUP ALL;")
    rows, *counts = await _message_sql(*statements, window=sdk_window, packed_page=fuzzy)
    next_cursor = None
    if len(rows) > limit:
        boundary = rows[limit - 1]
        payload = json.dumps([boundary["date"], boundary["id"]], ensure_ascii=False).encode()
        next_cursor = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    items = _timeline_items(rows[:limit], table)
    if items:
        marks = await _message_notes([m["id"] for m in items])
        for message in items:
            if message["id"] in marks:
                message["annotation"] = marks[message["id"]]
    if numbered:
        return {"items": items, "total": counts[0][0] if counts[0] else 0,
                "next_offset": (offset or 0) + limit if next_cursor else None}
    return {"items": items, "next_cursor": next_cursor}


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
        status = await placement.placement_status(container_id=cell_id, after=after, limit=2000)
        complete = {p["package_id"]: p.get("processing_ready") is True
                    for p in status["packages"] if p["status"] == "placed"}
        for member in status["files"]:
            if member["package_id"] not in complete:
                continue
            location = member["location"]
            if member["placed"] and member["package_id"] and location.get("version"):
                home = status["home"]
                if location.get("storage_scheme") == "seafile":
                    # Keep the same source_id across a backend move. Only the receipt locates bytes.
                    if location["key"] != home["folder"] + "/" + member["path"]:
                        raise HTTPException(409, "File is outside its current Cell")
                    location = location | {"key": home["prefix"] + member["path"]}
                yield home["prefix"], location, member["package_id"], complete[member["package_id"]]
        after = status.get("next_cursor")
        if not after:
            return


async def _sources(app: FastAPI, *, review: bool = False) -> list[dict[str, Any]]:
    """List the same committed Package placements that Process can resolve."""
    from server.studio.cell_vault import CellVault

    placement = _placement_service(app)
    prefix = _setting("SMSRAW_SOURCE_PREFIX")
    cells = await run_in_threadpool(placement.workspace.list_created_containers)
    async def read_cell(cell):
        items = []
        vault = None
        holder = HOLDER_BY_CELL.get(cell["label"])
        if not holder or (review and holder != "matt"):
            return items
        async for _, location, package_id, ready in _placed_files(placement, cell["unit_id"]):
            if review and not ready:
                continue
            key = location["key"]
            if key.startswith(prefix) and _is_original_backup(key):
                # A historical Drive placement can outlive its parent folder. Keep
                # the receipt but never offer a trashed export for a new import.
                if not ready and location.get("storage_scheme") == "gdrive":
                    from casebible_index.gdrive_store import parse_version_id
                    from casebible_index.object_store import ObjectStoreError

                    file_id, _ = parse_version_id(location["version"])
                    try:
                        async with placement.object_store(*_placed_store(location)) as drive:
                            metadata = await drive._get_file_by_id(file_id, allow_not_found=True)
                    except ObjectStoreError:
                        # A provider outage is not evidence that the owner discarded a file.
                        metadata = None
                    if metadata and metadata.get("trashed") is True:
                        continue
                item = _source_item(location)
                if ready:
                    try:
                        if vault is None:
                            vault = await run_in_threadpool(CellVault, placement.workspace, cell["unit_id"])
                        pin = await run_in_threadpool(resolve_sms, placement.workspace, cell["unit_id"],
                                                      package=package_id, key=key, vault=vault)
                    except HTTPException as exc:
                        if exc.status != 409:
                            raise
                        ready = False
                    else:
                        item.update(b2_address=pin.address, size=pin.size)
                items.append(item | {
                    "cell_id": cell["unit_id"], "cell_label": cell["label"], "holder": holder,
                    "package_id": package_id, "processing_ready": ready,
                })
        return items

    items = []
    for start in range(0, len(cells), 3):
        for sources in await asyncio.gather(*(read_cell(cell) for cell in cells[start:start + 3])):
            items.extend(sources)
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


async def _placed_source(placement: Any, key: str) -> PinnedBackup:
    """Resolve the exact key through the current committed Studio placement."""
    from propria_containerkit.locations import primary_storage_home_prefix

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
            return await run_in_threadpool(resolve_sms, placement.workspace, cell_id, package=package_id, key=key)
    raise HTTPException(409, "The SMS source has no current pinned Package placement")


async def _pinned(app: FastAPI, source_id: str) -> PinnedBackup:
    return await _placed_source(_placement_service(app), _source_key(source_id))


async def _worker_info(action: str, pin: PinnedBackup | None = None, **params):
    from server.studio.vault_delivery import worker_info

    timeout = float(NAMES["process_seconds"]) if action == "lint" else 100
    return await worker_info(action, pin.proof if pin else None, timeout=timeout, **params)


async def _lint(app: FastAPI, source_id: str) -> dict[str, Any]:
    return await _worker_info("lint", await _pinned(app, source_id))


async def _stored_lint(app: FastAPI, source_id: str) -> dict[str, Any]:
    """The stored lint result of a backup; 409 when it has not been linted, or was linted at another file version."""
    pin = await _pinned(app, source_id)
    document = await _worker_info("lint.json", pin)
    if document is None:
        raise HTTPException(409, "This backup has not been linted yet: POST /v1/sms/sources/{source_id}/lint")
    if document.get("b2_version_id") != pin.version:
        raise HTTPException(409, "The stored lint result is for another version of this backup: lint it again")
    return document


async def _known_failed_lint(pin: PinnedBackup) -> bool:
    lint = await _worker_info("lint.json", pin)
    return bool(lint and lint.get("b2_version_id") == pin.version and lint.get("ok") is False)


async def _exact_runs(pin: PinnedBackup, identity: tuple[str, str]):
    address, version = identity
    holder = pin.proof["holder"]
    table = RAW_TABLE if holder == "matt" else NAMES["holder_raw_tables"][holder]
    fields = {"cell_id": pin.cell_id, "backup_holder": holder, "source_b2_address": address,
              "source_b2_version_id": version, "source_file_size": pin.size,
              "package_dir": pin.inside.split("/", 1)[0] + "/", "status": "completed"}
    where = " AND ".join(f"{name} = {json.dumps(value)}" for name, value in fields.items())
    runs, = await _sql(f"SELECT run_id, own_lines_used_for_key, tables FROM run WHERE {where}")
    return [run for run in runs if table in (run.get("tables") or []) and RUN_ID.fullmatch(run["run_id"])]


async def _thread_index(pin: PinnedBackup) -> dict[str, Any] | None:
    """Reopen an unchanged index without a rescan or reusing another device's grouping."""
    document = await _worker_info("threads.json", pin)
    if not document or document.get("schema") != "propria.sms-threads/v1":
        return None
    if document.get("source") == f"{pin.address}@{pin.version}":
        return document
    if pin.original and document.get("source") == "@".join(pin.original):
        lines = document.get("own_lines")
        if isinstance(lines, list) and any(
            run.get("own_lines_used_for_key") == lines for run in await _exact_runs(pin, pin.original)
        ):
            return document
    return None


async def saved_message_preview(app, source_ref: str, body=None):
    """Resolve a Studio tree reference back to the exact moved source, without a provider lookup."""
    from urllib.parse import unquote, urlsplit
    from propria_containerkit.locations import primary_storage_home_prefix
    from server.studio.cell_vault import CellVault

    location = urlsplit(source_ref)
    key = primary_storage_home_prefix() + unquote(location.path).removeprefix("/")
    if not _is_original_backup(key):
        raise HTTPException(404, "This is not an SMS backup")
    pin = await _placed_source(_placement_service(app), key)
    if CellVault.uri(pin.proof) != source_ref:
        raise HTTPException(409, "Backup no longer matches the Package")
    if body is None:
        return {"root_id": pin.cell_id, "key": key, "source_ref": source_ref, "byte_length": pin.size,
                "etag": pin.proof["sha256"], "provider_version_id": pin.version}
    if (body.root_id != pin.cell_id or body.key != key or body.expected_byte_length != pin.size
            or body.expected_etag != pin.proof["sha256"] or body.expected_provider_version_id != pin.version):
        raise HTTPException(409, "File revision changed. Reopen the Package.")
    if body.cursor is not None and not re.fullmatch(r"[1-9][0-9]{0,5}", body.cursor):
        raise HTTPException(422, "Invalid message page")
    return await _saved_page(app, pin, int(body.cursor or "1"), body.limit)


def _preview_sender(row, direction):
    """Keep a group thread separate from the originating address of each MMS."""
    if direction != "received":
        return {}
    if row.get("element") == "mms":
        senders = {a["address"] for a in row.get("addrs") or []
                   if str(a.get("type")) == "137" and a.get("address")}
        if len(senders) != 1:
            return {}
        address, = senders
    else:
        address = row.get("address")
    if not isinstance(address, str) or address.strip().lower() in ("", "insert-address-token", "null"):
        return {}
    if re.search(r"[,~]", address):
        return {}
    result = {"sender": address}
    thread = row.get("thread_key") or ""
    name = _saved_contact_name(row.get("contact_name"))
    phone = _phone_registry_key(address)
    if name and not re.search(r"[,~]", thread) and (
        address == thread or (phone and phone == _phone_registry_key(thread))
    ):
        result.update(sender_name=name, sender_name_source="backup")
    return result


async def _fill_preview_names(messages):
    unresolved = [msg for msg in messages if msg.get("sender") and not msg.get("sender_name")]
    if unresolved:
        registry = await _contact_registry()
        for msg in unresolved:
            matches = registry.get(_phone_registry_key(msg["sender"]), ())
            if len(matches) == 1:
                msg.update(sender_name=next(iter(matches))[1], sender_name_source="registry")


async def _saved_page(app, pin: PinnedBackup, page: int, size: int = 25):
    """Read a bounded page of previously selected messages from this exact Package only."""
    identities = [(pin.address, pin.version)]
    if pin.original:
        identities.append(pin.original)
    ids = [run["run_id"] for identity in identities for run in await _exact_runs(pin, identity)]
    if not ids and pin.original:
        from server.studio.retained_sms import recovered_preview_run
        ids = [await recovered_preview_run(_placement_service(app).workspace, pin)]
    if not ids:
        raise HTTPException(409, "No saved messages for this backup revision")
    holder = pin.proof["holder"]
    table = RAW_TABLE if holder == "matt" else NAMES["holder_raw_tables"][holder]
    rows, = await _message_sql(
        f"SELECT {RAW_MESSAGE_COLUMNS}, thread_key, contact_name FROM {table} "
        f"WHERE array::intersect(runs, {json.dumps(ids)}) != [] "
        f"ORDER BY date_sort, id LIMIT {size + 1} START {(page - 1) * size}"
    )
    messages = []
    for row in rows[:size]:
        msg = _message_item(table, row.get("thread_key") or row.get("address") or "", row, normalized=False)["message"]
        text = msg["body"] or ""
        messages.append({
            "id": msg["id"], "kind": row.get("element"), "date_ms": row.get("date_sort"),
            "direction": msg["direction"] or "unknown", "participants": msg["addresses"],
            **_preview_sender(row, msg["direction"]),
            "body": text[:3000], "body_truncated": len(text) > 3000,
            "attachments": [{"content_type": part["mime"], "name": part["original_name"] or "",
                             "href": part.get("href")}
                            for part in msg["attachments"]],
        })
    await _fill_preview_names(messages)
    from server.studio.cell_vault import CellVault
    return {"status": "ready", "page_id": str(page), "messages": messages,
            "source": {"version_id": pin.version, "byte_length": pin.size, "etag": pin.proof["sha256"],
                       "source_ref": CellVault.uri(pin.proof)},
            "next_cursor": str(page + 1) if len(rows) > size else None, "scanned_bytes": 0, "preview_only": True}


async def _workflow(name: str, argument: Any, *extra: Any, timeout: float) -> Any:
    """Run one SMS workflow to its answer; an unknown source answers 404."""
    try:
        queue = _setting("PROPRIA_VAULT_WORKER_QUEUE")
        argument = {**argument, "message_index_queue": _setting("PROPRIA_WORKSPACE_WORKFLOW_QUEUE")}
        answer = await execute(name, argument, f"sms-raw-{uuid.uuid4().hex}", timeout=timeout, args=extra,
                               env={**os.environ, "PROPRIA_WORKSPACE_WORKFLOW_QUEUE": queue})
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
    # Older Note / Flag clients omit these fields. An omitted field preserves
    # the previous revision; a false Boolean or empty display_name clears it.
    reviewed: bool | None = None
    case_relevant: bool | None = None
    display_name: str | None = Field(default=None, max_length=256)
    contact_id: str | None = Field(default=None, max_length=1024)


_MESSAGE_NOTE_DEFAULTS = {
    "revision": 0, "important": False, "sentiment": "", "disputed": False, "notes": "",
    "reviewed": False, "case_relevant": False, "display_name": "", "contact_id": "",
}


async def _message_notes(ids: list[str]) -> dict[str, dict]:
    if not ids:
        return {}
    rows, = await _sql(
        "SELECT source_key, revision, important, sentiment, disputed, notes, reviewed, case_relevant, display_name, contact_id "
        "FROM context_source_annotation WHERE source_key IN $ids ORDER BY revision;",
        ids=ids,
    )
    # Old SCHEMALESS records do not have the new fields. Never rewrite them;
    # return typed defaults for fields that were not recorded in that revision.
    marks = {row["source_key"]: {**_MESSAGE_NOTE_DEFAULTS,
             **{k: v for k, v in row.items() if k != "source_key" and v is not None}}
             for row in rows}
    contact_ids = sorted({mark["contact_id"] for mark in marks.values() if mark["contact_id"]})
    if contact_ids:
        contacts, = await _sql(
            "SELECT id, name, canonical_name FROM person WHERE type::string(id) IN $contacts "
            "AND merged_into = NONE;",
            contacts=contact_ids,
        )
        labels = {row["id"]: _saved_contact_name(row.get("name")) or _saved_contact_name(row.get("canonical_name"))
                  for row in contacts}
        for mark in marks.values():
            # Resolved registry label is a read projection, not a stored rename.
            mark["contact_name"] = labels.get(mark["contact_id"]) or ""
    return marks


async def _attach_message_notes(items: list[dict]) -> None:
    """Hydrate a page with one batch read, keeping native row fields intact."""
    marks = await _message_notes([item["id"] for item in items])
    for item in items:
        if item["id"] in marks:
            item["annotation"] = marks[item["id"]]


async def _validate_message_contact(contact_id: str) -> None:
    if contact_id == "":
        return
    if not contact_id.startswith("person:") or len(contact_id) <= len("person:"):
        raise HTTPException(422, "Select an existing contact")
    rows, = await _sql(
        "SELECT VALUE id FROM type::record($contact_id) WHERE merged_into = NONE;",
        contact_id=contact_id,
    )
    if rows != [contact_id]:
        raise HTTPException(422, "Select an existing active contact")


async def _message_note(message_id: str) -> dict:
    table, separator, key = message_id.partition(":")
    if table not in MESSAGE_TABLES or not separator or not key or len(message_id) > 1024:
        raise HTTPException(422, "Select a message in an available message table")
    rows, = await _sql("SELECT VALUE id FROM type::record($message_id);", message_id=message_id)
    if rows != [message_id]:
        raise HTTPException(404, "Message not found")
    # An annotation belongs to the exact selected record. A raw record, a
    # normalized projection, and globally identified contacts are not aliases.
    return (await _message_notes([message_id])).get(message_id, dict(_MESSAGE_NOTE_DEFAULTS))


def register_sms_routes(app: FastAPI) -> None:
    """Mount /v1/sms/*; errors take the /v1 {error, detail} shape (server/api/errors.py)."""
    from server.api.sms_thread_decisions import register_sms_thread_decisions

    from server.api.message_progress import register_progress
    register_progress(app, NAMES["process_workflow"])
    register_sms_thread_decisions(app, _sql)

    @app.post("/v1/sms/packages/{package_id}/process", tags=["sms"])
    async def process_native_export(package_id: str, body: NativeExportRequest, request: Request) -> Any:
        """Process one owner-reviewed, version-pinned native source."""
        from server.api.cell_routes import owner

        actor = owner(request).subject
        whole = body.format in _WHOLE_NATIVE_FORMATS
        if (whole and (body.thread_key or body.zone)) or (not whole and not body.thread_key):
            raise HTTPException(422, "Use a direct conversation for thread formats, or a whole pinned source for account history")
        if body.archive_member_operation and not whole:
            raise HTTPException(422, "Archive derivatives require an approved whole-source template")
        placement = _placement_service(app)
        # Resolve against the current completed move once. resolve_sms checks both
        # the selected original revision and digest, and supplies the device owner.
        package = await run_in_threadpool(placement.workspace.package_document, package_id, member_limit=1)
        if not package or not package.get("adopted"):
            raise HTTPException(409, "Cell move incomplete")
        cell_id = package["owner_container_id"]
        pin = await run_in_threadpool(resolve_sms, placement.workspace, cell_id,
                                      package=package_id, revision=(body.version, body.sha256),
                                      **({"archive_member_operation": body.archive_member_operation}
                                         if body.archive_member_operation else {}))
        holder = pin.proof["holder"]
        if holder != "matt":
            raise HTTPException(409, "This review applies only to the owner's SMS Cell")
        location = {"key": pin.key, "storage_scheme": pin.store["scheme"],
                    "bucket": pin.store["bucket"], "size": pin.size}
        if not whole:
            filename = PurePosixPath(location["key"]).name
            peer = re.match(r"^\+[0-9]+(?= - |\.)", filename)
            if peer and peer.group() != body.thread_key:
                raise HTTPException(409, "The export names a different conversation")
            decisions, = await _sql("SELECT VALUE decision FROM sms_thread_decision WHERE thread_key = $thread",
                                    thread=body.thread_key)
            if decisions != ["keep"]:
                raise HTTPException(409, "Review this conversation and save Keep before importing")
        payload = {
            "cell_id": cell_id, "source_id": _source_item(location)["source_id"],
            "source_b2_version_id": pin.version, "source_size": pin.size,
            "source_store": pin.store, "backup_holder": holder,
            "native": {**body.model_dump(exclude={"version"}, exclude_none=True), "actor": actor},
        }
        from server.api.message_progress import submit
        return await submit(request, payload, package_id, NAMES, _setting("PROPRIA_VAULT_WORKER_QUEUE"))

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
        cached = await _worker_info("cached")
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
        return await current_decisions(index)

    async def current_decisions(index: dict) -> dict:
        if index["holder"] == "matt":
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
        """A completed move cannot be rewritten by the legacy provider repair path."""
        await _pinned(app, source_id)
        raise HTTPException(409, "Repair needs a new verified revision in this Package")

    @app.post("/v1/sms/sources/{source_id}/process", tags=["sms"], summary="Process one backup: cache it and list its threads")
    async def process_source(source_id: str, http_request: Request, body: ProcessRequest | None = None) -> Any:
        """Process the current vault revision and publish its verified thread index."""
        pin = await _pinned(app, source_id)
        if body is None:
            index = await _thread_index(pin)
            lines = (index or {}).get("own_lines") or []
        else:
            lines = body.own_lines
        if await _known_failed_lint(pin):
            raise HTTPException(409, "This revision failed its XML check")
        request = {"source_id": source_id, "cell_id": pin.cell_id, "source_b2_version_id": pin.version,
                   "source_size": pin.size, "own_lines": lines, "source_store": pin.store,
                   "backup_holder": pin.proof["holder"]}
        result = await _workflow(NAMES["process_workflow"], request,
                                 timeout=float(NAMES["process_seconds"]))
        index = await reviewed_index(pin)
        if index["holder"] == "matt":
            result["pending_review"] = undecided(index)
            if not result["pending_review"]:
                result["export"] = await submit_copy(RunRequest(
                    source_id=source_id, cell_id=pin.cell_id, reviewed_version=pin.version, use_kept_threads=True,
                ), pin, index, http_request)
        return result

    def undecided(index: dict) -> int:
        return sum(t["decision"] == "review" for t in index["threads"])

    @app.post("/v1/sms/runs", status_code=202, tags=["sms"], summary="Copy chosen threads to a new run (Send to Surreal)")
    async def start_run(body: RunRequest, request: Request) -> Any:
        """Returns {run_id, status, counts, tables}. The copy runs on as workflow <run_id>; GET the run for status and final counts."""
        if body.use_kept_threads == bool(body.thread_keys):
            raise HTTPException(422, "Provide thread_keys or use_kept_threads, exactly one")
        pin = await _pinned(app, body.source_id)
        if body.reviewed_version is not None and body.reviewed_version != pin.version:
            raise HTTPException(409, "Backup changed. Reload and review the current version.")
        if body.cell_id != pin.cell_id:
            raise HTTPException(409, "The backup belongs to a different Cell")
        return await submit_copy(body, pin, await reviewed_index(pin), request)

    async def submit_copy(body: RunRequest, pin: PinnedBackup, index: dict, http_request: Request) -> Any:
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
        if holder:
            request["backup_holder"] = holder
        if body.use_kept_threads:
            from server.api.cell_routes import owner
            request["cleanup_actor"] = owner(http_request).subject
        return await _workflow(NAMES["start_workflow"], request, int(_setting("SMSRAW_COPY_SECONDS")),
                               timeout=float(NAMES["prepare_seconds"]))

    @app.get("/v1/sms/contacts", tags=["sms"], summary="Find existing Analysis contact identities")
    async def message_contacts(request: Request, q: str = Query(default="", max_length=256),
                               limit: int = Query(default=30, ge=1, le=100)) -> dict:
        from server.api.cell_routes import owner
        owner(request)
        rows, = await _sql(
            "SELECT id, name, canonical_name FROM person WHERE merged_into = NONE AND "
            "($q = '' OR string::contains(string::lowercase(name ?? ''), $q) "
            "OR string::contains(string::lowercase(canonical_name ?? ''), $q)) "
            "ORDER BY name, id LIMIT $limit;",
            q=q.strip().lower(), limit=limit,
        )
        return {"items": rows}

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
        if body.contact_id is not None:
            await _validate_message_contact(body.contact_id)
        record = {**{name: current[name] for name in _MESSAGE_NOTE_DEFAULTS},
                  **body.model_dump(exclude={"message_id", "expected_revision"}, exclude_none=True)}
        record.update(source_key=body.message_id, revision=body.expected_revision + 1, edited_by=actor.subject)
        try:
            await _sql("CREATE context_source_annotation CONTENT object::extend($record, {edited_at: time::now()});",
                       record=record)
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

    @app.get("/v1/sms/tables/{table}/facets", tags=["sms"], summary="Available persisted message filter values")
    async def message_table_facets(
        table: str, request: Request, dimension: Literal["contact", "platform", "device", "direction"],
        q: str = Query(default="", max_length=256), limit: int = Query(default=100, ge=1, le=100),
        address: str | None = Query(default=None, min_length=1, max_length=768),
    ) -> dict:
        from server.api.cell_routes import owner
        owner(request)
        return await _workspace_facets(table, dimension, q, limit, address)

    @app.get("/v1/sms/tables/{table}/conversations", tags=["sms"], summary="Conversations in one message table")
    async def message_table_conversations(table: str) -> dict:
        normalized = _message_table(table)
        if normalized:
            rows, threads = await _sql(
                "SELECT thread, count() AS message_count, "
                + ("math::max(IF date = NONE { NONE } ELSE { time::unix(date) }) AS last_date "
                   if table == KATRINA_NORMALIZED_TABLE else "math::max(time::unix(date)) AS last_date ")
                + f"FROM {table} WHERE thread != NONE GROUP BY thread ORDER BY last_date DESC;",
                f"SELECT id, conversation_key, counterparts.name AS names FROM {NORMALIZED_SOURCES[table][0]};",
            )
            by_id = {thread["id"]: thread for thread in threads}
        else:
            date_field = "date_sort" if table in EXPORT_MESSAGE_TABLES else "<int>date"
            rows, = await _sql(
                f"SELECT thread_key AS address, count() AS message_count, math::max({date_field}) AS last_date FROM {table} "
                "WHERE thread_key != NONE GROUP BY thread_key ORDER BY last_date DESC;"
            )
            if table in RAW_TABLES:
                aliases = await _raw_caller_id_aliases(table)
                if aliases:
                    rows = _collapse_raw_conversations(rows, aliases)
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
                          "last_date": _message_time(row.get("last_date"), milliseconds=not normalized),
                          **({"aliases": row["aliases"]} if row.get("aliases") else {})})
        return {"items": items}

    @app.get("/v1/sms/tables/{table}/messages", tags=["sms"], summary="Page of messages in one conversation")
    async def message_table_messages(
        table: str, address: str = Query(min_length=1, max_length=768),
        start: datetime | None = Query(default=None, alias="from"),
        end: datetime | None = Query(default=None, alias="to"), q: str = "", mode: SearchMode = "standard",
        limit: int = Query(default=100, ge=1, le=400), offset: int = Query(default=0, ge=0),
        contact: str = "", platform: str = "", device: str = "", direction: str = "", sort: str = "asc",
    ) -> dict:
        normalized = _message_table(table)
        key = json.dumps(address, ensure_ascii=False)
        backend = await _search_backend(table, q, mode)
        score = _lexical_score(table, q, backend)
        search = {"search_backend": backend} if backend else {}
        filters = [*_message_filters(table, start, end, q, mode, indexed=backend in ("bm25", "fuzzy_indexed")), *_workspace_filters(table, contact, platform, device, direction)]
        if normalized:
            if not address.startswith(f"{NORMALIZED_SOURCES[table][0]}:"):
                raise HTTPException(404, "Conversation not found")
            page = await _message_timeline(None, limit, filters=[f"thread = type::record({key})", *filters],
                                           offset=offset, sort=sort, score=score,
                                            fuzzy=backend in ("fuzzy", "fuzzy_indexed"), table=table)
            return {"total": page["total"], "items": [{"type": "message", "message": item} for item in page["items"]], **search}
        columns = EXPORT_MESSAGE_COLUMNS if table in EXPORT_MESSAGE_TABLES else RAW_MESSAGE_COLUMNS
        order = _search_order(sort, "date_sort", score)
        if sort == "relevance":
            columns += f", {score} AS lexical_score"
        equivalent = await _raw_thread_keys(table, address)
        thread_predicate = (f"thread_key = {json.dumps(equivalent[0], ensure_ascii=False)}" if len(equivalent) == 1
                            else f"thread_key IN {json.dumps(equivalent, ensure_ascii=False)}")
        predicate = " AND ".join([thread_predicate, *filters])
        if backend in ("fuzzy", "fuzzy_indexed"):
            rows, count = await _message_sql(
                _single_scan_page(table, columns, f"WHERE {predicate}", order, offset, limit), packed_page=True)
        else:
            rows, count = await _message_sql(
                f"SELECT {columns} FROM {table} WHERE {predicate} ORDER BY {order} LIMIT {limit} START {offset};",
                f"SELECT VALUE count() FROM {table} WHERE {predicate} GROUP ALL;",
            )
        items = [_message_item(table, equivalent[0], row, normalized=False) for row in rows]
        await _attach_caller_alias_names(table, [item["message"] for item in items])
        await _attach_message_notes([item["message"] for item in items])
        return {"total": count[0] if count else 0, "items": items, **search}

    @app.get("/v1/sms/tables/{table}/window", tags=["sms"], summary="Read saved messages in a time window")
    async def message_table_window(
        table: str, start: datetime | None = Query(default=None, alias="from"),
        end: datetime | None = Query(default=None, alias="to"),
        limit: int = Query(default=50, ge=1, le=250), offset: int | None = Query(default=None, ge=0), q: str = "", mode: SearchMode = "standard",
        cursor: str | None = Query(default=None, min_length=1, max_length=8192, pattern=r"^[A-Za-z0-9_-]+$"),
        contact: str = "", platform: str = "", device: str = "", direction: str = "", sort: str = "asc",
    ) -> dict:
        """Read a bounded page of a table. Unfiltered/raw numbered pages are supported."""
        normalized = _message_table(table)
        backend = await _search_backend(table, q, mode)
        score = _lexical_score(table, q, backend)
        search = {"search_backend": backend} if backend else {}
        filters = [*_message_filters(table, start, end, q, mode, indexed=backend in ("bm25", "fuzzy_indexed")), *_workspace_filters(table, contact, platform, device, direction)]
        if cursor and (filters or offset is not None or not normalized or sort not in ("asc", "date", "date_asc")):
            raise HTTPException(422, "Use a cursor only for the unfiltered ascending timeline.")
        if normalized:
            page = await _message_timeline(cursor, limit, filters=filters,
                                           offset=offset if sort not in ("desc", "date_desc") else offset or 0,
                                            sort=sort, score=score, fuzzy=backend in ("fuzzy", "fuzzy_indexed"), table=table)
            return page | search
        if offset is None and (start is None or end is None):
            raise HTTPException(422, "Use both time bounds for a RAW window or explicitly request a numbered page.")
        numbered = offset is not None
        offset = offset or 0
        predicate = "WHERE " + " AND ".join(filters) if filters else ""
        columns = EXPORT_MESSAGE_COLUMNS if table in EXPORT_MESSAGE_TABLES else RAW_MESSAGE_COLUMNS
        columns, order = f"{columns}, thread_key AS window_thread", _search_order(sort, "date_sort", score)
        if sort == "relevance":
            columns += f", {score} AS lexical_score"
        fuzzy_page = numbered and backend in ("fuzzy", "fuzzy_indexed")
        if fuzzy_page:
            statements = [_single_scan_page(table, columns, predicate, order, offset, limit + 1)]
        else:
            statements = [f"SELECT {columns} FROM {table} {predicate} ORDER BY {order} LIMIT {limit + 1} START {offset};"]
            if numbered:
                statements.append(f"SELECT VALUE count() FROM {table} {predicate} GROUP ALL;")
        rows, *counts = await _message_sql(*statements, packed_page=fuzzy_page)
        items = [_message_item(table, row.get("window_thread") or "", row, normalized=False)["message"] for row in rows[:limit]]
        await _attach_caller_alias_names(table, items)
        await _attach_message_notes(items)
        return {"items": items, "next_offset": offset + limit if len(rows) > limit else None,
                **({"total": counts[0][0] if counts[0] else 0} if numbered else {}), **search}

    @app.get("/v1/sms/tables/{table}/records/{record_key}", tags=["sms"], summary="Read the exact normalized SMS record")
    async def message_table_record(table: str, record_key: str) -> dict:
        if table not in NORMALIZED_SOURCES:
            raise HTTPException(404, "Message not found")
        if len(record_key) > 1024 or not re.fullmatch(r"[A-Za-z0-9_-]+", record_key):
            raise HTTPException(404, "Message not found")
        try:
            record = base64.urlsafe_b64decode(record_key + "=" * (-len(record_key) % 4)).decode()
        except ValueError:
            raise HTTPException(404, "Message not found") from None
        if not record.startswith(f"{table}:"):
            raise HTTPException(404, "Message not found")
        page = await _message_timeline(
            None, 1, filters=[f"id = type::record({json.dumps(record, ensure_ascii=False)})"], offset=None, table=table)
        if not page["items"] or page["items"][0]["id"] != record:
            raise HTTPException(404, "Message not found")
        return page["items"][0]

    @app.get("/v1/sms/tables/{table}/raw-records/{record_key}", tags=["sms"], summary="Open one exact original raw message record")
    async def raw_message_record(table: str, record_key: str) -> dict:
        if _message_table(table) or len(record_key) > 1024 or not re.fullmatch(r"[A-Za-z0-9_-]+", record_key):
            raise HTTPException(404, "Original raw message not found")
        try:
            record = base64.urlsafe_b64decode(record_key + "=" * (-len(record_key) % 4)).decode()
        except ValueError:
            raise HTTPException(404, "Original raw message not found") from None
        if not record.startswith(f"{table}:"):
            raise HTTPException(404, "Original raw message not found")
        rows, = await _message_sql(
            f"SELECT * FROM {table} WHERE id = type::record({json.dumps(record, ensure_ascii=False)});"
        )
        if len(rows) != 1 or rows[0].get("id") != record:
            raise HTTPException(404, "Original raw message not found")
        return rows[0]

    @app.get("/v1/sms/tables/{table}/raw-records/{record_key}/original", tags=["sms"], summary="Open the version-pinned original Cell file")
    async def raw_message_original(table: str, record_key: str, location: str, version: str):
        raw = await raw_message_record(table, record_key)
        record = raw["id"]
        rows, = await _message_sql(
            "SELECT source_b2_address ?? type::record('run', run).source_b2_address AS location, "
            "source_b2_version_id ?? type::record('run', run).source_b2_version_id AS version, "
            "type::record('run', run).cell_id AS cell_id "
            f"FROM {table} WHERE id = type::record({json.dumps(record, ensure_ascii=False)});"
        )
        if len(rows) != 1 or (rows[0].get("location"), rows[0].get("version")) != (location, version) or not rows[0].get("cell_id"):
            raise HTTPException(409, "Original source reference changed or is incomplete")
        move, member = await run_in_threadpool(
            _resolve_cell_original, _placement_service(app).workspace, rows[0]["cell_id"], location, version
        )
        from server.studio.vault_delivery import member_redirect
        return await member_redirect(move, member["operation"])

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
        return await _stream_attachment(app, *locator, mime, name, "Attachment not found", source=source,
                                        disposition=disposition, range_header=request.headers.get("range"))

    @app.get("/v1/sms/runs", tags=["sms"], summary="Runs")
    async def list_runs(source_id: str | None = Query(default=None)) -> Any:
        """Runs, newest first: run_id, status, source, selected_threads, row_counts, created_at."""
        where = ""
        if source_id:
            key = _source_key(source_id)
            stores = _configured_source_stores()
            addresses = [_source_address(key, scheme, bucket) for scheme, bucket in sorted(stores)]
            where = f" WHERE vault_source.key = {json.dumps(key)} OR source_b2_address IN {json.dumps(addresses)}"
        return {"items": (await _sql(f"SELECT * OMIT id FROM run{where} ORDER BY created_at DESC;"))[0]}

    @app.post("/v1/sms/runs/{run_id}/retire-duplicate", tags=["sms"])
    async def retire_duplicate(run_id: str, source_id: str, request: Request, apply: bool = False):
        """Backfill through the same file worker as a new reviewed export."""
        from server.api.cell_routes import owner

        actor = owner(request).subject
        pin = await _pinned(app, source_id)
        return await _worker_info("retire_duplicate", pin, query=_run_id(run_id),
                                  actor=actor, apply=apply)

    @app.post("/v1/sms/runs/{run_id}/duplicate-receipt", include_in_schema=False)
    async def duplicate_receipt(run_id: str, request: Request):
        """File worker callback. Do not dispatch nested activities on its own queue."""
        from propria_containerkit.documents import APPROVER
        from propria_containerkit.membership import MembershipStore
        from server.api.vault_worker import require_worker
        from server.api.sms_duplicates import assess

        require_worker(request)
        rid = _run_id(run_id)
        body = await request.json()
        pin = await _placed_source(_placement_service(app), body["key"])
        if pin.proof != body["pin"] or not body["actor"]:
            raise HTTPException(409, "Backup changed during retirement")
        index = body["index"]
        if index.get("schema") != "propria.sms-threads/v1" or index.get("source") not in (
                pin.address + "@" + pin.version, "@".join(pin.original) if pin.original else ""):
            raise HTTPException(409, "Thread index does not match the original")
        index["holder"] = pin.proof["holder"]
        reason = await assess(pin, rid, await current_decisions(index), RAW_TABLE, _sql)
        if reason:
            return {"retired": False, "reason": reason}
        pid = pin.proof["package"]
        workspace = _placement_service(app).workspace
        store = MembershipStore(workspace)
        head = await run_in_threadpool(store._head, pin.cell_id)
        saved = body.get("receipt")
        if not saved:
            return {"eligible": True, "revision": head["membership_revision"], "package": pid}
        if saved.get("operation") != "duplicate-" + rid or not saved.get("directory_id"):
            raise HTTPException(409, "Missing recovery folder receipt")
        command = {"request_key": "sms-duplicate-" + rid,
                   "expected_membership_revision": body["revision"],
                   "edits": [{"operation": "remove_package", "package_id": pid}]}
        await run_in_threadpool(store.edit, pin.cell_id, command, actor=body["actor"], approved_by=APPROVER)
        _, _, packages = await run_in_threadpool(store.snapshot, pin.cell_id)
        if pid in packages:
            raise HTTPException(409, "Package removal not verified")
        return {"retired": True, "package": pid, "receipt": saved}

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

    async def _attachments(run_id: str) -> list[dict[str, Any]]:
        """Load stored attachments and their receipts in their existing index order."""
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
                              **{k: part[k] for k in ("sha256", "bytes") if k in part}})
        return items

    async def _xml_attachments(run_id: str, stored: list[dict[str, Any]], *, wanted: int | None = None):
        run = _run_id(run_id)
        receipts, = await _sql(
            f"SELECT cell_id, package_dir, status, source_b2_address, source_b2_version_id, source_file_size, "
            f"attachment_count, xml_media FROM type::record('run', {json.dumps(run)});"
        )
        if not receipts:
            return [], None
        receipt, = receipts
        count = receipt.get("attachment_count") or 0
        if (receipt.get("status") != "completed" or len(stored) >= count
                or not str(receipt.get("source_b2_address") or "").lower().endswith(".xml")
                or (wanted is not None and wanted > count)):
            return [], None
        if not all(receipt.get(key) for key in (
            "cell_id", "package_dir", "source_b2_version_id", "source_file_size",
        )):
            return [], None
        media = receipt.get("xml_media")
        if (media and media["version"] == receipt["source_b2_version_id"]
                and media["size"] == receipt["source_file_size"]
                and [p["index"] for p in media["parts"]] == list(range(len(stored) + 1, count + 1))):
            files = media["parts"]
            payload = None
            if wanted is not None:
                payload = await indexed_part(app.state.container_studio, receipt, files[wanted - len(stored) - 1])
            return [dict(p, link=f"/v1/sms/runs/{run}/attachments/{p['index']}/content") for p in files], payload
        table = await run_raw_table(run)
        parents, = await _sql(
            f"SELECT record::id(id) AS message, date, msg_box, address, addrs FROM {table} "
            f"WHERE runs CONTAINS {json.dumps(run)} AND element = 'mms';"
        )
        parts, payload = await read_run_xml_parts(
            _placement_service(app).workspace, receipt, parents, stored, wanted=wanted
        )
        if len(stored) + len(parts) != count:
            raise HTTPException(409, "The SMS attachment inventory does not reconcile with the run")
        for part in parts:
            part["link"] = f"/v1/sms/runs/{run}/attachments/{part['index']}/content"
        return parts, payload

    @app.get("/v1/sms/runs/{run_id}/attachments", tags=["sms"], summary="The run's attachments")
    async def run_attachments(run_id: str) -> Any:
        """List stored files and any additional parts verified in the original."""
        stored = await _attachments(run_id)
        recovered, _ = await _xml_attachments(run_id, stored)
        return {"items": [{k: v for k, v in item.items() if k not in ("sha256", "bytes", "start", "encoded_size")}
                          for item in [*stored, *recovered]]}

    @app.get("/v1/sms/runs/{run_id}/attachments/{index}/content", tags=["sms"], summary="One attachment's file")
    async def attachment_content(run_id: str, index: int, request: Request) -> Response:
        """Stream the file from the storage backing its saved Cell and Package."""
        if index < 1:
            raise HTTPException(404, f"no attachment {index} in {run_id}")
        stored = await _attachments(run_id)
        if index > len(stored):
            recovered, payload = await _xml_attachments(run_id, stored, wanted=index)
            if payload is None:
                raise HTTPException(404, f"no attachment {index} in {run_id}")
            return xml_part_response(recovered[index - len(stored) - 1], payload, request.headers.get("range"))
        row = stored[index - 1]
        bucket, _, key = row["link"].partition(":")
        return await _stream_attachment(app, bucket, key.lstrip("/"), row.get("mime_type"),
                                        str(row.get("file_name") or index), f"no attachment {index} in {run_id}",
                                        source=row, range_header=request.headers.get("range"))


async def _stream_attachment(
    app: FastAPI, cell: str, key: str, mime: str | None, name: str, missing: str, *,
    source: dict, disposition: str = "inline", range_header: str | None = None,
) -> RedirectResponse:
    """The browser downloads a verified revision directly from the file host."""
    from server.studio.vault_delivery import redirect

    digest, size = source.get("sha256"), source.get("bytes")
    if not digest or not isinstance(size, int) or size <= 0:
        raise HTTPException(409, "This part lacks an exact file receipt")
    pin = await run_in_threadpool(resolve_sms, _placement_service(app).workspace, cell, attachment=key)
    token = await _worker_info("attachment", pin, relative=key.split("/", 1)[1], sha256=digest, size=size)
    return redirect(token)
