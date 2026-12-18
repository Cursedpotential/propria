"""Read Probata's registry and committed context through the Legal Records contract."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel

Kind = Literal["entity", "event"]
Mode = Literal["DEV", "LIVE"]

_LOG = logging.getLogger(__name__)


class LegalRecordsUnavailable(RuntimeError):
    """The configured source or admitted case identity could not be read."""


class LegalRecordOrigin(BaseModel):
    system: Literal["probata"] = "probata"
    kind: Kind
    record_id: str
    record_version: str


class LegalRecord(BaseModel):
    origin: LegalRecordOrigin
    title: str
    record: dict[str, Any]


class LegalRecords(BaseModel):
    available: Literal[True] = True
    mode: Mode
    matter_id: str
    court_case_id: str
    records: list[LegalRecord]
    truncated: bool


_SCOPE_SQL = """
SELECT m.id::text AS matter_id, c.id::text AS court_case_id
FROM registry.matter m
JOIN registry.court_case c ON c.matter_id = m.id
WHERE m.id = %(matter)s AND c.id = %(court)s
"""

# Preserve the registry filters, field order and alias ordering used by
# modules/engine/postgres/case_identity_store.go and legal_context_store.go.
_PEOPLE_SQL = """
SELECT p.id::text AS id, coalesce(e.display_name::text, e.canonical_name::text, '') AS display_name,
       e.canonical_name::text AS canonical_name, p.short_name, p.role_in_case, p.connection_to,
       p.relationship_type, p.is_minor, e.is_party, p.notes, p.verification_state
FROM registry.person p JOIN registry.entity e ON e.id = p.id
WHERE e.merged_into_id IS NULL AND NOT (p.role_in_case = 'unknown' AND p.verification_state = 'proposed')
  AND (%(record_id)s::uuid IS NULL OR p.id = %(record_id)s::uuid)
ORDER BY CASE p.role_in_case WHEN 'user' THEN 0 ELSE 1 END, e.created_at, p.id
"""

_ALIASES_SQL = """
SELECT a.id::text AS id, a.entity_id::text AS entity_id, a.alias_text::text AS raw_value,
       coalesce(a.alias_kind, 'other') AS kind, coalesce(a.normalized, '') AS normalized,
       a.status, a.period, a.basis, a.recorded_by, a.created_at
FROM registry.entity_alias a WHERE a.entity_id = ANY(%(person_ids)s::uuid[])
ORDER BY a.entity_id, a.created_at, a.id
"""

_ALIAS_RANK = {"phone": 0, "email": 1, "account": 2, "handle": 2, "other": 4}

_EVENTS_SQL = """
SELECT e.id::text AS record_id, e.source_record_version AS record_version, e.display_summary AS title,
       jsonb_build_object(
           'scope', 'case', 'matter_id', %(matter)s::text, 'court_case_id', %(court)s::text,
           'id', e.id, 'source_system', e.source_system, 'source_record_id', e.source_record_id,
           'source_record_version', e.source_record_version, 'source_locator', e.source_locator,
           'extraction_run_id', e.extraction_run_id, 'temporal_precision', e.temporal_precision,
           'occurred_at', e.occurred_at, 'valid_from', e.valid_from, 'valid_to', e.valid_to,
           'display_summary', e.display_summary, 'event_type', e.event_type, 'entity_refs', e.entity_refs,
           'authority', 'candidate_context', 'created_at', e.created_at,
           'memberships', (
               SELECT jsonb_agg(jsonb_build_object('member_id', m.id, 'collection_id', m.collection_id) ORDER BY m.id)
               FROM timeline.timeline_member m
               WHERE m.candidate_id = e.id AND m.included AND m.member_authority = 'candidate_context'
           )
       ) AS record
FROM timeline.event_candidate e
WHERE e.source_system = 'probata.context' AND e.source_record_version IS NOT NULL AND e.source_record_version <> ''
  AND e.source_locator->>'schema' = 'probata.event-source/v1'
  AND EXISTS (
      SELECT 1 FROM timeline.timeline_member m
      WHERE m.candidate_id = e.id AND m.included AND m.member_authority = 'candidate_context'
  )
  AND EXISTS (
      SELECT 1 FROM context.proffer_preview_snapshot sn
      JOIN context.source_version sv ON sv.id = sn.source_version_id
      WHERE sn.preview_handle = e.source_locator->>'preview_handle'
        AND sn.normalized_generation_id::text = e.source_locator->>'normalized_generation_id'
        AND sv.matter_id = %(matter)s::uuid AND sv.court_case_id = %(court)s::uuid
  )
  AND (%(search)s = '' OR e.display_summary ILIKE %(pattern)s
       OR coalesce(e.source_locator->>'description', '') ILIKE %(pattern)s)
  AND (%(record_id)s::uuid IS NULL OR e.id = %(record_id)s::uuid)
