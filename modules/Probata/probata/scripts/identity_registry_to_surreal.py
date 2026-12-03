"""Copy the PostgreSQL case-identity registry into SurrealDB reference/case, then its versioned copies into analysis/main.

Byline: Claude Code · Opus 5.5 · 2026-11-24.

Matt 2026-11-24 15:53: one stable person ID; phone numbers, account IDs and every screen name point at it, each
with its dates. Target schema: phase4 files 01, 02 and 2026-11-24-07-identity-lossless-import.surql.
Mapping rules: docs/reviews/REVIEW-2026-11-24-shared-identity-surreal.md §1.

Dry run by default: reads the registry in a read-only snapshot, reads both targets, prints one JSON report and
writes nothing. ``--apply`` writes reference/case in one transaction, reads it back, then writes the copies into
analysis/main in one transaction. Record IDs come from the source IDs, so a second run creates nothing; a record
that already exists with different content stops the run instead of being overwritten.

Nearest siblings: ``server/temporal/package_selected_messages.py`` ``open_analysis`` (Analysis login from an
origin variable plus mounted credential files) and ``scripts/2026-10-01-seed-registry-identity.sh`` (the registry
seed: dry run unless asked, every row accounted for). Nothing earlier loads reference/case.

Alias table: edit alias-table.csv, then run ``--alias-csv alias-table.csv --apply``; rows are added or changed, never
duplicated, and the resolved names on message and call are refreshed (Stele TASK-21, 2026-11-30).

Configuration (no defaults; a missing value stops the run):
  PLATFORM_DATABASE_URL_FILE            file holding the registry PostgreSQL URL (the platform convention)
  IDENTITY_REFERENCE_SURREAL_{URL,NAMESPACE,DATABASE,AUTH_LEVEL,USER_FILE,PASSWORD_FILE}
  IDENTITY_ANALYSIS_SURREAL_{URL,NAMESPACE,DATABASE,AUTH_LEVEL,USER_FILE,PASSWORD_FILE}
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from server.temporal.surreal_cbor import compact_datetimes

# Registry alias status -> identifies.state. A candidate stays a proposal; nothing is promoted on import.
STATE_FROM_STATUS = {"confirmed": "confirmed", "candidate": "proposed", "retired": "retired"}

# Kinds the Analysis message projection mints from message addresses (07 B0 fn::sbr_identifier). Their key uses
# that same applied function so a message sender lands on the imported row; every other kind keeps the registry key.
ADDRESS_KINDS = ("phone", "email")

# Registry history subject -> destination table of its ref_row. matter and court_case have no identity destination.
HISTORY_SUBJECTS = {"registry.entity_alias": "identifies", "registry.entity": "person", "registry.person": "person"}

# Every source column and where it lands. "key" = becomes the record ID; "derived" = recomputed, not carried.
MAPPING: dict[str, dict[str, str]] = {
    "entity": {
        "id": "key", "entity_type": "table person (other types refused)", "display_name": "person.name",
        "canonical_name": "person.canonical_name", "normalized_name": "person.normalized_name",
        "sensitivity_tier": "person.sensitivity_tier", "is_party": "person.is_party", "data_tier": "person.data_tier",
        "evidence_confidence": "person.evidence_confidence", "provenance": "person.source_refs",
        "requires_human_review": "person.requires_human_review", "review_status": "person.review_status",
        "safe_for_legal_use": "person.safe_for_legal_use", "merged_into_id": "person.merged_into + retired",
        "first_seen_at": "person.first_seen_at", "last_seen_at": "person.last_seen_at",
        "sys_period": "person.system_from/system_to", "created_at": "person.created_at",
    },
    "person": {
        "id": "key", "relationship_type": "person.relationship_type", "connection_to": "person.connection_to",
        "role_in_case": "person.role", "gender": "person.gender", "is_minor": "person.is_minor",
        "is_flagged": "person.is_flagged", "notes": "person.notes", "verification_state": "person.verification_state",
        "identification_confidence": "person.identification_confidence",
        "identification_signal": "person.identification_signal", "short_name": "person.short_name",
    },
    "entity_alias": {
        "id": "key (identifies)", "entity_id": "identifies.out", "alias_text": "identifies.raw_value",
        "alias_kind": "identifies.source_kind + identifier.kind", "confidence": "identifies.confidence",
        "alias_dmeta": "derived (double metaphone generated from alias_text)", "provenance": "identifies.source_refs",
        "created_at": "identifies.asserted_at", "normalized": "identifier.registry_normalized (+ key for name kinds)",
        "status": "identifies.state + identifies.source_status", "period": "identifies.period_stated",
        "basis": "identifies.basis", "recorded_by": "identifies.asserted_by",
    },
    "identity_change": {
        "id": "reference_revision.source_change", "subject_table": "reference_revision.payload.subject_table",
        "subject_id": "reference_revision.ref_row", "before_state": "reference_revision.payload.before",
        "after_state": "reference_revision.payload.after", "change_reason": "reference_revision.change_reason",
        "recorded_by": "reference_revision.recorded_by", "recorded_by_uid": "reference_revision.recorded_by_uid",
        "idempotency_key": "reference_revision.idempotency_key", "recorded_at": "reference_revision.recorded_at",
    },
    "identifier_triage": {},  # no destination: an import with triage rows is refused (see _refusals)
}
FULL_DAY_RANGE = re.compile(r"^\d{4}-\d{2}-\d{2}\.\.\d{4}-\d{2}-\d{2}$")


def _env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"Set {name}")
    return value


def _file(variable: str) -> str:
    path = Path(_env(variable))
    if not path.is_absolute():
        raise SystemExit(f"{variable} must be an absolute path to the mounted credential file")
    value = path.read_text(encoding="utf-8").strip()
    if not value:
        raise SystemExit(f"{variable} names an empty file")
    return value


@dataclass(frozen=True)
class Target:
    """One SurrealDB destination, read entirely from its environment prefix."""

    label: str
    url: str
    namespace: str
    database: str
    auth_level: str
    username: str
    password: str

    @classmethod
    def from_env(cls, label: str, prefix: str) -> Target:
        endpoint = urlsplit(_env(f"{prefix}_URL"))
        if endpoint.scheme not in {"http", "https", "ws", "wss"} or not endpoint.hostname or endpoint.username:
            raise SystemExit(f"{prefix}_URL must be a plain SurrealDB origin without credentials")
        scheme = {"http": "ws", "https": "wss"}.get(endpoint.scheme, endpoint.scheme)
        level = _env(f"{prefix}_AUTH_LEVEL")
        if level not in {"root", "namespace", "database"}:
            raise SystemExit(f"{prefix}_AUTH_LEVEL must be root, namespace or database")
        return cls(label, urlunsplit((scheme, endpoint.netloc, "/rpc", "", "")), _env(f"{prefix}_NAMESPACE"),
                   _env(f"{prefix}_DATABASE"), level, _file(f"{prefix}_USER_FILE"), _file(f"{prefix}_PASSWORD_FILE"))


async def _query(db: Any, sql: str, variables: dict[str, Any] | None = None) -> list[Any]:
    """Run statements and fail on any statement error (a rolled-back transaction reports its cause per statement)."""
    response = await db.query_raw(sql, compact_datetimes(variables or {}))
    if not isinstance(response, dict) or response.get("error") or not isinstance(response.get("result"), list):
        raise RuntimeError(f"SurrealDB returned an invalid response: {str(response)[:300]}")
    errors = [str(s.get("result"))[:300] for s in response["result"] if s.get("status") != "OK"]
    if errors:
        raise RuntimeError("SurrealDB rejected a statement: " + " | ".join(errors))
    return [s.get("result") for s in response["result"]]


class _Session:
    def __init__(self, target: Target):
        self.target = target

    async def __aenter__(self) -> Any:
        from surrealdb import AsyncSurreal

        self._client = AsyncSurreal(self.target.url)
        db = await self._client.__aenter__()
        auth = {"username": self.target.username, "password": self.target.password}
        if self.target.auth_level in {"namespace", "database"}:
            auth["namespace"] = self.target.namespace
        if self.target.auth_level == "database":
            auth["database"] = self.target.database
        await db.signin(auth)
        await db.use(self.target.namespace, self.target.database)
        return db

    async def __aexit__(self, *exc: Any) -> None:
        await self._client.__aexit__(*exc)


# ---------------------------------------------------------------- registry (read-only snapshot)

def read_registry(url: str) -> dict[str, Any]:
    """Read every registry identity table in one REPEATABLE READ, READ ONLY transaction."""
    import psycopg
    from psycopg.rows import dict_row
    from psycopg.types.composite import CompositeInfo, register_composite

    with psycopg.connect(url, row_factory=dict_row, options="-c default_transaction_read_only=on") as conn:
        conn.read_only = True  # set before the first statement opens the snapshot
        conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        with conn.transaction():
            info = CompositeInfo.fetch(conn, "ai.source_ref")
            if info is not None:
                register_composite(info, conn)
            sql = {
                "entity": "SELECT * FROM registry.entity ORDER BY id",
                "person": "SELECT * FROM registry.person ORDER BY id",
                "entity_alias": "SELECT * FROM registry.entity_alias ORDER BY entity_id, id",
                "identity_change": "SELECT * FROM registry.identity_change ORDER BY recorded_at, id",
                "identifier_triage": "SELECT * FROM registry.identifier_triage ORDER BY recorded_at, id",
            }
            rows = {name: conn.execute(q).fetchall() for name, q in sql.items()}
            columns = defaultdict(list)
            for row in conn.execute(
                "SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'registry' "
                "AND table_name = ANY(%s) ORDER BY table_name, ordinal_position", (list(MAPPING),)
            ):
                columns[row["table_name"]].append(row["column_name"])
            header = {t: conn.execute(f"SELECT count(*) AS n FROM registry.{t}").fetchone()["n"]
                      for t in ("matter", "court_case")}
            readonly = conn.execute("SHOW transaction_read_only").fetchone()["transaction_read_only"]
    return {"rows": rows, "columns": dict(columns), "header_rows": header, "transaction_read_only": readonly}


def _refs(value: Any) -> list[dict[str, Any]]:
    """ai.source_ref[] -> [{system, native_id, locator}] exactly as read."""
    return [{"system": str(r.system), "native_id": r.native_id, "locator": r.locator} for r in (value or [])]


def _keep_nulls(value: Any) -> Any:
    """A JSON null in the change log stays NULL. The SDK sends Python None as NONE, which would drop the key
    and make {"short_name": null} read as {} (an add)."""
    from surrealdb.data.types.null import Null

    if value is None:
        return Null
    if isinstance(value, dict):
        return {k: _keep_nulls(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_keep_nulls(v) for v in value]
    return value


# ---------------------------------------------------------------- plan

def build_plan(source: dict[str, Any], party: dict[str, list[str]]) -> dict[str, Any]:
    """Map registry rows to reference/case records. ``party`` = raw value -> [fn::sbr_party, fn::sbr_party_kind]."""
    from surrealdb import RecordID

    rows = source["rows"]
    persons = {str(p["id"]): p for p in rows["person"]}
    entity_ids = {str(e["id"]) for e in rows["entity"]}

    history: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for change in rows["identity_change"]:
        table = HISTORY_SUBJECTS.get(change["subject_table"])
        if table:
            history[f"{table}:{change['subject_id']}"].append(change)
    revisions: list[dict[str, Any]] = []
    for row_key, changes in history.items():
        table, key = row_key.split(":", 1)
        for number, change in enumerate(changes, start=1):
            ref_row = RecordID(table, key)
            revisions.append({
                "id": RecordID("reference_revision", [ref_row, number]), "ref_row": ref_row, "ref_rev": number,
                "payload": {"subject_table": change["subject_table"], "before": _keep_nulls(change["before_state"]),
                            "after": _keep_nulls(change["after_state"])},
                "recorded_at": change["recorded_at"], "source_change": str(change["id"]),
                "change_reason": change["change_reason"], "recorded_by": change["recorded_by"],
                "recorded_by_uid": change["recorded_by_uid"], "idempotency_key": change["idempotency_key"],
            })

    def current_rev(table: str, key: str) -> int:
        return max(1, len(history.get(f"{table}:{key}", [])))

    def last_actor(table: str, key: str) -> str | None:
        changes = history.get(f"{table}:{key}", [])
        return changes[-1]["recorded_by"] if changes else None

    people = []
    for entity in rows["entity"]:
        key = str(entity["id"])
        detail = persons.get(key, {})
        period = entity["sys_period"]
        merge = None
        if entity["merged_into_id"]:
            sets = [n for n, c in enumerate(history.get(f"person:{key}", []), start=1)
                    if (c["after_state"] or {}).get("merged_into_id")]
            merge = RecordID("reference_revision", [RecordID("person", key), sets[-1]]) if sets else None
        people.append({
            "id": RecordID("person", key),
            "name": entity["display_name"] or entity["canonical_name"],  # vw_case_identifier's display rule
            "role": detail.get("role_in_case"), "ref_rev": current_rev("person", key),
            "changed_by": last_actor("person", key), "retired": entity["merged_into_id"] is not None,
            "canonical_name": entity["canonical_name"], "normalized_name": entity["normalized_name"],
            "short_name": detail.get("short_name"), "connection_to": detail.get("connection_to"),
            "relationship_type": detail.get("relationship_type"), "gender": detail.get("gender"),
            "is_minor": detail.get("is_minor"), "is_party": entity["is_party"], "is_flagged": detail.get("is_flagged"),
            "notes": detail.get("notes"), "verification_state": detail.get("verification_state"),
            "identification_signal": detail.get("identification_signal"),
            "identification_confidence": detail.get("identification_confidence"),
            "review_status": entity["review_status"], "requires_human_review": entity["requires_human_review"],
            "safe_for_legal_use": entity["safe_for_legal_use"], "sensitivity_tier": entity["sensitivity_tier"],
            "data_tier": entity["data_tier"], "evidence_confidence": entity["evidence_confidence"],
            "first_seen_at": entity["first_seen_at"], "last_seen_at": entity["last_seen_at"],
            "created_at": entity["created_at"], "system_from": period.lower if period else None,
            "system_to": period.upper if period else None, "source_refs": _refs(entity["provenance"]),
            "merged_into": RecordID("person", str(entity["merged_into_id"])) if entity["merged_into_id"] else None,
            "merge_decision": merge,
        })

    identifiers: dict[str, dict[str, Any]] = {}
    edges = []
    parity = []
    for alias in rows["entity_alias"]:
        kind, value = alias["alias_kind"], alias["normalized"]
        if kind in ADDRESS_KINDS:
            value, party_kind = party[str(alias["alias_text"])]
            # Parity report only: the two rules agree when the party form is the registry key plus the country prefix.
            if party_kind != kind or not value.endswith(alias["normalized"]):
                parity.append({"alias_id": str(alias["id"]), "raw": str(alias["alias_text"]), "registry_kind": kind,
                               "registry_normalized": alias["normalized"], "party_kind": party_kind, "party": value})
            kind = party_kind
        identifier_key = [kind, value]  # the registry states no platform or account, so every key is unscoped
        identifier = RecordID("identifier", identifier_key)
        identifiers.setdefault(str(identifier_key), {
            "id": identifier, "kind": kind, "normalized_value": value, "platform": None, "account_scope": None,
            "registry_normalized": alias["normalized"], "created_by": "registry_import", "ref_rev": 1,
        })
        key = str(alias["id"])
        edges.append({
            "id": RecordID("identifies", key), "in": identifier, "out": RecordID("person", str(alias["entity_id"])),
            "state": STATE_FROM_STATUS.get(alias["status"], alias["status"]), "source_status": alias["status"],
            "basis": alias["basis"], "raw_value": str(alias["alias_text"]), "source_kind": alias["alias_kind"],
            "period_stated": alias["period"], "valid_from": None, "valid_to": None,
            "confidence": alias["confidence"], "source_refs": _refs(alias["provenance"]),
            "asserted_by": alias["recorded_by"], "asserted_at": alias["created_at"],
            "ref_rev": current_rev("identifies", key),
        })

    alias_ids = {str(a["id"]) for a in rows["entity_alias"]}
    dangling = [r for r in revisions if r["ref_row"].table_name == "identifies" and r["ref_row"].id not in alias_ids]
    dangling += [r for r in revisions if r["ref_row"].table_name == "person" and r["ref_row"].id not in entity_ids]
    return {"person": people, "identifier": list(identifiers.values()), "identifies": edges,
            "reference_revision": revisions, "parity": parity, "dangling_history": len(dangling)}


def _refusals(source: dict[str, Any], plan: dict[str, Any]) -> list[str]:
    """Source rows or values with no destination. Any entry stops --apply."""
    rows, out = source["rows"], []
    for table, columns in source["columns"].items():
        missing = [c for c in columns if c not in MAPPING[table]]
        if missing and rows.get(table):
            out.append(f"registry.{table} columns with no destination: {', '.join(missing)}")
    types = Counter(str(e["entity_type"]) for e in rows["entity"] if str(e["entity_type"]) != "person")
    out += [f"registry.entity type {t} ({n} rows) has no destination table" for t, n in sorted(types.items())]
    out += [f"registry.entity {e['id']} has no registry.person row" for e in rows["entity"]
            if str(e["id"]) not in {str(p["id"]) for p in rows["person"]}]
    out += [f"registry.entity {e['id']} has neither display nor canonical name" for e in rows["entity"]
            if not (e["display_name"] or e["canonical_name"])]
    statuses = Counter(a["status"] for a in rows["entity_alias"] if a["status"] not in STATE_FROM_STATUS)
    out += [f"registry.entity_alias status {s} ({n} rows) has no mapping" for s, n in sorted(statuses.items())]
    out += [f"registry.entity_alias {a['id']} has no basis" for a in rows["entity_alias"] if not a["basis"]]
    subjects = Counter(c["subject_table"] for c in rows["identity_change"] if c["subject_table"] not in HISTORY_SUBJECTS)
    out += [f"registry.identity_change subject {s} ({n} rows) has no identity destination" for s, n in sorted(subjects.items())]
    if rows["identifier_triage"]:
        out.append(f"registry.identifier_triage has {len(rows['identifier_triage'])} rows and no destination (no kind is recorded)")
    out += [f"merged person {p['id']} has no recorded merge change" for p in plan["person"]
            if p["merged_into"] is not None and p["merge_decision"] is None]
    out += [f"address normalization differs: {p}" for p in plan["parity"]]
    return out


# ---------------------------------------------------------------- targets

def _plain(value: Any) -> Any:
    """Comparable form of a value as written or as read back."""
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items() if v is not None}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if hasattr(value, "table_name") and hasattr(value, "id"):
        return f"{value.table_name}:{_plain(value.id)}"
    return value


async def inspect_target(db: Any, records: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Per table: which planned records exist, match, or conflict; and which planned fields/values the live schema lacks."""
    report: dict[str, Any] = {}
    for table, planned in records.items():
        info = (await _query(db, f"INFO FOR TABLE {table};"))[0] or {}
        fields = info.get("fields", {})
        needed = sorted({k for r in planned for k in r if k not in {"id", "in", "out"}})
        existing = (await _query(db, "SELECT * FROM $ids;", {"ids": [r["id"] for r in planned]}))[0] if planned else []
        found = {_plain(r["id"]): r for r in existing or []}
        same = conflict = 0
        for row in planned:
            have = found.get(_plain(row["id"]))
            if have is None:
                continue
            want = _plain({k: v for k, v in row.items()})
            got = _plain({k: have.get(k) for k in row})
            same, conflict = (same + 1, conflict) if want == got else (same, conflict + 1)
        values = {}
        for field in ("kind", "state"):
            if field in fields:
                used = sorted({r[field] for r in planned if r.get(field)})
                values[field] = [v for v in used if f"'{v}'" not in fields[field]]
        counted = (await _query(db, f"SELECT count() FROM {table} GROUP ALL;"))[0] or [{"count": 0}]
        report[table] = {
            "planned": len(planned), "would_create": len(planned) - same - conflict, "already_same": same,
            "conflicts": conflict, "live_rows": counted[0]["count"],
            "fields_missing_in_live_schema": [f for f in needed if f not in fields],
            "values_rejected_by_live_schema": {k: v for k, v in values.items() if v},
        }
    return report


