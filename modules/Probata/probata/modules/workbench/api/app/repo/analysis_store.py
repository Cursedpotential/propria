"""Analysis store connection for the Workbench Timeline and Claims: analysis/main, read only (copy of geo_client).

Environment (geo_settings' form): ANALYSIS_SURREAL_URL, _USER, _PASSWORD or _PASSWORD_FILE, _NAMESPACE (analysis),
_DATABASE (main). A missing setting raises 503 naming it. The SDK is imported lazily: the Platform API image carries it; the standalone unit suite stubs the store.

Byline: Claude Code · Opus 5.5 · 2026-11-22 (timeline-20261122).
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol

from app.types import analysis_timeline_names as n
from app.types.analysis_timeline import TimelineError


class AnalysisStore(Protocol):
    """One open connection that runs one top-level SurrealQL statement with bound parameters."""

    async def query(self, sql: str, params: dict[str, Any]) -> Any: ...


@dataclass(frozen=True)
class StoreSettings:
    url: str
    namespace: str
    database: str
    user: str
    password: str


def store_settings(env: Mapping[str, str] | None = None) -> StoreSettings:
    """Read ANALYSIS_SURREAL_* from the environment (geo_settings' form); raise 503 naming exactly what is missing."""
    env = dict(os.environ) if env is None else env
    url, user = (env.get("ANALYSIS_SURREAL_URL") or "").strip(), (env.get("ANALYSIS_SURREAL_USER") or "").strip()
    missing = [name for name, value in (("ANALYSIS_SURREAL_URL", url), ("ANALYSIS_SURREAL_USER", user)) if not value]
    password, password_file = env.get("ANALYSIS_SURREAL_PASSWORD") or "", env.get("ANALYSIS_SURREAL_PASSWORD_FILE") or ""
    if not password and password_file:
        try:
            password = Path(password_file).read_text(encoding="utf-8").rstrip("\r\n")
        except OSError as error:
            raise TimelineError(503, f"ANALYSIS_SURREAL_PASSWORD_FILE is unreadable: {error}") from None
    if not password:
        missing.append("ANALYSIS_SURREAL_PASSWORD or ANALYSIS_SURREAL_PASSWORD_FILE")
    if missing:
        raise TimelineError(503, f"Analysis store ({n.NAMESPACE}/{n.DATABASE}) is not configured: set " + ", ".join(missing))
    namespace = (env.get("ANALYSIS_SURREAL_NAMESPACE") or n.NAMESPACE).strip()
    database = (env.get("ANALYSIS_SURREAL_DATABASE") or n.DATABASE).strip()
    return StoreSettings(url, namespace, database, user, password)


class _SdkStore:
    def __init__(self, db: Any, namespace: str, database: str):
        self._db = db
        self.namespace = namespace  # the target actually signed in to and USEd, echoed in every response
        self.database = database

    async def query(self, sql: str, params: dict[str, Any]) -> Any:
        result = await self._db.query(sql, params)
        return result


@asynccontextmanager
async def open_store() -> AsyncIterator[AnalysisStore]:
    """Open one SDK connection signed in to the Analysis database and USE it explicitly (copy of geo_client)."""
    target = store_settings()
    try:
        from surrealdb import AsyncSurreal  # the Platform API image carries the SDK; the standalone suite stubs this
    except ImportError:
        raise TimelineError(503, "Analysis store client (surrealdb SDK) is not installed in this process") from None
    try:
        async with AsyncSurreal(target.url) as db:
            await db.signin({"namespace": target.namespace, "database": target.database, "username": target.user, "password": target.password})
            await db.use(target.namespace, target.database)
            yield _SdkStore(db, target.namespace, target.database)
    except TimelineError:
        raise
    except Exception as error:  # noqa: BLE001 - the SDK raises several types; all mean the store could not be read
        raise TimelineError(502, f"Analysis store read failed: {error}") from None


def plain(value: Any) -> Any:
    """SDK values to JSON: record ids to "table:id" text, datetimes to UTC ISO text, decimals to floats."""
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
    return str(value)
