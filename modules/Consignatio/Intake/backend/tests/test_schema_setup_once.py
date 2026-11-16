"""Schema setup once: N prepared child steps issue zero DDL; the setup applies each version once.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps). Matt, 2026-11-16 11:15, "Stop." to the
schema DDL every Python child step of the Go worker ran on each call. Each child is a fresh
process, so these tests clear the once-per-process cache before every call, as a new child would
start with it empty. Real embedded SurrealDB (``mem://``) through the real ``graph_session``; only
``_connect`` (the hosted login) is replaced.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
import pytest_asyncio

from casebible_index.investigation import synapse_activity as sa

pytestmark = pytest.mark.asyncio

ENDPOINT = "ws://store.example:8000/rpc"


def ddl_count(statements: list[str]) -> int:
    """How many DEFINE or REMOVE statements the recorded batches hold."""
    return sum(
        1
        for batch in statements
        for line in batch.split(";")
        if line.strip().upper().startswith(("DEFINE", "REMOVE"))
    )


@pytest_asyncio.fixture
async def embedded(monkeypatch):
    """Point _connect at a fresh embedded store and record every query batch sent to it."""
    from surrealdb import AsyncSurreal

    from casebible_index.context import ContextStore

    sent: list[str] = []
    async with AsyncSurreal("mem://") as db:
        await db.use("propria", "platform")
        store = ContextStore(db, database="platform", namespace="propria")
        real_query = store._query

        async def recording_query(sql, variables=None):
            sent.append(sql)
            return await real_query(sql, variables)

        async def recording_initialize():
            sent.append(sa._CONTEXT_SCHEMA)
            await db.use("propria", "platform")
            await real_query(sa._CONTEXT_SCHEMA)

        store._query = recording_query
        store.initialize_schema = recording_initialize
        binding = SimpleNamespace(
            actor="subject_test", endpoint=ENDPOINT, namespace="propria", database="platform"
        )

        @asynccontextmanager
        async def connect(subject: str):
            yield store, None, binding

        monkeypatch.setattr(sa, "_connect", connect)
        monkeypatch.delenv(sa.SCHEMA_READY_ENV, raising=False)
        sa._SCHEMA_READY.clear()
        yield SimpleNamespace(sent=sent, store=store, db=db)
    sa._SCHEMA_READY.clear()


async def child_calls(n: int) -> None:
    """Open ``graph_session`` n times as n fresh child processes would (empty cache each time)."""
    for _ in range(n):
        sa._SCHEMA_READY.clear()
        async with sa.graph_session("pkg-step-test"):
            pass


async def test_prepared_children_issue_no_ddl(embedded, monkeypatch):
    """After setup, 25 child calls carrying the setup's marker issue zero DDL."""
    result = await sa.setup_schemas({"chunk_plan": ["DEFINE TABLE IF NOT EXISTS t SCHEMALESS;"]})
    assert result["parts"]["intake"]["applied"] is True
    assert result["parts"]["chunk_plan"]["applied"] is True
    assert ddl_count(embedded.sent) > 0
    monkeypatch.setenv(sa.SCHEMA_READY_ENV, result["ready"])
    embedded.sent.clear()
    await child_calls(25)
    assert ddl_count(embedded.sent) == 0, embedded.sent


async def test_unprepared_children_still_run_ddl(embedded):
    """Control: without the marker each fresh child runs the DDL (the behaviour Matt stopped)."""
    await child_calls(3)
    per_call = ddl_count(await sa.schema_statements())
    assert per_call > 10
    assert ddl_count(embedded.sent) == 3 * per_call


async def test_marker_for_another_store_or_version_is_not_trusted(embedded, monkeypatch):
    """A marker naming another server, database or schema digest makes the child run its own DDL."""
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
        assert ddl_count(embedded.sent) > 0, marker
    monkeypatch.setenv(
        sa.SCHEMA_READY_ENV,
        sa.ready_marker("http://STORE.example:8000", "propria", "platform", {"intake": digest}),
    )
    embedded.sent.clear()
    await child_calls(1)
    assert ddl_count(embedded.sent) == 0, "the same server under http:// must be trusted"


async def test_setup_applies_each_version_once(embedded):
    """A second setup at the same code applies nothing; a changed part applies once, recorded."""
    first = await sa.setup_schemas({"chunk_plan": ["DEFINE TABLE IF NOT EXISTS t SCHEMALESS;"]})
    embedded.sent.clear()
    sa._SCHEMA_READY.clear()
    second = await sa.setup_schemas({"chunk_plan": ["DEFINE TABLE IF NOT EXISTS t SCHEMALESS;"]})
    assert second["ready"] == first["ready"]
    assert {p: v["applied"] for p, v in second["parts"].items()} == {
        "intake": False,
        "chunk_plan": False,
    }
    # Only the record table's own DEFINE runs on a repeat.
    assert ddl_count(embedded.sent) == 1, embedded.sent
    changed = await sa.setup_schemas({"chunk_plan": ["DEFINE TABLE IF NOT EXISTS t2 SCHEMALESS;"]})
    assert changed["parts"]["chunk_plan"]["applied"] is True
    assert changed["parts"]["intake"]["applied"] is False
    assert changed["ready"] != first["ready"]
    rows = (await embedded.store._query(f"SELECT part, digest FROM {sa.SCHEMA_RECORD_TABLE};"))[0]
    assert sorted(r["part"] for r in rows) == ["chunk_plan", "chunk_plan", "intake"]
    info = (await embedded.store._query("INFO FOR DB;"))[0]
    assert {"context_unit_catalog", "context_package_member", "t", "t2"} <= set(info["tables"])
