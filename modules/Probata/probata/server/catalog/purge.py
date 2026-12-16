"""Purge one unit from the legacy catalog, using its dedicated database credentials.

Byline: Claude Code · Opus 5.5 · 2026-11-04. Owner rule: purge test data after live tests. Plan D7: the platform
backend talks to SurrealDB intake/context directly, so this route runs in the Platform API, not as a relay to the
Superindex.

POST /api/unit-catalog/commands/purge {unit_id, expected_revision, reason}

- Deletes the ``context_unit_catalog`` row and every ``context_unit_source_lookup`` row of that unit in one
  SurrealDB transaction. Touches nothing in B2, ``si``, Container Studio, ``context_source`` or analysis.
- 404 when the unit is absent (so a second call changes nothing and writes no receipt); 409 when
  ``expected_revision`` differs from the row's projection revision (the ``revision`` GET /api/unit-catalog/{id}
  returns); 409 when the unit has processed records (context_record / context_generation) or a process run
  (intake.package_process_receipt), unless ``include_processed`` is true.
- ``include_processed: true`` (added 2026-11-05 for the owner's purge of the test Accept "+12025550197") also deletes,
  in the same transaction, the unit's ``context_record`` rows, the ``context_generation`` and ``context_source`` rows
  they and the lookups point at, and its ``context_stream_receipt`` rows. It refuses with 409 when another unit's
  lookup or record shares one of those sources or generations, so only this unit's own rows go. A process-run row in
  the PostgreSQL journal is left there (it is history) and named in the response.
- ``dry_run: true`` returns what would be deleted and deletes nothing.
- Writes one receipt row to ``intake.unit_purge_receipt`` in the PostgreSQL process journal after the SurrealDB
  commit. The two stores share no transaction: if the receipt insert fails, the delete stands and the route
  answers 500 naming the missing receipt.
- This legacy command stays on its original target. The live feed follows the configured Platform Store.

The catalog key mirrors Intake's ``investigation/unit_catalog.py``: sha256 of canonical JSON
``[SCOPE, matter_id, unit_id]``. The matter is the server's configured matter, never the request body.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from typing import Any, Protocol

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

log = logging.getLogger(__name__)

SCOPE = "intake-probata-rebuild-20261029"
CATALOG = "context_unit_catalog"
LOOKUP = "context_unit_source_lookup"

PURGE_HEAD = """BEGIN TRANSACTION;
LET $old = (SELECT * FROM ONLY $id);
IF $old = NONE { THROW 'context_unit_catalog_absent'; };
IF $old.revision != $expected { THROW 'context_unit_catalog_conflict'; };"""
PURGE_TAIL = """DELETE context_unit_source_lookup WHERE scope = $scope AND matter_id = $matter AND unit_id = $unit;
DELETE $id;
COMMIT TRANSACTION;"""
# Processed rows, deleted only with include_processed and only for tables that hold some (a DELETE on a table that
# was never defined fails in SurrealDB 3).
PROCESSED_DELETES = {
    "records": "DELETE context_record WHERE unit_id = $unit;",
    "generations": "DELETE context_generation WHERE id IN $generation_ids;",
    "sources": "DELETE context_source WHERE id IN $source_ids;",
    "stream_receipts": "DELETE context_stream_receipt WHERE unit_id = $unit;",
}
PURGE_SQL = PURGE_HEAD + "\n" + PURGE_TAIL

RECEIPT_SQL = """INSERT INTO intake.unit_purge_receipt
 (unit_id, matter_id, catalog_key, revision, lookup_count, actor, reason)
VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING receipt_id, purged_at"""

PROCESS_RUN_SQL = "SELECT workflow_id FROM intake.package_process_receipt WHERE package_id = %s LIMIT 1"


def canonical(value: object) -> str:
    """Encode deterministic JSON exactly as Intake's synapse.canonical does (the catalog key depends on it)."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def catalog_key(matter_id: str, unit_id: str) -> str:
    """Return the context_unit_catalog record key Intake writes for one unit in the active scope."""
    return hashlib.sha256(canonical([SCOPE, matter_id, unit_id]).encode()).hexdigest()


class PurgeCommand(BaseModel):
    """The purge request body; extra fields are refused."""

    model_config = ConfigDict(extra="forbid")
    unit_id: str = Field(min_length=1, max_length=512)
    expected_revision: int = Field(ge=1)
    reason: str = Field(min_length=1, max_length=1000)
    include_processed: bool = False
    dry_run: bool = False


