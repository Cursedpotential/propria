"""Bind Synapse projection/readback Activities to the existing Superindex worker.

Inputs: authenticated source references. Outputs: bounded persisted-payload receipts.
Effects: hosted reads and immutable SurrealFS writes; Go owns orchestration.
"""

from contextlib import asynccontextmanager

from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.store import ContextConflict, ContextStore
from .synapse import build_snapshot, publish_snapshot, read_snapshot

_SCHEMA_READY: set[tuple[str, str, str]] = set()


async def ensure_schemas(store, binding) -> None:
    """Define every Intake table and index once per database per process.

    Inputs: connected store and its binding. Output: none. Effects: additive DDL on the first
    call for this endpoint/namespace/database, nothing afterwards; a failure raises and is
    retried by the next session, so a database that was down at startup heals itself. The app
    and the Python worker both open a session at startup so the DDL has run before any request.
    """
    key = (binding.endpoint, binding.namespace, binding.database)
    if key in _SCHEMA_READY:
        return
    from .container_catalog import ensure_schema

    await store.initialize_schema()
    await ensure_schema(store)
    await store._query("DEFINE TABLE IF NOT EXISTS context_stream_receipt SCHEMALESS;")
    await store._query("""
        DEFINE TABLE IF NOT EXISTS context_source_annotation SCHEMALESS;
        DEFINE INDEX IF NOT EXISTS source_annotation_revision ON context_source_annotation
            FIELDS source_key, revision UNIQUE;
    """)
    _SCHEMA_READY.add(key)


async def prepare_schemas() -> None:
    """Run the one-time schema DDL now (called at app startup and at worker startup).

    Inputs: none (server environment). Output: none. Effects: opens one session; raises with the
    underlying connection or DDL error when the workspace database is not reachable.
    """
    async with graph_session("intake-schema-startup"):
        pass


@asynccontextmanager
async def graph_session(subject: str):
    """Open the hosted database and filesystem for a subject; DDL runs only the first time.

    Input: the caller's subject. Output: store/filesystem/binding. Effects: connection plus the
    once-per-process schema DDL (see ensure_schemas); choose for graph reads/writes.
    """
    import hashlib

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
        await ensure_schemas(store, binding)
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
