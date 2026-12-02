"""Schema setup once: prepared child steps issue zero DDL; each version applies once, recorded.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps). Matt, 2026-11-16 11:15, "Stop." to the
schema DDL every Python child step of the Go worker ran on each call. Each child is a fresh
process, so these tests clear the once-per-process cache before every call, as a new child would
start with it empty. Real embedded SurrealDB (``mem://``) through the real ``graph_session``; only
``_connect`` (the hosted login) is replaced.

Task surrealfix (Claude Code · Opus 5.5 · 2026-11-16; Surreal advisor review, Matt 16:48 approved
the names): the ledger is ``schema_migrations`` (SCHEMAFULL, ``[part, digest]`` IDs, typed
``applied_at``, the applied statements, the driver's engine version); the Platform API path
(``ensure_schemas`` without a marker) reads and writes the same ledger; ``schema_catalog`` is
generated from INFO; ``setup_schemas`` takes a second store (propria/staging).
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime
from types import SimpleNamespace

import pytest
import pytest_asyncio

from casebible_index.investigation import synapse_activity as sa
from casebible_index.platform_connection import PlatformConnection

pytestmark = pytest.mark.asyncio

ENDPOINT = "ws://store.example:8000/rpc"
LEDGER_SELECT = "SELECT id FROM ONLY $id;"


def ddl_count(statements: list[str]) -> int:
    """How many DEFINE or REMOVE statements the recorded batches hold."""
    return sum(
        1
        for batch in statements
        for line in batch.split(";")
        if line.strip().upper().startswith(("DEFINE", "REMOVE"))
    )


def recording(store, sent: list[str]):
    """Wrap a store's query and schema calls so every batch it is sent is recorded."""
    real_query = store._query
    db = store._db

    async def recording_query(sql, variables=None):
        sent.append(sql)
        return await real_query(sql, variables)

    async def recording_initialize():
        sent.append(sa._CONTEXT_SCHEMA)
        await db.use(store.namespace, store.database)
        await real_query(sa._CONTEXT_SCHEMA)

    store._query = recording_query
    store.initialize_schema = recording_initialize
    return store


@pytest_asyncio.fixture
async def embedded(monkeypatch):
    """Point _connect at fresh embedded platform and staging stores; record their queries."""
    from surrealdb import AsyncSurreal

    from casebible_index.context import ContextStore

    sent: list[str] = []
    staging_sent: list[str] = []
    async with AsyncSurreal("mem://") as db, AsyncSurreal("mem://") as other:
        await db.use("propria", "platform")
        await other.use("propria", "staging")
        store = recording(ContextStore(db, database="platform", namespace="propria"), sent)
        staging = recording(
            ContextStore(other, database="staging", namespace="propria"), staging_sent
        )
        binding = SimpleNamespace(
            actor="subject_test", endpoint=ENDPOINT, namespace="propria", database="platform"
        )
        staging_binding = SimpleNamespace(
            actor="subject_test", endpoint=ENDPOINT, namespace="propria", database="staging"
        )

        @asynccontextmanager
        async def connect(subject: str, connection=None):
            if connection is not None and connection.database == "staging":
                yield staging, None, staging_binding
            else:
                yield store, None, binding

        monkeypatch.setattr(sa, "_connect", connect)
        monkeypatch.setenv("PLATFORM_STORE", f"{binding.namespace}/{binding.database}")
        monkeypatch.delenv(sa.SCHEMA_READY_ENV, raising=False)
        sa._SCHEMA_READY.clear()
        yield SimpleNamespace(
            sent=sent, store=store, db=db, staging=staging, staging_sent=staging_sent
        )
    sa._SCHEMA_READY.clear()


async def child_calls(n: int) -> None:
    """Open ``graph_session`` n times as n fresh child processes would (empty cache each time)."""
    for _ in range(n):
        sa._SCHEMA_READY.clear()
        async with sa.graph_session("pkg-step-test"):
            pass


async def test_prepared_children_issue_no_ddl(embedded, monkeypatch):
    """After setup, 25 child calls carrying the setup's marker issue no query at all."""
    result = await sa.setup_schemas({"chunk_plan": ["DEFINE TABLE IF NOT EXISTS t SCHEMALESS;"]})
    assert result["parts"]["intake"]["applied"] is True
    assert result["parts"]["chunk_plan"]["applied"] is True
    assert ddl_count(embedded.sent) > 0
    monkeypatch.setenv(sa.SCHEMA_READY_ENV, result["ready"])
    embedded.sent.clear()
    await child_calls(25)
    assert embedded.sent == []


