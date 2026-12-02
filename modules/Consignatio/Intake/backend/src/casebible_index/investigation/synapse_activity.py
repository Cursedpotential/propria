"""Bind Synapse projection/readback Activities to the existing Superindex worker.

Inputs: authenticated source references. Outputs: bounded persisted-payload receipts.
Effects: hosted reads and immutable SurrealFS writes; Go owns orchestration.

Also the one home of the platform store session (``graph_session``) and its schema setup:
``setup_schemas`` (run once per schema version by the Go worker) and ``ensure_schemas`` (skipped
in the child steps the worker prepared).
Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps: schema setup once; task surrealfix: the
``schema_migrations`` ledger, the ``schema_catalog`` generated from INFO, a second store binding).
"""

import dataclasses
import hashlib
import json
import logging
import os
import re
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.store import _SCHEMA as _CONTEXT_SCHEMA
from ..context.store import ContextConflict, ContextStore, ContextStoreError
from .synapse import build_snapshot, publish_snapshot, read_snapshot

log = logging.getLogger(__name__)

_SCHEMA_READY: set[tuple[str, str, str]] = set()

# Schema setup once (Matt, 2026-11-16 11:15, "Stop." to the DDL every child step ran on each
# call; task steps, Claude Code · Opus 5.5 · 2026-11-16). The Go worker runs ``setup_schemas``
# once per schema version (a capped child step, ``platform_schema_setup_activity``), then hands
# every child step that opens this store the marker it returned in SCHEMA_READY_ENV. A child
# whose marker names this store and this code's Intake schema digest skips the DDL entirely.
# Without the marker (the Platform API app, which runs ``prepare_schemas`` at startup) the
# once-per-process behaviour below is unchanged.
SCHEMA_READY_ENV = "PROPRIA_SCHEMA_READY"
# The ledger of applied schema versions, one per database: schema_migrations:['<part>',
# '<digest>'], one row per part version (Surreal advisor review 2026-11-16; Matt 16:48 approved
# the name; renamed from platform_schema_setup, which never held live rows). Fields use OVERWRITE
# so a corrected field definition reaches a database that already has the older one; the ledger
# records its own definition as part SCHEMA_LEDGER_PART, so these statements run only when they
# change. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix).
SCHEMA_RECORD_TABLE = "schema_migrations"
SCHEMA_LEDGER_PART = "schema_migrations"
LEDGER_DDL = (
    "DEFINE TABLE IF NOT EXISTS schema_migrations SCHEMAFULL COMMENT 'id [part, digest]; "
    "one row per schema part version applied to this database' PERMISSIONS NONE;",
    "DEFINE FIELD OVERWRITE part ON schema_migrations TYPE string;",
    "DEFINE FIELD OVERWRITE digest ON schema_migrations TYPE string;",
    "DEFINE FIELD OVERWRITE applied_at ON schema_migrations TYPE datetime "
    "DEFAULT time::now() READONLY;",
    "DEFINE FIELD OVERWRITE applied_by ON schema_migrations TYPE string;",
    "DEFINE FIELD OVERWRITE engine_version ON schema_migrations TYPE string;",
    "DEFINE FIELD OVERWRITE statements ON schema_migrations TYPE array<string>;",
    "DEFINE INDEX IF NOT EXISTS schema_migrations_part ON schema_migrations "
    "FIELDS part, applied_at;",
)
# The catalog of every table's definition, one table in the Platform Store (Matt 16:48 approved
# the name), generated from plain INFO FOR DB / INFO FOR TABLE text after each setup and never
# written by hand: schema_catalog:['<ns>', '<db>', '<table>', '<definition_digest>']. A changed
# definition is a new row; an unchanged one only moves last_seen_at.
# Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix).
SCHEMA_CATALOG_TABLE = "schema_catalog"
SCHEMA_CATALOG_PART = "schema_catalog"
CATALOG_DDL = (
    "DEFINE TABLE IF NOT EXISTS schema_catalog SCHEMAFULL COMMENT 'id [namespace, database, "
    "table_name, definition_digest]; generated from INFO, never hand-written' PERMISSIONS NONE;",
    "DEFINE FIELD OVERWRITE namespace ON schema_catalog TYPE string;",
    "DEFINE FIELD OVERWRITE database ON schema_catalog TYPE string;",
    "DEFINE FIELD OVERWRITE table_name ON schema_catalog TYPE string;",
    "DEFINE FIELD OVERWRITE first_seen_at ON schema_catalog TYPE datetime READONLY;",
    "DEFINE FIELD OVERWRITE last_seen_at ON schema_catalog TYPE datetime;",
    "DEFINE FIELD OVERWRITE definition ON schema_catalog TYPE string;",
    "DEFINE FIELD OVERWRITE fields ON schema_catalog TYPE object FLEXIBLE;",
    "DEFINE FIELD OVERWRITE indexes ON schema_catalog TYPE object FLEXIBLE;",
    "DEFINE FIELD OVERWRITE events ON schema_catalog TYPE object FLEXIBLE;",
    "DEFINE FIELD OVERWRITE definition_digest ON schema_catalog TYPE string;",
    "DEFINE INDEX IF NOT EXISTS schema_catalog_table ON schema_catalog "
    "FIELDS namespace, database, table_name, last_seen_at;",
)
_TABLE_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# The part name of the Intake DDL in the marker and the record IDs.
INTAKE_SCHEMA_PART = "intake"


