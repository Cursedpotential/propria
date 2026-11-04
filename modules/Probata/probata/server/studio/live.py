"""One live-query channel from SurrealDB to the browser (plan D10).

The backend holds one persistent WebSocket per SurrealDB endpoint. Each source (Container Studio's working tables
in container_studio/workspace, the platform catalog in intake/context) gets its own session on that socket, signed
in with its own scoped login, and subscribes with LIVE SELECT to each of its tables. Every change is fanned out to
browsers on GET /api/live as Server-Sent Events. Writes never go through here; they stay on the kit's API.

Event contract (proposed to propria-5c, 2026-11-04):

- ``event: change``: ``{"source", "table", "action": "create"|"update"|"delete", "id": "table:key",
  "record": {...}, "at": ISO-8601 UTC}``. For a delete, ``record`` is the last state. The SSE ``id:`` is a
  per-process sequence number.
- ``event: status``: ``{"sources": {name: {"state": "live"|"down", "error", "tables"}}, "resync": bool}``. Sent
  on connect and whenever a source's state changes. ``resync: true`` means changes may have been missed (live
  queries do not replay), so the client refetches through the kit's API.
- ``: ping`` comment every 15 seconds.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator, Mapping
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.responses import StreamingResponse

log = logging.getLogger(__name__)

STUDIO_TABLES = (
    "cs_container",
    "cs_package",
    "cs_occurrence",
    "cs_edge",
    "cs_finding",
    "cs_audit",
    "cs_outbox",
    "cs_meta",
)
CATALOG_TABLES = ("context_unit_catalog", "context_unit_source_lookup")
RETRY_DELAYS = (2.0, 5.0, 10.0, 30.0, 60.0)
TABLE_RETRY_SECONDS = 60.0
PING_SECONDS = 15.0
QUEUE_SIZE = 1000
ACTIONS = {"CREATE": "create", "UPDATE": "update", "DELETE": "delete"}


def _delay(attempt: int) -> float:
    """Return the backoff delay for a zero-based retry attempt."""
    return RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)]


def _now() -> str:
    """Return the current UTC time as ISO-8601."""
    return datetime.now(UTC).isoformat()


def json_safe(value: Any) -> Any:
    """Convert SDK values (RecordID, UUID, Datetime, Decimal) into JSON-ready values; record ids become 'table:key'."""
    return json.loads(json.dumps(value, default=str, ensure_ascii=False))


@dataclass(frozen=True)
class LiveSource:
    """One subscribed source: a namespace/database, its scoped sign-in and the tables to watch."""

    name: str
    url: str
    namespace: str
    database: str
    signin: dict[str, str] = field(repr=False)
    tables: tuple[str, ...]

    @property
    def endpoint(self) -> str:
        """Return the endpoint key that sources share one socket on (URL without a trailing /rpc)."""
        return self.url.rstrip("/").removesuffix("/rpc")


def with_password_file(env: Mapping[str, str]) -> dict[str, str] | str:
    """Return the environment with CS_DB_PASSWORD read from CS_DB_PASSWORD_FILE, or the reason it can't be read.

    Inputs: environment. Output: a copy of it, or an error string. Side effects: reads one secret file, only when
    CS_DB_PASSWORD is unset and CS_DB_PASSWORD_FILE is set. Lets the Platform API mount the secret file from
    /data/probata/secrets instead of carrying the password in Coolify env.
    """
    out = dict(env)
    path = out.get("CS_DB_PASSWORD_FILE") or ""
    if not out.get("CS_DB_PASSWORD") and path:
        try:
            out["CS_DB_PASSWORD"] = Path(path).read_text(encoding="utf-8").rstrip("\r\n")
        except OSError as exc:
            return f"CS_DB_PASSWORD_FILE is unreadable: {exc}"
    return out


def studio_source(env: Mapping[str, str]) -> LiveSource | str:
    """Build the Container Studio source from CS_DB_* settings, or return the reason it is not configured.

    Inputs: environment. Output: a LiveSource or an error string. Side effects: none. Uses the kit's own login
    (database-scoped by default) so the live channel sees exactly what the mounted kit sees.
    """
    if (env.get("CS_DB_MODE") or "").strip().lower() != "hosted":
        return "not configured: set CS_DB_MODE=hosted and CS_DB_URL"
    resolved = with_password_file(env)
    if isinstance(resolved, str):
        return resolved
    env = resolved
    url = (env.get("CS_DB_URL") or "").strip()
    user, password = env.get("CS_DB_USERNAME") or "", env.get("CS_DB_PASSWORD") or ""
    if not url or not user or not password:
        return "not configured: set CS_DB_URL, CS_DB_USERNAME and CS_DB_PASSWORD (or CS_DB_PASSWORD_FILE)"
    namespace = env.get("CS_DB_NAMESPACE") or "container_studio"
    database = env.get("CS_DB_DATABASE") or "workspace"
    level = (env.get("CS_DB_AUTH_LEVEL") or "database").lower()
    signin: dict[str, str] = {"username": user, "password": password}
    if level in ("database", "namespace"):
        signin["namespace"] = namespace
    if level == "database":
        signin["database"] = database
    return LiveSource("studio", url, namespace, database, signin, STUDIO_TABLES)


def catalog_source(env: Mapping[str, str]) -> LiveSource | str:
    """Build the platform catalog source (intake/context) from PROPRIA_CONTEXT_SURREAL_* settings.

    Inputs: environment. Output: a LiveSource or an error string. Side effects: reads the password file named by
    PROPRIA_CONTEXT_SURREAL_PASSWORD_FILE when no PROPRIA_CONTEXT_SURREAL_PASSWORD is set. Same names the
    Superindex used for intake/context, so one secret serves the catalog routes and this channel.
    """
    url = (env.get("PROPRIA_CONTEXT_SURREAL_URL") or "").strip()
    database = (env.get("PROPRIA_CONTEXT_SURREAL_DATABASE") or "context").strip()
    user = (env.get("PROPRIA_CONTEXT_SURREAL_USER") or "").strip()
    password = env.get("PROPRIA_CONTEXT_SURREAL_PASSWORD") or ""
    password_file = env.get("PROPRIA_CONTEXT_SURREAL_PASSWORD_FILE") or ""
    if not url or not user:
        return "not configured: set PROPRIA_CONTEXT_SURREAL_URL and PROPRIA_CONTEXT_SURREAL_USER"
    if not password and password_file:
        try:
            password = Path(password_file).read_text(encoding="utf-8").rstrip("\r\n")
        except OSError as exc:
            return f"PROPRIA_CONTEXT_SURREAL_PASSWORD_FILE is unreadable: {exc}"
    if not password:
        return "not configured: set PROPRIA_CONTEXT_SURREAL_PASSWORD or PROPRIA_CONTEXT_SURREAL_PASSWORD_FILE"
    signin = {"namespace": "intake", "database": database, "username": user, "password": password}
    return LiveSource("catalog", url, "intake", database, signin, CATALOG_TABLES)


@dataclass(eq=False)
class Subscriber:
    """One browser connection: a bounded queue of SSE frames and an optional table filter."""

    tables: frozenset[str] | None
    queue: asyncio.Queue[str] = field(default_factory=lambda: asyncio.Queue(QUEUE_SIZE))


class LiveHub:
    """Hold the SurrealDB live queries and fan their changes out to every SSE subscriber."""

    def __init__(self, sources: list[LiveSource], unconfigured: dict[str, str] | None = None) -> None:
        """Keep the configured sources; record each unconfigured one as down with its reason."""
        self.sources = sources
        self.status: dict[str, dict[str, Any]] = {
            src.name: {"state": "down", "error": "starting", "tables": {}} for src in sources
        }
        for name, reason in (unconfigured or {}).items():
            self.status[name] = {"state": "down", "error": reason, "tables": {}}
        self._subscribers: set[Subscriber] = set()
        self._seq = 0
        self._task: asyncio.Task[None] | None = None

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] | None = None) -> LiveHub:
        """Build the hub from CS_DB_* (studio) and PROPRIA_CONTEXT_SURREAL_* (catalog) settings. Never connects."""
        env = os.environ if environ is None else environ
        sources: list[LiveSource] = []
        unconfigured: dict[str, str] = {}
        for name, built in (("studio", studio_source(env)), ("catalog", catalog_source(env))):
            if isinstance(built, LiveSource):
                sources.append(built)
            else:
                unconfigured[name] = built
        return cls(sources, unconfigured)

    # ---- lifecycle -------------------------------------------------------------------------------------------

    def start(self) -> None:
        """Start one background connection loop per endpoint. Never blocks startup."""
        if self._task is None and self.sources:
            self._task = asyncio.create_task(self._run(), name="live-hub")

    async def stop(self) -> None:
        """Cancel the connection loops; open SDK sockets close as their context managers unwind."""
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await self._task
            self._task = None

    async def _run(self) -> None:
        """Group sources by endpoint so each endpoint gets one socket, then run each endpoint's loop."""
        by_endpoint: dict[str, list[LiveSource]] = {}
        for src in self.sources:
            by_endpoint.setdefault(src.endpoint, []).append(src)
        await asyncio.gather(*(self._run_endpoint(srcs) for srcs in by_endpoint.values()))

    async def _run_endpoint(self, sources: list[LiveSource]) -> None:
        """Keep one WebSocket to an endpoint open, reconnecting with backoff; each source gets its own session."""
        from surrealdb import AsyncSurreal

        attempt = 0
        url = sources[0].url
        while True:
            try:
                async with AsyncSurreal(url) as db:
                    attempt = 0
                    # A TaskGroup cancels every source's session when one hits a transport failure.
                    async with asyncio.TaskGroup() as group:
                        for src in sources:
                            group.create_task(self._run_source(db, src))
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - any failure is reported on the channel and retried
                if isinstance(exc, ExceptionGroup) and exc.exceptions:
                    exc = exc.exceptions[0]
                delay = _delay(attempt)
                attempt += 1
                for src in sources:
                    self._set_state(
                        src, "down", f"connection to {url} failed: {_describe(exc)} (retrying in {delay:.0f}s)"
                    )
                log.warning("live hub connection to %s failed: %s", url, exc)
                await asyncio.sleep(delay)

    async def _run_source(self, db: Any, src: LiveSource) -> None:
        """Sign one session in, LIVE SELECT each table, and consume notifications until the socket drops.

        A sign-in failure or a missing table is retried on the same socket without disturbing the other source;
        a transport failure propagates so the endpoint loop reconnects every source.
        """
        from surrealdb.errors import SurrealError, TransportError

        attempt = 0
        while True:
            try:
                session = await db.new_session()
                await session.signin(src.signin)
                await session.use(src.namespace, src.database)
                break
            except TransportError:
                raise
            except SurrealError as exc:
                delay = _delay(attempt)
                attempt += 1
                self._set_state(
                    src,
                    "down",
                    f"sign-in to {src.namespace}/{src.database} failed: {_describe(exc)} (retrying in {delay:.0f}s)",
                )
                await asyncio.sleep(delay)

        consumers: dict[str, asyncio.Task[None]] = {}
        table_errors: dict[str, str] = {}
        try:
            while True:
                attached = False
                for table in src.tables:
                    if table in consumers:
                        continue
                    try:
                        query_id = await session.live(table)
                    except TransportError:
                        raise
                    except SurrealError as exc:
                        table_errors[table] = _describe(exc)
                        continue
                    table_errors.pop(table, None)
                    consumers[table] = asyncio.create_task(self._consume(db, src, table, query_id))
                    attached = True
                tables = {t: ("live" if t in consumers else table_errors.get(t, "pending")) for t in src.tables}
                error = "; ".join(f"{t}: {e}" for t, e in table_errors.items()) or None
                self._set_state(src, "live" if consumers else "down", error, tables, resync=attached)
                timeout = TABLE_RETRY_SECONDS if table_errors else None
                if not consumers:
                    await asyncio.sleep(TABLE_RETRY_SECONDS)
                    continue
                done, _ = await asyncio.wait(consumers.values(), timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    task.result()  # re-raise the consumer's failure
                    raise ConnectionError("live query ended")
        finally:
            for task in consumers.values():
                task.cancel()

    async def _consume(self, db: Any, src: LiveSource, table: str, query_id: Any) -> None:
        """Turn each live notification for one table into a change event and broadcast it."""
        async for note in await db.subscribe_live(query_id):
            action = ACTIONS.get(str(note.get("action", "")).upper())
            if action is None:
                continue
            record = note.get("result")
            record_id = note.get("record") or (record.get("id") if isinstance(record, dict) else None)
            self.publish_change(
                {
                    "source": src.name,
                    "table": table,
                    "action": action,
                    "id": str(record_id) if record_id is not None else None,
                    "record": json_safe(record),
                    "at": _now(),
                }
            )

    # ---- fan-out ---------------------------------------------------------------------------------------------

    def _set_state(
        self,
        src: LiveSource,
        state: str,
        error: str | None,
        tables: dict[str, str] | None = None,
        *,
        resync: bool = False,
    ) -> None:
        """Record a source's state and broadcast a status event when it changed or a resync is needed."""
        previous = self.status.get(src.name)
        current = {
            "state": state,
            "error": error,
            "tables": tables if tables is not None else {t: "down" for t in src.tables},
        }
        self.status[src.name] = current
        if resync or previous != current:
            self._broadcast(self._frame("status", {"sources": self.status, "resync": resync}), None)

    def status_payload(self, *, resync: bool) -> dict[str, Any]:
        """Return the current status of every source, as sent in a status event."""
        return {"sources": self.status, "resync": resync}

    def publish_change(self, event: dict[str, Any]) -> None:
        """Broadcast one change event to every subscriber whose table filter accepts it."""
        self._broadcast(self._frame("change", event), event.get("table"))

    def _frame(self, kind: str, payload: dict[str, Any]) -> str:
        """Format one SSE frame with the next sequence number."""
        self._seq += 1
        return f"id: {self._seq}\nevent: {kind}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"

    def _broadcast(self, frame: str, table: str | None) -> None:
        """Queue a frame for each subscriber; a full queue is cleared and told to resync instead of blocking."""
        for sub in list(self._subscribers):
            if table is not None and sub.tables is not None and table not in sub.tables:
                continue
            try:
                sub.queue.put_nowait(frame)
            except asyncio.QueueFull:
                while not sub.queue.empty():
                    sub.queue.get_nowait()
                sub.queue.put_nowait(self._frame("status", self.status_payload(resync=True)))

    def subscribe(self, tables: frozenset[str] | None) -> Subscriber:
        """Register a subscriber and queue its opening status event (resync: true)."""
        sub = Subscriber(tables)
        sub.queue.put_nowait(self._frame("status", self.status_payload(resync=True)))
        self._subscribers.add(sub)
        return sub

    def unsubscribe(self, sub: Subscriber) -> None:
        """Remove a subscriber; safe to call twice."""
        self._subscribers.discard(sub)


def _describe(exc: BaseException) -> str:
    """Return 'ErrorType: message' for an exception, for status and log lines."""
    text = str(exc).strip()
    return f"{type(exc).__name__}: {text}" if text else type(exc).__name__


def register_live_routes(app: FastAPI, hub: LiveHub) -> None:
    """Add GET /api/live (the SSE stream) and GET /api/live/status (a JSON snapshot) to the app.

    Inputs: the Platform API app and the live hub. Output: none. Side effects: registers two routes. Pick
    /api/live for push updates in the Workbench; /api/live/status is for health checks and diagnostics.
    """

    @app.get("/api/live")
    async def live_stream(request: Request, tables: str | None = Query(default=None)) -> StreamingResponse:
        """Stream Container Studio and platform catalog changes as Server-Sent Events.

        Input: optional ``tables`` (comma-separated table names) to filter change events. Output: a
        text/event-stream of ``status`` and ``change`` events plus a ping every 15 seconds. Side effects: none;
        read-only. Writes go through the kit's API under /api/studio.
        """
        wanted = frozenset(t.strip() for t in tables.split(",") if t.strip()) if tables else None
        sub = hub.subscribe(wanted)

        async def frames() -> AsyncIterator[str]:
            """Yield queued frames, pinging while idle, until the client disconnects."""
            try:
                while True:
                    try:
                        yield await asyncio.wait_for(sub.queue.get(), timeout=PING_SECONDS)
                    except TimeoutError:
                        if await request.is_disconnected():
                            return
                        yield ": ping\n\n"
            finally:
                hub.unsubscribe(sub)

        return StreamingResponse(
            frames(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        )

    @app.get("/api/live/status")
    async def live_status() -> dict[str, Any]:
        """Return the live channel's per-source state, per-table state and last error, without streaming."""
        return hub.status_payload(resync=False)
