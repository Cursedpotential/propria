"""Geo Data read API (/api/geo): Vestigia's analysis/geo SurrealDB database for the Workbench Geo Data card.

Most read routes call stored SurrealDB functions (vestigia/db/surreal). The record inspector reads source-bound
records and their linked provider payloads across geo and geo2 with parameterized queries. Reads only.

Settings (PROPRIA_GEO_SURREAL_*): URL (ws://...), NAMESPACE (analysis), DATABASE (geo), USER, PASSWORD or
PASSWORD_FILE. A missing setting answers 503 naming it. Eastern times come back as text ("YYYY-MM-DD HH:MM:SS");
the SDK labels SurrealDB 4 local timestamps as UTC, so any datetime left in a result is sent as UTC ISO text.

Byline: Claude Code · Opus 5.5 · 2026-11-10; flags route Claude Code · Opus 5.5 · 2026-11-12; Claude Code · Opus ·
2026-11-13: analyses and report sections pass the picked export as `export` (geo2 reads take their scope from fn::scope);
Claude Code · Opus · 2026-11-13: a report run for an unknown export answers 404, and /sources/{sha}/positions pages the
position table (merge plan steps B-F). Owner: "build it" (vestigia/docs/plans/2026-11-10-geo-visualization-plan.md),
location analytics as a table (08:57-08:59), Eastern time in every derived view (09:02).
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field, field_validator, model_validator
from server.geo.reports import run_html, run_markdown

SHA = re.compile(r"^[0-9a-f]{64}$")
MAX_LIMIT = (
    50000  # the whole record is 6,545 paths and 39,974 fixes; a window read may return all of it (owner 2026-11-11)
)
ORDERS = ("visits", "overnights", "late_nights", "time", "recent")
DEFAULT_MAX_WINDOW_DAYS = 366
DEFAULT_QUERY_TIMEOUT_SECONDS = 30.0


def max_window_days(env: Mapping[str, str] | None = None) -> int:
    """Maximum allowed date span in days for a single Geo query (configurable via PROPRIA_GEO_MAX_WINDOW_DAYS)."""
    raw = ((dict(os.environ) if env is None else env).get("PROPRIA_GEO_MAX_WINDOW_DAYS") or "").strip()
    if raw:
        try:
            parsed = int(raw)
            if parsed > 0:
                return parsed
        except ValueError:
            pass
    return DEFAULT_MAX_WINDOW_DAYS


def query_timeout_seconds(env: Mapping[str, str] | None = None) -> float:
    """Per-query timeout in seconds for SurrealDB Geo calls (configurable via PROPRIA_GEO_QUERY_TIMEOUT_SECONDS)."""
    raw = ((dict(os.environ) if env is None else env).get("PROPRIA_GEO_QUERY_TIMEOUT_SECONDS") or "").strip()
    if raw:
        try:
            parsed = float(raw)
            if parsed > 0:
                return parsed
        except ValueError:
            pass
    return DEFAULT_QUERY_TIMEOUT_SECONDS


def validate_window_span(
    start: datetime | None,
    end: datetime | None,
    *,
    require_bounds: bool = False,
    env: Mapping[str, str] | None = None,
) -> None:
    """Refuse unbounded or multi-year Geo queries before they can OOM-kill surreal-analysis."""
    limit_days = max_window_days(env)
    if start is None or end is None:
        if require_bounds:
            raise HTTPException(
                400,
                f"Geo queries require both `from` and `to` within {limit_days} days; narrow the date range.",
            )
        return
    if end <= start:
        raise HTTPException(400, "`to` must be after `from`")
    span_days = (end - start).total_seconds() / 86400.0
    if span_days > limit_days + 1e-6:
        raise HTTPException(
            400,
            f"Geo time window spans {int(span_days)} days, exceeding the {limit_days}-day safety limit. "
            "Narrow the date range to 1 year or less.",
        )


@dataclass(frozen=True)
class GeoSettings:
    """Where the geo database is and how to sign in."""

    url: str
    namespace: str
    database: str
    user: str
    password: str


def geo_settings(env: Mapping[str, str]) -> GeoSettings | str:
    """Read PROPRIA_GEO_SURREAL_* from the environment.

    Inputs: environment mapping. Output: GeoSettings, or a sentence naming what is missing. Side effects: reads the
    password file named by PROPRIA_GEO_SURREAL_PASSWORD_FILE when no password is set inline.
    """
    url = (env.get("PROPRIA_GEO_SURREAL_URL") or "").strip()
    user = (env.get("PROPRIA_GEO_SURREAL_USER") or "").strip()
    password = env.get("PROPRIA_GEO_SURREAL_PASSWORD") or ""
    password_file = env.get("PROPRIA_GEO_SURREAL_PASSWORD_FILE") or ""
    if not url or not user:
        return "not configured: set PROPRIA_GEO_SURREAL_URL and PROPRIA_GEO_SURREAL_USER"
    if not password and password_file:
        try:
            password = Path(password_file).read_text(encoding="utf-8").rstrip("\r\n")
        except OSError as exc:
            return f"PROPRIA_GEO_SURREAL_PASSWORD_FILE is unreadable: {exc}"
    if not password:
        return "not configured: set PROPRIA_GEO_SURREAL_PASSWORD or PROPRIA_GEO_SURREAL_PASSWORD_FILE"
    namespace = (env.get("PROPRIA_GEO_SURREAL_NAMESPACE") or "analysis").strip()
    database = (env.get("PROPRIA_GEO_SURREAL_DATABASE") or "geo").strip()
    return GeoSettings(url, namespace, database, user, password)


def graph_database(env: Mapping[str, str] | None = None) -> str:
    """The geo graph database (analysis/geo2, built 2026-11-10/11) that the Accuracy screen reads before the rest of Geo Data
    moves to it. PROPRIA_GEO_GRAPH_DATABASE overrides the default."""
    return ((dict(os.environ) if env is None else env).get("PROPRIA_GEO_GRAPH_DATABASE") or "geo2").strip()


@asynccontextmanager
async def geo_client(env: Mapping[str, str] | None = None, database: str | None = None) -> AsyncIterator[Any]:
    """Open one SDK client signed in to analysis/geo (or the named database) as a database user; 503 when not configured."""
    from surrealdb import AsyncSurreal

    settings = geo_settings(dict(os.environ) if env is None else env)
    if isinstance(settings, str):
        raise HTTPException(503, f"Geo database (surreal-analysis) is {settings}")
    if database:
        settings = GeoSettings(settings.url, settings.namespace, database, settings.user, settings.password)
    async with AsyncSurreal(settings.url) as db:
        await db.signin(
            {
                "namespace": settings.namespace,
                "database": settings.database,
                "username": settings.user,
                "password": settings.password,
            }
        )
        await db.use(settings.namespace, settings.database)
        yield db


def plain(value: Any) -> Any:
    """Turn SDK values into JSON: record ids to "table:id" text, datetimes to UTC ISO text, decimals to floats."""
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [plain(v) for v in value]
    if isinstance(value, datetime):
        moment = value if value.tzinfo else value.replace(tzinfo=UTC)
        return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    from surrealdb.data.types.geometry import Geometry

    if isinstance(value, Geometry):
        # The SDK's str() of a point is the SurrealQL literal "(lng, lat)", which no client can parse; send GeoJSON instead
        return {
            "type": value.__class__.__name__.removeprefix("Geometry"),
            "coordinates": plain(value.get_coordinates()),
        }
    return str(value)


async def _geo_raw_call(sql: str, params: dict[str, Any], database: str | None = None) -> Any:
    """Run one statement against analysis/geo (or the named database) and return its result as plain JSON values.

    Inputs: one SurrealQL statement that calls a stored fn::* function, its parameters, and optionally the database
    (the Accuracy routes pass the geo graph database). Output: the statement's result. Effects: one connection. A
    SurrealDB error answers 502 with its message.
    """
    timeout = query_timeout_seconds()
    async with geo_client(database=database) as db:
        try:
            result = await asyncio.wait_for(db.query(sql, params), timeout=timeout)
        except TimeoutError as exc:
            raise HTTPException(
                504,
                f"Geo database query timed out after {int(timeout)}s; narrow the date range or filters.",
            ) from exc
        except Exception as exc:  # the SDK raises several error types; all mean the read failed
            raise HTTPException(502, f"Geo database read failed: {exc}") from exc
    if isinstance(result, list) and len(result) == 1:
        result = result[0]
    return plain(result)


# Resolve both sides only when a gap is opened. The source time index includes
# segment and sequence so ties are stable even outside the current day or page.
GAP_POINTS_SQL = """
RETURN {
    LET $lo = <datetime> $start;
    LET $hi = <datetime> $end;
    LET $left = (SELECT id, of FROM geo_point_t:[$sha]..=[$sha, $lo, ..] ORDER BY id DESC LIMIT 1)[0].of;
    LET $right = (SELECT id, of FROM geo_point_t:[$sha, $hi]..[$sha, ..] ORDER BY id ASC LIMIT 1)[0].of;
    RETURN {
        before: { xy: $left.location.coordinates, utc: $left.time_utc },
        after: { xy: $right.location.coordinates, utc: $right.time_utc }
    };
};
"""


def source_clock_sql(requested: str, prepared: str) -> str:
    """Bind source times and coordinates to the immutable references after applying display corrections."""
    point_window = requested.startswith("RETURN fn::geo_window_points(")
    events = requested.startswith("RETURN fn::geo_events(")
    scoped = requested.startswith("RETURN fn::geo_scoped_events(")
    visits = requested.startswith(("RETURN fn::geo_query(", "RETURN fn::geo_window_visits("))
    activities = requested.startswith("RETURN fn::geo_window_activities(")
    if not (point_window or visits or activities or events or scoped):
        return prepared
    # The existing adapters choose the location basis and preserve the canonical original ref.
    # Bind the source clock by that exact reference, never by a place or rounded timestamp.
    expr = prepared.removeprefix("RETURN ").removesuffix(";")
    rows = "$page" if events else "$page.rows"
    if point_window:
        fields = "{ time_utc: $r.id.time_utc, recorded_xy: $r.id.location.coordinates }"
    elif visits:
        fields = "{ recorded_xy: $r.id.location.coordinates }"
    elif activities:
        fields = (
            "{ recorded_start_xy: $r.id.start_location.coordinates, recorded_end_xy: $r.id.end_location.coordinates }"
        )
    else:
        fields = """{
            start_recorded: $r.ref.raw.startTime, end_recorded: $r.ref.raw.endTime,
            recorded_xy: IF $r.kind = 'visit' THEN $r.ref.location.coordinates END,
            recorded_start_xy: IF $r.kind = 'activity' THEN $r.ref.start_location.coordinates
                ELSE IF $r.kind = 'path' THEN $r.point_record_ids[0].location.coordinates END,
            recorded_end_xy: IF $r.kind = 'activity' THEN $r.ref.end_location.coordinates
                ELSE IF $r.kind = 'path' THEN array::last($r.point_record_ids ?? []).location.coordinates END,
            gap_resume_utc: IF $r.kind = 'gap' AND $r.ref.after_kind = 'path'
                THEN type::record('geo_path_d', record::id($r.ref.after)).first_point_utc
                ELSE IF $r.kind = 'gap' THEN $r.ref.after.start_utc END
        }"""
    mapped = f"array::map({rows}, |$r| object::extend($r, {fields}))"
    projected = mapped if events else "object::extend($page, { rows: " + mapped + " })"
    return f"RETURN {{ LET $page = {expr}; RETURN {projected}; }};"


async def call(sql: str, params: dict[str, Any], database: str | None = None) -> Any:
    """Run a Geo capability with the authoritative server location basis and registry snapshot.

    Inputs: one stored capability statement, bound parameters, optional database. Output: the original
    capability shape. The selected basis/revision is exposed in HTTP metadata; client overlay maps
    are discarded. Verified reads fail explicitly when their registry/adapters are unavailable.
    """
    from server.geo.read_context import prepare_geo_read

    requested_sql = sql
    sql, params = await prepare_geo_read(_geo_raw_call, graph_database(), sql, params, database)
    if database is None:
        sql = source_clock_sql(requested_sql, sql)
    return await _geo_raw_call(sql, params, database=database)


SPOT_KEY = re.compile(r"^-?\d{1,3}\.\d{4},-?\d{1,3}\.\d{4}$")


def spot_key(key: str) -> str:
    """Validate a spot key (the 4-decimal "lat,lng" text a location is keyed by); 400 otherwise."""
    if not SPOT_KEY.match(key):
        raise HTTPException(400, "spot key must be 4-decimal lat,lng text, e.g. 43.0110,-83.6940")
    return key


def source_sha(sha: str) -> str:
    """Validate a geo source id (the export's sha256); 400 when it is not 64 lowercase hex characters."""
    if not SHA.match(sha):
        raise HTTPException(400, "source must be the export's sha256 (64 lowercase hex characters)")
    return sha


CURSOR_KEYS = ("time", "kind", "segment", "seq", "export")


def encode_cursor(cursor: Mapping[str, Any]) -> str:
    """Turn the next-page position cursor {time, kind, segment, seq, export} into one URL-safe text token."""
    data = json.dumps({k: cursor.get(k) for k in CURSOR_KEYS}, separators=(",", ":"))
    return base64.urlsafe_b64encode(data.encode()).decode().rstrip("=")


def decode_cursor(token: str) -> dict[str, Any]:
    """Read a position cursor token back into {time, kind, segment, seq, export}; 400 when it is not one."""
    try:
        data = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
        out = {k: data[k] for k in CURSOR_KEYS}
        datetime.fromisoformat(str(out["time"]))
        if not isinstance(out["segment"], int) or not isinstance(out["seq"], int) or not SHA.match(str(out["export"])):
            raise ValueError("bad cursor fields")
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(400, "cursor must be the `next` text of the previous page") from exc
    return out


def bounded(limit: int) -> int:
    """Clamp a row limit to 1..MAX_LIMIT."""
    return max(1, min(limit, MAX_LIMIT))


WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


class GeoNear(BaseModel):
    """A radius around a point: visits within `miles` of (lat, lng)."""

    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    miles: float = Field(gt=0, le=500)


class GeoScope(BaseModel):
    """One scope for fn::geo_query: time window (UTC), Eastern arrival hours, weekdays, places, radius, home, types,
    stay length, overnight or late-night only, chart bucket and row limit. Every field is optional."""

    from_: datetime | None = Field(default=None, alias="from")
    to: datetime | None = None
    bucket: str = "month"
    hour_from: float | None = Field(default=None, ge=0, le=24)
    hour_to: float | None = Field(default=None, ge=0, le=24)
    weekdays: list[str] = []
    loc_keys: list[str] = Field(default=[], max_length=500)
    near: GeoNear | None = None
    home: str = "any"
    include_locations: bool = False
    location_basis: str = "verified"
    verification_revision: int | None = Field(default=None, ge=0)
    types: list[str] = []
    min_s: int | None = Field(default=None, ge=0)
    max_s: int | None = Field(default=None, ge=0)
    overnight_only: bool = False
    late_only: bool = False
    night_event_only: bool = False
    late_start_only: bool = False
    overnight_home_only: bool = False
    home_unknown_only: bool = False
    limit: int = Field(default=2000, ge=1, le=MAX_LIMIT)

    @field_validator("bucket")
    @classmethod
    def _bucket(cls, value: str) -> str:
        if value not in ("day", "week", "month", "quarter", "year"):
            raise ValueError("bucket must be day, week, month, quarter or year")
        return value

    @field_validator("home")
    @classmethod
    def _home(cls, value: str) -> str:
        if value not in ("any", "only", "exclude", "unknown"):
            raise ValueError("home must be any, only, exclude (away from a known home) or unknown")
        return value

    @field_validator("location_basis")
    @classmethod
    def _location_basis(cls, value: str) -> str:
        """Select interpretation without excluding unassigned source occurrences."""
        if value not in ("recorded", "verified"):
            raise ValueError("location_basis must be recorded or verified")
        return value

    @field_validator("weekdays")
    @classmethod
    def _weekdays(cls, value: list[str]) -> list[str]:
        bad = [day for day in value if day not in WEEKDAYS]
        if bad:
            raise ValueError(f"unknown weekdays: {bad}")
        return value

    @model_validator(mode="after")
    def _ranges(self) -> GeoScope:
        """Reject reversed time and stay-length bounds before any database call."""
        if self.from_ is not None and self.to is not None:
            start = self.from_.replace(tzinfo=UTC) if self.from_.tzinfo is None else self.from_
            end = self.to.replace(tzinfo=UTC) if self.to.tzinfo is None else self.to
            if end <= start:
                raise ValueError("to must be after from")
        if self.min_s is not None and self.max_s is not None and self.min_s > self.max_s:
            raise ValueError("maximum stay length must be at least minimum stay length")
        return self

    def as_params(self) -> dict[str, Any]:
        """The scope as SurrealDB parameters: unset fields left out, datetimes as UTC ISO text."""
        data = self.model_dump(by_alias=True, exclude_none=True)
        for key in ("from", "to"):
            if key in data:
                data[key] = plain(data[key])
        return data


class GeoEventScope(GeoScope):
    """A visit scope plus event kinds for the contextual all-records read."""

    kinds: list[str] = Field(default_factory=list, max_length=4)

    @field_validator("kinds")
    @classmethod
    def _kinds(cls, value: list[str]) -> list[str]:
        """Reject unknown event kinds before the stored read runs."""
        if any(kind not in ("visit", "activity", "path", "gap") for kind in value):
            raise ValueError("kinds must contain only visit, activity, path or gap")
        return list(dict.fromkeys(value))


class GeoRecordDetailRequest(BaseModel):
    """Identify one existing source record for complete read-only provider inspection."""

    kind: str
    id: str = Field(min_length=1, max_length=1024)

    @field_validator("kind")
    @classmethod
    def _kind(cls, value: str) -> str:
        """Accept only the four original Geo record kinds."""
        if value not in ("visit", "activity", "path", "point"):
            raise ValueError("kind must be visit, activity, path or point")
        return value


GEO_RECORD_ID = re.compile(
    r"""^geo_(visit|activity|path|point):\[\s*['"]([0-9a-f]{64})['"]\s*,\s*(\d+)"""
    r"""(?:\s*,\s*(\d+))?\s*\]$"""
)


async def record_detail_read(sql: str, params: dict[str, Any], database: str | None = None) -> Any:
    """Run a constant provider-inspection read block as one statement with bound source parameters."""
    return await call("RETURN {" + sql + "};", params, database=database)


async def record_details(sha: str, request: GeoRecordDetailRequest) -> dict[str, Any]:
    """Read an original record, derivation and every known linked provider payload.

    Inputs: a validated export sha and actual geo record id of the declared kind. Output: identity,
    original and derived records, complete provider records with lookup metadata, source locators
    and explicit availability notes. Reads existing geo and geo2 only; never changes provider claims
    or source coordinates. Pick for record inspection, rather than the summarized map/window rows.
    """
    matched = GEO_RECORD_ID.fullmatch(request.id)
    if not matched or matched[1] != request.kind:
        raise HTTPException(400, "id must be an actual geo record id matching the declared kind")
    if matched[2] != sha:
        raise HTTPException(404, "record does not belong to the requested source")
    segment = int(matched[3])
    sequence = int(matched[4]) if matched[4] is not None else None
    if (request.kind == "point") != (sequence is not None):
        raise HTTPException(
            400, "point ids require source, segment and sequence; other kinds require source and segment"
        )
    params = {"sha": sha, "kind": request.kind, "segment": segment, "sequence": sequence}
    found = await record_detail_read(
        """
        LET $src = type::record('geo_source', $sha);
        LET $table = 'geo_' + $kind;
        LET $key = IF $kind = 'point' THEN [$sha, $segment, $sequence] ELSE [$sha, $segment] END;
        LET $r = type::record($table, $key);
        RETURN IF $r.source != $src THEN NONE ELSE {
            original: $r.*, derived: type::record($table + '_d', $key).*, source: $src.*,
            path_points: IF $kind = 'path' THEN (
                SELECT id, type::record('geo_point_d', record::id(id)).* AS derived
                FROM geo_point WHERE path = $r AND source = $src
            ) ELSE [] END,
            activity: IF $kind = 'path' THEN type::record('geo_path_d', $key).activity.* ELSE NONE END,
            activity_derived: IF $kind = 'path' AND type::record('geo_path_d', $key).activity != NONE THEN type::record('geo_activity_d', record::id(type::record('geo_path_d', $key).activity)).* ELSE NONE END
        } END;
        """,
        params,
    )
    if not found or not found.get("original"):
        raise HTTPException(404, "record does not belong to the requested source or does not exist")
    original, derived = found["original"], found.get("derived") or {}
    lookups: list[dict[str, Any]] = []

    def radar_links(data: Mapping[str, Any], role: str, record_id: str) -> None:
        """Keep both selected and exact Radar associations, including their original lookup metadata."""
        for field, suffix in (
            ("radar", ""),
            ("radar_exact", "_exact"),
            ("start_radar", "_start"),
            ("end_radar", "_end"),
        ):
            if data.get(field):
                lookups.append(
                    {
                        "provider": "radar",
                        "role": role + suffix,
                        "record_id": data[field],
                        "lookup": {
                            "database": "geo",
                            "matched_record_id": record_id,
                            "field": field,
                            "radar_match": data.get("radar_match"),
                            "radar_request_m": data.get("radar_request_m"),
                            "radar_answer_m": data.get("radar_answer_m"),
                        },
                    }
                )

    radar_links(derived, request.kind, original["id"])
    google_ids = [original["place_id"]] if original.get("place_id") else []
    google_ids.extend(original.get("trip_destination_place_ids") or [])
    if request.kind == "path":
        for point in found.get("path_points") or []:
            radar_links(point.get("derived") or {}, "path_point", point["id"])
        activity = found.get("activity") or {}
        if activity.get("source") == original.get("source"):
            google_ids.extend(activity.get("trip_destination_place_ids") or [])
            radar_links(found.get("activity_derived") or {}, "associated_activity", activity["id"])
    google_ids = list(dict.fromkeys(google_ids))
    cached = await record_detail_read(
        """
        RETURN {
            google: array::map($google, |$p| type::record('geo_place', $p).*),
            radar: array::map($radar, |$p| (<record> $p).*)
        };
        """,
        {"google": google_ids, "radar": list(dict.fromkeys(x["record_id"] for x in lookups))},
    )
    providers: list[dict[str, Any]] = []
    notes: list[str] = []
    google_role = "visit_place" if request.kind == "visit" else "activity_destination"
    for payload in cached.get("google") or []:
        if payload and payload.get("id"):
            providers.append(
                {
                    "provider": "google",
                    "role": google_role,
                    "record_id": payload["id"],
                    "payload": payload,
                    "lookup": {
                        "database": "geo",
                        "matched_record_id": original["id"],
                        "source_field": "place_id" if request.kind == "visit" else "trip_destination_place_ids",
                    },
                }
            )
    radar = {x["id"]: x for x in cached.get("radar") or [] if x and x.get("id")}
    for lookup in lookups:
        payload = radar.get(lookup["record_id"])
        if payload:
            providers.append({**lookup, "payload": payload})
        else:
            notes.append("A linked Radar cache record is absent: " + lookup["record_id"])
    graph = await record_detail_read(
        """
        LET $e = type::record('export', $sha);
        LET $g = IF $kind = 'visit' THEN (SELECT * FROM visited WHERE export = $e AND segment = $segment LIMIT 1)[0]
            ELSE IF $kind = 'activity' THEN ((SELECT * FROM trip WHERE export = $e AND segment = $segment LIMIT 1)[0] ?? (SELECT * FROM trip_memory WHERE export = $e AND segment = $segment LIMIT 1)[0])
            ELSE IF $kind = 'path' THEN (SELECT * FROM track WHERE export = $e AND segment = $segment LIMIT 1)[0]
            ELSE type::record('track_point', [$sha, <datetime> $point_time, $segment, $sequence]).* END;
        LET $targets = array::filter(IF $g = NONE THEN [] ELSE IF $kind = 'visit' THEN [$g.out]
            ELSE IF $kind = 'activity' THEN [$g.from, $g.out]
            ELSE IF $kind = 'point' THEN [$g.id, type::record('location', fn::key4($g.point))]
            ELSE (SELECT VALUE id FROM track_point WHERE track = $g.id) END, |$r| $r != NONE);
        LET $edges = SELECT * FROM resolved_to WHERE in IN $targets;
        RETURN {
            record: $g,
            providers: array::map($edges, |$edge| { edge: $edge, payload: $edge.out.* }),
            google: IF $g.place_id != NONE THEN type::record('place', $g.place_id).* ELSE NONE END,
            google_destinations: IF $kind IN ['activity', 'path'] THEN array::map($google_ids, |$p| type::record('place', $p).*) ELSE [] END
        };
        """,
        {**params, "point_time": original.get("time_utc"), "google_ids": google_ids},
        database=graph_database(),
    )
    graph_record = (graph or {}).get("record")
    for row in (graph or {}).get("providers") or []:
        edge, payload = row.get("edge") or {}, row.get("payload")
        if payload:
            providers.append(
                {
                    "provider": edge.get("provider") or "unknown",
                    "role": "graph_resolved_to",
                    "record_id": payload["id"],
                    "payload": payload,
                    "lookup": {"database": graph_database(), **edge},
                }
            )
    payload = (graph or {}).get("google")
    if payload:
        providers.append(
            {
                "provider": "google",
                "role": "graph_visit_place",
                "record_id": payload["id"],
                "payload": payload,
                "lookup": {
                    "database": graph_database(),
                    "matched_record_id": graph_record.get("id") if graph_record else None,
                    "source_field": "place_id",
                },
            }
        )
    for payload in (graph or {}).get("google_destinations") or []:
        if payload:
            providers.append(
                {
                    "provider": "google",
                    "role": "graph_activity_destination",
                    "record_id": payload["id"],
                    "payload": payload,
                    "lookup": {
                        "database": graph_database(),
                        "matched_record_id": graph_record.get("id") if graph_record else None,
                        "source_field": "trip_destination_place_ids",
                        "associated_record_id": (found.get("activity") or {}).get("id"),
                    },
                }
            )
    if not graph_record:
        notes.append("No corresponding geo2 graph record is retained for this original record.")
    raw_present = original.get("raw") is not None
    if not raw_present:
        notes.append(
            "The full original JSON payload is not retained on this database record; its source package remains required. Stored source fields and coordinates are returned unchanged."
        )
    if not providers:
        notes.append(
            "No linked provider payload is retained for this record; no nearby Google or Radar claim has been invented."
        )
    return {
        "identity": {
            "id": original["id"],
            "kind": request.kind,
            "source": original["source"],
            "segment": segment,
            "sequence": sequence,
        },
        "original": original,
        "derived": derived or None,
        "providers": providers,
        "graph": {"database": graph_database(), "record": graph_record},
        "provenance": {
            "source_id": original["source"],
            "source_sha256": sha,
            "file_names": (found.get("source") or {}).get("file_names") or [],
            "record_id": original["id"],
            "segment_index": segment,
            "sequence": sequence,
            "graph_record_id": graph_record.get("id") if graph_record else None,
        },
        "availability": {
            "raw_payload": "present" if raw_present else "not_retained_in_record",
            "notes": list(dict.fromkeys(notes)),
        },
    }


GAP_KINDS = ("all", "moved", "same", "after_night_moved", "after_night_same")
# Stored read functions with the signature (source, options) that /read/{name} may call. Adding a read function to the
# database needs one line here and no new route. Functions that write (fn::geo_build_*, fn::geo_apply_*) never go here.
READ_FUNCTIONS = {
    "trips": "fn::geo_trips",
    "trip-legs": "fn::geo_trip_legs",
    "sequences": "fn::geo_sequences",
    "visits-where": "fn::geo_visits_where",
}


# Every analysis and detector over the geo graph (analysis/geo2), callable by name through /api/geo/analyses (owner
# 2026-11-11 18:15-18:17: "an API endpoint for all of the analysis and detections ... we should be able to just run it";
# "I like the idea of the registry"). name -> (group, SurrealQL call). {o} is the options object with `from` / `to` cast to
# datetimes and `export` (the picked export's sha256, when given) for fn::scope; every function takes from, to, limit, export
# and its own options (Claude Code · Opus · 2026-11-13, geo merge plan step A). Adding a stored read function to the database needs
# one line here. Descriptions are not written here: GET /api/geo/analyses reads each function's COMMENT from the database.
# Only read functions go here; functions that write (fn::build_*, fn::accuracy_mark) never do.
ANALYSES: dict[str, tuple[str, str]] = {
    "slow-steps": ("hidden stops", "fn::slow_steps({o})"),
    "slow-legs": ("hidden stops", "fn::slow_legs({o})"),
    "slow-trips": ("hidden stops", "fn::slow_trips({o})"),
    "slow-repeats": ("hidden stops", "fn::slow_repeats({o})"),
    "slow-trip-points": ("hidden stops", "fn::slow_trip_points({o})"),
    "off-visit": ("second device", "fn::dd_off_visit({o})"),
    "stay-and-move": ("second device", "fn::dd_flip_flop({o})"),
    "aba-flip": ("second device", "fn::dd_aba_flip({o})"),
    "same-minute-jump": ("second device", "fn::dd_jump({o})"),
    "two-paths": ("second device", "fn::dd_cross_path({o})"),
    "impossible-speed": ("second device", "fn::dd_impossible_speed({o})"),
    "intermixed-paths": ("second device", "fn::dd_alternating({o})"),
    "second-device-days": ("second device", "fn::dd_days({o})"),
    "gaps": ("patterns", "fn::gaps({o}.min_hours ?? 12, {o}.limit ?? 2000, {o}.from, {o}.to, {o})"),
    "rhythm": ("patterns", "fn::place_rhythm({o}.min_visits ?? 3, {o}.from, {o}.to, {o})"),
    "timeline": ("patterns", "fn::place_timeline({o}.min_visits ?? 3, {o}.from, {o}.to, {o})"),
    "accuracy": ("accuracy", "fn::accuracy({o})"),
    "night-silences": ("silences", "fn::night_silences({o})"),
    "unusual-silences": ("silences", "fn::unusual_silences({o})"),
    "could-reach": ("silences", "fn::could_reach({o})"),
    "daily-measures": ("behaviour", "fn::daily_measures({o})"),
    "anchor-places": ("behaviour", "fn::anchor_places({o})"),
    "overnights": ("behaviour", "fn::overnights_in({o})"),
    "late-nights": ("behaviour", "fn::late_nights_in({o})"),
    "trips": ("behaviour", "fn::trips({o})"),
    "homes": ("behaviour", "fn::homes_in({o})"),
    "coverage": ("data quality", "fn::coverage({o})"),
    "source-confidence": ("data quality", "fn::source_confidence({o})"),
    "noise-points": ("data quality", "fn::noise_points({o})"),
    "twins": ("data quality", "fn::dd_twins({o})"),
    "method-rules": ("data quality", "fn::method_rules()"),
    "predictability": ("behaviour", "fn::predictability({o})"),
    "unusual-days": ("behaviour", "fn::unusual_days({o})"),
    "rare-transitions": ("behaviour", "fn::rare_transitions({o})"),
    "distance-mismatch": ("data quality", "fn::distance_mismatch({o})"),
}
OPTIONS_SQL = (
    "object::extend($opts, { from: IF $opts.from != NONE THEN <datetime> $opts.from END,"
    " to: IF $opts.to != NONE THEN <datetime> $opts.to END })"
)
FN_NAME = re.compile(r"fn::(\w+)")
RUN_ID = re.compile(r"^[a-z0-9]{8,40}$")
REPORT_NAME = re.compile(r"^[a-z0-9-]{2,60}$")
#: Report runs in progress; held here so the tasks are not collected before they finish.
REPORT_TASKS: set[asyncio.Task[None]] = set()
COMMENT = re.compile(r"COMMENT\s+(['\"])(.*?)(?<!\\)\1", re.DOTALL)


def analysis_sql(name: str) -> str:
    """The single SurrealQL statement that runs one registered analysis with the options in $opts; 404 for an unknown name."""
    entry = ANALYSES.get(name)
    if entry is None:
        raise HTTPException(404, f"unknown analysis {name!r}; known: {', '.join(ANALYSES)}")
    return f"RETURN {entry[1].format(o=f'({OPTIONS_SQL})')};"


def function_comments(info: Any) -> dict[str, str]:
    """Map each stored function name (without fn::) to its COMMENT text, from an INFO FOR DB result."""
    out: dict[str, str] = {}
    for key, definition in ((info or {}).get("functions") or {}).items():
        found = COMMENT.search(str(definition))
        out[str(key).removeprefix("fn::")] = found.group(2) if found else ""
    return out


def read_options(options: dict[str, Any]) -> dict[str, Any]:
    """Check the options sent to a stored read function; 400 when `from` or `to` is not an ISO datetime or the export is
    not a sha256.

    Inputs: the request body. `export` (or its alias `source`) names the export to read: the stored functions resolve it
    with fn::scope, and every export is read when it is missing. Output: the same options, with `from` and `to` as UTC
    ISO text (the route casts them to datetimes in the statement) and `source` folded into `export`. Side effects: none.
    """
    checked = dict(options)
    export = checked.pop("source", None) or checked.get("export")
    if export:
        checked["export"] = source_sha(str(export))
    else:
        checked.pop("export", None)
    for key in ("from", "to"):
        value = checked.get(key)
        if value is None:
            checked.pop(key, None)
            continue
        try:
            checked[key] = plain(datetime.fromisoformat(str(value).replace("Z", "+00:00")))
        except ValueError as exc:
            raise HTTPException(400, f"`{key}` must be an ISO datetime (UTC), got {value!r}") from exc
    return checked


def register_geo(app: FastAPI) -> None:
    """Add the /api/geo routes to the Platform API. Register before the Workbench SPA catch-all."""

    from server.geo.rebuild import register_rebuilt_geo

    read_contract = (os.environ.get("PROPRIA_GEO_READ_CONTRACT") or "").strip()
    register_rebuilt_geo(app, read_contract)


def register_legacy_geo(app: FastAPI) -> None:
    """Retained migration reference; the retired data paths are not registered by Workbench."""

    from server.geo.read_context import install_location_basis
    from server.geo.annotations import register_annotation_routes
    from server.geo.stalls import register_stall_routes
    from server.geo.verified import register_verified_routes

    install_location_basis(app)

    register_verified_routes(app, call, record_detail_read, graph_database(), source_sha)
    register_stall_routes(app, _geo_raw_call, graph_database(), source_sha)
    register_annotation_routes(app, _geo_raw_call, graph_database(), source_sha, GEO_RECORD_ID)
    src = "type::record('geo_source', $sha)"

    @app.get("/api/geo/sources", tags=["geo"])
    async def sources() -> Any:
        """List the loaded geo exports (subject, files, date range, counts). Read-only; use it to pick a source."""
        return await call("RETURN fn::geo_sources();", {})

    @app.get("/api/geo/sources/{sha}/summary", tags=["geo"])
    async def summary(sha: str) -> Any:
        """Card summary for one export: points, paths, top-level and nested visits, activities, enrichment and
        review counts, Eastern first and last times, method notes. Read-only."""
        return await call(f"RETURN fn::geo_summary({src});", {"sha": source_sha(sha)})

    async def window(kind: str, sha: str, start: datetime, end: datetime, limit: int) -> Any:
        validate_window_span(start, end, require_bounds=True)
        return await call(
            f"RETURN fn::geo_window_{kind}({src}, <datetime> $from, <datetime> $to, $limit);",
            {"sha": source_sha(sha), "from": plain(start), "to": plain(end), "limit": bounded(limit)},
        )

    @app.get("/api/geo/sources/{sha}/visits", tags=["geo"])
    async def visits(
        sha: str, start: datetime = Query(alias="from"), end: datetime = Query(alias="to"), limit: int = 2000
    ) -> Any:
        """Visits starting in [from, to): Eastern times, address, place name, Google place label and link, Maps
        link, overnight and home flags, Radar distances. Returns {rows, total_in_window, truncated}. Read-only."""
        return await window("visits", sha, start, end, limit)

    @app.get("/api/geo/sources/{sha}/activities", tags=["geo"])
    async def activities(
        sha: str, start: datetime = Query(alias="from"), end: datetime = Query(alias="to"), limit: int = 2000
    ) -> Any:
        """Activities starting in [from, to): start and end coordinates, addresses, place names and Maps links,
        miles, Eastern times. Returns {rows, total_in_window, truncated}. Read-only."""
        return await window("activities", sha, start, end, limit)

    @app.get("/api/geo/sources/{sha}/paths", tags=["geo"])
    async def paths(
        sha: str, start: datetime = Query(alias="from"), end: datetime = Query(alias="to"), limit: int = 1000
    ) -> Any:
        """Paths (one Google array each) whose first point is in [from, to): ordered [lng, lat, unix] points, the
        same times in Eastern text, alignment class. Returns {rows, total_in_window, truncated}. Read-only."""
        return await window("paths", sha, start, end, limit)

    @app.get("/api/geo/sources/{sha}/gap-points", tags=["geo"])
    async def gap_points(sha: str, start: str, end: str) -> Any:
        """Original GPS observations at or outside both boundaries of an event gap."""
        try:
            a, b = datetime.fromisoformat(start), datetime.fromisoformat(end)
        except ValueError as exc:
            raise HTTPException(400, "Expected two ISO instants") from exc
        if a.tzinfo is None or b.tzinfo is None or b < a:
            raise HTTPException(400, "Expected ordered timestamps with UTC offsets")
        return await _geo_raw_call(GAP_POINTS_SQL, {"sha": source_sha(sha), "start": start, "end": end})

    @app.get("/api/geo/sources/{sha}/points", tags=["geo"])
    async def points(
        sha: str, start: datetime = Query(alias="from"), end: datetime = Query(alias="to"), limit: int = 5000
    ) -> Any:
        """GPS points in [from, to): coordinate, Eastern time, gap and step, address, place name, Maps link and
        Radar distances. Returns {rows, total_in_window, truncated}. Read-only."""
        return await window("points", sha, start, end, limit)

    @app.get("/api/geo/homes", tags=["geo"])
    async def homes() -> Any:
        """The home bases with their date ranges, address points and Maps links. Read-only."""
        return await call("RETURN fn::geo_homes();", {})

    @app.get("/api/geo/sources/{sha}/locations", tags=["geo"])
    async def locations(sha: str, order: str = "visits", limit: int = 1000) -> Any:
        """Visited-location analytics (table geo_location_stats): per location first and last visit, visits, days,
        average, median, longest and shortest stay, overnights and late nights with percentages, arrival and
        departure ranges, weekday and hour mix, home share, dual-device hits. Order: visits, overnights,
        late_nights, time or recent. Read-only."""
        if order not in ORDERS:
            raise HTTPException(400, f"order must be one of {', '.join(ORDERS)}")
        return await call(
            f"RETURN fn::geo_location_stats({src}, $order, $limit);",
            {"sha": source_sha(sha), "order": order, "limit": bounded(limit)},
        )

    @app.get("/api/geo/sources/{sha}/cells", tags=["geo"])
    async def cells(sha: str, min_points: int = 6) -> Any:
        """Unique ~11 m GPS cells with at least min_points points, with address, place name, Maps link and Eastern
        first and last seen. Read-only."""
        return await call(
            f"RETURN fn::geo_unique_cells({src}, $min);", {"sha": source_sha(sha), "min": max(1, min_points)}
        )

    @app.get("/api/geo/sources/{sha}/overnights", tags=["geo"])
    async def overnights(sha: str, away_only: bool = False) -> Any:
        """Overnight visits in Eastern time with address, place name, Google place and home base distance;
        away_only drops visits at the home in effect. Read-only."""
        return await call(f"RETURN fn::geo_overnights({src}, $away);", {"sha": source_sha(sha), "away": away_only})

    @app.get("/api/geo/sources/{sha}/late-night", tags=["geo"])
    async def late_night(sha: str) -> Any:
        """Late-night visits and activities (20 min+ inside 00:00-04:00 Eastern), in time order, with addresses and
        links. Read-only."""
        return await call(f"RETURN fn::geo_late_night({src});", {"sha": source_sha(sha)})

    @app.get("/api/geo/sources/{sha}/monthly", tags=["geo"])
    async def monthly(sha: str) -> Any:
        """Monthly series for the charts: visits by type, overnights at home vs away, late-night starts, GPS
        points. Read-only."""
        return await call(f"RETURN fn::geo_monthly({src});", {"sha": source_sha(sha)})

    @app.get("/api/geo/sources/{sha}/hour-grid", tags=["geo"])
    async def hour_grid(sha: str) -> Any:
        """Visit starts by Eastern weekday and hour, for the weekday x hour grid. Read-only."""
        return await call(f"RETURN fn::geo_hour_grid({src});", {"sha": source_sha(sha)})

    @app.get("/api/geo/sources/{sha}/review", tags=["geo"])
    async def review(sha: str, rule: str | None = None) -> Any:
        """Open review findings (path alignment, activities without points, recording gaps), Eastern times,
        optionally one rule. Read-only."""
        return await call(f"RETURN fn::geo_review_open({src}, $rule);", {"sha": source_sha(sha), "rule": rule})

    @app.get("/api/geo/sources/{sha}/dual-device", tags=["geo"])
    async def dual_device(sha: str) -> Any:
        """DRAFT dual-device test counts (T1-T5). Candidate signals, not review findings. Read-only."""
        return await call(f"RETURN fn::geo_dd_summary({src});", {"sha": source_sha(sha)})

    @app.post("/api/geo/sources/{sha}/query", tags=["geo"])
    async def query(sha: str, scope: GeoScope) -> Any:
        """Scoped visits for the scope bar: filters (time, Eastern arrival hours, weekdays, places, radius, home, Google
        types, stay length, overnight or late-night only) and, within that scope, the rows, per-bucket series, calendar
        days, weekday x hour grid, stay-length bins, arrival times and top places. One SurrealDB function
        (fn::geo_query); read-only. Datetimes in the body are UTC; every time returned is Eastern."""
        validate_window_span(scope.from_, scope.to, require_bounds=not scope.loc_keys)
        params = scope.as_params()
        sql = f"RETURN fn::geo_query({src}, $scope);"
        return await call(sql, {"sha": source_sha(sha), "scope": params})

    @app.post("/api/geo/accuracy", tags=["geo"])
    async def accuracy(options: dict[str, Any] = Body(default_factory=dict)) -> Any:
        """The Accuracy worklist: each recorded spot compared with Radar's answer and Google's place, worst first.

        Body (all optional): min_m (acceptable variance in metres, default 30; rows within it are hidden as noise),
        only ('anomalies', 'disagree', 'unanswered', 'unchecked', 'checked', 'wrong', 'all'), sample (a random sample
        of N rows instead of worst-first), limit (default 500). Output: summary counts and rows. Reads the geo graph
        database. Pick this for the Accuracy screen; the visit and window routes serve the map and tables.
        """
        opts: dict[str, Any] = {}
        if "min_m" in options:
            opts["min_m"] = max(0.0, min(float(options["min_m"]), 100000.0))
        if options.get("only") in ("anomalies", "disagree", "unanswered", "unchecked", "checked", "wrong", "all"):
            opts["only"] = options["only"]
        if options.get("sample"):
            opts["sample"] = bounded(int(options["sample"]))
        opts["limit"] = bounded(int(options.get("limit", 500)))
        return await call("RETURN fn::accuracy($o);", {"o": opts}, database=graph_database())

    @app.get("/api/geo/accuracy/spots/{key}", tags=["geo"])
    async def accuracy_spot(key: str) -> Any:
        """One spot in full for the Accuracy close-up: its recorded visit points, every Radar hit of its call, its Google
        places and the current check. `key` is the spot's 4-decimal "lat,lng" text. Reads the geo graph database."""
        return await call("RETURN fn::accuracy_spot($k);", {"k": spot_key(key)}, database=graph_database())

    @app.post("/api/geo/accuracy/spots/{key}/check", tags=["geo"])
    async def accuracy_check(key: str, body: dict[str, Any] = Body(...)) -> Any:
        """Save the owner's check of one spot's resolved location: verdict 'correct', 'wrong' or 'unsure'; optional
        provider ('radar', 'google', 'both', 'neither'), use_hit (another Radar hit id) and note. Replaces any earlier
        check of that spot; provider answers are never changed. Writes the geo graph database; returns the stored check."""
        verdict = body.get("verdict")
        if verdict not in ("correct", "wrong", "unsure"):
            raise HTTPException(400, "verdict must be correct, wrong or unsure")
        provider = body.get("provider") or "both"
        if provider not in ("radar", "google", "both", "neither"):
            raise HTTPException(400, "provider must be radar, google, both or neither")
        note = (body.get("note") or "").strip()[:2000] or None
        hit = (body.get("use_hit") or "").strip()[:100] or None
        return await call(
            "RETURN fn::accuracy_mark($k, $v, $p, $h, $n);",
            {"k": spot_key(key), "v": verdict, "p": provider, "h": hit, "n": note},
            database=graph_database(),
        )

    @app.get("/api/geo/address-search", tags=["geo"])
    async def address_search(q: str = Query(min_length=3, max_length=120), limit: int = 15) -> Any:
        """Addresses and Google places whose text contains `q`: every address any GPS fix, visit spot or trip end resolved
        to, not only visited places, with its point and how many records resolved there, most-used first. Reads the geo
        graph database. Pick this for the radius picker; /location-choices lists visited places only."""
        return await call(
            "RETURN fn::address_search($q, $l);", {"q": q, "l": max(1, min(limit, 50))}, database=graph_database()
        )

    @app.post("/api/geo/patterns/{name}", tags=["geo"])
    async def patterns(name: str, options: dict[str, Any] = Body(default_factory=dict)) -> Any:
        """One pattern report over the geo graph, optionally bounded by dates.

        name: 'rhythm' (per address: visits, first and last visit, calendar weeks present out of weeks spanned, weekday
        and time-of-day mix), 'timeline' (first and last seen per address; addresses new and ended per month), or 'gaps'
        (silences of at least min_hours, default 12, with the place before and after and the distance moved). Body:
        from / to (UTC ISO datetimes, optional), min_visits (default 3), min_hours, limit. Reads the geo graph database.
        Pick this for the Patterns tab; the scope query serves the Visits, Charts and Map tabs.
        """
        if name not in ("rhythm", "timeline", "gaps"):
            raise HTTPException(404, f"unknown pattern {name!r}; known: gaps, rhythm, timeline")
        return await call(analysis_sql(name), {"opts": read_options(options)}, database=graph_database())

    @app.get("/api/geo/flags", tags=["geo"])
    async def flags(source: str | None = None, export: str | None = None) -> Any:
        """List the owner's flagged records (review_flag with rule:owner_flag), oldest first.

        Inputs: source or export (optional, the export's sha256): only flags about that export's records (a flag about a
        record with no export is always listed); omitted = every export, as before. Output: one row per flag with the
        trip it is about (Eastern start and end, duration, miles, start and end address and Maps links), the Radar routed
        time for the same route and hour when that route was asked (radar_estimate), and the flag's days, route text,
        verdict and note. Reads the geo graph database (fn::owner_flags, vestigia db/graph/016_flags.surql); read-only.
        Pick this for the Review view's Flagged list; /sources/{sha}/review lists the automatic review findings."""
        sha = source or export
        opts = {"export": source_sha(sha)} if sha else {}
        return await call("RETURN fn::owner_flags($opts);", {"opts": opts}, database=graph_database())

    @app.get("/api/geo/basemap-keys", tags=["geo"])
    async def basemap_keys() -> dict[str, str | None]:
        """Give the map the keys its optional basemap providers need.

        Output: {"stadia": key or null}, read from the STADIA_API_KEY setting of this service (owner's Stadia Maps
        key, 2026-11-12; never in git). A missing setting returns null and the map shows the Stadia choices disabled.
        Reads no database; no side effects. Pick this for the basemap picker only."""
        return {"stadia": (os.environ.get("STADIA_API_KEY") or "").strip() or None}

    def run_id(value: str) -> str:
        """Validate a report run id; 400 otherwise."""
        if not RUN_ID.match(value):
            raise HTTPException(400, "run id must be the id text returned when the report was started")
        return value

    def ready(sections: list[dict[str, Any]] | None) -> bool:
        """True when at least one of a template's sections names a registered analysis, so the report can run. Sections
        without one are saved as 'Not built' and shown that way in the rendered report."""
        return any(x.get("analysis") in ANALYSES for x in sections or [])

    async def report_template(name: str) -> dict[str, Any]:
        """One report template by name, with `ready`; 404 for an unknown name."""
        if REPORT_NAME.match(name):
            for row in await call("RETURN fn::report_defs();", {}, database=graph_database()) or []:
                if row.get("name") == name:
                    return {**row, "ready": ready(row.get("sections"))}
        raise HTTPException(404, f"unknown report {name!r}")

    async def report_work(run: str, sections: list[dict[str, Any]], opts: dict[str, Any]) -> None:
        """Run a report's sections in order and save each result as it finishes, then close the run.

        Inputs: the run id, the template's sections and the checked options. Side effects: one report_section per
        section and the run's end status, in the geo graph database. One failing section is saved with its error and
        never stops the others; the run ends 'failed' only when every section failed."""
        failed = 0
        for position, section in enumerate(sections, start=1):
            name = str(section.get("analysis") or "")
            if name not in ANALYSES:
                await call(
                    "RETURN fn::report_section_save($r, $p, $h, 'none', 'none', NONE, 'Not built', NONE);",
                    {"r": run, "p": position, "h": str(section.get("heading") or "")},
                    database=graph_database(),
                )
                failed += 1
                continue
            function = "fn::" + FN_NAME.search(ANALYSES[name][1]).group(1)  # type: ignore[union-attr]
            started, value, error = datetime.now(UTC), None, None
            try:
                value = await call(analysis_sql(name), {"opts": opts}, database=graph_database())
            except HTTPException as exc:
                error, failed = str(exc.detail), failed + 1
            seconds = round((datetime.now(UTC) - started).total_seconds(), 2)
            saved: dict[str, Any] = {
                "r": run,
                "p": position,
                "h": str(section.get("heading") or name),
                "a": name,
                "f": function,
            }
            try:
                await call(
                    "RETURN fn::report_section_save($r, $p, $h, $a, $f, $s, $e, $v);",
                    {**saved, "s": seconds, "e": error, "v": value},
                    database=graph_database(),
                )
            except HTTPException as exc:
                failed += 0 if error else 1
                await call(
                    "RETURN fn::report_section_save($r, $p, $h, $a, $f, $s, $e, NONE);",
                    {**saved, "s": seconds, "e": error or f"The result could not be saved: {exc.detail}"},
                    database=graph_database(),
                )
        status = "failed" if sections and failed == len(sections) else "done"
        await call("RETURN fn::report_run_finish($r, $s);", {"r": run, "s": status}, database=graph_database())

    @app.get("/api/geo/reports", tags=["geo"])
    async def reports() -> Any:
        """List every report template in catalogue order: name, title, group, description, its sections (heading and the
        registered analysis each runs) and `ready` (true when at least one section's analysis exists, so the report can run).
        Reads the geo graph database (fn::report_defs, vestigia db/graph/017_reports.surql). Pick this for the Reports
        tab's catalogue; GET /api/geo/reports/runs lists the saved runs."""
        rows = await call("RETURN fn::report_defs();", {}, database=graph_database()) or []
        return [{**r, "ready": ready(r.get("sections"))} for r in rows]

    @app.post("/api/geo/reports/{name}/run", tags=["geo"])
    async def report_run(name: str, body: dict[str, Any] = Body(default_factory=dict)) -> Any:
        """Start a saved run of one report template and return at once with its id.

        Body: source (the export's sha256), from / to (UTC ISO datetimes; omitted = whole record), start / end (the
        Eastern dates to print on the report), and any option the analyses take (ratio, limit, min_hours, ...).
        Every analysis reads that export only (sent to it as `export`); an export the geo graph database does not hold
        answers 404 and saves nothing. Output: {id, status: 'running'}. Side effects:
        writes one report_run now, then one report_section per section as each analysis finishes (in the background, in this process), then the run's end status. The person's records
        are only read. A template with no section that can run answers 409. Poll
        GET /api/geo/reports/runs for the status; GET /api/geo/reports/runs/{id}/render shows it."""
        template = await report_template(name)
        if not template["ready"]:
            raise HTTPException(409, f"report {name!r} cannot run yet: none of its sections has a registered analysis")
        sha = source_sha(str(body.get("source") or ""))
        opts = read_options({k: v for k, v in body.items() if k not in ("source", "start", "end")})
        from server.geo.read_context import context_options

        opts = await context_options(_geo_raw_call, graph_database(), {**opts, "export": sha}, [sha])
        # The analyses read the geo graph database, so the export must exist there; an unknown sha used to save an empty run.
        sources = await call("RETURN fn::exports();", {}, database=graph_database()) or []
        known = next((s for s in sources if s.get("sha256") == sha), None)
        if known is None:
            raise HTTPException(404, f"no export {sha} in the geo graph database")
        subject = known.get("subject")
        run = await call(
            "RETURN fn::report_run_start($d, $s, $who, $db, $p);",
            {
                "d": name,
                "s": sha,
                "who": subject,
                "db": graph_database(),
                "p": {
                    **{k: v for k, v in opts.items() if k not in ("verified_assignments", "verified_place_origins")},
                    "start": body.get("start"),
                    "end": body.get("end"),
                },
            },
            database=graph_database(),
        )
        # The analyses read the picked export only (fn::scope); `export` is not added to the saved params.
        task = asyncio.create_task(report_work(str(run), template["sections"], {**opts, "export": sha}))
        REPORT_TASKS.add(task)
        task.add_done_callback(REPORT_TASKS.discard)
        return {"id": run, "status": "running"}

    @app.get("/api/geo/reports/runs", tags=["geo"])
    async def report_runs(limit: int = 200) -> Any:
        """List the saved report runs, newest first: id, template, title, person, parameters, status, when made (Eastern)
        and how many sections are stored and how many failed. Results are not included. A run still 'running' fifteen
        minutes after it started is reported as 'interrupted' (the service restarted under it). Reads the geo graph
        database. Pick this for the Reports tab's saved list and to poll a run that was just started."""
        rows = await call("RETURN fn::report_runs($l);", {"l": bounded(limit)}, database=graph_database()) or []
        now = datetime.now(UTC)
        for row in rows:
            try:
                age = (now - datetime.fromisoformat(str(row.get("made_at") or "")[:19] + "+00:00")).total_seconds()
            except ValueError:
                age = 0.0
            if row.get("status") == "running" and age > 900:
                row["status"] = "interrupted"
        return rows

    @app.get("/api/geo/reports/runs/{run}/render", tags=["geo"], response_model=None)
    async def report_render(run: str, format: str = Query("html", pattern="^(html|md|json)$")) -> Any:
        """Render one saved run from what it stored: format html (a self-contained page with sortable, filterable tables,
        day links to the GPS page and a print layout), md (Markdown) or json (the stored run as saved). Nothing is run
        again: the same run renders the same at any time. Reads the geo graph database (fn::report_run). 404 for an
        unknown run."""
        saved = await call("RETURN fn::report_run($r);", {"r": run_id(run)}, database=graph_database())
        if not saved or not saved.get("run"):
            raise HTTPException(404, "no saved report run with that id")
        if format == "json":
            return saved
        if format == "md":
            return PlainTextResponse(run_markdown(saved), media_type="text/markdown; charset=utf-8")
        return HTMLResponse(run_html(saved))

    @app.delete("/api/geo/reports/runs/{run}", tags=["geo"])
    async def report_delete(run: str) -> Any:
        """Delete one saved report run and its stored sections. Templates and the person's records are not touched.
        Writes the geo graph database; returns {deleted: true}."""
        await call("RETURN fn::report_run_delete($r);", {"r": run_id(run)}, database=graph_database())
        return {"deleted": True}

    @app.get("/api/geo/analyses", tags=["geo"])
    async def analyses() -> Any:
        """List every registered analysis and detector: name, group (hidden stops, second device, patterns, accuracy), the
        stored function it calls and that function's own description, read from the geo graph database. Read-only. Pick
        this to see what can be run; POST /api/geo/analyses/run runs them."""
        comments = function_comments(await call("INFO FOR DB;", {}, database=graph_database()))
        rows = []
        for name, (group, expr) in ANALYSES.items():
            function = FN_NAME.search(expr).group(1)  # type: ignore[union-attr]
            rows.append(
                {"name": name, "group": group, "function": f"fn::{function}", "description": comments.get(function, "")}
            )
        return rows

    @app.post("/api/geo/analyses/run", tags=["geo"])
    async def analyses_run(options: dict[str, Any] = Body(default_factory=dict)) -> Any:
        """Run several analyses (or all of them) over one window and return every result by name.

        Body: analyses (list of names from GET /api/geo/analyses; omitted or empty = all), group (run only one group),
        from / to (UTC ISO datetimes; omitted = whole record), export (or source: the export's sha256; omitted = every
        export in the database, an unknown sha gives empty results), and any other option the functions take (ratio, limit,
        min_trips, min_each, min_hours, min_visits, ...). Output: {window, results: {name: {group, seconds, result} or
        {group, error}}}; one failing analysis is reported by name and never stops the others. Reads the geo graph
        database, one call per analysis, in registry order. Pick this to run everything for a period; POST
        /api/geo/analyses/{name} runs one."""
        wanted = [str(n) for n in options.get("analyses") or []] or list(ANALYSES)
        unknown = [n for n in wanted if n not in ANALYSES]
        if unknown:
            raise HTTPException(404, f"unknown analyses {unknown}; known: {', '.join(ANALYSES)}")
        if options.get("group"):
            wanted = [n for n in wanted if ANALYSES[n][0] == options["group"]]
        opts = read_options({k: v for k, v in options.items() if k not in ("analyses", "group")})
        results: dict[str, Any] = {}
        for name in wanted:
            started = datetime.now(UTC)
            try:
                result = await call(analysis_sql(name), {"opts": opts}, database=graph_database())
                seconds = (datetime.now(UTC) - started).total_seconds()
                results[name] = {"group": ANALYSES[name][0], "seconds": round(seconds, 2), "result": result}
            except HTTPException as exc:
                results[name] = {"group": ANALYSES[name][0], "error": exc.detail}
        return {"window": {"from": opts.get("from"), "to": opts.get("to")}, "results": results}

    @app.post("/api/geo/analyses/{name}", tags=["geo"])
    async def analysis_one(name: str, options: dict[str, Any] = Body(default_factory=dict)) -> Any:
        """Run one registered analysis by name (see GET /api/geo/analyses) with the body as its options: from / to (UTC ISO
        datetimes, optional), export (or source: the export's sha256; omitted = every export), limit, and its own options. Reads the geo graph database. An unknown name answers 404 with
        the known names."""
        return await call(analysis_sql(name), {"opts": read_options(options)}, database=graph_database())

    @app.post("/api/geo/sources/{sha}/read/{name}", tags=["geo"])
    async def read(sha: str, name: str, options: dict[str, Any] = Body(default_factory=dict)) -> Any:
        """Call one stored read function by name with any options: trips (the place -> place trip graph), trip-legs
        (the individual trips, optionally of one edge), sequences (runs of consecutive places), visits-where (visits
        with night labels under any rules). The body is the function's options object; `from` and `to` are UTC ISO
        datetimes. Read-only: only functions listed in READ_FUNCTIONS can be called. Pick this over a dedicated route
        for any stored function that takes (source, options); an unknown name answers 404 with the known names."""
        function = READ_FUNCTIONS.get(name)
        if function is None:
            raise HTTPException(404, f"unknown geo read {name!r}; known: {', '.join(sorted(READ_FUNCTIONS))}")
        sql = (
            f"RETURN {function}({src}, object::extend($opts, {{"
            " from: IF $opts.from != NONE THEN <datetime> $opts.from END,"
            " to: IF $opts.to != NONE THEN <datetime> $opts.to END }));"
        )
        return await call(sql, {"sha": source_sha(sha), "opts": read_options(options)})

    @app.post("/api/geo/sources/{sha}/record-details", tags=["geo"])
    async def inspect_record(sha: str, request: GeoRecordDetailRequest) -> Any:
        """Inspect one actual source record with its full derivation, provider payloads and provenance.

        Body: kind (visit, activity, path, point), id (the existing geo record id). Output: identity,
        original, derived, providers, provenance and availability. Enforces kind and requested source;
        reads known linked records in geo and geo2 only. No arbitrary lookup, source edits or corrections.
        Pick for a record details panel rather than the map and grid summary endpoints.
        """
        return await record_details(source_sha(sha), request)

    @app.post("/api/geo/sources/{sha}/events/query", tags=["geo"])
    async def scoped_events(sha: str, scope: GeoEventScope) -> Any:
        """Read all event kinds within an applied scope and disclose contextual matching.

        Inputs: the same UTC time and visit filters as /query, plus kinds (visit, activity, path, gap).
        Output: rows, total, truncated and effective_scope. With visit filters, matching top-level visits
        are exact; nested visits, activities, paths and gaps are context from the same Eastern days.
        Every row identifies scope_match. Without visit filters, every event is bounded by its own
        UTC start. Reads existing geo_event and visit rows only; never rebuilds or changes them.
        Pick for All records with applied filters; GET /events retains its time-window contract.
        """
        validate_window_span(scope.from_, scope.to, require_bounds=not scope.loc_keys)
        return await call(
            f"RETURN fn::geo_scoped_events({src}, $scope);",
            {"sha": source_sha(sha), "scope": scope.as_params()},
        )

    @app.get("/api/geo/sources/{sha}/events", tags=["geo"])
    async def events(
        sha: str, start: datetime = Query(alias="from"), end: datetime = Query(alias="to"), limit: int = 5000
    ) -> Any:
        """Every event in [from, to) from the flat table geo_event, in time order: visits at every level, activities,
        paths and data gaps, each with Eastern times, place, address, Google label, Maps links, home, night labels,
        the next event and the gap to it, and twin/flip/noise point counts. Read-only."""
        validate_window_span(start, end, require_bounds=True)
        return await call(
            f"RETURN fn::geo_events({src}, <datetime> $from, <datetime> $to, $limit);",
            {"sha": source_sha(sha), "from": plain(start), "to": plain(end), "limit": bounded(limit)},
        )

    @app.get("/api/geo/sources/{sha}/gaps", tags=["geo"])
    async def gaps(sha: str, which: str = "all", limit: int = 2000) -> Any:
        """Data gaps (no recorded data for at least geo_parameter gap_min_min) with both ends, distance, the next event
        as a link, and night labels. which: all, moved, same, after_night_moved or after_night_same. Read-only."""
        if which not in GAP_KINDS:
            raise HTTPException(400, f"which must be one of {', '.join(GAP_KINDS)}")
        return await call(
            f"RETURN fn::geo_gaps({src}, $which, $limit);",
            {"sha": source_sha(sha), "which": which, "limit": bounded(limit)},
        )

    @app.get("/api/geo/sources/{sha}/noise", tags=["geo"])
    async def noise(sha: str) -> Any:
        """Point counts per noise reason (duplicate, stationary jitter at a visit or a stay) plus twin and flip counts,
        the two-phone signals that are never noise. Read-only."""
        return await call(f"RETURN fn::geo_noise_summary({src});", {"sha": source_sha(sha)})

    @app.get("/api/geo/sources/{sha}/twins", tags=["geo"])
    async def twins(sha: str, limit: int = 2000) -> Any:
        """Twin fixes (both phones on her: a near-copy of the previous fix in the same minute, a few metres apart) with
        Eastern time, distance, address and Maps link. A dual-device signal, not noise. Read-only."""
        return await call(f"RETURN fn::geo_twins({src}, $limit);", {"sha": source_sha(sha), "limit": bounded(limit)})

    @app.get("/api/geo/sources/{sha}/positions", tags=["geo"])
    async def positions(
        sha: str,
        start: Annotated[datetime | None, Query(alias="from")] = None,
        end: Annotated[datetime | None, Query(alias="to")] = None,
        cursor: str | None = None,
        limit: int = 500,
    ) -> Any:
        """Every moment the export puts the person at a coordinate, one row each, in time order, one page at a time.

        Inputs: sha (the export's sha256), from / to (UTC ISO datetimes; omitted = the whole record), cursor (the `next`
        text of the previous page; omitted = the first page), limit (rows per page, default 500, at most 5000). Output:
        {rows, next_cursor, next, total_in_window, limit, from, to}: rows from the position table (a GPS point, a visit's
        arrival and departure, an activity's start and end), each with Eastern and UTC time, kind, lat and lng, the
        spot's address and place name where known, the source record and segment, export and person; `next` is null on
        the last page. Reads the geo graph database (fn::positions, vestigia db/graph/024_positions.surql); read-only.
        Pick this for the flat time-ordered table; /events lists the records themselves, not their moments."""
        if start and end and end <= start:
            raise HTTPException(400, "`to` must be after `from`")
        opts: dict[str, Any] = {"export": source_sha(sha), "limit": max(1, min(limit, 5000))}
        if start:
            opts["from"] = plain(start)
        if end:
            opts["to"] = plain(end)
        if cursor:
            opts["cursor"] = decode_cursor(cursor)
        result = await call(
            "RETURN fn::positions(object::extend($o, { from: IF $o.from != NONE THEN <datetime> $o.from END,"
            " to: IF $o.to != NONE THEN <datetime> $o.to END }));",
            {"o": opts},
            database=graph_database(),
        )
        if isinstance(result, dict):
            following = result.get("next_cursor")
            result["next"] = encode_cursor(following) if following else None
        return result

    @app.get("/api/geo/sources/{sha}/location-choices", tags=["geo"])
    async def location_choices(sha: str) -> Any:
        """Every visited location for the scope bar's place picker: real address, Google name, visits, point, Maps link.
        Read-only."""
        return await call(f"RETURN fn::geo_location_choices({src});", {"sha": source_sha(sha)})
