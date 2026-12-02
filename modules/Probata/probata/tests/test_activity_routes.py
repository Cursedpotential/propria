"""GET /v1/activity and /v1/activity/{id} through the Temporal bridge, and the /v1 {error, detail} shape.

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C, slice 1).
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.api import activity_routes
from server.api.activity_routes import register_activity_routes
from server.api.errors import register_error_shape
from server.temporal_bridge import BridgeError


def _app(monkeypatch, seen: list[str]) -> TestClient:
    async def list_executions(query: str, *, limit: int, env=None):
        seen.append(query)
        return [{"workflow_id": "w1", "status": "running"}], False

    async def describe(workflow_id: str, *, env=None):
        if workflow_id == "missing":
            raise BridgeError("not_found", "no such workflow")
        return {"workflow_id": workflow_id, "pending_activities": []}

    monkeypatch.setenv("PROPRIA_WORKSPACE_WORKFLOW_QUEUE", "q1")
    monkeypatch.setattr(activity_routes, "list_executions", list_executions)
    monkeypatch.setattr(activity_routes, "describe", describe)
    app = FastAPI()
    register_error_shape(app)
    register_activity_routes(app)
    return TestClient(app)


def test_list_filters_on_the_worker_queue(monkeypatch):
    seen: list[str] = []
    client = _app(monkeypatch, seen)
    response = client.get("/v1/activity", params={"status": "failed", "workflow_type": "sms_raw_copy_workflow"})
    assert response.status_code == 200
    assert response.json() == {"items": [{"workflow_id": "w1", "status": "running"}], "truncated": False}
    assert seen[0].startswith('TaskQueue="q1" AND (ExecutionStatus="Failed"')
    assert seen[0].endswith('AND WorkflowType="sms_raw_copy_workflow"')


def test_unknown_workflow_is_404_in_the_v1_error_shape(monkeypatch):
    client = _app(monkeypatch, [])
    response = client.get("/v1/activity/missing")
    assert response.status_code == 404
    assert response.json() == {"error": "not_found", "detail": "no such workflow"}


def test_missing_queue_is_503(monkeypatch):
    client = _app(monkeypatch, [])
    monkeypatch.delenv("PROPRIA_WORKSPACE_WORKFLOW_QUEUE")
    response = client.get("/v1/activity")
    assert response.status_code == 503
    assert response.json()["error"] == "unavailable"