async def test_unprepared_children_apply_once_through_the_ledger(embedded):
    """No marker (Platform API path): the first child applies and records; later ones only read."""
    await child_calls(1)
    first = ddl_count(embedded.sent)
    intake = ddl_count(await sa.schema_statements())
    assert intake > 10
    assert first == len(sa.LEDGER_DDL) + intake + len(sa.CATALOG_DDL)
    embedded.sent.clear()
    await child_calls(3)
    assert ddl_count(embedded.sent) == 0, embedded.sent
    rows = (await embedded.store._query("SELECT part, applied_by FROM schema_migrations;"))[0]
    assert {(r["part"], r["applied_by"]) for r in rows} == {
        ("schema_migrations", "ensure_schemas"),
        ("intake", "ensure_schemas"),
        ("schema_catalog", "ensure_schemas"),
    }


async def test_marker_for_another_store_or_version_is_not_trusted(embedded, monkeypatch):
    """A marker for another server, database or digest makes the child check the ledger itself."""
    digest = await sa.intake_schema_digest()
    for marker in (
        sa.ready_marker("ws://other:8000/rpc", "propria", "platform", {"intake": digest}),
        sa.ready_marker(ENDPOINT, "propria", "elsewhere", {"intake": digest}),
        sa.ready_marker(ENDPOINT, "propria", "platform", {"intake": "0" * 24}),
        "garbage",
    ):
        monkeypatch.setenv(sa.SCHEMA_READY_ENV, marker)
        embedded.sent.clear()
        await child_calls(1)
        assert LEDGER_SELECT in embedded.sent, marker
    monkeypatch.setenv(
        sa.SCHEMA_READY_ENV,
        sa.ready_marker("http://STORE.example:8000", "propria", "platform", {"intake": digest}),
    )
    embedded.sent.clear()
    await child_calls(1)
    assert embedded.sent == [], "the same server under http:// must be trusted"


async def test_setup_applies_each_version_once(embedded):
    """A repeat applies nothing; a changed part applies once and is recorded with its text."""
    first = await sa.setup_schemas({"chunk_plan": ["DEFINE TABLE IF NOT EXISTS t SCHEMALESS;"]})
    embedded.sent.clear()
    sa._SCHEMA_READY.clear()
    second = await sa.setup_schemas({"chunk_plan": ["DEFINE TABLE IF NOT EXISTS t SCHEMALESS;"]})
    assert second["ready"] == first["ready"]
    assert {p: v["applied"] for p, v in second["parts"].items()} == {
        "schema_migrations": False,
        "intake": False,
        "chunk_plan": False,
        "schema_catalog": False,
    }
    assert ddl_count(embedded.sent) == 0, embedded.sent
    changed = await sa.setup_schemas({"chunk_plan": ["DEFINE TABLE IF NOT EXISTS t2 SCHEMALESS;"]})
    assert changed["parts"]["chunk_plan"]["applied"] is True
    assert changed["parts"]["intake"]["applied"] is False
    assert changed["ready"] != first["ready"]
    rows = (await embedded.store._query("SELECT * FROM schema_migrations;"))[0]
    assert sorted(r["part"] for r in rows) == [
        "chunk_plan",
        "chunk_plan",
        "intake",
        "schema_catalog",
        "schema_migrations",
    ]
    plan_row = next(
        r
        for r in rows
        if r["part"] == "chunk_plan" and r["digest"] == changed["parts"]["chunk_plan"]["digest"]
    )
    assert plan_row["statements"] == ["DEFINE TABLE IF NOT EXISTS t2 SCHEMALESS;"]
    assert plan_row["applied_by"] == "platform-schema-setup"
    assert isinstance(plan_row["applied_at"], datetime)
    assert plan_row["engine_version"]
    assert list(plan_row["id"].id) == ["chunk_plan", plan_row["digest"]]
    info = (await embedded.store._query("INFO FOR DB;"))[0]
    assert {"context_unit_catalog", "context_package_member", "t", "t2"} <= set(info["tables"])
    assert {"schema_migrations", "schema_catalog"} <= set(info["tables"])


async def test_ledger_refuses_an_untyped_row(embedded):
    """The ledger is SCHEMAFULL and typed: a string applied_at or a statement count is refused."""
    await sa.setup_schemas()
    from casebible_index.context import ContextStoreError

    with pytest.raises(ContextStoreError):
        await embedded.store._query(
            "CREATE schema_migrations:['x', 'y'] CONTENT { part: 'x', digest: 'y', "
            "applied_by: 'a', engine_version: 'e', statements: 3 };"
        )


