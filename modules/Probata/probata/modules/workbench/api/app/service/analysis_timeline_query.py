"""Validated requests and bound SurrealQL statements for the Workbench Analysis timeline read (MVP Phase 6).

Every identifier comes from ``app.types.analysis_timeline_names``; every request value is validated here and bound,
never put in the SQL text. Pages are ``ORDER BY <time>, id`` with ``LIMIT``/``START``, one row long to report
``truncated``.

Byline: Claude Code · Opus 5.5 · 2026-11-22 (timeline-20261122).
"""

from __future__ import annotations

import base64
import json
import re
from datetime import UTC, date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from app.repo.analysis_store import plain
from app.types import analysis_timeline_names as n
from app.types.analysis_timeline import (
    AXES,
    DATE_ONLY_ZONE,
    DEFAULT_LIMIT,
    MAX_LIMIT,
    UNDATED_KINDS,
    VIEWS,
    TimelineError,
    TimelineRequest,
)

_SUBJECT_KEY = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_-]{0,127}$")
_TEXT_FILTER = re.compile(r"^[^\x00-\x1f\\]{1,512}$")
_SUBJECT_QUOTES = {"`": "`", "⟨": "⟩"}
CLAIM_AXIS_FIELDS = {
    "occurred": (n.OCCURRED_START, n.OCCURRED_END),
    "said": (n.SAID_AT, None),
    "discovered": (n.DISCOVERED_AT, None),
}


def parse_bound(raw: str, label: str) -> datetime | None:
    """A bound is an ISO datetime with an offset, or a bare date meaning midnight Eastern of that day."""
    raw = raw.strip()
    if not raw:
        return None
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
            return datetime.combine(date.fromisoformat(raw), time(), ZoneInfo(DATE_ONLY_ZONE)).astimezone(UTC)
        moment = datetime.fromisoformat(raw)
    except ValueError:
        raise TimelineError(422, f"{label} must be YYYY-MM-DD or an ISO datetime with an offset") from None
    if moment.tzinfo is None:
        raise TimelineError(422, f"{label} needs an explicit offset (or give a bare date)")
    return moment.astimezone(UTC)


