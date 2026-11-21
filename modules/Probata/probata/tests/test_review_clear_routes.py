"""Matt's clear route and the clean slate route (task runclear): who may call them and what they send the engine.

Byline: Claude Code · Opus 5.5 · 2026-11-21. The Temporal start is replaced by a recorder; the live proof is the clear
of a real run after deploy.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from server.review import clear_routes

RUN = "package-process-" + "a" * 64


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch) -> tuple[FastAPI, list[tuple[str, dict, str]]]:
    """The two routes behind a stand-in identity layer (header x-subject), Matt being subject 'matt'."""
    started: list[tuple[str, dict, str]] = []

    async def start(env: dict, name: str, body: dict, workflow_id: str) -> JSONResponse:
        started.append((name, body, workflow_id))
        return JSONResponse({"workflow_id": workflow_id})

    monkeypatch.setattr(clear_routes, "start_and_wait", start)
    monkeypatch.setattr("server.review.routes._owner_check", lambda: (lambda subject, principal: subject == "matt"))
    application = FastAPI()

    @application.middleware("http")
    async def identity(request: Request, call_next):
        request.state.subject_uid = request.headers.get("x-subject", "")
        request.state.principal = request.headers.get("x-subject", "")
        return await call_next(request)

    clear_routes.register_clear_routes(application, env=lambda: {})
    return application, started


def test_only_matt_clears_a_run(app) -> None:
    application, started = app
    refused = TestClient(application).post(f"/api/review/runs/{RUN}/clear", json={"dry_run": True, "reason": "x"},
                                           headers={"x-subject": "agent"})
    assert refused.status_code == 403 and started == []


def test_the_clear_needs_an_explicit_dry_run_and_a_package_run(app) -> None:
    application, started = app
    client, headers = TestClient(application), {"x-subject": "matt"}
    assert client.post(f"/api/review/runs/{RUN}/clear", json={"reason": "x"}, headers=headers).status_code == 422
    assert client.post("/api/review/runs/agent-run/clear", json={"dry_run": True, "reason": "x"},
                       headers=headers).status_code == 400
    assert started == []


def test_matts_clear_may_stop_an_open_run(app) -> None:
    application, started = app
    answer = TestClient(application).post(f"/api/review/runs/{RUN}/clear",
                                          json={"dry_run": False, "reason": "Brain stages pinned off"},
                                          headers={"x-subject": "matt"})
    assert answer.status_code == 200
    name, body, workflow_id = started[0]
    assert name == "package_run_clear_workflow" and workflow_id == "package-run-clear-" + RUN
    assert body == {"workflow_id": RUN, "dry_run": False, "allow_open": True, "actor": "matt",
                    "reason": "Brain stages pinned off"}


def test_the_clean_slate_is_a_dry_run_unless_asked(app) -> None:
    application, started = app
    client = TestClient(application)
    assert client.post("/api/review/clean-slate", json={"reason": "check"}, headers={"x-subject": "agent"}).status_code == 403
    assert client.post("/api/review/clean-slate", json={"reason": "check"}, headers={"x-subject": "matt"}).status_code == 200
    name, body, workflow_id = started[0]
    assert name == "package_clean_slate_workflow" and body["dry_run"] is True and workflow_id.endswith("dry-run")


def test_the_start_uses_names_this_temporalio_has() -> None:
    from temporalio.common import WorkflowIDConflictPolicy, WorkflowIDReusePolicy

    assert WorkflowIDConflictPolicy.USE_EXISTING and WorkflowIDReusePolicy.ALLOW_DUPLICATE
    assert clear_routes.clear_workflow_id(RUN, True) == "package-run-clear-dry-" + RUN