class PurgeRefused(Exception):
    """A purge the caller must fix; ``status`` is the HTTP status it maps to."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class Journal(Protocol):
    """The process-journal operations the purge needs."""

    async def process_run(self, unit_id: str) -> str | None:
        """Return one process workflow ID recorded for the unit, or None."""

    async def write_receipt(self, receipt: dict[str, Any]) -> dict[str, Any]:
        """Insert one purge receipt and return its receipt_id and purged_at."""


async def statements(db: Any, sql: str, variables: dict[str, Any]) -> list[Any]:
    """Run parameterized SurrealQL and return each statement's result, raising on any failed statement.

    Inputs: a connected SDK client, SQL, variables. Output: per-statement results. Effects: whatever the SQL does.
    Same checking as Intake's ContextStore._query: a THROW inside a transaction fails every statement.
    """
    response = await db.query_raw(sql, variables)
    if not isinstance(response, dict) or response.get("error"):
        raise RuntimeError(f"invalid SurrealDB response: {response!r}"[:500])
    results = response.get("result")
    if not isinstance(results, list):
        raise RuntimeError("SurrealDB returned no statement results")
    errors = [str(s.get("result", "")) for s in results if s.get("status") != "OK"]
    if errors:
        raise RuntimeError(" | ".join(errors))
    return [s.get("result") for s in results]


async def read(db: Any, sql: str, variables: dict[str, Any]) -> Any:
    """Run one read statement; a table that was never defined reads as no rows (SurrealDB 3 raises NotFound)."""
    try:
        return (await statements(db, sql, variables))[0]
    except RuntimeError as exc:
        if "does not exist" in str(exc):
            return None
        raise


async def purge_unit(db: Any, journal: Journal, command: PurgeCommand, *, matter_id: str, actor: str) -> dict[str, Any]:
    """Check, delete and journal one unit purge.

    Inputs: a client signed in to intake/context, the journal, the command, the server's matter and the signed-in
    actor. Output: the receipt. Effects: deletes the catalog row and its lookup rows; inserts one journal row.
    Raises PurgeRefused for 404/409 cases and RuntimeError when the receipt could not be written after the delete.
    """
    from surrealdb import RecordID

    unit = command.unit_id
    key = catalog_key(matter_id, unit)
    record = RecordID(CATALOG, key)
    row = await read(db, "SELECT revision FROM ONLY $id;", {"id": record})
    if row is None:
        raise PurgeRefused(404, f"Unit {unit} is not in the platform catalog (already purged or never registered)")
    if row.get("revision") != command.expected_revision:
        raise PurgeRefused(
            409, f"Unit {unit} is at revision {row.get('revision')}, not {command.expected_revision}; reread it"
        )
    scoped = {"scope": SCOPE, "matter": matter_id, "unit": unit}
    lookups = (
        await read(
            db,
            "SELECT source_key FROM context_unit_source_lookup "
            "WHERE scope = $scope AND matter_id = $matter AND unit_id = $unit;",
            scoped,
        )
        or []
    )
    keys = sorted({r["source_key"] for r in lookups if r.get("source_key")})
    found = await processed_rows(db, unit, keys)
    counts = {name: len(found[name]) for name in PROCESSED_DELETES}
    if any(counts.values()) and not command.include_processed:
        raise PurgeRefused(
            409,
            f"Unit {unit} has processed records in intake/context ({_counted(counts)}); it is not test data to purge."
            " Send include_processed: true to delete them with the unit",
        )
    run = await journal.process_run(unit)
    if run and not command.include_processed:
        raise PurgeRefused(409, f"Unit {unit} has a process run ({run}); it is not test data to purge")
    if command.include_processed:
        shared = (
            await read(
                db,
                "SELECT VALUE unit_id FROM context_unit_source_lookup WHERE source_key IN $keys AND unit_id != $unit;",
                {"keys": found["source_keys"], "unit": unit},
            )
            or []
        ) + (
            await read(
                db,
                "SELECT VALUE unit_id FROM context_record WHERE generation_key IN $gkeys AND unit_id != $unit;",
                {"gkeys": found["generation_keys"], "unit": unit},
            )
            or []
        )
        if shared:
            raise PurgeRefused(
                409, f"Unit {unit} shares sources or generations with units {sorted(set(map(str, shared)))}; not purged"
            )
    plan = {
        "unit_id": unit,
        "revision": command.expected_revision,
        "lookup_count": len(lookups),
        "processed": counts,
        "process_run": run,
    }
    if command.dry_run:
        return {"status": "dry_run", **plan}
    deletes = [PROCESSED_DELETES[name] for name in PROCESSED_DELETES if counts[name]]
    sql = "\n".join([PURGE_HEAD, *deletes, PURGE_TAIL])
    variables = {
        "id": record,
        "expected": command.expected_revision,
        "generation_ids": found["generations"],
        "source_ids": found["sources"],
        **scoped,
    }
    try:
        await statements(db, sql, variables)
    except RuntimeError as exc:
        text = str(exc)
        if "context_unit_catalog_absent" in text:
            raise PurgeRefused(404, f"Unit {unit} was purged by another request") from None
        if "context_unit_catalog_conflict" in text:
            raise PurgeRefused(409, f"Unit {unit} changed while purging; reread its revision") from None
        raise
    receipt = {
        "unit_id": unit,
        "matter_id": matter_id,
        "catalog_key": key,
        "revision": command.expected_revision,
        "lookup_count": len(lookups),
        "actor": actor,
        "reason": command.reason + (f" [also deleted: {_counted(counts)}]" if any(counts.values()) else ""),
    }
    try:
        written = await journal.write_receipt(receipt)
    except Exception as exc:  # noqa: BLE001 - the delete stands; say so instead of hiding it
        log.error("unit %s purged but its receipt was not written: %s", unit, exc)
        raise RuntimeError(
            f"Unit {unit} was purged from SurrealDB, but the receipt in intake.unit_purge_receipt was not written: "
            f"{type(exc).__name__}: {exc}"
        ) from exc
    return {"status": "purged", **receipt, **written, "processed": counts, "process_run": run}


def _counted(counts: dict[str, int]) -> str:
    """Render row counts as 'N records, N generations, ...' for messages and receipts."""
    return ", ".join(f"{n} {name.replace('_', ' ')}" for name, n in counts.items() if n) or "none"


async def processed_rows(db: Any, unit: str, lookup_keys: list[str]) -> dict[str, list[Any]]:
    """Find the unit's processed rows in intake/context; read-only.

    Inputs: a client, the unit, the source keys of its lookup rows. Output: ``records``, ``generations``,
    ``sources`` and ``stream_receipts`` (record IDs), plus the ``source_keys`` and ``generation_keys`` involved.
    Generations are those the unit's records name and those built from its lookup sources; sources are those keys.
    """
    from surrealdb import RecordID

    records = await read(db, "SELECT id, generation_key FROM context_record WHERE unit_id = $unit;", {"unit": unit})
    records = records or []
    gkeys = {str(r["generation_key"]) for r in records if r.get("generation_key")}
    by_source = (
        await read(
            db, "SELECT id, source_key FROM context_generation WHERE source_key IN $keys;", {"keys": lookup_keys}
        )
        if lookup_keys
        else []
    ) or []
    by_record = (
        await read(
            db,
            "SELECT id, source_key FROM context_generation WHERE id IN $ids;",
            {"ids": [RecordID("context_generation", k) for k in sorted(gkeys)]},
        )
        if gkeys
        else []
    ) or []
    generations = {str(g["id"]): g for g in [*by_source, *by_record]}
    source_keys = sorted(set(lookup_keys) | {str(g["source_key"]) for g in generations.values() if g.get("source_key")})
    generation_keys = sorted(gkeys | {_key(g["id"]) for g in generations.values()})
    sources = (
        await read(
            db,
            "SELECT VALUE id FROM context_source WHERE id IN $ids;",
            {"ids": [RecordID("context_source", k) for k in source_keys]},
        )
        if source_keys
        else []
    ) or []
    receipts = await read(db, "SELECT VALUE id FROM context_stream_receipt WHERE unit_id = $unit;", {"unit": unit})
    return {
        "records": [r["id"] for r in records],
        "generations": [g["id"] for g in generations.values()],
        "sources": list(sources),
        "stream_receipts": list(receipts or []),
        "source_keys": source_keys,
        "generation_keys": generation_keys,
    }


def _key(record_id: Any) -> str:
    """Return the key part of a RecordID (or of a 'table:key' string)."""
    value = getattr(record_id, "id", None)
    return str(value) if value is not None else str(record_id).split(":", 1)[-1]


class PostgresJournal:
    """The process journal in the platform PostgreSQL database, reached with PLATFORM_DATABASE_URL(_FILE)."""

    def __init__(self, url: str) -> None:
        """Keep the connection URL; connect per call (purges are rare)."""
        self._url = url

    @classmethod
    def from_environment(cls, env: dict[str, str] | None = None) -> PostgresJournal:
        """Build the journal from PLATFORM_DATABASE_URL or the file PLATFORM_DATABASE_URL_FILE names.

        Raises PurgeRefused(503) naming the missing setting, so the route answers with what to fix.
        """
        env = dict(os.environ) if env is None else env
        url = (env.get("PLATFORM_DATABASE_URL") or "").strip()
        path = env.get("PLATFORM_DATABASE_URL_FILE") or ""
        if not url and path:
            try:
                url = Path(path).read_text(encoding="utf-8").strip()
            except OSError as exc:
                raise PurgeRefused(503, f"PLATFORM_DATABASE_URL_FILE is unreadable: {exc}") from None
        if not url:
            raise PurgeRefused(503, "Set PLATFORM_DATABASE_URL_FILE so purges can write their receipt")
        return cls(url)

    async def process_run(self, unit_id: str) -> str | None:
        """Return one PackageProcessWorkflow ID recorded for the unit, or None."""
        import psycopg

        async with await psycopg.AsyncConnection.connect(self._url) as conn:
            cur = await conn.execute(PROCESS_RUN_SQL, (unit_id,))
            row = await cur.fetchone()
        return str(row[0]) if row else None

    async def write_receipt(self, receipt: dict[str, Any]) -> dict[str, Any]:
        """Insert one row into intake.unit_purge_receipt and return its receipt_id and purged_at."""
        import psycopg

        values = tuple(
            receipt[k] for k in ("unit_id", "matter_id", "catalog_key", "revision", "lookup_count", "actor", "reason")
        )
        async with await psycopg.AsyncConnection.connect(self._url) as conn:
            cur = await conn.execute(RECEIPT_SQL, values)
            row = await cur.fetchone()
            await conn.commit()
        if row is None:
            raise RuntimeError("the receipt insert returned no row")
        return {"receipt_id": int(row[0]), "purged_at": row[1].isoformat()}


def _legacy_purge_connection(env: Mapping[str, str]) -> tuple[str, dict[str, str]] | str:
    """Keep the old purge authority scoped to its original database, independent of live subscriptions."""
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
    return url, signin


@asynccontextmanager
async def context_client(env: dict[str, str] | None = None) -> AsyncIterator[Any]:
    """Open only the legacy purge target. Missing credentials disable this command."""
    from surrealdb import AsyncSurreal

    source = _legacy_purge_connection(os.environ if env is None else env)
    if isinstance(source, str):
        raise PurgeRefused(503, f"Legacy catalog is {source}")
    url, signin = source
    async with AsyncSurreal(url) as db:
        await db.signin(dict(signin))
        await db.use(signin["namespace"], signin["database"])
        yield db


def _server_identity(request: Request) -> tuple[str, str]:
    """Return (matter_id, actor): the configured matter and the principal the identity middleware set."""
    from app.service.matter_mode import configured_matter_id  # type: ignore[import-not-found]

    actor = str(getattr(request.state, "principal", "") or "")
    if not actor:
        raise PurgeRefused(403, "No signed-in principal on this request")
    return str(configured_matter_id()), actor


def register_unit_purge(
    app: FastAPI,
    *,
    client: Callable[[], AbstractAsyncContextManager[Any]] = context_client,
    journal: Callable[[], Journal] = PostgresJournal.from_environment,
    identity: Callable[[Request], tuple[str, str]] = _server_identity,
) -> None:
    """Add POST /api/unit-catalog/commands/purge to the Platform API.

    Register it before the Workbench routes. The keyword arguments exist so tests can point the route at an
    embedded SurrealDB and a test journal; production uses the defaults.
    """

    @app.post("/api/unit-catalog/commands/purge", tags=["logical-units"])
    async def purge(request: Request) -> dict[str, Any]:
        """Purge one test unit from the platform catalog and journal the purge.

        Inputs: JSON {unit_id, expected_revision, reason}; the matter and actor come from the server and the
        sign-in. Output: the receipt {status, unit_id, revision, lookup_count, actor, reason, receipt_id,
        purged_at}. Effects: deletes the unit's context_unit_catalog and context_unit_source_lookup rows (one
        SurrealDB transaction) and inserts one intake.unit_purge_receipt row. Refuses with 404 when the unit is
        absent and 409 on a revision mismatch or when the unit has processed records or a process run, unless
        include_processed is true (then those rows go too); dry_run reports without deleting. Use it only to remove
        units a live test created; nothing in B2, si or Container Studio changes.
        """
        try:
            command = PurgeCommand.model_validate_json(await request.body())
        except ValidationError as exc:
            raise HTTPException(422, "Invalid purge command: " + str(exc)) from None
        try:
            matter_id, actor = identity(request)
            book = journal()
            async with client() as db:
                return await purge_unit(db, book, command, matter_id=matter_id, actor=actor)
        except PurgeRefused as exc:
            raise HTTPException(exc.status, str(exc)) from None
        except RuntimeError as exc:
            raise HTTPException(500, str(exc)) from None