ORDER BY e.occurred_at DESC NULLS LAST, e.id
LIMIT %(fetch_limit)s
"""


def _database_url() -> str:
    url = os.environ.get("PLATFORM_DATABASE_URL", "").strip()
    path = os.environ.get("PLATFORM_DATABASE_URL_FILE", "").strip()
    if not url and path:
        url = Path(path).read_text(encoding="utf-8").strip()
    if not url:
        raise LegalRecordsUnavailable("The platform records connection is not configured")
    if url.startswith("postgresql+psycopg://"):
        url = "postgresql://" + url.removeprefix("postgresql+psycopg://")
    return url


def _case_id(setting: str) -> UUID:
    value = UUID(os.environ.get(setting, "").strip())
    if not value.int:
        raise LegalRecordsUnavailable("The canonical case scope is not configured")
    return value


def _alias_time(value: datetime) -> str:
    """Keep the Go RFC3339Nano representation of the registry timestamp."""
    value = value.astimezone(timezone.utc)
    fraction = f".{value.microsecond:06d}".rstrip("0") if value.microsecond else ""
    return f"{value:%Y-%m-%dT%H:%M:%S}{fraction}Z"


def _registry_json(record: dict[str, Any]) -> str:
    # Go's json.Marshal keeps struct field order, escapes HTML delimiters and
    # JavaScript line separators, and leaves other UTF-8 characters unescaped.
    value = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
    return value.translate({ord(char): f"\\u{ord(char):04x}" for char in "<>&\u2028\u2029"})


def _people(
    conn: psycopg.Connection,
    record_id: UUID | None,
    search: str,
    limit: int,
) -> list[LegalRecord]:
    people = conn.execute(_PEOPLE_SQL, {"record_id": record_id}).fetchall()
    if not people:
        return []
    person_ids = [person["id"] for person in people]
    aliases: dict[str, list[dict[str, Any]]] = {person_id: [] for person_id in person_ids}
    for alias in conn.execute(_ALIASES_SQL, {"person_ids": person_ids}):
        alias["created_at"] = _alias_time(alias["created_at"])
        aliases[alias["entity_id"]].append(alias)
    results: list[LegalRecord] = []
    for person in people:
        person["identifiers"] = sorted(
            aliases[person["id"]], key=lambda alias: (_ALIAS_RANK.get(alias["kind"], 3), alias["normalized"])
        )
        detail = {"scope": "registry", "person": person}
        serialized = _registry_json(detail)
        if search and search not in serialized.lower():
            continue
        version = "view-sha256:" + hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        results.append(LegalRecord(
            origin=LegalRecordOrigin(kind="entity", record_id=person["id"], record_version=version),
            title=person["display_name"],
            record=detail,
        ))
        if len(results) > limit:
            break
    return results


def _events(
    conn: psycopg.Connection,
    scope: dict[str, Any],
    record_id: UUID | None,
    search: str,
    limit: int,
) -> list[LegalRecord]:
    params = {
        "matter": scope["matter_id"],
        "court": scope["court_case_id"],
        "record_id": record_id,
        "search": search,
        "pattern": f"%{search}%",
        "fetch_limit": limit + 1,
    }
    return [
        LegalRecord(
            origin=LegalRecordOrigin(kind="event", record_id=row["record_id"], record_version=row["record_version"]),
            title=row["title"],
            record=row["record"],
        )
        for row in conn.execute(_EVENTS_SQL, params)
    ]


def read_legal_records(mode: Mode, kind: Kind, search: str, record_id: UUID | None, limit: int) -> LegalRecords:
    """Project one real case snapshot without accepting a caller-selected case."""
    try:
        matter = _case_id("PROFFER_MATTER_ID")
        court = _case_id("PROFFER_COURT_CASE_ID")
        with psycopg.connect(_database_url(), connect_timeout=3, row_factory=dict_row) as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            conn.execute("SET LOCAL statement_timeout = '7s'")
            scope = conn.execute(_SCOPE_SQL, {"matter": matter, "court": court}).fetchone()
            if scope is None:
                raise LegalRecordsUnavailable("The configured canonical case was not found")
            if kind == "entity":
                records = _people(conn, record_id, search.lower(), limit)
            else:
                records = _events(conn, scope, record_id, search, limit)
    except (OSError, ValueError, psycopg.Error) as exc:
        _LOG.warning("Legal Records query unavailable (%s)", type(exc).__name__)
        raise LegalRecordsUnavailable("Probata context records are unavailable") from None
    return LegalRecords(mode=mode, **scope, records=records[:limit], truncated=len(records) > limit)