async def party_keys(db: Any, raws: list[str]) -> dict[str, list[str]]:
    """The applied Analysis address rule (07 B0) for each raw value; never reimplemented here."""
    result = (await _query(db, "RETURN $raws.map(|$r| [fn::sbr_party($r), fn::sbr_party_kind(fn::sbr_party($r))]);",
                           {"raws": raws}))[0] if raws else []
    return dict(zip(raws, result, strict=True))


def _insert_sql(records: dict[str, list[dict[str, Any]]], relations: set[str]) -> tuple[str, dict[str, Any]]:
    parts, variables = ["BEGIN TRANSACTION;"], {}
    for table, rows in records.items():
        if rows:
            variables[table] = rows
            parts.append(f"INSERT {'RELATION ' if table in relations else ''}INTO {table} ${table};")
    parts.append("COMMIT TRANSACTION;")
    return "\n".join(parts), variables


def _stop_on_conflicts(target_report: dict[str, Any]) -> None:
    """Stop before any write when a record differs (never overwritten) or the target lacks the 2026-11-24 migration."""
    for table, state in target_report.items():
        if state["conflicts"]:
            raise SystemExit(f"{table}: {state['conflicts']} existing records differ from the registry; nothing written")
        if state["fields_missing_in_live_schema"] or state["values_rejected_by_live_schema"]:
            raise SystemExit(f"{table}: the live schema lacks the identity migration; nothing written")


