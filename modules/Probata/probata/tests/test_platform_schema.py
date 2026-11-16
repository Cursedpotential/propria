"""The chunk plan's part of schema setup once: a prepared child step defines no table.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps; Matt 11:15 "Stop." to per-call schema DDL). The marker is
what the Go worker's ``platform_schema_setup_activity`` returns (Intake ``setup_schemas``); the Intake side is
tested in modules/Consignatio/Intake/backend/tests/test_schema_setup_once.py.
"""

from __future__ import annotations

from casebible_index.investigation.synapse_activity import ready_marker, schema_digest

from server.temporal.package_chunk_plan_activities import SCHEMA_PART, TABLE_DDL, PlanStore, schema_prepared

URL = "http://surreal-case:8000"


class _Client:
    """Counts the statements a PlanStore sends."""

    def __init__(self) -> None:
        self.sent: list[str] = []

    def query(self, sql: str, variables: dict | None = None) -> _Client:
        self.sent.append(sql)
        return self

    def execute(self) -> None:
        return None


def _marker(store: str = "propria/platform", digest: str | None = None, url: str = "ws://surreal-case:8000/rpc") -> str:
    namespace, database = store.split("/")
    return ready_marker(
        url, namespace, database, {"intake": "x" * 24, SCHEMA_PART: digest or schema_digest(list(TABLE_DDL))}
    )


def test_prepared_store_runs_no_ddl_across_many_calls() -> None:
    """Twenty prepared chunk-plan calls send no DEFINE; an unprepared one sends exactly its table statements."""
    env = {"PROPRIA_SCHEMA_READY": _marker(), "PROPRIA_PLATFORM_SURREAL_URL": URL}
    client = _Client()
    for _ in range(20):
        PlanStore(client).initialize(prepared=schema_prepared("propria/platform", env))
    assert client.sent == []
    PlanStore(client).initialize(prepared=schema_prepared("propria/platform", {"PROPRIA_PLATFORM_SURREAL_URL": URL}))
    assert client.sent == list(TABLE_DDL)


def test_marker_must_name_this_store_server_and_digest() -> None:
    """Another database, server or table digest is not trusted."""
    assert schema_prepared("propria/platform", {"PROPRIA_SCHEMA_READY": _marker(), "PROPRIA_PLATFORM_SURREAL_URL": URL})
    for marker, store in (
        (_marker("propria/other"), "propria/platform"),
        (_marker(), "propria/other"),
        (_marker(digest="0" * 24), "propria/platform"),
        (_marker(url="ws://elsewhere:8000/rpc"), "propria/platform"),
    ):
        assert not schema_prepared(store, {"PROPRIA_SCHEMA_READY": marker, "PROPRIA_PLATFORM_SURREAL_URL": URL})
