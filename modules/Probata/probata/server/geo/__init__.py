"""Geo Data read API (/api/geo): Vestigia's analysis/geo SurrealDB database for the Workbench Geo Data card.

Every route calls one stored read function in SurrealDB (vestigia/db/surreal/0007-0009); no SurrealQL logic lives
here, so the same answers come from Surreal Studio, this API and any Temporal Activity. Reads only.

Settings (PROPRIA_GEO_SURREAL_*): URL (ws://...), NAMESPACE (analysis), DATABASE (geo), USER, PASSWORD or
PASSWORD_FILE. A missing setting answers 503 naming it. Eastern times come back as text ("YYYY-MM-DD HH:MM:SS");
the SDK labels SurrealDB 4 local timestamps as UTC, so any datetime left in a result is sent as UTC ISO text.

Byline: Claude Code · Opus 5.5 · 2026-11-10. Owner: "build it" (vestigia/docs/plans/2026-11-10-geo-visualization-plan.md),
location analytics as a table (08:57-08:59), Eastern time in every derived view (09:02).
"""

from __future__ import annotations

import os
import re
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query

SHA = re.compile(r"^[0-9a-f]{64}$")
MAX_LIMIT = 5000
ORDERS = ("visits", "overnights", "late_nights", "time", "recent")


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


@asynccontextmanager
async def geo_client(env: Mapping[str, str] | None = None) -> AsyncIterator[Any]:
    """Open one SDK client signed in to analysis/geo as a database user; 503 when not configured."""
    from surrealdb import AsyncSurreal

    settings = geo_settings(dict(os.environ) if env is None else env)
    if isinstance(settings, str):
        raise HTTPException(503, f"Geo database (surreal-analysis) is {settings}")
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
        moment = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return str(value)


async def call(sql: str, params: dict[str, Any]) -> Any:
    """Run one statement against analysis/geo and return its result as plain JSON values.

    Inputs: one SurrealQL statement that calls a stored fn::geo_* function, and its parameters. Output: the
    statement's result. Effects: one connection, one read. A SurrealDB error answers 502 with its message.
    """
    async with geo_client() as db:
        try:
            result = await db.query(sql, params)
        except Exception as exc:  # the SDK raises several error types; all mean the read failed
            raise HTTPException(502, f"Geo database read failed: {exc}") from exc
    if isinstance(result, list) and len(result) == 1:
        result = result[0]
    return plain(result)


def source_sha(sha: str) -> str:
    """Validate a geo source id (the export's sha256); 400 when it is not 64 lowercase hex characters."""
    if not SHA.match(sha):
        raise HTTPException(400, "source must be the export's sha256 (64 lowercase hex characters)")
    return sha


def bounded(limit: int) -> int:
    """Clamp a row limit to 1..MAX_LIMIT."""
    return max(1, min(limit, MAX_LIMIT))


def register_geo(app: FastAPI) -> None:
    """Add the read-only /api/geo routes to the Platform API. Register before the Workbench SPA catch-all."""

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
        if end <= start:
            raise HTTPException(400, "`to` must be after `from`")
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
        """Visits and activities starting 23:00-04:59 Eastern, in time order, with addresses and links. Read-only."""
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
