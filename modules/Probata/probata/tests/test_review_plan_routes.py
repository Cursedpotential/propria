"""Unit checks for the chunk-plan and decision read routes (task p2read).

Byline: Claude Code · Opus 5.5 · 2026-11-16 (stored revision: task surrealfix)

The Workbench identity middleware is replaced by two test headers, as in test_review_decisions.py. The store opener
and journal are recorders behind the routes' own injection points; the read of a real stored plan is the parent's
live verification call (see plan_routes.py).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

pytest.importorskip("temporalio")
from server.review.plan_routes import register_plan_routes  # noqa: E402

RUN = "package-process-0123456789abcdef"
MATT = {"x-test-subject": "keycloak:b9da3042", "x-test-principal": "msalem85"}
A = "package_chunk_plan:" + "a" * 64
B = "package_chunk_plan:" + "b" * 64


class _Result:
    def __init__(self, row: Any) -> None:
        self.row = row

    def first(self) -> Any:
        return self.row


class FakeClient:
    """Answers PlanStore.read's one SELECT from plan documents keyed by record ID, each with its stored revision."""

    def __init__(self, plans: dict[str, dict[str, Any]]) -> None:
        self.plans = plans

    def query(self, _sql: str, params: dict[str, Any]) -> _Result:
        doc = self.plans.get("package_chunk_plan:" + params["id"].id)
        if doc is None:
            return _Result(None)
        body = {k: v for k, v in doc.items() if k != "_revision"}
        return _Result({"payload_json": json.dumps(body), "revision": doc["_revision"]})


def plan(ref: str, previous: str | None, revision: int = 1) -> dict[str, Any]:
    return {
        "plan_ref": ref,
        "file_key": "f1",
        "basis": {"previous_plan_ref": previous},
        "chunks": [{"chunk_id": "c"}],
        "_revision": revision,
    }


def client(plans: dict[str, dict[str, Any]], rows: dict[str, dict[str, Any]] | None = None) -> TestClient:
    app = FastAPI()

    @app.middleware("http")
    async def identity(request: Request, call_next):  # type: ignore[no-untyped-def]
        request.state.subject_uid = request.headers.get("x-test-subject", "")
        request.state.principal = request.headers.get("x-test-principal", "")
        return await call_next(request)

    @contextmanager
    def opener(_store: str) -> Iterator[FakeClient]:
        yield FakeClient(plans)

    class Journal:
        async def get(self, decision_id: str) -> dict[str, Any] | None:
            return (rows or {}).get(decision_id)

    register_plan_routes(app, journal=lambda: Journal(), opener=opener, env=lambda: {"PLATFORM_STORE": "propria/platform"})  # type: ignore[arg-type]
    return TestClient(app)


URL = f"/api/review/runs/{RUN}/chunk-plan"


def test_plan_read_with_stored_revision() -> None:
    """The revision is the stored one, read in one SELECT (task surrealfix: no chain walk)."""
    c = client({A: plan(A, None), B: plan(B, A, 2)})
    ok = c.get(URL, params={"file_key": "f1", "plan_ref": B, "revision": 2}, headers=MATT)
    assert ok.status_code == 200 and ok.json()["plan_revision"] == 2 and ok.json()["chunks"]
    assert c.get(URL, params={"file_key": "f1", "plan_ref": A}, headers=MATT).json()["plan_revision"] == 1


def test_refusals() -> None:
    c = client({A: plan(A, None)})
    q = {"file_key": "f1", "plan_ref": A}
    assert c.get(URL, params=q).status_code == 403
    assert c.get(URL, params={**q, "revision": 2}, headers=MATT).status_code == 409
    assert c.get(URL, params={**q, "file_key": "other"}, headers=MATT).status_code == 409
    assert c.get(URL, params={**q, "plan_ref": B}, headers=MATT).status_code == 404
    assert c.get(URL, params={**q, "plan_ref": "nope"}, headers=MATT).status_code == 400
    assert c.get("/api/review/runs/other/chunk-plan", params=q, headers=MATT).status_code == 400


def test_decision_readback() -> None:
    row = {
        "decision_id": "d1", "workflow_id": RUN, "pause": "chunks", "update_name": "chunk_decision",
        "target_key": "f1", "revision": 1, "decided_by": "keycloak:b9", "is_test": False,
        "delivery_state": "applied", "attempts": 1, "outcome": {"ok": True}, "payload": {"approve": True},
        "decided_at": None,
    }
    c = client({}, {"d1": row})
    got = c.get("/api/review/decisions/d1", headers=MATT)
    assert got.status_code == 200 and got.json()["delivery_state"] == "applied" and got.json()["file_key"] == "f1"
    assert c.get("/api/review/decisions/d2", headers=MATT).status_code == 404
    assert c.get("/api/review/decisions/d1").status_code == 403
