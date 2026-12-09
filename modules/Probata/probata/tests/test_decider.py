"""The one owner check (server/decider.py), the /v1 identity rule, and the /api/review fold into /v1/review.

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C, slice 3).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from server import decider
from server.api.fold import fold_routes


def _request(subject: str = "", principal: str = ""):
    return SimpleNamespace(state=SimpleNamespace(subject_uid=subject, principal=principal))


def _owner(subject: str, principal: str) -> bool:
    return subject == "matt"


def test_decision_paths_need_identity_and_reads_do_not():
    assert decider.needs_identity("/v1/review/runs/package-process-x/candidate-decision")
    assert decider.needs_identity("/v1/runs/r1/continue")
    assert decider.needs_identity("/v1/knowledge-reconcile/reviews/abc/decision")
    assert not decider.needs_identity("/v1/sms/runs")
    assert not decider.needs_identity("/v1/reviews/decisions/d1")
    assert not decider.needs_identity("/v1/activity")
    assert decider.needs_identity("/v1/cells/ctr_demo/packages/placement-preview", "POST")


def test_owner_agent_and_stranger(monkeypatch):
    env = {"REVIEW_AGENT_PRINCIPALS": "agent-a"}
    assert decider.authorize(_request("matt", "matt"), env, owner_factory=lambda: _owner).principal == "matt"
    assert decider.authorize(_request("sa", "agent-a"), env, owner_factory=lambda: _owner).principal == "agent-a"
    with pytest.raises(HTTPException) as refused:
        decider.authorize(_request("sa", "someone"), env, owner_factory=lambda: _owner)
    assert refused.value.status_code == 403
    with pytest.raises(HTTPException) as anonymous:
        decider.authorize(_request(), env, owner_factory=lambda: _owner)
    assert anonymous.value.status_code == 403


def test_test_client_only_on_its_listed_run():
    env = {"REVIEW_TEST_CLIENT_ID": "t", "REVIEW_TEST_WORKFLOW_IDS": "package-process-throwaway"}
    request = _request("keycloak-sa:t", "keycloak-sa:t")
    assert decider.authorize(request, env, workflow_id="package-process-throwaway", owner_factory=lambda: _owner).is_test
    with pytest.raises(HTTPException):
        decider.authorize(request, env, workflow_id="package-process-real", owner_factory=lambda: _owner)


def test_fold_serves_v1_and_hides_the_old_path():
    app = FastAPI()

    @app.post("/api/review/runs/{workflow_id}/clear", tags=["review"])
    async def clear(workflow_id: str) -> dict:
        return {"workflow_id": workflow_id}

    assert fold_routes(app, "/api/review", "/v1/review") == ["/v1/review/runs/{workflow_id}/clear"]
    client = TestClient(app)
    assert client.post("/v1/review/runs/w1/clear").json() == {"workflow_id": "w1"}
    assert client.post("/api/review/runs/w1/clear").status_code == 200
    paths = app.openapi()["paths"]
    assert "/v1/review/runs/{workflow_id}/clear" in paths and "/api/review/runs/{workflow_id}/clear" not in paths
