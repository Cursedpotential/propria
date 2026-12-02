"""/v1/sms/* route contract for SurrealDB reads, B2 reads and the copy workflow.

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C).
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.api import sms_routes
from server.api.errors import register_error_shape
from server.api.sms_routes import NAMES, register_sms_routes
from server.temporal_bridge import BridgeError

RUN = "run_0123456789ab"
ATTACHMENT = {"index": 3, "file_name": "x – 1.jpg", "mime_type": "image/jpeg", "byte_count": 3, "message_index": 7,
              "link": "ctr_1:/pkg/attachments/run_0123456789ab/3_x.jpg"}


def _client(monkeypatch, calls: list) -> TestClient:
    async def sql(query: str):
        calls.append(("sql", query))
        if "FROM run WHERE" in query:
            return [[{"run_id": RUN, "status": "completed"}]] if RUN in query else [[]]
        if "_import_attachments" in query:
            return [[ATTACHMENT]]
        return [[{"idx": 1}, {"idx": 2}]]

    async def execute(name, argument, workflow_id, *, timeout, env=None, args=()):
        calls.append((name, argument, args))
        if argument == "unknown":
            raise BridgeError("failed", "not found", NAMES["not_found_type"])
        if name == NAMES["start_workflow"]:
            return {"run_id": RUN, "status": "running", "counts": {"messages": 0, "attachments": 0}, "tables": []}
        return [{"thread_key": "t1"}]

    monkeypatch.setenv("SMSRAW_COPY_SECONDS", "7200")
    monkeypatch.setenv("SOURCE_BUCKET", "bucket")
    monkeypatch.setattr(sms_routes, "_sql", sql)
    monkeypatch.setattr(sms_routes, "execute", execute)
    app = FastAPI()
    register_error_shape(app)
    register_sms_routes(app)
    return TestClient(app)


def test_messages_are_a_lookup_with_a_cursor(monkeypatch):
    calls: list = []
    response = _client(monkeypatch, calls).get(f"/v1/sms/runs/{RUN}/messages", params={"cursor": 5, "limit": 2})
    assert response.status_code == 200 and response.json() == {"items": [{"idx": 1}, {"idx": 2}], "next_cursor": 2}
    assert calls[0][0] == "sql" and f"FROM {RUN} WHERE record::id(id) > 5" in calls[0][1]


def test_start_passes_the_copy_bound(monkeypatch):
    calls: list = []
    client = _client(monkeypatch, calls)
    body = {"source_id": "s1", "thread_keys": ["t1"], "cell_id": "ctr_1"}
    started = client.post("/v1/sms/runs", json=body)
    assert started.status_code == 202 and started.json()["run_id"] == RUN
    assert calls == [("sms_raw_start_workflow", body, (7200,))]


def test_unknown_run_and_unknown_source_are_404(monkeypatch):
    client = _client(monkeypatch, [])
    assert client.get("/v1/sms/runs/run_ffffffffffff").json() == {"error": "not_found", "detail": "no run run_ffffffffffff"}
    assert client.get("/v1/sms/runs/not-a-run").status_code == 404
    assert client.get("/v1/sms/sources/unknown/threads").status_code == 404


def test_attachments_expose_native_bucket_links(monkeypatch):
    calls: list = []
    response = _client(monkeypatch, calls).get(f"/v1/sms/runs/{RUN}/attachments")
    assert response.status_code == 200 and response.json() == {"items": [ATTACHMENT]}
    assert "bucket_file AS link" in calls[0][1]
