"""/v1/sms/*: reads are lookups (SurrealDB analysis/raw, B2); the thread parse and the copy are worker workflows.

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C).
"""

from __future__ import annotations

import io

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.api import sms_routes
from server.api.errors import register_error_shape
from server.api.sms_routes import NAMES, register_sms_routes
from server.temporal_bridge import BridgeError

RUN = "run_0123456789ab"
ATTACHMENT = {"index": 3, "file_name": "x – 1.jpg", "mime_type": "image/jpeg", "byte_count": 3, "message_index": 7,
              "link": "vault/c/ctr_1/pkg/attachments/run_0123456789ab/3_x.jpg"}


class _B2:
    def __init__(self) -> None:
        self.keys: list[str] = []

    def get_object(self, Bucket: str, Key: str):  # noqa: N803 - boto3's names
        self.keys.append(f"{Bucket}/{Key}")
        body = io.BytesIO(b"img")
        body.iter_chunks = lambda: iter([b"img"])  # type: ignore[attr-defined]
        return {"Body": body}


def _client(monkeypatch, calls: list, b2: _B2 | None = None) -> TestClient:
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
    monkeypatch.setattr(sms_routes, "_b2", lambda: b2 or _B2())
    app = FastAPI()
    register_error_shape(app)
    register_sms_routes(app)
    return TestClient(app)


def test_messages_are_a_lookup_with_a_cursor(monkeypatch):
    calls: list = []
    response = _client(monkeypatch, calls).get(f"/v1/sms/runs/{RUN}/messages", params={"cursor": 5, "limit": 2})
    assert response.status_code == 200 and response.json() == {"items": [{"idx": 1}, {"idx": 2}], "next_cursor": 2}
    assert calls[0][0] == "sql" and f"FROM {RUN} WHERE record::id(id) > 5" in calls[0][1]


def test_threads_are_the_duckdb_lookup_and_start_passes_the_copy_bound(monkeypatch):
    calls: list = []
    client = _client(monkeypatch, calls)

    async def threads(source_id):
        calls.append(("threads", source_id))
        return [{"thread_key": "t1"}]

    monkeypatch.setattr(sms_routes, "_threads", threads)
    assert client.get("/v1/sms/sources/s1/threads").json() == {"items": [{"thread_key": "t1"}]}
    started = client.post("/v1/sms/runs", json={"source_id": "s1", "thread_keys": ["t1"]})
    assert started.status_code == 202 and started.json()["run_id"] == RUN
    assert calls[0] == ("threads", "s1")
    assert calls[1] == ("sms_raw_start_workflow", {"source_id": "s1", "thread_keys": ["t1"]}, (7200,))


def test_unknown_run_and_unknown_source_are_404(monkeypatch):
    client = _client(monkeypatch, [])
    assert client.get("/v1/sms/runs/run_ffffffffffff").json() == {"error": "not_found", "detail": "no run run_ffffffffffff"}
    assert client.get("/v1/sms/runs/not-a-run").status_code == 404
    assert client.get("/v1/sms/sources/not-a-backup/threads").status_code == 404


def test_attachment_content_streams_the_b2_key_from_the_row(monkeypatch):
    b2 = _B2()
    response = _client(monkeypatch, [], b2).get(f"/v1/sms/runs/{RUN}/attachments/3/content")
    assert response.status_code == 200 and response.content == b"img"
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["content-disposition"] == "inline; filename*=UTF-8''x%20%E2%80%93%201.jpg"
    assert b2.keys == ["bucket/" + ATTACHMENT["link"]]
