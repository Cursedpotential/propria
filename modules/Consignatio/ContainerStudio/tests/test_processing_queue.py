"""Matt's processing queue mark on an adopted package (processing_queue.py, MembershipStore, the queue routes).

> _Byline: Claude Code · Opus 5.5 · 2026-11-20 (task queuebuild; Matt 16:42-16:45)_

Real-engine tests on a throwaway embedded store (the pinned engine, as test_candidates_only.py). The queue DDL is
applied here by hand because ``connect`` never runs it (it waits for the Surreal adviser and Matt).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from propria_containerkit import processing_queue
from propria_containerkit.membership import MembershipError, MembershipStore
from propria_containerkit.sessions import SessionManager
from propria_containerkit.workspace import DOCUMENT_DDL

from test_candidates_only import _app, adopt, connected, scan

pytest.importorskip("surrealdb")
pytest.importorskip("surrealdb_embedded")


@pytest.fixture(autouse=True)
def _reset_sessions():
    """Drop shared sessions between tests so each store stays isolated."""
    SessionManager.reset()
    yield
    SessionManager.reset()


def apply_queue_ddl(ws) -> None:
    """Apply the proposal's DDL to this throwaway store only."""
    for statement in processing_queue.QUEUE_DDL:
        ws._query(statement)


def adopted_store(tmp_path, phone_files):
    """A store with one created container, one adopted package and one candidate left alone."""
    ws = connected(tmp_path)
    report = scan(ws, phone_files)
    cid = MembershipStore(ws).create({"request_key": "c1", "label": "Mine"}, actor="owner",
                                     approved_by="matt")["container_id"]
    adopted, candidate = report.packages[0].id, report.packages[1].id
    adopt(ws, cid, adopted)
    return ws, cid, adopted, candidate


def test_connect_never_applies_the_queue_ddl(tmp_path, phone_files):
    ws, _, adopted, _ = adopted_store(tmp_path, phone_files)
    try:
        assert not set(processing_queue.QUEUE_DDL) & set(DOCUMENT_DDL)
        assert processing_queue.queued_packages(ws) == {"defined": False, "packages": [], "truncated": False}
        with pytest.raises(MembershipError) as refused:
            MembershipStore(ws).queue_for_processing(adopted, actor="matt-uid", approved_by="matt")
        assert refused.value.status == 503 and refused.value.error["code"] == "queue_not_defined"
    finally:
        ws.close()


def test_matt_queues_an_adopted_package_and_a_candidate_is_refused(tmp_path, phone_files):
    ws, cid, adopted, candidate = adopted_store(tmp_path, phone_files)
    try:
        apply_queue_ddl(ws)
        store = MembershipStore(ws)
        with pytest.raises(MembershipError) as refused:
            store.queue_for_processing(adopted, actor="agent", approved_by="agent")
        assert refused.value.status == 403
        with pytest.raises(MembershipError) as refused:
            store.queue_for_processing(candidate, actor="matt-uid", approved_by="matt")
        assert refused.value.status == 404 and refused.value.error["code"] == "not_adopted"
        first = store.queue_for_processing(adopted, actor="matt-uid", approved_by="matt")
        assert first["already_queued"] is False and first["processing_queue_order"] == 1
        assert first["container_id"] == cid and first["processing_queued_by"] == "matt-uid"
        assert isinstance(first["processing_queued_at"], str) and first["processing_queued_at"]
        # A second call keeps the mark, its place and its time, so the engine's run keeps its name.
        again = store.queue_for_processing(adopted, actor="matt-uid", approved_by="matt", order=7)
        assert again["already_queued"] is True
        assert (again["processing_queue_order"], again["processing_queued_at"]) == (1, first["processing_queued_at"])
        listed = processing_queue.queued_packages(ws)
        assert listed["defined"] is True and [p["package_id"] for p in listed["packages"]] == [adopted]
        assert list(listed["packages"][0])[:2] == ["package_id", "container_id"]
        # The candidate row never carries the mark.
        assert "processing_queued_at" not in (ws._read("cs_package", candidate) or {})
        gone = store.unqueue_from_processing(adopted, actor="matt-uid", approved_by="matt")
        assert gone == {"package_id": adopted, "queued": False, "was_queued": True}
        assert processing_queue.queued_packages(ws)["packages"] == []
        audit = ws._query("SELECT VALUE kind FROM cs_audit WHERE target = $p ORDER BY at;", {"p": adopted})
        assert audit.count("processing_queue") == 2 and audit.count("processing_unqueue") == 1
    finally:
        ws.close()


def test_the_database_refuses_a_partial_mark(tmp_path, phone_files):
    ws, _, adopted, _ = adopted_store(tmp_path, phone_files)
    try:
        apply_queue_ddl(ws)
        with pytest.raises(Exception):
            ws._query("UPDATE $r SET processing_queued_at = time::now();", {"r": ws._doc_rid("package", adopted)})
        assert processing_queue.queued_packages(ws)["packages"] == []
    finally:
        ws.close()


def test_the_queue_routes_need_matt_and_the_switch_needs_the_host(tmp_path, phone_files, monkeypatch):
    monkeypatch.setenv("CS_OWNER_SUBJECTS", "matt-uid")
    app, ws, _ = _app(tmp_path, phone_files, monkeypatch)
    agent, matt = {"X-Test-Subject": "agent-1"}, {"X-Test-Subject": "matt-uid"}
    with TestClient(app) as client:
        ws.enable_documents()
        apply_queue_ddl(ws)
        assert client.post("/api/packages/x/processing-queue", headers=agent).status_code == 403
        assert client.post("/api/packages/x/processing-queue", headers=matt).status_code == 404
        assert client.delete("/api/packages/x/processing-queue", headers=agent).status_code == 403
        assert client.get("/api/processing-queue").status_code == 403
        assert client.get("/api/processing-queue", headers=agent).json() == {
            "defined": True, "packages": [], "truncated": False}
        for path in ("/api/processing-queue/schedule/enable", "/api/processing-queue/schedule/disable",
                     "/api/processing-queue/run-now"):
            assert client.post(path, headers=agent).status_code == 403, path
            assert client.post(path, headers=matt).status_code == 503, path
        assert client.get("/api/processing-queue/schedule", headers=agent).status_code == 503