async def _apply_schemas(store) -> None:
    """Run every Intake table and index statement on the store (additive, idempotent).

    Inputs: a connected store (or the statement recorder below). Output: none. Effects: DDL
    only. The one list of Intake schema statements: ``ensure_schemas`` and ``setup_schemas``
    run it, ``schema_statements`` records it.
    """
    from .container_catalog import ensure_schema

    await store.initialize_schema()
    await ensure_schema(store)
    await store._query("DEFINE TABLE IF NOT EXISTS context_stream_receipt SCHEMALESS;")
    await store._query("""
        DEFINE TABLE IF NOT EXISTS context_source_annotation SCHEMALESS;
        DEFINE INDEX IF NOT EXISTS source_annotation_revision ON context_source_annotation
            FIELDS source_key, revision UNIQUE;
    """)


class _StatementRecorder:
    """A stand-in store that records the schema statements instead of running them."""

    def __init__(self) -> None:
        self.statements: list[str] = []

    async def initialize_schema(self) -> None:
        """Record the context schema text ``ContextStore.initialize_schema`` runs."""
        self.statements.append(_CONTEXT_SCHEMA)

    async def _query(self, sql: str, variables: dict | None = None) -> list:
        """Record one statement batch; answers nothing, as DDL does."""
        self.statements.append(sql)
        return []


async def schema_statements() -> list[str]:
    """Return the Intake schema statements in the order they run, without connecting.

    Inputs: none. Output: the statement batches. Effects: none (the DDL code runs against a
    recorder).
    """
    recorder = _StatementRecorder()
    await _apply_schemas(recorder)
    return recorder.statements


def schema_digest(statements: list[str]) -> str:
    """A part's schema version: SHA-256 of its whitespace-normalized statements, 24 hex. Pure."""
    text = "\n;\n".join(" ".join(s.split()) for s in statements)
    return hashlib.sha256(text.encode()).hexdigest()[:24]


def ready_marker(endpoint: str, namespace: str, database: str, digests: dict[str, str]) -> str:
    """The marker passed to child steps: ``<endpoint>|<ns>/<db>|<part>=<digest>,...``. Pure."""
    parts = ",".join(f"{part}={digest}" for part, digest in sorted(digests.items()))
    return f"{endpoint}|{namespace}/{database}|{parts}"


def _server(endpoint: str) -> str:
    """An endpoint's host and port, lowercased (``ws://h:8000/rpc`` = ``http://h:8000``). Pure."""
    from urllib.parse import urlsplit

    return urlsplit((endpoint or "").strip()).netloc.lower()


def marker_covers(
    marker: str, endpoint: str, namespace: str, database: str, part: str, digest: str
) -> bool:
    """Whether a ready marker says ``part`` at ``digest`` was applied to exactly this store. Pure.

    Inputs: the marker (``SCHEMA_READY_ENV``'s value) and the store and part a caller is about
    to use. Output: True only when the server (host and port), namespace/database and part
    digest all match; anything else means "not proven ready".
    """
    fields = (marker or "").split("|")
    if (
        len(fields) != 3
        or not _server(endpoint)
        or _server(fields[0]) != _server(endpoint)
        or fields[1] != f"{namespace}/{database}"
    ):
        return False
    return f"{part}={digest}" in fields[2].split(",")


