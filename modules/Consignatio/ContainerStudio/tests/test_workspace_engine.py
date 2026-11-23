# Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
"""Real-engine workspace contracts against an actual SurrealDB datastore.

Ported from the desktop 0.3.0 copy (E:/AI_Workspace/Projects/ContainerStudio, LOCAL-RUN.md,
2026-11-01) onto 0.3.2a1. They run on a throwaway embedded SurrealKV store, so they exercise
real SurrealQL rather than the fake client used by ``test_workspace.py``. That fake accepted an
upsert into the graph edge table, which is how an edge-write bug once shipped. The desktop
copy's session/lock tests are ported too (owner 2026-11-04: ``sessions.py`` comes back, beside
``workspace_lock.py`` for the cross-process lock).
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from propria_containerkit.engine import discover
from propria_containerkit.sessions import DatastoreBusy, ReentrantReadWriteLock, SessionManager
from propria_containerkit.storage import LocalStorage
from propria_containerkit.workspace import (
    TABLES,
    SurrealWorkspace,
    WorkspaceConfig,
    WorkspaceUnavailable,
)

pytest.importorskip("surrealdb")
pytest.importorskip("surrealdb_embedded")


@pytest.fixture(autouse=True)
def _reset_sessions():
    """Drop shared sessions between tests so each store stays isolated."""
    SessionManager.reset()
    yield
    SessionManager.reset()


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


def test_rescan_replaces_stale_rows_and_keeps_selections(tmp_path, phone_files):
    """A rescan drops findings and files an earlier scan proposed; a kept package stays kept (fix 2026-11-05)."""
    report = discover(LocalStorage(phone_files), provider="phone")
    container = report.containers[0]
    with workspace(tmp_path) as ws:
        ws.save_report(report)
        package_id = ws.list_packages()[0]["unit_id"]
        ws.triage([package_id], "keep")
        ws._query("CREATE cs_finding:stale SET container_id = $c, code = 'no_thread_anchor';", {"c": container.id})
        ws._query("CREATE cs_occurrence:stale SET container_id = $c, role = 'container_source', path = 'gone.txt', uri = 'file:///gone.txt';",
                  {"c": container.id})
        ws.save_report(report)
        assert not ws._query("SELECT * FROM cs_finding WHERE code = 'no_thread_anchor';")
        assert "gone.txt" not in [m["path"] for m in ws.container_files(container.id)["payload"]["members"]]
        assert ws.get_package(package_id)["selection"] == "keep"


def test_container_files_lists_only_the_containers_own_files(tmp_path, phone_files):
    """The container file viewer gets every physical file once, not the package member rows."""
    report = discover(LocalStorage(phone_files), provider="phone", keep=["+19062044529"])
    with workspace(tmp_path) as ws:
        ws.save_report(report)
        container = report.containers[0]
        files = ws.container_files(container.id)
        paths = [m["path"] for m in files["payload"]["members"]]
        assert sorted(paths) == sorted(container.members) and not files["truncated"]
        assert all(m["uri"] for m in files["payload"]["members"])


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


def test_triage_persists_in_the_candidate_table(tmp_path, phone_files):
    """Triage writes readable candidate rows on the real engine; the legacy platform staging is gone (2026-11-11)."""
    report = discover(LocalStorage(phone_files), provider="phone", keep=["+19062044529"])
    with workspace(tmp_path) as ws:
        ws.save_report(report)
        package = ws.list_packages()[0]
        assert package["selection"] == "keep"
        assert ws.triage([package["unit_id"]], "exclude")["changed_count"] == 1
        assert ws.get_package(package["unit_id"])["selection"] == "exclude"
        ws.triage([package["unit_id"]], "keep")

        assert ws.get_package(package["unit_id"])["selection"] == "keep"
        assert not hasattr(ws, "stage_for_platform") and not hasattr(ws, "list_outbox")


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


def test_embedded_session_is_shared_not_duplicated(tmp_path):
    """A second workspace on the same embedded store reuses one session and one lock (desktop sessions.py)."""
    first = workspace(tmp_path).connect()
    second = workspace(tmp_path).connect()
    try:
        assert first._lease is not None and second._lease is not None
        assert first._lease.client is second._lease.client, "embedded must not open twice"
        assert first._session_lock() is second._session_lock(), "one datastore, one lock"
        assert first.runtime_status()["embedded_process_lock"] is True
    finally:
        first.close()
        second.close()
    # The last close frees the store for the next owner.
    with workspace(tmp_path) as again:
        assert again.list_containers() == []


def test_datastore_busy_is_reported_clearly(tmp_path, monkeypatch):
    """A file-lock collision surfaces as guidance, not a raw IO error."""
    from propria_containerkit import async_transport

    def explode(self):
        raise RuntimeError("Failed to create datastore: IO error: The process cannot access the file "
                           "because another process has locked a portion of the file. (os error 33)")

    monkeypatch.setattr(async_transport.AsyncSurrealBridge, "connect", explode)
    with pytest.raises(WorkspaceUnavailable) as excinfo:
        workspace(tmp_path).connect()
    assert "locked by another process" in str(excinfo.value)
    assert isinstance(excinfo.value.__cause__, DatastoreBusy)


def test_read_write_lock_allows_concurrent_readers():
    lock = ReentrantReadWriteLock()
    overlaps = []
    barrier = threading.Barrier(4)

    def reader():
        with lock.reading():
            barrier.wait(timeout=5)
            overlaps.append(threading.get_ident())

    threads = [threading.Thread(target=reader) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
    assert len(overlaps) == 4, "four readers should hold the lock simultaneously"


def test_write_lock_excludes_readers():
    lock = ReentrantReadWriteLock()
    observed = []
    holding = threading.Event()
    release = threading.Event()

    def writer():
        with lock.writing():
            holding.set()
            release.wait(timeout=5)

    def reader():
        holding.wait(timeout=5)
        with lock.reading():
            observed.append("read")

    w = threading.Thread(target=writer)
    r = threading.Thread(target=reader)
    w.start()
    r.start()
    holding.wait(timeout=5)
    assert observed == [], "reader must wait for the writer"
    release.set()
    w.join(timeout=10)
    r.join(timeout=10)
    assert observed == ["read"]


def test_read_inside_write_is_reentrant():
    """Compound writes call the primitive read helpers while holding the lock."""
    lock = ReentrantReadWriteLock()
    with lock.writing(), lock.reading(), lock.writing():
        pass


def test_sms_summary_is_saved_on_the_candidate_and_survives_a_rescan(tmp_path, phone_files):
    """The Go SBV summary lands on its candidate package, a rescan keeps it, a stale or foreign one is refused.

    Claude Code · Opus 5.5 · 2026-11-23 (task sbvsummary).
    """
    report = discover(LocalStorage(phone_files), provider="phone")
    package = report.packages[0]
    path = package.members[0].path
    size = next(r.size for r in report.inventory if r.path == path)
    entry = {"source": {"source_ref": "b2://bucket/" + path, "byte_length": size},
             "summary": {"kinds": {"sms": 3, "mms": 1, "call": 2}, "records_seen": 6, "people": []}}
    with workspace(tmp_path) as ws:
        ws.save_report(report)
        outcome = ws.save_sms_summary(package.id, path, entry)
        assert outcome["summaries"] == 1
        row = ws.get_package(package.id)
        assert row["sms_summaries"][0]["path"] == path and row["message_count"] == 4
        ws.save_sms_summary(package.id, path, entry)  # a repeat replaces, never appends
        assert len(ws.get_package(package.id)["sms_summaries"]) == 1
        ws.save_report(report)
        kept = ws.get_package(package.id)
        assert kept["sms_summaries"][0]["summary"]["records_seen"] == 6 and kept["message_count"] == 4
        with pytest.raises(ValueError):
            ws.save_sms_summary(package.id, "not/a/member.xml", entry)
        with pytest.raises(KeyError):
            ws.save_sms_summary("pkg_missing", path, entry)
        # A file whose size changed since the summary was read loses the summary at the next scan.
        stale = dict(entry, source={"source_ref": "b2://bucket/" + path, "byte_length": size + 1})
        ws.save_sms_summary(package.id, path, stale)
        ws.save_report(report)
        assert not ws.get_package(package.id).get("sms_summaries")