def encode_cursor(request: TimelineRequest, offset: int) -> str:
    raw = json.dumps({"o": offset, "f": request.fingerprint()}, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(token: str, fingerprint: str) -> int:
    if not token:
        return 0
    try:
        data = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
        offset = data["o"]
        if not isinstance(offset, int) or offset < 0 or data["f"] != fingerprint:
            raise ValueError
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise TimelineError(400, "cursor does not belong to this view, filter and window; start from the first page") from None
    return offset


def build_request(*, view: str, kind: str = "event", axis: str = "occurred", start: str = "", end: str = "",
                  review: list[str] | None = None, container: str = "", package: str = "", conversation: str = "",
                  subject: str = "", lane: str = "", limit: int = DEFAULT_LIMIT, cursor: str = "") -> TimelineRequest:
    """Validate one read request; every value is checked here and bound later, never interpolated."""
    if view not in VIEWS:
        raise TimelineError(422, f"view must be one of {', '.join(VIEWS)}")
    if kind not in UNDATED_KINDS:
        raise TimelineError(422, f"kind must be one of {', '.join(UNDATED_KINDS)}")
    if axis not in AXES:
        raise TimelineError(422, f"axis must be one of {', '.join(AXES)}")
    states = tuple(sorted(set(review or ())))
    if any(state not in n.REVIEW_STATES for state in states):
        raise TimelineError(422, f"review must be among {', '.join(n.REVIEW_STATES)}")
    for label, value in (("container", container), ("package", package), ("conversation", conversation)):
        if value and not _TEXT_FILTER.fullmatch(value):
            raise TimelineError(422, f"{label} is not a valid identifier")
    subject = subject.strip().removeprefix(f"{n.PERSON}:")
    if subject and subject[-1] == _SUBJECT_QUOTES.get(subject[0]):
        subject = subject[1:-1]
    places = view == "places" or (view == "undated" and kind == "place")
    if places and not _SUBJECT_KEY.fullmatch(subject):
        raise TimelineError(422, "Place lanes require a person key")
    if lane and lane not in n.ENTRY_LANES:
        raise TimelineError(422, "lane must be believed or literal")
    if not 1 <= limit <= MAX_LIMIT:
        raise TimelineError(422, f"limit must be between 1 and {MAX_LIMIT}")
    lower, upper = parse_bound(start, "from"), parse_bound(end, "to")
    if lower and upper and lower >= upper:
        raise TimelineError(422, "from must be before to (to is exclusive)")
    base = TimelineRequest(view=view, kind=kind, axis=axis, start=lower, end=upper, start_input=start.strip(),
                           end_input=end.strip(), review=states, container=container, package=package,
                           conversation=conversation, subject=subject if places else "", lane=lane if places else "", limit=limit)
    return TimelineRequest(**{**base.__dict__, "offset": decode_cursor(cursor, base.fingerprint())})


# ---------- SQL (identifiers from the names module only) ----------


def _knowledge_filters(request: TimelineRequest, conditions: list[str], params: dict[str, Any]) -> None:
    if request.container:
        conditions.append(f"{n.CONTAINER_ID} = $container")
        params["container"] = request.container
    if request.package:
        conditions.append(f"{n.PACKAGE_ID} = $package")
        params["package"] = request.package
    if request.conversation:
        matches = " OR ".join(f"{field} CONTAINS $conversation" for field in n.CONVERSATION_FIELDS)
        conditions.append(f"({matches})")
        params["conversation"] = request.conversation
    if request.review:
        conditions.append(f"{n.REVIEW_STATE} INSIDE $review")
        params["review"] = list(request.review)


def _window(field: str, end_field: str | None, request: TimelineRequest, conditions: list[str], params: dict[str, Any]) -> None:
    """Dated rows only. Event time is the half-open interval [start, end), or the point start when end is NONE: it is
    in the window when it overlaps [from, to). A point time (statement time, place start) is in it when
    from <= t < to. Bounds travel as UTC ISO text cast with <datetime>, the form the live /api/geo window reads use."""
    conditions.append(f"{field} != NONE")
    if request.end:
        conditions.append(f"{field} < <datetime> $to")
        params["to"] = plain(request.end)
    if request.start:
        conditions.append(f"(({end_field} != NONE AND {end_field} > <datetime> $from) OR ({end_field} = NONE AND {field} >= <datetime> $from))"
                          if end_field else f"{field} >= <datetime> $from")
        params["from"] = plain(request.start)


def _mention_projection(source: str = "") -> str:
    return (f"{source}->({n.MENTIONS} WHERE {n.EDGE_STATUS} != 'rejected').{{ "
            f"id, who: out, name: out.{n.PERSON_NAME}, {n.EDGE_BASIS}, {n.EDGE_STATUS}, {n.SOURCE_SPAN_REFS} }}")


def _conflict_projection(*, incoming: bool, source: str = "") -> str:
    direction, endpoint = ("<-", "in") if incoming else ("->", "out")
    fields = f"{n.EDGE_BASIS}, {n.EDGE_STATUS}, {n.EDGE_REASON}, {n.SOURCE_SPAN_REFS}"
    return (f"{source}{direction}({n.CONTRADICTS} WHERE {n.EDGE_STATUS} != 'rejected')"
            f".{{ id, other: {endpoint}, {fields} }}")


def _account_projection() -> str:
    claim_fields = ", ".join(n.ACCOUNT_COLUMNS)
    return (f"<-({n.DESCRIBES} WHERE {n.EDGE_STATUS} != 'rejected').{{ "
            f"account: in.{{ {claim_fields} }}, "
            f"speaker: in->({n.SAID_BY} WHERE {n.EDGE_STATUS} != 'rejected').{{ who: out, name: out.{n.PERSON_NAME} }}, "
            f"mentions: {_mention_projection('in')}, "
            f"conflicts: in->{n.CONTRADICTS}->(?), "
            f"incoming_conflicts: {_conflict_projection(incoming=True, source='in')}, "
            f"outgoing_conflicts: {_conflict_projection(incoming=False, source='in')}, "
            f"{n.EDGE_BASIS}, {n.EDGE_STATUS} }} AS accounts")


def _page(params: dict[str, Any], request: TimelineRequest) -> str:
    params["limit"] = request.limit + 1
    params["offset"] = request.offset
    return "LIMIT $limit START $offset"


def _active_same_events() -> str:
    """Read both endpoints of applied groupings that have no applied split."""
    reconciliation = n.SAME_EVENT_RECONCILIATION
    applied = n.RECONCILIATION_DECISION
    return (
        f"array::distinct((SELECT VALUE IF in = $parent.id {{ out }} ELSE {{ in }} FROM {n.SAME_EVENT_AS} "
        f"WHERE (in = $parent.id OR out = $parent.id) AND {reconciliation}.{applied} != NONE "
        f"AND {reconciliation}.{n.RECONCILIATION_RESOLUTION} = 'same_event' "
        f"AND array::len((SELECT VALUE id FROM {n.EVENT_RECONCILIATION} "
        f"WHERE {n.RECONCILIATION_RESOLUTION} = 'split' AND {applied} != NONE "
        f"AND {n.RECONCILIATION_INPUTS}.*.item_id CONTAINS <string> $parent.{reconciliation})) = 0)) "
        "AS applied_same_event"
    )


def events_sql(request: TimelineRequest, dated: bool = True) -> tuple[str, dict[str, Any]]:
    """05 query (a)'s projection over a page of events ordered by event time."""
    conditions: list[str] = []
    params: dict[str, Any] = {}
    if dated:
        _window(n.OCCURRED_START, n.OCCURRED_END, request, conditions, params)
    else:
        conditions.append(f"{n.OCCURRED_START} = NONE")
    _knowledge_filters(request, conditions, params)
    fields = ", ".join(n.EVENT_COLUMNS)
    reconciliation = ", ".join(n.RECONCILIATION_COLUMNS)
    order_fields = f"{n.EDGE_BASIS}, {n.EDGE_STATUS}, {n.SOURCE_SPAN_REFS}"
    before = f"({n.OCCURRED_BEFORE} WHERE {n.EDGE_STATUS} != 'rejected')"
    order = f"{n.OCCURRED_START}, id" if dated else "id"
    sql = (f"SELECT {fields}, {_account_projection()}, "
           f"<-{n.PARTICIPATED_IN}.{{ who: in, name: in.{n.PERSON_NAME}, {n.PARTICIPANT_ROLE}, {n.EDGE_STATUS} }} AS participants, "
           f"{_active_same_events()}, "
           f"<-{before}.{{ id, event: in, {order_fields} }} AS earlier_events, "
           f"->{before}.{{ id, event: out, {order_fields} }} AS later_events, "
           f"{_conflict_projection(incoming=True)} AS incoming_conflicts, "
           f"{_conflict_projection(incoming=False)} AS outgoing_conflicts, "
           f"(SELECT {reconciliation} FROM {n.EVENT_RECONCILIATION} WHERE {n.RECONCILIATION_CANDIDATE} = $parent.id "
           f"OR {n.RECONCILIATION_COMPARED}.* CONTAINS $parent.id) AS reconciliations "
           f"FROM {n.EVENT} WHERE {' AND '.join(conditions)} ORDER BY {order} {_page(params, request)}")
    return sql, params


def claims_sql(request: TimelineRequest, dated: bool = True) -> tuple[str, dict[str, Any]]:
    """Attributed claims on the selected time axis, each with speakers and described events."""
    conditions: list[str] = []
    params: dict[str, Any] = {}
    time_field, end_field = CLAIM_AXIS_FIELDS[request.axis]
    if dated:
        _window(time_field, end_field, request, conditions, params)
    else:
        conditions.append(f"{n.OCCURRED_START} = NONE")
    _knowledge_filters(request, conditions, params)
    fields = ", ".join(n.CLAIM_COLUMNS)
    order = f"{time_field}, id" if dated else "id"
    sql = (f"SELECT {fields}, "
           "(SELECT VALUE payload.citation FROM analysis_candidate WHERE published_target = $parent.id LIMIT 1)[0] AS chat_citation, "
           f"->({n.SAID_BY} WHERE {n.EDGE_STATUS} != 'rejected').{{ who: out, name: out.{n.PERSON_NAME}, {n.SPEAKER_ROLE}, {n.EDGE_STATUS} }} AS speakers, "
           f"->({n.DESCRIBES} WHERE {n.EDGE_STATUS} != 'rejected')->{n.EVENT} AS describes_events, "
           f"{_mention_projection()} AS mentions, "
           f"->{n.CONTRADICTS}->(?) AS conflicts, "
           f"{_conflict_projection(incoming=True)} AS incoming_conflicts, "
           f"{_conflict_projection(incoming=False)} AS outgoing_conflicts "
           f"FROM {n.CLAIM} WHERE {' AND '.join(conditions)} ORDER BY {order} {_page(params, request)}")
    return sql, params


def places_sql(request: TimelineRequest, dated: bool = True) -> tuple[str, dict[str, Any]]:
    """05 query (c)'s believed/literal entries and lane mismatches for one person (the GPS lane stays on /api/geo)."""
    conditions = [f"{n.ENTRY_SUBJECT} = type::record('{n.PERSON}', $subject)"]
    params: dict[str, Any] = {"subject": request.subject}
    if dated:
        _window(n.ENTRY_START, None, request, conditions, params)
    else:
        conditions.append(f"{n.ENTRY_START} = NONE")
    if request.lane:
        conditions.append(f"{n.ENTRY_LANE} = $lane")
        params["lane"] = request.lane
    if request.review:
        conditions.append(f"{n.REVIEW_STATE} INSIDE $review")
        params["review"] = list(request.review)
    fields = ", ".join(n.ENTRY_COLUMNS)
    order = f"{n.ENTRY_START}, id" if dated else "id"
    sql = (f"SELECT {fields}, ->({n.LANE_MISMATCH} WHERE {n.REVIEW_STATE} != 'rejected').{{ out, {n.EDGE_BASIS}, {n.REVIEW_STATE} }} AS mismatches "
           f"FROM {n.TIMELINE_ENTRY} WHERE {' AND '.join(conditions)} ORDER BY {order} {_page(params, request)}")
    return sql, params


def statement(request: TimelineRequest) -> tuple[str, str, dict[str, Any]]:
    """Return (tables group, SQL, bound params) for one request."""
    if request.view == "undated":
        group = {"event": "events", "claim": "claims", "place": "places"}[request.kind]
        builder = {"events": events_sql, "claims": claims_sql, "places": places_sql}[group]
        sql, params = builder(request, dated=False)
        return group, sql, params
    builder = {"events": events_sql, "claims": claims_sql, "places": places_sql}[request.view]
    sql, params = builder(request)
    return request.view, sql, params
