"""The P3 held-batch read (server/review/held_batch.py, route in plan_routes.py; task brainwire, 2026-11-22).

Byline: Claude Code · Opus 5.5 · 2026-11-22. The decision store, the run's progress, the plan store and the Brain are
recorders behind the route's own injection points; the plan is the real planner's fixture plan
(test_retained_brain_handoff). Live proof needs a real held batch on the deployed Brain.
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
    """Answers GET /v1/documents/{id}/held from per-document metadata and candidates; records each read."""

    def __init__(self, documents: dict[str, dict[str, Any]]) -> None:
        self.documents = documents
        self.reads: list[str] = []

    def held_page(self, document_id: str, start: int, limit: int) -> dict[str, Any]:
        self.reads.append(document_id)
        doc = self.documents[document_id]
        rows = doc["candidates"]
        return {"documentId": document_id, "objectMeta": doc["meta"], "total": len(rows), "start": start, "next": None,
                "candidates": rows[start : start + limit]}

    def get(self, path: str) -> dict[str, Any]:
        """The document header and, after a decision, its candidate audit view (every held row stays listed)."""
        document_id = path.split("/")[3].replace("%3A", ":")
        self.reads.append(path)
        doc = self.documents[document_id]
        if path.endswith("/candidates"):
            return {"documentId": document_id, "candidates": [{**row, "heldAt": "2026-11-28T00:00:00Z"} for row in doc["candidates"]]}
        return {"id": document_id, "objectMeta": doc["meta"], "runs": []}


class Temporal:
    def __init__(self, progress: Any) -> None:
        self.answer = progress
        self.calls = 0

    async def progress(self, workflow_id: str) -> Any:
        self.calls += 1
        if self.answer is None:
            raise SendError("not_found", f"no package run {workflow_id}")
        return self.answer


class Journal:
    def __init__(self, row: dict[str, Any] | None) -> None:
        self.row = row

    async def latest_applied(self, workflow_id: str, pause: str, target_key: str) -> dict[str, Any] | None:
        assert (workflow_id, pause) == (RUN, "candidates")
        return self.row if self.row and target_key == BATCH else None


def _fixture(digest_override: str | None = None, swap_meta: bool = False):
    plan, _, pin = _make()
    layout = bh.submitted_layout(plan, 2, pin)
    mixed = layout[0]
    user, assistant = mixed.turns
    documents = [[mixed.chunk_id, "source_document:a"]]
    member = {
        "file_key": pin.file_key, "source_type": "ai_chat", "occurrence_id": pin.occurrence_id, "version_id": pin.version_id,
        "generation_id": pin.generation_id, "plan_ref": pin.plan_ref, "plan_store_revision": 2,
        "plan_digest": digest_override or pin.plan_digest, "batch_key": BATCH, "stage": "awaiting_candidates",
        "pause": "P3", "revision": 1, "decisions": ["d-p1", "d-p2", "d-commit"], "held_candidates": 3,
        "brain_documents": {"left_behind_count": 1, "unsent_no_source_time_count": 1, "documents": documents},
    }
    progress = {"package_id": pin.package_id, "members": [{"file_key": "other", "source_type": "messaging"}, member]}
    meta = {"record_locator": mixed.record_locator, "chunk_id": mixed.chunk_id}
    if swap_meta:
        meta = {"record_locator": layout[1].record_locator, "chunk_id": layout[1].chunk_id}
    candidates = [
        {"id": "candidate:user", "kind": "fact", "span": {"cpStart": user.submitted_cp_start, "cpEnd": user.submitted_cp_end, "exact": True}},
        {"id": "candidate:assistant", "kind": "fact", "span": {"cpStart": assistant.submitted_cp_start + 1, "cpEnd": assistant.submitted_cp_end, "exact": True}},
        {"id": "candidate:chunk", "kind": "entity", "span": {"charStart": 0, "charEnd": 3, "exact": False}},
    ]
    brain = Brain({"source_document:a": {"meta": meta, "candidates": candidates}})
    record = {
        "batch_key": BATCH, "package_id": pin.package_id, "file_key": pin.file_key, "source_type": "ai_chat",
        "occurrence_id": pin.occurrence_id, "version_id": pin.version_id, "generation_id": pin.generation_id,
        "plan_ref": pin.plan_ref, "plan_store_revision": 2, "plan_digest": pin.plan_digest, "candidate_count": 3,
        "left_behind_count": 1, "unsent_no_source_time_count": 1, "documents": documents,
    }
    decided = {"decision_id": "dec_" + "1" * 32, "revision": 1, "applied_at": "2026-11-22T23:00:00Z",
               "payload": {"batch_key": BATCH, "revision": 1, "ticked": ["candidate:user"], "rejected": ["candidate:assistant"]},
               "outcome": {"pause": "P3", "brain_batch": record}}
    return plan, progress, brain, decided


def _client(plan: dict[str, Any], temporal: Temporal, brain: Brain, journal: Journal) -> TestClient:
    app = FastAPI()

    @app.middleware("http")
    async def identity(request: Request, call_next):  # type: ignore[no-untyped-def]
        request.state.subject_uid = request.headers.get("x-test-subject", "")
        request.state.principal = request.headers.get("x-test-principal", "")
        return await call_next(request)

    @contextmanager
    def opener(_store: str) -> Iterator[Store]:
        yield Store(plan, 2)

    register_plan_routes(app, journal=lambda: journal, opener=opener, env=lambda: {"PLATFORM_STORE": "propria/platform"},  # type: ignore[arg-type]
                         temporal=lambda: temporal, brain=lambda: brain)
    return TestClient(app)


def test_before_a_decision_reads_the_runs_recorded_documents_and_marks_assistant_words() -> None:
    plan, progress, brain, _ = _fixture()
    answer = _client(plan, Temporal(progress), brain, Journal(None)).get(URL, params={"batch_key": BATCH}, headers=MATT)
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert brain.reads == ["source_document:a"]  # exactly the recorded document, no discovery listing
    assert body["record_source"] == "run_progress" and body["run"]["pause"] == "P3"
    assert (body["left_behind_count"], body["unsent_no_source_time_count"]) == (1, 1)  # nothing silently missing
    by_id = {c["id"]: c for c in body["documents"][0]["candidates"]}
    user, assistant, chunk = by_id["candidate:user"], by_id["candidate:assistant"], by_id["candidate:chunk"]
    assert user["source"]["roles"] == ["user"] and not user["source"]["generated"]
    assert user["source"]["turns"][0]["ordinal"] == 2
    assert assistant["source"]["generated"] and assistant["source"]["roles"] == ["assistant"]
    assert assistant["source"]["turns"][0]["turn_cp_start"] == 1
    assert chunk["source"] is None  # no exact code-point span: never guessed
    assert (body["generated_count"], body["role_unproven_count"], body["candidates_read"]) == (1, 1, 3)
    assert "p3" not in user


def test_after_a_decision_reads_from_the_decision_store_even_when_temporal_forgot_the_run() -> None:
    plan, _, brain, decided = _fixture()
    temporal = Temporal(None)
    answer = _client(plan, temporal, brain, Journal(decided)).get(URL, params={"batch_key": BATCH}, headers=MATT)
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert temporal.calls == 0 and body["record_source"] == "decision_store"
    assert body["decision"]["ticked"] == ["candidate:user"] and body["decision"]["rejected"] == ["candidate:assistant"]
    verdicts = {c["id"]: c["p3"] for c in body["documents"][0]["candidates"]}
    assert verdicts == {"candidate:user": "kept", "candidate:assistant": "rejected", "candidate:chunk": "held"}


def test_needs_identity_and_refuses_unknown_batches_and_records_off_the_plan() -> None:
    plan, progress, brain, _ = _fixture()
    c = _client(plan, Temporal(progress), brain, Journal(None))
    assert c.get(URL, params={"batch_key": BATCH}).status_code == 403
    assert c.get(URL, params={"batch_key": "brainbatch:other"}, headers=MATT).status_code == 404
    assert _client(plan, Temporal(None), brain, Journal(None)).get(URL, params={"batch_key": BATCH}, headers=MATT).status_code == 404
    plan, progress, brain, _ = _fixture(digest_override="d" * 64)
    refused = _client(plan, Temporal(progress), brain, Journal(None)).get(URL, params={"batch_key": BATCH}, headers=MATT)
    assert refused.status_code == 409 and "digest" in refused.text
    plan, progress, brain, _ = _fixture(swap_meta=True)
    refused = _client(plan, Temporal(progress), brain, Journal(None)).get(URL, params={"batch_key": BATCH}, headers=MATT)
    assert refused.status_code == 409 and "is not chunk" in refused.text


def test_pages_whole_documents_until_every_held_candidate_is_read() -> None:
    """No cap: a page ends after the document that reaches ``limit``; the cursor reads the rest (TASK-22)."""
    plan, progress, brain, _ = _fixture()
    _, _, pin = _make()
    second = bh.submitted_layout(plan, 2, pin)[1]
    member = progress["members"][1]
    member["brain_documents"]["documents"].append([second.chunk_id, "source_document:b"])
    member["held_candidates"] = 4
    brain.documents["source_document:b"] = {
        "meta": {"record_locator": second.record_locator, "chunk_id": second.chunk_id},
        "candidates": [{"id": "candidate:second", "kind": "entity", "span": {"exact": False}}],
    }
    c = _client(plan, Temporal(progress), brain, Journal(None))
    first = c.get(URL, params={"batch_key": BATCH, "limit": 1}, headers=MATT).json()
    assert [d["document_id"] for d in first["documents"]] == ["source_document:a"]
    assert (first["candidates_read"], first["document_count"], first["next_after_document"]) == (3, 2, 0)
    rest = c.get(URL, params={"batch_key": BATCH, "limit": 1, "after_document": 0}, headers=MATT).json()
    assert [d["document_id"] for d in rest["documents"]] == ["source_document:b"]
    assert (rest["candidates_read"], rest["next_after_document"]) == (1, None)
    whole = c.get(URL, params={"batch_key": BATCH}, headers=MATT).json()
    assert whole["candidates_read"] == 4 and whole["next_after_document"] is None