async def _missing(db: Any, records: dict[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
    """Only records whose ID is not there yet, so a replay inserts nothing."""
    out = {}
    for table, rows in records.items():
        ids = [r["id"] for r in rows]
        present = {_plain(r["id"]) for r in ((await _query(db, "SELECT id FROM $ids;", {"ids": ids}))[0] or [])} if ids else set()
        out[table] = [r for r in rows if _plain(r["id"]) not in present]
    return out


async def run(apply: bool) -> dict[str, Any]:
    source = read_registry(_file("PLATFORM_DATABASE_URL_FILE"))
    reference = Target.from_env("reference", "IDENTITY_REFERENCE_SURREAL")
    analysis = Target.from_env("analysis", "IDENTITY_ANALYSIS_SURREAL")
    rows = source["rows"]
    raws = sorted({str(a["alias_text"]) for a in rows["entity_alias"] if a["alias_kind"] in ADDRESS_KINDS})
    async with _Session(analysis) as adb:
        party = await party_keys(adb, raws)
    plan = build_plan(source, party)
    refusals = _refusals(source, plan)
    ref_records = {t: plan[t] for t in ("person", "identifier", "identifies", "reference_revision")}
    copy_records = {t: plan[t] for t in ("person", "identifier", "identifies")}
    async with _Session(reference) as rdb:
        ref_report = await inspect_target(rdb, ref_records)
    async with _Session(analysis) as adb:
        copy_report = await inspect_target(adb, copy_records)

    if apply:
        if refusals:
            raise SystemExit("Refusing to apply:\n" + "\n".join(refusals))
        _stop_on_conflicts(ref_report)
        _stop_on_conflicts(copy_report)
        async with _Session(reference) as rdb:
            sql, variables = _insert_sql(await _missing(rdb, ref_records), {"identifies"})
            await _query(rdb, sql, variables)
            readback = {t: (await _query(rdb, "SELECT * FROM $ids;", {"ids": [r["id"] for r in rs]}))[0] or []
                        for t, rs in copy_records.items()}
        async with _Session(analysis) as adb:
            copies = {}
            for table, rows_back in readback.items():
                fields = set(((await _query(adb, f"INFO FOR TABLE {table};"))[0] or {}).get("fields", {}))
                keep = (fields - {"copied_at"}) | {"id", "in", "out"}  # copied_at is the copy's own write time
                copies[table] = [{k: v for k, v in r.items() if k in keep} for r in rows_back]
            sql, variables = _insert_sql(await _missing(adb, copies), {"identifies"})
            await _query(adb, sql, variables)

    return report(source, plan, refusals, {"reference": ref_report, "analysis": copy_report}, apply)


# ---------------------------------------------------------------- report

def report(source: dict[str, Any], plan: dict[str, Any], refusals: list[str], targets: dict[str, Any], apply: bool) -> dict[str, Any]:
    rows = source["rows"]
    names = Counter((e["display_name"] or e["canonical_name"] or "").strip().lower() for e in rows["entity"])
    by_person: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for edge in plan["identifies"]:
        by_person[edge["out"].id].append({
            "alias_id": edge["id"].id, "raw_value": edge["raw_value"], "source_kind": edge["source_kind"],
            "identifier": f"identifier:{_plain(edge['in'].id)}", "state": edge["state"],
            "source_status": edge["source_status"], "period": edge["period_stated"], "basis": edge["basis"],
            "ref_rev": edge["ref_rev"],
        })
    periods = Counter("none" if not e["period_stated"] else "full_day_range" if FULL_DAY_RANGE.match(e["period_stated"])
                      else "other_text" for e in plan["identifies"])
    return {
        "mode": "apply" if apply else "dry_run (nothing written)",
        "registry_transaction_read_only": source["transaction_read_only"],
        "source_counts": {
            "entities_by_type": dict(Counter(str(e["entity_type"]) for e in rows["entity"])),
            "person_rows": len(rows["person"]),
            "aliases": len(rows["entity_alias"]),
            "aliases_by_kind_status": {f"{k}/{s}": n for (k, s), n in sorted(Counter(
                (a["alias_kind"], a["status"]) for a in rows["entity_alias"]).items())},
            "distinct_registry_normalized": len({a["normalized"] for a in rows["entity_alias"]}),
            "merged_entities": sum(1 for e in rows["entity"] if e["merged_into_id"]),
            "history_by_subject_table": dict(Counter(c["subject_table"] for c in rows["identity_change"])),
            "triage_rows": len(rows["identifier_triage"]),
            "case_header_rows_not_in_this_step": source["header_rows"],
        },
        "plan_counts": {t: len(plan[t]) for t in ("person", "identifier", "identifies", "reference_revision")},
        "history_rows_whose_subject_is_gone": plan["dangling_history"],
        "people_sharing_a_full_name": sum(n for n in names.values() if n > 1),
        "period_split": dict(periods),
        "address_normalization_differences": plan["parity"],
        "refusals": refusals,
        "targets": targets,
        "people": [{"person": f"person:{p['id'].id}", "name": p["name"], "canonical_name": p["canonical_name"],
                    "short_name": p["short_name"], "role": p["role"], "connection_to": p["connection_to"],
                    "verification_state": p["verification_state"], "ref_rev": p["ref_rev"],
                    "merged_into": _plain(p["merged_into"]), "identifiers": by_person.get(p["id"].id, [])}
                   for p in plan["person"]],
    }


# ---------------------------------------------------------------- alias-table.csv (the one editable alias source)
# Owner 2026-11-30 12:10: alias-table.csv is the single editable source; reloading it adds and changes rows, never
# duplicates them. Every named contact is a person (12:16); the number stays the identifier and the saved name is its
# label (12:15); names on the normalized message/call rows are refreshed after each reload (12:17). Schema: DDL 10.

_ALIAS_LOAD = """
FOR $p IN $persons {
    LET $old = SELECT ref_rev FROM ONLY $p.id;
    IF $old = NONE { CREATE $p.id CONTENT {name: $p.name, canonical_name: $p.name, contact_sources: $p.sources}; }
    ELSE IF $p.contact { UPDATE $p.id MERGE {name: $p.name, canonical_name: $p.name, contact_sources: $p.sources,
        ref_rev: ($old.ref_rev ?? 0) + 1}; }
    ELSE { UPDATE $p.id MERGE {contact_sources: $p.sources, ref_rev: ($old.ref_rev ?? 0) + 1}; };
};
FOR $i IN $identifiers {
    LET $old = SELECT * FROM ONLY $i.id;
    IF $old = NONE { CREATE $i.id CONTENT $i.data; }
    ELSE { UPDATE $i.id MERGE $i.data + {
        labels_seen: array::union($old.labels_seen ?? [], $i.data.labels_seen),
        raw_values: array::union($old.raw_values ?? [], $i.data.raw_values), ref_rev: ($old.ref_rev ?? 0) + 1}; };
};
FOR $e IN $edges {
    LET $same = SELECT VALUE id FROM identifies WHERE in = $e.in AND out = $e.out AND valid_from = $e.valid_from;
    IF array::len($same) = 0 {
        INSERT RELATION INTO identifies {id: $e.id, in: $e.in, out: $e.out, valid_from: $e.valid_from,
            valid_to: $e.valid_to, state: $e.state, basis: $e.basis, source_file: $e.source_file, recorded_at: time::now()};
    } ELSE {
        LET $cur = SELECT * FROM ONLY $same[0];
        IF $cur.valid_to != $e.valid_to OR $cur.state != $e.state OR $cur.basis != $e.basis {
            UPDATE $same[0] MERGE {valid_to: $e.valid_to, state: $e.state, basis: $e.basis, ref_rev: ($cur.ref_rev ?? 0) + 1};
        };
    };
};
FOR $m IN $candidates { UPSERT $m.id MERGE {a: $m.a, b: $m.b, rule: $m.rule, evidence: $m.evidence}; };
"""


def _alias_norm(kind: str, value: str) -> str:
    """Python twin of fn::alias_norm (DDL 10): numbers by the SBV party rule, addresses lowercased, names collapsed."""
    from alias_table_from_contacts import party

    if kind in {"phone", "short_code"}:
        return party(value)
    if kind in {"email", "handle", "screen_name"}:
        return value.strip().lower()
    return " ".join(value.lower().split())


def _alias_plan(path: str) -> dict[str, list[dict[str, Any]]]:
    """Map alias-table.csv rows to persons, identifiers, identifies edges and merge candidates (no writes)."""
    import csv

    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    parties = {"Matthew S. Salem", "Katrina Kinzel"}
    persons: dict[tuple, dict[str, Any]] = {}
    identifiers: dict[tuple, dict[str, Any]] = {}
    edges: dict[tuple, dict[str, Any]] = {}
    for n, row in enumerate(rows, start=2):
        kind = row["kind"].strip()
        if not re.fullmatch(r"[a-z][a-z0-9_]*", kind) or not row["raw_value"].strip():
            raise SystemExit(f"alias-table.csv row {n}: kind and raw_value are required (kind lowercase)")
        key = (kind, _alias_norm(kind, row["raw_value"]))
        sources = [x.strip() for x in row["source"].split("|") if x.strip()]
        ident = identifiers.setdefault(key, {"kind": kind, "normalized_value": key[1], "labels_seen": [],
                                             "raw_values": [], "created_by": "contacts_file"})
        if row["label"] and row["label"] not in ident["labels_seen"]:
            ident["labels_seen"].append(row["label"])
        if row["raw_value"] not in ident["raw_values"]:
            ident["raw_values"].append(row["raw_value"])
        for field, value in (("label", ident.get("label") or row["label"]), ("organization", row["organization"]),
                             ("class", row["class"]), ("source_file", row["source"]), ("platform", row["platform"]),
                             ("account_scope", row["account_scope"])):
            if value:
                ident[field] = value
        ident["source_row"] = str(n)
        person = row["person"].strip()
        if not person or row["class"] == "system":
            continue
        pid = ("party", person) if person in parties else ("contact", " ".join(person.lower().split()))
        entry = persons.setdefault(pid, {"name": person, "sources": [], "contact": pid[0] == "contact"})
        entry["sources"] = sorted(set(entry["sources"]) | set(sources))
        start = row["valid_from"] or None
        edges.setdefault((key, pid, start or "open"), {
            "valid_from": start, "valid_to": row["valid_to"] or None,
            "state": row["state"] if row["state"] in {"confirmed", "from_contacts", "proposed", "retired"} else "from_contacts",
            "basis": row["notes"] or f"alias-table.csv row {n}", "source_file": row["source"] or None})
    # Merge candidates: two contact persons with the same saved name (suffix removed) and a shared area code, or no
    # number on one side. Never on a single first name; never across area codes (owner 12:04-12:05).
    areas: dict[tuple, set[str]] = defaultdict(set)
    for key, pid, _start in edges:
        if key[0] == "phone" and key[1].startswith("+1") and len(key[1]) == 12:
            areas[pid].add(key[1][2:5])
    by_base: dict[str, list[tuple]] = defaultdict(list)
    for pid, entry in persons.items():
        if entry["contact"]:
            by_base[re.sub(r" \(.*\)$", "", pid[1])].append(pid)
    candidates = []
    for base, pids in by_base.items():
        if len(pids) < 2 or len(base.split()) < 2:
            continue
        ordered = sorted(pids)
        for i, a in enumerate(ordered):
            for b in ordered[i + 1:]:
                if not areas[a] or not areas[b] or areas[a] & areas[b]:
                    candidates.append({"rule": "same_name_same_area", "a": a, "b": b, "evidence":
                                       f"saved name {base!r}; area codes {sorted(areas[a])} / {sorted(areas[b])}"})
    return {"persons": [{"pid": k, **v} for k, v in persons.items()],
            "identifiers": [{"key": k, "data": v} for k, v in identifiers.items()],
            "edges": [{"key": k, **v} for k, v in edges.items()], "candidates": candidates}


async def run_alias_csv(path: str, apply: bool) -> dict[str, Any]:
    """Load alias-table.csv into reference/case and analysis/main, then refresh resolved names on message and call."""
    from surrealdb import RecordID  # type: ignore[import-not-found]

    plan = _alias_plan(path)
    report: dict[str, Any] = {"mode": "apply" if apply else "dry_run (nothing written)",
                              "plan": {k: len(v) for k, v in plan.items()}, "targets": {}}
    for label, prefix in (("reference", "IDENTITY_REFERENCE_SURREAL"), ("analysis", "IDENTITY_ANALYSIS_SURREAL")):
        target = Target.from_env(label, prefix)
        async with _Session(target) as db:
            found = (await _query(db, "SELECT id, name FROM person WHERE name INSIDE "
                                      "['Matthew S. Salem', 'Katrina Kinzel'];"))[0]
            party_ids = {row["name"]: row["id"] for row in found}
            if len(party_ids) != 2:
                raise SystemExit(f"{label}: the registry people are not loaded; run the registry load first")

            def person_id(pid: tuple, ids: dict = party_ids) -> Any:
                return ids[pid[1]] if pid[0] == "party" else RecordID("person", ["contact", pid[1]])

            def when(value: str | None) -> datetime | None:
                return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None

            variables = {
                "persons": [{"id": person_id(p["pid"]), "name": p["name"], "sources": p["sources"],
                             "contact": p["contact"]} for p in plan["persons"]],
                "identifiers": [{"id": RecordID("identifier", list(i["key"])), "data": i["data"]}
                                for i in plan["identifiers"]],
                "edges": [{"id": RecordID("identifies", [RecordID("identifier", list(e["key"][0])),
                                                          person_id(e["key"][1]), e["key"][2]]),
                           "in": RecordID("identifier", list(e["key"][0])), "out": person_id(e["key"][1]),
                           "valid_from": when(e["valid_from"]), "valid_to": when(e["valid_to"]),
                           "state": e["state"], "basis": e["basis"], "source_file": e["source_file"]}
                          for e in plan["edges"]],
                "candidates": [{"id": RecordID("merge_candidate", [m["rule"], m["a"][1], m["b"][1]]),
                                "a": person_id(m["a"]), "b": person_id(m["b"]), "rule": m["rule"],
                                "evidence": m["evidence"]} for m in plan["candidates"]] if label == "analysis" else [],
            }
            if apply:
                await _query(db, "BEGIN TRANSACTION;" + _ALIAS_LOAD + "COMMIT TRANSACTION;", variables)
                if label == "analysis":
                    # ~15 ms a message: batches of 500 stay inside the SDK's 30 s reply budget (TASK-21).
                    # Calls only: messages store no names, they are read from the person record (Matt 2026-12-03).
                    ids = (await _query(db, "RETURN (SELECT VALUE id FROM call);"))[0] or []
                    for start in range(0, len(ids), 500):
                        await _query(db, "RETURN fn::refresh_names($ids);", {"ids": ids[start:start + 500]})
            counts = await _query(db, "RETURN [count(SELECT id FROM person), count(SELECT id FROM identifier), "
                                      "count(SELECT id FROM identifies)];")
            report["targets"][label] = {"person_identifier_identifies": counts[0]}
    report["merge_candidates"] = [m["evidence"] for m in plan["candidates"]]
    report["refusals"] = []
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="write; without it the run only reads and reports")
    parser.add_argument("--alias-csv", help="load alias-table.csv (the editable alias source) instead of the registry")
    args = parser.parse_args()
    result = asyncio.run(run_alias_csv(args.alias_csv, args.apply) if args.alias_csv else run(args.apply))
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False, default=str)
    sys.stdout.write("\n")
    return 1 if result["refusals"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
