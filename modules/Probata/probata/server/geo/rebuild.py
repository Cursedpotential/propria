"""Read the verified Google Timeline ledger without invoking retired Geo functions."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException

CONTRACT = "google-timeline-ledger/1"
REQUIRED_TABLES = {"source_asset", "segment", "provider_event", "path_point"}
UNSUPPORTED = "This capability has not been rebuilt for the recorded Google Timeline ledger."
ASSETS = """RETURN encoding::json::encode((
    SELECT id, source_sha256, locator, size_bytes, expected, contract
    FROM source_asset ORDER BY id LIMIT 101
));"""
SUMMARY = """RETURN encoding::json::encode({
    assets: (SELECT id, source_sha256, locator, size_bytes, expected, contract
        FROM source_asset WHERE source_sha256 = $sha LIMIT 2),
    segments: (SELECT count() AS n FROM segment WHERE source_sha256 = $sha GROUP ALL),
    points: (SELECT count() AS n FROM path_point WHERE source_sha256 = $sha GROUP ALL),
    kinds: (SELECT kind, count() AS n FROM provider_event WHERE source_sha256 = $sha GROUP BY kind),
    first: (SELECT normalized.start.utc AS utc, time_ns FROM segment
        WHERE source_sha256 = $sha AND time_ns != NONE ORDER BY time_ns ASC LIMIT 1),
    last: (SELECT normalized.end.utc AS utc, <int> normalized.end.epoch_ns AS ns FROM segment
        WHERE source_sha256 = $sha AND normalized.end.epoch_ns != NONE ORDER BY ns DESC LIMIT 1)
});"""


def single(value: Any) -> Any:
    """The Python SDK wraps each statement result in a singleton list."""
    return value[0] if isinstance(value, list) and len(value) == 1 else value


@asynccontextmanager
async def session() -> AsyncIterator[Any]:
    """Open only the explicitly configured current ledger database and validate its schema."""
    from server.geo import geo_client, query_timeout_seconds

    if not all(
        os.environ.get(name, "").strip() for name in ("PROPRIA_GEO_SURREAL_NAMESPACE", "PROPRIA_GEO_SURREAL_DATABASE")
    ):
        raise HTTPException(503, "The Geo ledger namespace and database must be explicitly configured.")
    try:
        async with geo_client() as db:
            info = single(await asyncio.wait_for(db.query("INFO FOR DB;"), timeout=query_timeout_seconds()))
            if not isinstance(info, dict) or not REQUIRED_TABLES.issubset(info.get("tables", {})):
                raise HTTPException(503, "Configured Geo target does not contain the required ledger schema.")
            yield db
    except HTTPException:
        raise
    except TimeoutError as exc:
        raise HTTPException(504, "Geo ledger read timed out.") from exc
    except Exception as exc:
        # Do not disclose provider credentials, addresses, or raw query errors.
        raise HTTPException(502, "Configured Geo ledger could not be read.") from exc


async def select(db: Any, sql: str, params: dict[str, Any] | None = None) -> Any:
    from server.geo import query_timeout_seconds

    result = single(await asyncio.wait_for(db.query(sql, params or {}), timeout=query_timeout_seconds()))
    if not isinstance(result, str):
        raise HTTPException(502, "Geo ledger returned an unexpected result shape.")
    return json.loads(result)


def asset_view(row: dict[str, Any]) -> dict[str, Any]:
    from server.geo import SHA

    if row.get("contract") != CONTRACT or not SHA.fullmatch(str(row.get("source_sha256", ""))):
        raise HTTPException(503, "Configured Geo source does not match the required ledger contract.")
    expected = row.get("expected")
    if not isinstance(expected, dict):
        raise HTTPException(502, "Geo ledger source manifest is missing.")
    return {
        "id": row["id"],
        "sha256": row["source_sha256"],
        "contract": CONTRACT,
        "locator": row["locator"],
        "size_bytes": row["size_bytes"],
        "expected": expected,
        "file_names": [],
        # These are manifest-declared counts, not observed counts. Summary reads actual rows.
        "segment_count": expected.get("segments"),
        "point_count": expected.get("points"),
    }


def total(rows: list[dict[str, Any]]) -> int:
    return rows[0]["n"] if rows else 0


def endpoint_time(rows: list[dict[str, Any]]) -> tuple[str | None, str | None]:
    if not rows:
        return None, None
    utc = rows[0]["utc"]
    instant = datetime.fromisoformat(utc.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        raise HTTPException(502, "Geo ledger returned a timestamp without an offset.")
    return utc, instant.astimezone(ZoneInfo("America/New_York")).isoformat()


async def sources() -> list[dict[str, Any]]:
    async with session() as db:
        rows = await select(db, ASSETS)
        if not isinstance(rows, list) or len(rows) > 100:
            raise HTTPException(503, "Geo source inventory exceeds the supported bounded catalog.")
        results = [asset_view(row) for row in rows]
        if len({row["sha256"] for row in results}) != len(results):
            raise HTTPException(503, "Geo source digest is ambiguous.")
        return results


async def summary(sha: str) -> dict[str, Any]:
    async with session() as db:
        data = await select(db, SUMMARY, {"sha": sha})
        assets = data["assets"]
        if not assets:
            raise HTTPException(404, "Geo source not found in the active ledger.")
        if len(assets) != 1:
            raise HTTPException(503, "Geo source digest is ambiguous.")
        source = asset_view(assets[0])
        kinds = {row["kind"]: row["n"] for row in data["kinds"]}
        first_utc, first_et = endpoint_time(data["first"])
        last_utc, last_et = endpoint_time(data["last"])
        return {
            "contract": CONTRACT,
            "source": source["id"],
            "source_sha256": source["sha256"],
            "first_utc": first_utc,
            "last_utc": last_utc,
            "first_et": first_et,
            "last_et": last_et,
            "timezone": "America/New_York",
            "segment_count": total(data["segments"]),
            "points": total(data["points"]),
            "paths": kinds.get("timelinePath", 0),
            "recorded_visits": kinds.get("visit", 0),
            "activities": kinds.get("activity", 0),
            "timeline_memories": kinds.get("timelineMemory", 0),
            "event_counts": kinds,
        }


def register_rebuilt_geo(app: FastAPI, read_contract: str) -> None:
    """Expose source inventory and summary only; no legacy reads or writes are registered."""
    from server.geo import source_sha

    def require_contract() -> None:
        if read_contract != CONTRACT:
            raise HTTPException(503, "Configure the supported Geo ledger read contract before accessing GPS sources.")

    @app.get("/api/geo/sources", tags=["geo"])
    async def list_sources() -> Any:
        require_contract()
        return {"contract": CONTRACT, "items": await sources()}

    @app.get("/api/geo/sources/{sha}/summary", tags=["geo"])
    async def source_summary(sha: str) -> Any:
        require_contract()
        return await summary(source_sha(sha))

    @app.api_route(
        "/api/geo/{unsupported:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        tags=["geo"],
        include_in_schema=False,
    )
    async def retired_capability(unsupported: str) -> Any:
        require_contract()
        raise HTTPException(501, UNSUPPORTED)