_INTAKE_DIGEST: str | None = None


async def intake_schema_digest() -> str:
    """This code's Intake schema digest (computed once per process from the statements)."""
    global _INTAKE_DIGEST
    if _INTAKE_DIGEST is None:
        _INTAKE_DIGEST = schema_digest(await schema_statements())
    return _INTAKE_DIGEST


def _ledger_missing(error: Exception) -> bool:
    """Whether a store error says the ledger table itself is not defined yet (and nothing else).

    Only "the table 'schema_migrations' does not exist" counts; a connection, login or any other
    error is not "not recorded" and must raise (Surreal advisor check, 2026-11-16). Pure.
    """
    text = str(error).lower()
    return f"'{SCHEMA_RECORD_TABLE}'" in text and "does not exist" in text


async def _ledger_has(store, part: str, digest: str) -> bool:
    """Whether ``schema_migrations:[part, digest]`` is recorded in the store's database.

    Output: False also before the ledger table exists. Effects: one SELECT.
    Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix).
    """
    from surrealdb import RecordID

    record = RecordID(SCHEMA_RECORD_TABLE, [part, digest])
    try:
        found = (await store._query("SELECT id FROM ONLY $id;", {"id": record}))[0]
    except ContextStoreError as error:
        if _ledger_missing(error):
            return False
        raise
    return bool(found)


async def _record_applied(
    store, part: str, digest: str, statements: list[str], applied_by: str, engine: str
) -> None:
    """Write the ledger row for a part version just applied; a row another setup wrote stays.

    Inputs: the part, its digest, the statement batches applied, who applied them and the
    engine version the driver reported. Effects: one CREATE of ``schema_migrations:[part,
    digest]`` (``applied_at`` filled by its DEFAULT).
    Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix).
    """
    from surrealdb import RecordID

    row = {
        "part": part,
        "digest": digest,
        "applied_by": applied_by,
        "engine_version": engine,
        "statements": list(statements),
    }
    try:
        await store._query(
            "CREATE $id CONTENT $row RETURN NONE;",
            {"id": RecordID(SCHEMA_RECORD_TABLE, [part, digest]), "row": row},
        )
    except ContextStoreError as error:
        if "already exists" not in str(error):
            raise


async def _engine_version(store) -> str:
    """The server version as the driver reports it (SurrealQL ``version()`` fails on 4.0.1)."""
    return str(await store._db.version())


async def _migrate(store, parts: dict[str, list[str]], applied_by: str) -> dict[str, dict]:
    """Apply each schema part whose version this database's ledger lacks, and record it there.

    Inputs: a connected store, ``{part: [statement batches]}`` (the Intake part runs through
    ``_apply_schemas``) and who is applying. Output: ``{part: {"digest", "applied"}}``.
    Effects: the ledger's own DDL first, only when its version is not recorded; then, per part,
    one ledger SELECT and, for a missing version, the part's DDL and its ledger row. A part
    already recorded at its digest runs no DDL. Note: a statement written ``IF NOT EXISTS``
    changes nothing on an existing object even though its digest changed; a changed table or
    index definition must be written ``DEFINE ... OVERWRITE`` (Surreal advisor review,
    2026-11-16). Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix).
    """
    engine = await _engine_version(store)
    applied: dict[str, dict] = {}
    ledger = [*LEDGER_DDL]
    for part, statements in {SCHEMA_LEDGER_PART: ledger, **parts}.items():
        digest = schema_digest(statements)
        if await _ledger_has(store, part, digest):
            applied[part] = {"digest": digest, "applied": False}
            continue
        if part == INTAKE_SCHEMA_PART:
            await _apply_schemas(store)
        else:
            for statement in statements:
                await store._query(statement)
        await _record_applied(store, part, digest, statements, applied_by, engine)
        applied[part] = {"digest": digest, "applied": True}
    return applied


