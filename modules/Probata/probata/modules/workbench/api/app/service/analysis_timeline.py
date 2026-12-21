"""Bounded reads of the Analysis graph for the Workbench Timeline and Claims (MVP Phase 6).

One read contract, ``workbench-analysis-timeline/v1``, over four views of ``analysis/main``:

* ``events``: typed events in a date window, each with its accounts, speakers, conflicts, participants, relative
  order links, applied same-event links and reconciliations (05 corrected query (a), run over a page).
* ``claims``: attributed claims in a date window on the event, statement or discovery axis,
  each with its speakers, mentions and the events it describes.
* ``undated``: events, claims or place entries whose time could not be placed (``occurred_start`` / ``start`` NONE).
  Uncertain dates stay uncertain: they are never given a date here.
* ``places``: one person's believed and literal place entries with their lane mismatches (05 query (c)). The GPS lane
  stays on the existing ``/api/geo`` reads; ``visited`` is not in ``analysis/main`` before the geo move.

Every identifier comes from ``analysis_timeline_names``; every request value is bound. Pages are ``ORDER BY <time>,
id`` with ``LIMIT``/``START``, fetched one row long to report ``truncated``. A missing setting answers 503 naming it,
tables that are not applied answer 503 naming them, and a store error answers 502: an unreachable store is never an
empty list. Reads only: nothing here writes Analysis, Evidence or any other store.

LIVE PROOF PENDING: Phase 4 has not applied these tables and Phase 5 has not written rows (2026-11-22). The unit tests
use a stubbed store client; they prove the SQL shape, binding and response contract, not live behaviour.

Byline: Claude Code · Opus 5.5 · 2026-11-22 (timeline-20261122).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from app.repo.analysis_store import AnalysisStore, open_store, plain
from app.service.analysis_timeline_query import CLAIM_AXIS_FIELDS, build_request, encode_cursor, statement
from app.types import analysis_timeline_names as n
from app.types.analysis_timeline import (
    CONTRACT,
    DATE_ONLY_ZONE,
    DEFAULT_LIMIT,
    MAX_ACCOUNTS,
    TimelineError,
    TimelineRequest,
)

__all__ = ["DEFAULT_LIMIT", "TimelineError", "build_request", "open_store", "read"]


# ---------- response shaping ----------


def _table(ref: Any) -> str:
    return ref.split(":", 1)[0] if isinstance(ref, str) and ":" in ref else ""


def _ref(ref: Any, name: Any = None) -> dict[str, Any] | None:
    """A linked record with its kind named by its table: a person is a person (with its stored full name), an identifier
    stays an identifier."""
    if ref is None:
        return None
    kind = _table(ref) or "unknown"
    return {"ref": ref, "kind": kind, "name": name if kind == n.PERSON and isinstance(name, str) else None}


def _shape_links(
    values: Any, endpoint: str, *, extra_fields: tuple[str, ...] = ()
) -> list[dict[str, Any]]:
    return [
        {
            **{key: edge.get(key) for key in ("id", n.EDGE_BASIS, n.EDGE_STATUS, *extra_fields)},
            endpoint: _ref(edge.get(endpoint), edge.get("name")),
            n.SOURCE_SPAN_REFS: edge.get(n.SOURCE_SPAN_REFS) or [],
        }
        for edge in values or []
        if isinstance(edge, Mapping)
    ]


def _conflict_details(row: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    return {
        "incoming": _shape_links(row.get("incoming_conflicts"), "other", extra_fields=(n.EDGE_REASON,)),
        "outgoing": _shape_links(row.get("outgoing_conflicts"), "other", extra_fields=(n.EDGE_REASON,)),
    }


def anchor(raw: Mapping[str, Any], origin: str) -> dict[str, Any]:
    """An anchor exactly as stored, plus an ``open`` reader pin only when every reader coordinate is present."""
    value = dict(raw)
    missing = [pin for pin in n.READER_PINS if value.get(pin) in (None, "")]
    opener = None if missing else {
        "unit_id": value[n.PIN_UNIT], "occurrence_id": value[n.PIN_OCCURRENCE], "version_id": value[n.PIN_VERSION],
        "generation_id": value[n.PIN_GENERATION], "ordinal": value[n.PIN_ORDINAL],
        **({"conversation_id": value[n.PIN_CONVERSATION]} if value.get(n.PIN_CONVERSATION) else {}),
    }
    return {"origin": origin, "stored": value, "open": opener, "missing_pins": missing}


def anchors_of(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [anchor(a, "anchors") for a in row.get(n.ANCHORS) or [] if isinstance(a, Mapping)] + \
           [{**anchor(a, "context_anchors"), **({"citation": row["chat_citation"]} if row.get("chat_citation") else {})}
            for a in row.get(n.CONTEXT_ANCHORS) or [] if isinstance(a, Mapping)]


def window_match(start: str | None, end: str | None, request: TimelineRequest) -> str | None:
    """within: the whole half-open interval [start, end) (or the point start) is inside [from, to); overlaps: only
    part of it is, as for a month-precision date read in a ten-day window."""
    if not start or (not request.start and not request.end):
        return None
    lower = datetime.fromisoformat(start)
    upper = datetime.fromisoformat(end) if end else None
    fits_end = request.end is None or (upper <= request.end if upper else lower < request.end)
    inside = (request.start is None or lower >= request.start) and fits_end
    return "within" if inside else "overlaps"


def event_label(row: Mapping[str, Any]) -> str:
    """Reconciled only when an applied same-event link exists; otherwise the stored resolution_state decides."""
    if row.get("applied_same_event"):
        return "reconciled_event"
    return {"candidate": "event_candidate", "reviewed_identity": "identity_reviewed_event", "unresolved": "unresolved_event"}.get(
        row.get(n.EVENT_RESOLUTION) or "", "event")


def shape_event(row: Mapping[str, Any], request: TimelineRequest) -> dict[str, Any]:
    accounts = [a for a in row.get("accounts") or [] if isinstance(a, Mapping)]
    return {
        "kind": "event",
        "label": event_label(row),
        "id": row.get("id"),
        "description": row.get(n.EVENT_DESCRIPTION),
        "resolution_state": row.get(n.EVENT_RESOLUTION),
        "disputed_attributes": row.get(n.EVENT_DISPUTED) or [],
        "chronology": row.get(n.EVENT_CHRONOLOGY),
        "time": {"occurred": row.get(n.OCCURRED), "occurred_stated": row.get(n.OCCURRED_STATED),
                 "occurred_start": row.get(n.OCCURRED_START), "occurred_end": row.get(n.OCCURRED_END),
                 "said_at": row.get(n.SAID_AT), "discovered_at": row.get(n.DISCOVERED_AT),
                 "uncertainties": row.get(n.UNCERTAINTIES) or [], "unresolved_time": row.get(n.UNRESOLVED_TIME) or [],
                 "window_match": window_match(row.get(n.OCCURRED_START), row.get(n.OCCURRED_END), request)},
        "review": {"review_state": row.get(n.REVIEW_STATE), "kept": row.get(n.KEPT), "relevance": row.get(n.RELEVANCE), "stage": row.get(n.STAGE)},
        "scope": {"container_id": row.get(n.CONTAINER_ID), "package_id": row.get(n.PACKAGE_ID)},
        "anchors": anchors_of(row),
        "accounts": [{
            "account_kind": _table((a.get("account") or {}).get("id")) or "unknown",
            "account": {**{k: v for k, v in (a.get("account") or {}).items() if k not in (n.ANCHORS, n.CONTEXT_ANCHORS)},
                        "anchors": anchors_of(a.get("account") or {})},
            "speakers": [_ref(s.get("who"), s.get("name")) for s in a.get("speaker") or [] if isinstance(s, Mapping)],
            "mentions": _shape_links(a.get("mentions"), "who"),
            "conflicts": [_ref(c) for c in a.get("conflicts") or []],
            "conflict_details": _conflict_details(a),
            "basis": a.get(n.EDGE_BASIS), "status": a.get(n.EDGE_STATUS),
        } for a in accounts[:MAX_ACCOUNTS]],
        "accounts_total": len(accounts),
        "participants": [{"who": _ref(p.get("who"), p.get("name")), "role": p.get(n.PARTICIPANT_ROLE), "status": p.get(n.EDGE_STATUS)}
                         for p in row.get("participants") or [] if isinstance(p, Mapping)],
        "applied_same_event": row.get("applied_same_event") or [],
        "reconciliations": row.get("reconciliations") or [],
        "occurred_before": {
            "earlier": _shape_links(row.get("earlier_events"), "event"),
            "later": _shape_links(row.get("later_events"), "event"),
        },
        "conflict_details": _conflict_details(row),
    }


def shape_claim(row: Mapping[str, Any], request: TimelineRequest) -> dict[str, Any]:
    time_field, end_field = CLAIM_AXIS_FIELDS[request.axis]
    return {
        "kind": "claim",
        "label": "attributed_claim",
        "id": row.get("id"),
        **{field: row.get(field) for field in n.CLAIM_FIELDS},
        "time": {"occurred": row.get(n.OCCURRED), "occurred_stated": row.get(n.OCCURRED_STATED),
                 "occurred_start": row.get(n.OCCURRED_START), "occurred_end": row.get(n.OCCURRED_END),
                 "said_at": row.get(n.SAID_AT), "discovered_at": row.get(n.DISCOVERED_AT),
                 "uncertainties": row.get(n.UNCERTAINTIES) or [], "unresolved_time": row.get(n.UNRESOLVED_TIME) or [],
                 "axis": request.axis,
                 "window_match": window_match(row.get(time_field), row.get(end_field) if end_field else None, request)
                 if request.view != "undated" else None},
        "review": {"review_state": row.get(n.REVIEW_STATE), "kept": row.get(n.KEPT), "relevance": row.get(n.RELEVANCE),
                   "stage": row.get(n.STAGE), "factual_status": row.get("factual_status")},
        "scope": {"container_id": row.get(n.CONTAINER_ID), "package_id": row.get(n.PACKAGE_ID)},
        "anchors": anchors_of(row),
        "speakers": [{"who": _ref(s.get("who"), s.get("name")), "role": s.get(n.SPEAKER_ROLE), "status": s.get(n.EDGE_STATUS)}
                     for s in row.get("speakers") or [] if isinstance(s, Mapping)],
        "describes_events": row.get("describes_events") or [],
        "mentions": _shape_links(row.get("mentions"), "who"),
        "conflicts": [_ref(c) for c in row.get("conflicts") or []],
        "conflict_details": _conflict_details(row),
    }


def shape_place(row: Mapping[str, Any], request: TimelineRequest) -> dict[str, Any]:
    return {
        "kind": "timeline_entry",
        "label": f"{row.get(n.ENTRY_LANE) or 'unknown'}_place",
        "id": row.get("id"),
        "lane": row.get(n.ENTRY_LANE),
        "basis": _ref(row.get(n.ENTRY_BASIS)),  # the record this place entry rests on; not an event
        "time": {"start": row.get(n.ENTRY_START), "end": row.get(n.ENTRY_END), "when_stated": row.get(n.ENTRY_WHEN_STATED),
                 "discovered_at": row.get("discovered_at"), "window_match": window_match(row.get(n.ENTRY_START), None, request)},
        "place": {k: row.get(k) for k in ("place_name", "address", "location", "place")},
        "review": {"review_state": row.get(n.REVIEW_STATE), "chronology": row.get("chronology")},
        "mismatches": [{"other": m.get("out"), "basis": m.get(n.EDGE_BASIS), "review_state": m.get(n.REVIEW_STATE)}
                       for m in row.get("mismatches") or [] if isinstance(m, Mapping)],
    }


SHAPERS = {"events": shape_event, "claims": shape_claim, "places": shape_place}


def _rows(result: Any) -> list[Mapping[str, Any]]:
    if isinstance(result, list) and len(result) == 1 and isinstance(result[0], list):
        result = result[0]
    if not isinstance(result, list) or not all(isinstance(row, Mapping) for row in result):
        raise TimelineError(502, "Analysis store returned a result that is not a list of records")
    return result


async def _check_tables(store: AnalysisStore, group: str) -> None:
    info = plain(await store.query("INFO FOR DB", {}))
    if isinstance(info, list) and len(info) == 1:
        info = info[0]
    tables = info.get("tables") if isinstance(info, Mapping) else None
    if not isinstance(tables, Mapping):
        raise TimelineError(502, "Analysis store did not describe its tables")
    missing = [table for table in n.REQUIRED_TABLES[group] if table not in tables]
    if missing:
        raise TimelineError(503, f"Analysis tables are not applied in {getattr(store, 'namespace', n.NAMESPACE)}/{getattr(store, 'database', n.DATABASE)}: {', '.join(missing)}")


async def read(request: TimelineRequest, store: AnalysisStore) -> dict[str, Any]:
    """Run one bounded read and return the contract envelope."""
    group, sql, params = statement(request)
    try:
        await _check_tables(store, group)
        rows = _rows(plain(await store.query(sql, params)))
    except TimelineError:
        raise
    except Exception as error:  # noqa: BLE001 - any SDK or decoding failure means the store could not be read
        raise TimelineError(502, f"Analysis store read failed: {error}") from None
    truncated = len(rows) > request.limit
    items = [SHAPERS[group](row, request) for row in rows[: request.limit]]
    return {
        "contract": CONTRACT,
        "view": request.view,
        "kind": group if request.view == "undated" else None,
        "axis": request.axis if group == "claims" else None,
        "store": {"namespace": getattr(store, "namespace", n.NAMESPACE), "database": getattr(store, "database", n.DATABASE)},
        "window": {"from": plain(request.start), "to": plain(request.end), "from_input": request.start_input or None,
                   "to_input": request.end_input or None, "to_exclusive": True, "date_only_zone": DATE_ONLY_ZONE,
                   "applies": request.view != "undated"},
        "filters": {"review": list(request.review), "container": request.container or None, "package": request.package or None,
                    "conversation": request.conversation or None, "subject": request.subject or None, "lane": request.lane or None},
        "items": items,
        "offset": request.offset,
        "truncated": truncated,
        "next_cursor": encode_cursor(request, request.offset + request.limit) if truncated else None,
        "evidence_promoted": False,
    }
