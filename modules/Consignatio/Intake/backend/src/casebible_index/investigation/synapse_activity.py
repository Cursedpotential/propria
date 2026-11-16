"""Bind Synapse projection/readback Activities to the existing Superindex worker.

Inputs: authenticated source references. Outputs: bounded persisted-payload receipts.
Effects: hosted reads and immutable SurrealFS writes; Go owns orchestration.

Also the one home of the platform store session (``graph_session``) and its schema setup:
``setup_schemas`` (run once per schema version by the Go worker) and ``ensure_schemas`` (skipped
in the child steps the worker prepared).
Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps: schema setup once).
"""

import hashlib
import logging
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.store import _SCHEMA as _CONTEXT_SCHEMA
from ..context.store import ContextConflict, ContextStore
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
# The table that records which schema version was applied to a database (one row per part).
SCHEMA_RECORD_TABLE = "platform_schema_setup"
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


async def ensure_schemas(store, binding) -> None:
    """Define every Intake table and index once per database per process; never in a prepared step.

    Inputs: connected store and its binding. Output: none. Effects: nothing when
    SCHEMA_READY_ENV carries a marker for this endpoint/namespace/database and this code's
    Intake digest (the Go worker ran ``setup_schemas`` first). Otherwise additive DDL on the
    first call for this endpoint/namespace/database and nothing afterwards; a failure raises
    and is retried by the next session, so a database that was down at startup heals itself.
    The Platform API app opens a session at startup so the DDL has run before any request.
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
    await _apply_schemas(store)
    _SCHEMA_READY.add(key)


async def setup_schemas(
    extra_parts: dict[str, list[str]] | None = None, subject: str = "platform-schema-setup"
) -> dict:
    """Apply each schema part once per schema version to the platform store and record it.

    Inputs: further parts beyond Intake's own (``{part: [statements]}``, e.g. the chunk plan
    table) and the session subject. Output: ``{"ready": <marker>, "store": "<ns>/<db>",
    "parts": {part: {"digest", "applied"}}}``; the Go worker passes ``ready`` to child steps as
    SCHEMA_READY_ENV. Effects: one connection; ``DEFINE TABLE IF NOT EXISTS
    platform_schema_setup``; for each part whose ``<part>-<digest>`` row is missing, its DDL and
    then that row (``applied`` True); a part already recorded at the same digest runs no DDL
    (``applied`` False). Changing any statement changes the digest, so the new DDL runs once on
    the next setup. Pick it at worker start (the Go step runner calls it before the first store
    step); ``prepare_schemas`` stays the in-process path of the Platform API app.
    """
    from surrealdb import RecordID

    parts = {INTAKE_SCHEMA_PART: await schema_statements(), **(extra_parts or {})}
    applied: dict[str, dict] = {}
    async with _connect(subject) as (store, _fs, binding):
        await store._query(f"DEFINE TABLE IF NOT EXISTS {SCHEMA_RECORD_TABLE} SCHEMALESS;")
        for part, statements in parts.items():
            digest = schema_digest(statements)
            record = RecordID(SCHEMA_RECORD_TABLE, f"{part}-{digest}")
            found = (await store._query("SELECT * FROM ONLY $id;", {"id": record}))[0]
            if found:
                applied[part] = {"digest": digest, "applied": False}
                continue
            if part == INTAKE_SCHEMA_PART:
                await _apply_schemas(store)
            else:
                for statement in statements:
                    await store._query(statement)
            row = {
                "part": part,
                "digest": digest,
                "statements": len(statements),
                "applied_at": datetime.now(UTC).isoformat(),
                "applied_by": subject,
            }
            await store._query("UPSERT $id CONTENT $row;", {"id": record, "row": row})
            applied[part] = {"digest": digest, "applied": True}
        _SCHEMA_READY.add((binding.endpoint, binding.namespace, binding.database))
        digests = {part: info["digest"] for part, info in applied.items()}
        marker = ready_marker(binding.endpoint, binding.namespace, binding.database, digests)
        store_name = f"{binding.namespace}/{binding.database}"
        return {"ready": marker, "store": store_name, "parts": applied}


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
async def _connect(subject: str):
    """Open the hosted platform database and filesystem for a subject, with no schema DDL.

    Input: the caller's subject. Output: store/filesystem/binding. Effects: connection, sign-in
    and ``INFO FOR DB`` only; ``graph_session`` and ``setup_schemas`` decide about the DDL.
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
    connection = platform_connection()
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
