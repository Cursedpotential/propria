"""The P3 held-batch read (server/review/held_batch.py, route in plan_routes.py; task brainwire, 2026-11-22).

Byline: Claude Code · Opus 5.5 · 2026-11-22. The run's progress, the plan store and the Brain are recorders behind the
route's own injection points; the plan is the real planner's fixture plan (test_retained_brain_handoff). Live proof
needs a real held batch on the deployed Brain.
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
from server.context_chunks import brain_handoff as bh
from server.review.plan_routes import register_plan_routes
from server.review.temporal_client import SendError
from tests.test_retained_brain_handoff import _make

RUN = "package-process-0123456789abcdef"
MATT = {"x-test-subject": "keycloak:b9da3042", "x-test-principal": "msalem85"}
BATCH = "brainbatch:" + "c" * 64
URL = f"/api/review/runs/{RUN}/held-batch"


class _Result:
    def __init__(self, row: Any) -> None:
        self.row = row

    def first(self) -> Any:
        return self.row


class Store:
    def __init__(self, plan: dict[str, Any], revision: int) -> None:
        self.plan, self.revision = plan, revision

    def query(self, _sql: str, params: dict[str, Any]) -> _Result:
        if "package_chunk_plan:" + params["id"].id != self.plan["plan_ref"]:
            return _Result(None)
        return _Result({"payload_json": json.dumps(self.plan), "revision": self.revision})


class Brain:
    def __init__(self, documents: list[dict[str, Any]], candidates: dict[str, list[dict[str, Any]]]) -> None:
        self.documents, self.candidates = documents, candidates
        self.filters: list[dict[str, str]] = []

    def held_documents(self, filters: dict[str, str]) -> list[dict[str, Any]]:
        self.filters.append(filters)
        return self.documents

    def held_page(self, document_id: str, start: int, limit: int) -> dict[str, Any]:
        rows = self.candidates.get(document_id, [])
        return {"documentId": document_id, "total": len(rows), "start": start, "next": None, "candidates": rows[start : start + limit]}


class Temporal:
    def __init__(self, progress: Any) -> None:
        self.answer = progress

    async def progress(self, workflow_id: str) -> Any:
        if self.answer is None:
            raise SendError("not_found", f"no package run {workflow_id}")
        return self.answer


def _fixture(digest_override: str | None = None):
    plan, _, pin = _make()
    layout = bh.submitted_layout(plan, 2, pin)
    mixed = layout[0]
    user, assistant = mixed.turns
    member = {
        "file_key": pin.file_key, "source_type": "ai_chat", "occurrence_id": pin.occurrence_id, "version_id": pin.version_id,
        "generation_id": pin.generation_id, "plan_ref": pin.plan_ref, "plan_store_revision": 2,
        "plan_digest": digest_override or pin.plan_digest, "batch_key": BATCH, "stage": "awaiting_analysis_publish",
        "pause": "", "revision": 1, "decisions": ["d-p1", "d-p2", "d-commit", "d-p3"], "held_candidates": 2,
    }
    progress = {"package_id": pin.package_id, "members": [{"file_key": "other", "source_type": "messaging"}, member]}
    mine = {"id": "source_document:a", "objectMeta": {"record_locator": mixed.record_locator, "chunk_id": mixed.chunk_id}, "reviewHold": {"held": 2}}
    stray = {"id": "source_document:z", "objectMeta": {"record_locator": "propria:ai-chat:chunk:v1:other", "chunk_id": "x"}, "reviewHold": {"held": 5}}
    candidates = {
        "source_document:a": [
            {"id": "candidate:user", "kind": "fact", "span": {"cpStart": user.submitted_cp_start, "cpEnd": user.submitted_cp_end, "exact": True}},
            {"id": "candidate:assistant", "kind": "fact", "span": {"cpStart": assistant.submitted_cp_start + 1, "cpEnd": assistant.submitted_cp_end, "exact": True}},
            {"id": "candidate:chunk", "kind": "entity", "span": {"charStart": 0, "charEnd": 3, "exact": False}},
        ],
        "source_document:z": [{"id": "candidate:stray", "span": {"cpStart": 0, "cpEnd": 1, "exact": True}}],
    }
    return plan, pin, progress, Brain([mine, stray], candidates)


def _client(plan: dict[str, Any], progress: Any, brain: Brain) -> TestClient:
    app = FastAPI()

    @app.middleware("http")
    async def identity(request: Request, call_next):  # type: ignore[no-untyped-def]
        request.state.subject_uid = request.headers.get("x-test-subject", "")
        request.state.principal = request.headers.get("x-test-principal", "")
        return await call_next(request)

    @contextmanager
    def opener(_store: str) -> Iterator[Store]:
        yield Store(plan, 2)

    register_plan_routes(app, opener=opener, env=dict, temporal=lambda: Temporal(progress), brain=lambda: brain)  # type: ignore[arg-type]
    return TestClient(app)


def test_reads_the_runs_batch_maps_each_span_to_its_turn_and_marks_assistant_words() -> None:
    plan, pin, progress, brain = _fixture()
    answer = _client(plan, progress, brain).get(URL, params={"batch_key": BATCH}, headers=MATT)
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert brain.filters == [{"package_id": pin.package_id, "occurrence_id": pin.occurrence_id, "version_id": pin.version_id,
                              "generation_id": pin.generation_id}]
    assert [d["document_id"] for d in body["documents"]] == ["source_document:a"]  # another plan's document is not shown
    by_id = {c["id"]: c for c in body["documents"][0]["candidates"]}
    user, assistant, chunk = by_id["candidate:user"], by_id["candidate:assistant"], by_id["candidate:chunk"]
    assert user["source"]["roles"] == ["user"] and not user["source"]["generated"]
    assert user["source"]["turns"][0]["ordinal"] == 2
    assert assistant["source"]["generated"] and assistant["source"]["roles"] == ["assistant"]
    assert assistant["source"]["turns"][0]["turn_cp_start"] == 1
    assert chunk["source"] is None  # no exact code-point span: never guessed
    assert body["generated_count"] == 1 and body["candidate_count"] == 3
    # After the partial decision the batch is still readable from the run's progress.
    assert body["stage"] == "awaiting_analysis_publish" and body["decisions"][-1] == "d-p3"


def test_needs_identity_and_refuses_an_unknown_batch_or_run_and_a_plan_off_the_runs_pins() -> None:
    plan, _, progress, brain = _fixture()
    c = _client(plan, progress, brain)
    assert c.get(URL, params={"batch_key": BATCH}).status_code == 403
    assert c.get(URL, params={"batch_key": "brainbatch:other"}, headers=MATT).status_code == 404
    assert _client(plan, None, brain).get(URL, params={"batch_key": BATCH}, headers=MATT).status_code == 404
    plan, _, progress, brain = _fixture(digest_override="d" * 64)
    refused = _client(plan, progress, brain).get(URL, params={"batch_key": BATCH}, headers=MATT)
    assert refused.status_code == 409 and "digest" in refused.text