def _definition_digest(definition: str, fields: dict, indexes: dict, events: dict) -> str:
    """SHA-256 (24 hex) of a table's definition, fields, indexes and events as INFO prints them.

    Live queries and the undocumented generation keys are left out, so a client opening a LIVE
    SELECT does not make a new catalog row. Pure.
    """
    text = json.dumps(
        {"definition": definition, "fields": fields, "indexes": indexes, "events": events},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(text.encode()).hexdigest()[:24]


async def catalog_rows(store, namespace: str, database: str) -> tuple[list[dict], list[str]]:
    """Read every table's definition from plain ``INFO FOR DB`` / ``INFO FOR TABLE`` text.

    Never STRUCTURE (internal, may change). Inputs: a store whose session is on
    ``namespace/database``. Output: (rows, skipped): one row per table with its ``key`` (``[ns,
    db, table, digest]``) and ``doc`` (``definition``, ``fields``, ``indexes``, ``events``,
    ``definition_digest``); and the names of tables not read because their name is not a plain
    identifier (``_TABLE_NAME``), reported, never dropped silently. Effects: read-only INFO.
    Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix).
    """
    info = (await store._query("INFO FOR DB;"))[0] or {}
    every = info.get("tables") or {}
    tables = {name: text for name, text in every.items() if _TABLE_NAME.match(name)}
    skipped = sorted(name for name in every if name not in tables)
    names = sorted(tables)
    if not names:
        return [], skipped
    details = await store._query("".join(f"INFO FOR TABLE `{name}`;" for name in names))
    rows = []
    for name, detail in zip(names, details, strict=True):
        detail = detail or {}
        fields = detail.get("fields") or {}
        indexes = detail.get("indexes") or {}
        events = detail.get("events") or {}
        digest = _definition_digest(tables[name], fields, indexes, events)
        rows.append(
            {
                "key": [namespace, database, name, digest],
                "doc": {
                    "namespace": namespace,
                    "database": database,
                    "table_name": name,
                    "definition": tables[name],
                    "fields": fields,
                    "indexes": indexes,
                    "events": events,
                    "definition_digest": digest,
                },
            }
        )
    return rows, skipped


async def write_catalog(catalog_store, read: tuple[list[dict], list[str]], applied_by: str) -> dict:
    """Record the tables just read into ``schema_catalog`` in the catalog store (propria/platform).

    Inputs: the catalog store's session, what ``catalog_rows`` returned and who runs the setup.
    Output: ``{"tables": n, "new": n, "skipped": [names], "run_at": iso}``; a row whose
    ``last_seen_at`` is before ``run_at`` was not seen by this run (dropped or renamed table).
    Effects: the catalog part's DDL once per version
    (through the ledger); one read of which rows exist; then one transaction: a row whose
    ``[ns, db, table, digest]`` is new is created with ``first_seen_at`` and ``last_seen_at``
    now; an existing one only gets ``last_seen_at`` now. Rows of older digests stay as history.
    Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix).
    """
    from surrealdb import RecordID

    rows, skipped = read
    await _migrate(catalog_store, {SCHEMA_CATALOG_PART: [*CATALOG_DDL]}, applied_by)
    now = datetime.now(UTC)
    result = {"tables": len(rows), "new": 0, "skipped": skipped, "run_at": now.isoformat()}
    if not rows:
        return result
    # The times are stamped by the database (time::now()), never sent as variables: the Python SDK
    # (surrealdb 3.0.0b10) sends a datetime as CBOR tag 0, which SurrealDB 4.0.1 refuses ("send tag 12").
    # Seen live 2026-11-16 at the first worker start. Claude Code · Opus 5.5 · 2026-11-16.
    items = [{"id": RecordID(SCHEMA_CATALOG_TABLE, row["key"]), "doc": row["doc"]} for row in rows]
    found = (
        await catalog_store._query("SELECT VALUE id FROM $ids;", {"ids": [i["id"] for i in items]})
    )[0] or []
    known = {str(record) for record in found}
    new = [item for item in items if str(item["id"]) not in known]
    await catalog_store._query(
        """
        BEGIN TRANSACTION;
        LET $now = time::now();
        FOR $item IN $new {
            CREATE $item.id SET
                namespace = $item.doc.namespace,
                database = $item.doc.database,
                table_name = $item.doc.table_name,
                first_seen_at = $now,
                last_seen_at = $now,
                definition = $item.doc.definition,
                fields = $item.doc.fields,
                indexes = $item.doc.indexes,
                events = $item.doc.events,
                definition_digest = $item.doc.definition_digest
            RETURN NONE;
        };
        UPDATE $seen SET last_seen_at = $now RETURN NONE;
        COMMIT TRANSACTION;
        """,
        {"new": new, "seen": [i["id"] for i in items if str(i["id"]) in known]},
    )
    return {**result, "new": len(new)}


async def ensure_schemas(store, binding) -> None:
    """Define the Intake tables and indexes once per schema version and database, unprepared only.

    Inputs: connected store and its binding. Output: none. Effects: nothing when
    SCHEMA_READY_ENV carries a marker for this endpoint/namespace/database and this code's
    Intake digest (the Go worker ran ``setup_schemas`` first). Otherwise, on the first call for
    this endpoint/namespace/database in this process, the ledger check: the Intake DDL and its
    ``schema_migrations`` row only when this version is not yet recorded there, then the catalog
    is refreshed when anything was applied (task surrealfix: the Platform API path writes ledger
    rows too); nothing afterwards. A failure raises and is retried by the next session, so a
    database that was down at startup heals itself. The Platform API app opens a session at
    startup so the DDL has run before any request.
    """
    key = (binding.endpoint, binding.namespace, binding.database)
    if key in _SCHEMA_READY:
        return
    marker = os.environ.get(SCHEMA_READY_ENV, "")
    if marker:
        if marker_covers(marker, *key, INTAKE_SCHEMA_PART, await intake_schema_digest()):
            _SCHEMA_READY.add(key)
            return
        log.warning(
            "%s does not cover %s/%s at this code's Intake schema; running the DDL here",
            SCHEMA_READY_ENV,
            binding.namespace,
            binding.database,
        )
    from ..platform_connection import configured_platform_store

    here = (binding.namespace, binding.database)
    is_catalog = "/".join(here) == configured_platform_store()
    parts = {INTAKE_SCHEMA_PART: await schema_statements()}
    if is_catalog:
        parts[SCHEMA_CATALOG_PART] = [*CATALOG_DDL]
    applied = await _migrate(store, parts, "ensure_schemas")
    if is_catalog and any(info["applied"] for info in applied.values()):
        await write_catalog(store, await catalog_rows(store, *here), "ensure_schemas")
    _SCHEMA_READY.add(key)


async def setup_schemas(
    extra_parts: dict[str, list[str]] | None = None,
    subject: str = "platform-schema-setup",
    *,
    connection=None,
    intake: bool = True,
    catalog_connection=None,
) -> dict:
    """Apply each schema part once per version to one store, record it, and refresh the catalog.

    Inputs: further parts beyond Intake's own (``{part: [statements]}``, e.g. the chunk plan
    table); the session subject (also the ledger's ``applied_by``); ``connection``, a
    ``PlatformConnection`` for another store on the same server (``dataclasses.replace(
    platform_connection(), database="staging")`` for propria/staging), default the platform
    store; ``intake`` False to leave Intake's own tables out of that store;
    ``catalog_connection`` the login for the configured Platform Store when ``connection``'s login is scoped to
    its own database (default: ``connection`` re-pointed at the configured Platform Store). Output: ``{"ready":
    <marker>, "store": "<ns>/<db>", "parts": {part: {"digest", "applied"}}, "catalog": {"tables",
    "new"}}``; the Go worker passes ``ready`` to child steps as SCHEMA_READY_ENV. Effects: one
    connection to the store (a second to the Platform Store when the store is another one, for the
    catalog); per part (the ledger's own first) its DDL and its ``schema_migrations:[part,
    digest]`` row only when that version is not recorded (``applied`` True), nothing otherwise;
    then ``schema_catalog`` rows for every table of the store from INFO. Pick it at worker start
    (the Go step runner calls it before the first store step); ``prepare_schemas`` stays the
    in-process path of the Platform API app. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task
    surrealfix: ledger renamed and typed, catalog, second store).
    """
    from ..platform_connection import configured_platform_store, platform_connection

    if catalog_connection is not None:
        catalog_identity = (catalog_connection.namespace, catalog_connection.database)
    else:
        namespace, database = configured_platform_store().split("/", 1)
        catalog_identity = (namespace, database)
    parts = {
        **({INTAKE_SCHEMA_PART: await schema_statements()} if intake else {}),
        **(extra_parts or {}),
    }
    async with _connect(subject, connection) as (store, _fs, binding):
        is_catalog = (binding.namespace, binding.database) == catalog_identity
        if is_catalog:
            # The catalog table is defined before the tables are read, so it catalogs itself too.
            parts[SCHEMA_CATALOG_PART] = [*CATALOG_DDL]
        applied = await _migrate(store, parts, subject)
        read = await catalog_rows(store, binding.namespace, binding.database)
        if is_catalog:
            catalog = await write_catalog(store, read, subject)
        else:
            home = catalog_connection or dataclasses.replace(
                connection or platform_connection(),
                namespace=catalog_identity[0],
                database=catalog_identity[1],
            )
            async with _connect(subject, home) as (catalog_store, _cfs, _cbinding):
                catalog = await write_catalog(catalog_store, read, subject)
        _SCHEMA_READY.add((binding.endpoint, binding.namespace, binding.database))
        digests = {part: info["digest"] for part, info in applied.items()}
        marker = ready_marker(binding.endpoint, binding.namespace, binding.database, digests)
        store_name = f"{binding.namespace}/{binding.database}"
        return {"ready": marker, "store": store_name, "parts": applied, "catalog": catalog}


async def prepare_schemas() -> None:
    """Run the one-time schema DDL now (called at app startup and at worker startup).

    Inputs: none (server environment). Output: none. Effects: opens one session; raises with the
    underlying connection or DDL error when the workspace database is not reachable.
    """
    async with graph_session("intake-schema-startup"):
        pass


@asynccontextmanager
async def graph_session(subject: str):
    """Open the hosted database and filesystem for a subject; DDL at most once per process.

    Input: the caller's subject. Output: store/filesystem/binding. Effects: connection plus the
    schema DDL ``ensure_schemas`` decides on (once per process, or none when the Go worker's
    ready marker covers this store); choose for graph reads/writes.
    """
    async with _connect(subject) as (store, fs, binding):
        await ensure_schemas(store, binding)
        yield store, fs, binding


@asynccontextmanager
async def _connect(subject: str, connection=None):
    """Open the hosted platform database (or ``connection``'s) and filesystem, with no schema DDL.

    Input: the caller's subject and optionally a ``PlatformConnection`` for another store on the
    same server (default ``platform_connection()``). Output: store/filesystem/binding. Effects:
    connection, sign-in and ``INFO FOR DB`` only (which fails for a database that does not exist,
    so nothing is created); ``graph_session`` and ``setup_schemas`` decide about the DDL.
    """
    from surrealdb import AsyncSurreal
    from surrealfs import SurrealFs

    from ..platform_connection import platform_connection
    from ..projections.surrealfs_runtime import SurrealWorkspaceBinding

    if (
        not isinstance(subject, str)
        or not subject.strip()
        or len(subject) > 512
        or any(ord(c) < 32 for c in subject)
    ):
        raise ValueError("Authenticated platform subject is required")
    connection = connection or platform_connection()
    binding = SurrealWorkspaceBinding(
        connection.endpoint,
        connection.namespace,
        connection.database,
        "subject_" + hashlib.sha256(subject.encode()).hexdigest(),
        connection.username,
        connection.password,
        connection.auth_level,
    )
    async with AsyncSurreal(binding.endpoint) as db:
        await db.signin(connection.signin())
        await db.use(binding.namespace, binding.database)
        await db.query("INFO FOR DB;")
        store = ContextStore(db, database=binding.database, namespace=binding.namespace)
        yield (
            store,
            SurrealFs(db, user=binding.actor),
            binding,
        )


@activity.defn(name="synapse_project_context_activity")
async def project_context(request: dict) -> dict:
    """Project one stored generation into an immutable hosted graph payload.

    Inputs: exact source refs. Outputs: payload digest/count receipt. Effects: source reads
    and serialized SurrealFS addition; choose before independent verification.
    """
    try:
        async with graph_session(request.get("subject", "")) as (store, fs, binding):
            snapshot = await build_snapshot(store, request)
            return await publish_snapshot(fs, binding, request, snapshot)
    except (ValueError, ContextConflict) as exc:
        raise ApplicationError(str(exc), type="SynapseSelection", non_retryable=True) from None


@activity.defn(name="synapse_verify_context_activity")
async def verify_context(request: dict) -> dict:
    """Independently reopen a published derivative through a new hosted connection.

    Inputs: exact source refs. Outputs: persisted payload digest/counts. Effects: reads
    only; choose after publication and on explicit cold-reopen checks.
    """
    async with graph_session(request.get("subject", "")) as (_, fs, binding):
        _, result = await read_snapshot(fs, binding, request)
        return result
