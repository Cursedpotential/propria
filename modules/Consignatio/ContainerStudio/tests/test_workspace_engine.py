"""Real-engine workspace contracts against an actual SurrealDB datastore.

Ported from the desktop 0.3.0 copy (E:/AI_Workspace/Projects/ContainerStudio, LOCAL-RUN.md,
2026-11-01) onto 0.3.2a1. They run on a throwaway embedded SurrealKV store, so they exercise
real SurrealQL rather than the fake client used by ``test_workspace.py``. That fake accepted an
upsert into the graph edge table, which is how an edge-write bug once shipped. The desktop
copy's session/lock tests are not ported: 0.3.2a1 replaced ``sessions.py`` with one workspace
owner per process and ``workspace_lock.py``, which has its own tests.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from propria_containerkit.engine import discover
from propria_containerkit.storage import LocalStorage
from propria_containerkit.workspace import (
    TABLES,
    SurrealWorkspace,
    WorkspaceConfig,
    WorkspaceUnavailable,
)

pytest.importorskip("surrealdb")
pytest.importorskip("surrealdb_embedded")


def workspace(tmp_path: Path, name: str = "db") -> SurrealWorkspace:
    """A workspace on a fresh embedded store under the test's temporary folder."""
    data = tmp_path / name
    return SurrealWorkspace(
        WorkspaceConfig(
            url="surrealkv://" + (data / "surrealkv").as_posix(),
            data_dir=data,
            namespace="studio_test",
            database="workspace",
        )
    )


def test_graph_edge_is_a_real_relation(tmp_path, phone_files):
    """cs_edge must be a native relation table whose rows traverse."""
    report = discover(LocalStorage(phone_files), provider="phone", keep=["+19062044529"])
    with workspace(tmp_path) as ws:
        outcome = ws.save_report(report)
        assert outcome["saved"]["containers"] == 1
        assert outcome["saved"]["edges"] > 0
        assert "TYPE RELATION" in ws._query("INFO FOR DB;")["tables"]["cs_edge"]
        edges = ws._query("SELECT * FROM cs_edge;")
        assert edges and all(e["relation"] for e in edges)
        traversed = ws._query("SELECT ->cs_edge->cs_occurrence AS occurrences FROM cs_container LIMIT 1;")
        assert traversed and traversed[0].get("occurrences")
        stored = ws._query("SELECT count() AS n FROM cs_occurrence GROUP ALL;")
        assert stored[0]["n"] == outcome["saved"]["occurrences"]  # batched upserts land every row


def test_rescan_does_not_duplicate_edges(tmp_path, phone_files):
    """A stable edge id keeps repeat scans idempotent."""
    report = discover(LocalStorage(phone_files), provider="phone", keep=["+19062044529"])
    with workspace(tmp_path) as ws:
        ws.save_report(report)
        first = len(ws._query("SELECT * FROM cs_edge;"))
        ws.save_report(report)
        assert len(ws._query("SELECT * FROM cs_edge;")) == first


def test_schema_bootstrap_defines_every_table(tmp_path):
    """SurrealDB 3 raises NotFoundError on SELECT of an undefined table."""
    with workspace(tmp_path) as ws:
        for name in TABLES:
            assert isinstance(ws._list(name), list), name


def test_bootstrap_repairs_an_empty_mistyped_edge_table(tmp_path):
    """DEFINE ... IF NOT EXISTS cannot fix a wrong type; an empty table is rebuilt."""
    with workspace(tmp_path) as ws:
        ws._query("REMOVE TABLE cs_edge;")
        ws._query("DEFINE TABLE cs_edge TYPE ANY SCHEMALESS;")
        assert "TYPE RELATION" not in ws._query("INFO FOR DB;")["tables"]["cs_edge"]
    with workspace(tmp_path) as repaired:
        assert "TYPE RELATION" in repaired._query("INFO FOR DB;")["tables"]["cs_edge"]


def test_bootstrap_refuses_to_drop_mistyped_edges(tmp_path):
    """Existing edge rows are never discarded by a repair."""
    with workspace(tmp_path) as ws:
        ws._query("REMOVE TABLE cs_edge;")
        ws._query("DEFINE TABLE cs_edge TYPE ANY SCHEMALESS;")
        ws._query("CREATE cs_edge:stale SET relation = 'STALE', unit_id = 'stale';")
    with pytest.raises(WorkspaceUnavailable, match="not a relation table"):
        workspace(tmp_path).connect()


def test_triage_and_platform_stage_persist(tmp_path, phone_files):
    """Triage and platform staging write readable rows on the real engine."""
    report = discover(LocalStorage(phone_files), provider="phone", keep=["+19062044529"])
    with workspace(tmp_path) as ws:
        ws.save_report(report)
        package = ws.list_packages()[0]
        assert package["selection"] == "keep"
        assert ws.triage([package["unit_id"]], "exclude")["changed_count"] == 1
        assert ws.get_package(package["unit_id"])["selection"] == "exclude"
        ws.triage([package["unit_id"]], "keep")

        container_id = ws.list_containers()[0]["unit_id"]
        assert ws.stage_for_platform(container_id)["state"] == "pending"
        assert ws.stage_for_platform(container_id)["idempotent"] is True
        row = ws.list_outbox()[0]
        with pytest.raises(ValueError):
            ws.acknowledge_outbox(row["outbox_id"], {"platform_record_id": "x"})
        acked = ws.acknowledge_outbox(
            row["outbox_id"], {"bundle_hash": row["bundle_hash"], "platform_record_id": "platform-1"}
        )
        assert acked["state"] == "acknowledged"
        assert ws.get_outbox(row["outbox_id"])["state"] == "acknowledged"


def test_merged_container_keeps_old_links_working(tmp_path, phone_files):
    """Deleting a duplicate with merged_into leaves an alias; an unknown ID says it no longer exists."""
    import pytest as _pytest
    report = discover(LocalStorage(phone_files), provider="phone", source_id="a")
    other = discover(LocalStorage(phone_files), provider="phone", source_id="b")
    with workspace(tmp_path) as ws:
        ws.save_report(report)
        ws.save_report(other)
        old, new = report.containers[0].id, other.containers[0].id
        assert old != new
        removed = ws.delete_container(old, merged_into=new, reason="test")
        assert removed["occurrences"] > 0 and ws.get_container(old) is None
        assert not ws._query("SELECT * FROM cs_package WHERE container_id = $c;", {"c": old})
        view = ws.container_view(old)
        assert view["container"]["unit_id"] == new and view["merged_from"] == old
        with _pytest.raises(KeyError, match="no longer exists"):
            ws.container_view("ctr_missing")


def test_delete_container_removes_its_edges(tmp_path, phone_files):
    """delete_container leaves no edge pointing into or out of the removed container's records."""
    report = discover(LocalStorage(phone_files), provider="phone", source_id="a")
    with workspace(tmp_path) as ws:
        ws.save_report(report)
        before = len(ws._query("SELECT * FROM cs_edge;"))
        assert before > 0
        for c in report.containers:
            ws.delete_container(c.id)
        assert ws._query("SELECT * FROM cs_edge;") == []
        assert ws._query("SELECT * FROM cs_occurrence;") == []
