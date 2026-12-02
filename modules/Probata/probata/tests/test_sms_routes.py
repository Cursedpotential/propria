"""/v1/sms/* start the engine's smsraw workflows through the Temporal bridge (no starter hop).

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C, slice 2).
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.api import sms_routes
from server.api.errors import register_error_shape
from server.api.sms_routes import register_sms_routes
from server.temporal_bridge import BridgeError


def _client(monkeypatch, calls: list) -> TestClient:
    async def execute(name, argument, workflow_id, *, timeout, env=None):
        calls.append((name, argument, workflow_id))
        if argument.get("run_id") == "run_missing0000":
            raise BridgeError("failed", "not found", "SMSRawNotFound")
        if argument.get("op") == "attachment_link":
            return {"url": "https://b2.example/signed"}
        if name == sms_routes.START_WORKFLOW:
            return {"run_id": "run_0123456789ab", "status": "running", "counts": {"messages": 0, "attachments": 0}, "tables": []}
        return b'{"items": []}'

    monkeypatch.setattr(sms_routes, "execute", execute)
    app = FastAPI()
    register_error_shape(app)
    register_sms_routes(app)
    return TestClient(app)


def test_reads_go_to_the_query_workflow(monkeypatch):
    calls: list = []
    client = _client(monkeypatch, calls)
    response = client.get("/v1/sms/runs/run_0123456789ab/messages", params={"cursor": 5, "limit": 10})
    assert response.status_code == 200 and response.json() == {"items": []}
    name, argument, workflow_id = calls[0]
    assert name == "sms_raw_query_workflow"
    assert argument == {"op": "messages", "run_id": "run_0123456789ab", "cursor": 5, "limit": 10}
    assert workflow_id.startswith("sms-raw-")


def test_start_returns_202_with_the_run(monkeypatch):
    calls: list = []
    client = _client(monkeypatch, calls)
    response = client.post("/v1/sms/runs", json={"source_id": "s", "thread_keys": ["t"]})
    assert response.status_code == 202
    assert response.json()["run_id"] == "run_0123456789ab"
    assert calls[0][0] == "sms_raw_start_workflow"


def test_unknown_run_is_404(monkeypatch):
    client = _client(monkeypatch, [])
    response = client.get("/v1/sms/runs/run_missing0000")
    assert response.status_code == 404
    assert response.json() == {"error": "not_found", "detail": "not found"}


def test_attachment_content_redirects_to_the_signed_link(monkeypatch):
    client = _client(monkeypatch, [])
    response = client.get("/v1/sms/runs/run_0123456789ab/attachments/3/content", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "https://b2.example/signed"
