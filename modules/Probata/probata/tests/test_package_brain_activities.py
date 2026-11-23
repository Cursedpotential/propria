"""S3c and S4 of the package run (server/temporal/package_brain_activities.py) against a recorded Brain transport.

Byline: Claude Code · Opus 5.5 · 2026-11-22 (task brainwire). The plan is the real planner's fixture plan from
test_retained_brain_handoff; the Brain answers come from an httpx transport that records every request, so the tests
check exactly what would be sent. Live proof needs the deployed Brain (see the module docstring).
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from temporalio.exceptions import ApplicationError

from server.context_chunks import brain_handoff as bh
from server.temporal import package_brain_activities as pba
from tests.test_retained_brain_handoff import _make


def _params(pin: bh.BrainPlanPin, **overrides: Any) -> pba.BrainStageParams:
    values: dict[str, Any] = {
        "subject": "agent",
        "matter_id": pin.matter_id,
        "package_id": pin.package_id,
        "file_key": pin.file_key,
        "workflow_id": "package-process-fixture",
        "source_type": "ai_chat",
        "occurrence_id": pin.occurrence_id,
        "version_id": pin.version_id,
        "generation_id": pin.generation_id,
        "plan_ref": pin.plan_ref,
        "plan_revision": pin.plan_revision,
        "plan_digest": pin.plan_digest,
        "platform_store": pin.platform_store,
    }
    values.update(overrides)
    return pba.BrainStageParams(**values)


class FakeBrain:
    """Answers the Brain routes the steps call and records each request."""

    def __init__(self, *, hold: bool = True, throttle_first: int = 0, held: list[dict[str, Any]] | None = None):
        self.hold, self.throttle_left, self.held = hold, throttle_first, held or []
        self.requests: list[httpx.Request] = []
        self.sleeps: list[float] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        assert request.headers["authorization"] == "Bearer key-fixture"
        path = request.url.path
        if path == "/v1/review/hold":
            return httpx.Response(200, json={"holdForReview": self.hold})
        if path == "/v1/ingest/document":
            if self.throttle_left:
                self.throttle_left -= 1
                return httpx.Response(429, headers={"retry-after": "7"}, json={})
            body = json.loads(request.content)
            doc = "source_document:" + body["objectMeta"]["chunk_id"][:12]
            return httpx.Response(200, json={"documentId": doc, "deduplicated": False, "runs": [{"runId": "r", "packId": "ai_chat", "status": "done"}], "held": 2})
        if path == "/v1/review/held":
            return httpx.Response(200, json={"total": len(self.held), "start": 0, "next": None, "documents": self.held})
        return httpx.Response(404, json={})

    def client(self) -> pba.BrainClient:
        transport = httpx.MockTransport(self.handler)
        return pba.BrainClient("http://brain.test", "key-fixture", client=httpx.Client(transport=transport), sleep=self.sleeps.append)

    def posts(self) -> list[dict[str, Any]]:
        return [json.loads(r.content) for r in self.requests if r.url.path == "/v1/ingest/document"]


def _ready(monkeypatch: pytest.MonkeyPatch) -> tuple[dict[str, Any], list[Any], bh.BrainPlanPin]:
    plan, rows, pin = _make()
    monkeypatch.setattr(pba, "read_pinned_plan", lambda params, opener=None: (plan, 2))
    monkeypatch.setattr(pba, "read_rows", lambda params, reader=None: rows)
    return plan, rows, pin


def test_refuses_any_source_but_ai_chat_and_an_unpinned_plan() -> None:
    _, _, pin = _make()
    with pytest.raises(ApplicationError, match="never goes to the Brain") as refused:
        pba.validate(_params(pin, source_type="messaging"), pba.DOCUMENTS_ACTIVITY)
    assert refused.value.non_retryable
    with pytest.raises(ApplicationError, match="stored revision and digest"):
        pba.validate(_params(pin, plan_digest=""), pba.DOCUMENTS_ACTIVITY)
    with pytest.raises(ApplicationError, match="stored revision and digest"):
        pba.validate(_params(pin, plan_revision=0), pba.DOCUMENTS_ACTIVITY)


def test_no_text_leaves_while_the_brain_hold_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    _, _, pin = _ready(monkeypatch)
    brain = FakeBrain(hold=False)
    with pytest.raises(ApplicationError, match="no source text is sent") as refused:
        pba.brain_documents(_params(pin), brain=brain.client())
    assert refused.value.type == "BrainHoldOff"
    assert [r.url.path for r in brain.requests] == ["/v1/review/hold"]


def test_sends_labelled_chunks_held_paced_and_skips_left_behind_and_undated(monkeypatch: pytest.MonkeyPatch) -> None:
    plan, rows, pin = _ready(monkeypatch)
    brain = FakeBrain(throttle_first=1)
    answer = pba.brain_documents(_params(pin), brain=brain.client())
    handoff = bh.materialize_brain_handoff(plan, 2, rows, pin=pin)
    sendable = [c for c in handoff.chunks if c.route_label != "leave_behind" and c.occurred_from is not None]
    posts = brain.posts()
    assert [p["objectMeta"]["chunk_id"] for p in posts[1:]] == [c.chunk_id for c in sendable]
    assert posts[0] == posts[1]  # the 429 answer was waited out and the same body posted again
    assert 7.0 in brain.sleeps
    first = posts[1]
    assert first["text"] == "user: 同じ 🧭\n\nassistant: 同じ 🧭"
    assert first["mode"] == "sync" and first["indexers"] == ["ai_chat"] and first["storeContent"] is True
    assert first["occurredAt"] == sendable[0].occurred_from
    meta = first["objectMeta"]
    assert meta["span_basis"] == "submitted_text" and meta["record_locator"] == sendable[0].record_locator
    assert {meta["package_id"], meta["occurrence_id"], meta["version_id"], meta["generation_id"]} == {
        pin.package_id, pin.occurrence_id, pin.version_id, pin.generation_id}
    # Only keys the Brain's objectMeta parser accepts (document-object-meta.ts).
    assert set(meta) <= {"record_locator", "container_id", "package_id", "occurrence_id", "version_id", "generation_id",
                         "conversation_id", "chunk_id", "device_holder", "source_party", "span_basis", "occurred_at",
                         "discovered_at", "recorded_at"}
    assert answer["submitted_count"] == len(sendable)
    assert answer["left_behind_count"] == 1
    assert answer["unsent_no_source_time_count"] == len(handoff.chunks) - len(sendable) - 1
    assert answer["held_count"] == 2 * len(sendable)
    assert "text" not in json.dumps(answer)
    again = pba.brain_documents(_params(pin), brain=FakeBrain().client())
    assert again["submission_digest"] == answer["submission_digest"]


def test_held_batch_keeps_only_this_plans_documents_and_keys_an_empty_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    plan, _, pin = _ready(monkeypatch)
    layout = bh.submitted_layout(plan, 2, pin)
    empty = pba.held_batch(_params(pin), brain=FakeBrain().client())
    assert empty["batch_key"].startswith(pba.BATCH_PREFIX) and empty["candidate_count"] == 0
    mine = {"id": "source_document:a", "objectMeta": {"record_locator": layout[0].record_locator, "chunk_id": layout[0].chunk_id},
            "reviewHold": {"held": 3}}
    other = {"id": "source_document:b", "objectMeta": {"record_locator": "propria:ai-chat:chunk:v1:other", "chunk_id": "x"},
             "reviewHold": {"held": 9}}
    brain = FakeBrain(held=[mine, other])
    batch = pba.held_batch(_params(pin), brain=brain.client())
    assert (batch["candidate_count"], batch["document_count"]) == (3, 1)
    assert batch["batch_key"] != empty["batch_key"]
    assert pba.held_batch(_params(pin), brain=FakeBrain(held=[other, mine]).client())["batch_key"] == batch["batch_key"]
    query = dict(brain.requests[0].url.params)
    assert {k: query[k] for k in ("package_id", "occurrence_id", "version_id", "generation_id")} == {
        "package_id": pin.package_id, "occurrence_id": pin.occurrence_id, "version_id": pin.version_id,
        "generation_id": pin.generation_id}