async def test_catalog_is_generated_from_info_and_versions_changed_tables(embedded):
    """Every table gets a catalog row; a repeat moves last_seen_at; a new definition adds a row."""
    first = await sa.setup_schemas({"chunk_plan": ["DEFINE TABLE IF NOT EXISTS t SCHEMALESS;"]})
    tables = set(((await embedded.store._query("INFO FOR DB;"))[0])["tables"])
    rows = (await embedded.store._query("SELECT * FROM schema_catalog;"))[0]
    assert {r["table_name"] for r in rows} == tables
    assert first["catalog"]["tables"] == first["catalog"]["new"] == len(tables)
    assert first["catalog"]["skipped"] == [] and first["catalog"]["run_at"]
    row = next(r for r in rows if r["table_name"] == "schema_migrations")
    assert row["namespace"] == "propria" and row["database"] == "platform"
    assert set(row["fields"]) >= {"part", "digest", "applied_at", "statements"}
    assert "schema_migrations_part" in row["indexes"]
    assert list(row["id"].id) == [
        "propria",
        "platform",
        "schema_migrations",
        row["definition_digest"],
    ]
    sa._SCHEMA_READY.clear()
    again = await sa.setup_schemas({"chunk_plan": ["DEFINE TABLE IF NOT EXISTS t SCHEMALESS;"]})
    assert (again["catalog"]["tables"], again["catalog"]["new"]) == (len(tables), 0)
    moved = (await embedded.store._query("SELECT * FROM ONLY $id;", {"id": row["id"]}))[0]
    assert (
        moved["first_seen_at"] == row["first_seen_at"]
        and moved["last_seen_at"] > row["last_seen_at"]
    )
    sa._SCHEMA_READY.clear()
    grown = await sa.setup_schemas(
        {
            "chunk_plan": [
                "DEFINE TABLE IF NOT EXISTS t SCHEMALESS;",
                "DEFINE FIELD OVERWRITE a ON t TYPE string;",
            ]
        }
    )
    assert grown["catalog"]["new"] == 1
    versions = (
        await embedded.store._query(
            "SELECT definition_digest FROM schema_catalog WHERE table_name = 't';"
        )
    )[0]
    assert len(versions) == 2, "the older definition stays as history"


async def test_second_store_gets_its_own_ledger_and_platform_holds_the_catalog(embedded):
    """setup_schemas on propria/staging: its own ledger, its catalog rows in propria/platform."""
    staging = PlatformConnection(ENDPOINT, "user", "secret", "root", "propria", "staging")
    result = await sa.setup_schemas(
        {"staging_part": ["DEFINE TABLE IF NOT EXISTS staged SCHEMALESS;"]},
        connection=staging,
        intake=False,
    )
    assert result["store"] == "propria/staging"
    assert set(result["parts"]) == {"schema_migrations", "staging_part"}
    staged = (await embedded.staging._query("SELECT part FROM schema_migrations;"))[0]
    assert {r["part"] for r in staged} == {"schema_migrations", "staging_part"}
    staging_info = (await embedded.staging._query("INFO FOR DB;"))[0]
    assert "schema_catalog" not in staging_info["tables"], (
        "the catalog lives in propria/platform only"
    )
    catalog = (
        await embedded.store._query(
            "SELECT table_name FROM schema_catalog WHERE database = 'staging';"
        )
    )[0]
    assert {r["table_name"] for r in catalog} == {"schema_migrations", "staged"}


async def test_a_table_the_catalog_cannot_name_is_reported_not_dropped(embedded):
    """A table whose name is not a plain identifier is listed in ``skipped`` (no silent caps)."""
    result = await sa.setup_schemas({"odd": ["DEFINE TABLE IF NOT EXISTS `odd-name` SCHEMALESS;"]})
    assert result["catalog"]["skipped"] == ["odd-name"]
    names = (await embedded.store._query("SELECT VALUE table_name FROM schema_catalog;"))[0]
    assert "odd-name" not in names and "schema_catalog" in names


async def test_only_a_missing_ledger_table_reads_as_not_recorded():
    """Any other store error (connection, login, another table) must raise, not rerun DDL."""
    assert sa._ledger_missing(RuntimeError("The table 'schema_migrations' does not exist"))
    assert not sa._ledger_missing(RuntimeError("The table 'other' does not exist"))
    assert not sa._ledger_missing(RuntimeError("connection refused"))
    assert not sa._ledger_missing(RuntimeError("There was a problem with authentication"))
