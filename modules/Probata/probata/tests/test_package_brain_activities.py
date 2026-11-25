"""S3c and S4 of the package run (server/temporal/package_brain_activities.py) against a recorded Brain transport.

Byline: Claude Code · Opus 5.5 · 2026-11-22 (task brainwire). The plan is the real planner's fixture plan from
test_retained_brain_handoff; the Brain answers come from an httpx transport that records every request, so the tests
check exactly what would be sent. Live proof needs the deployed Brain (see the module docstring).
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import unquote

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

    def __init__(self, *, hold: bool = True, throttle_first: int = 0, held: dict[str, dict[str, Any]] | None = None,
                 general_only: bool = False, routed_status: str = "done"):
        self.hold, self.throttle_left, self.held, self.general_only = hold, throttle_first, held or {}, general_only
        self.routed_status = routed_status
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
            runs = [{"runId": "g", "packId": bh.GENERAL_INDEXER_ID, "status": "done"}]
            if not self.general_only:
                runs.append({"runId": "r", "packId": "ai_personal_history", "status": self.routed_status})
            return httpx.Response(200, json={"documentId": doc, "deduplicated": False, "mode": "sync", "runs": runs, "held": 2})
        if path.startswith("/v1/documents/") and path.endswith("/held"):
            doc = self.held.get(unquote(path.removeprefix("/v1/documents/").removesuffix("/held")))
            if doc is None:
                return httpx.Response(404, json={})
            return httpx.Response(200, json={"documentId": "x", "total": doc["total"], "objectMeta": doc["objectMeta"], "candidates": []})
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
    assert first["mode"] == "sync" and first["indexers"] == "auto" and first["storeContent"] is True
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
    assert [pair[0] for pair in answer["documents"]] == [c.chunk_id for c in sendable]
    again = pba.brain_documents(_params(pin), brain=FakeBrain().client())
    assert again["submission_digest"] == answer["submission_digest"]


def test_refuses_when_no_chunk_reached_a_domain_pack(monkeypatch: pytest.MonkeyPatch) -> None:
    _, _, pin = _ready(monkeypatch)
    with pytest.raises(ApplicationError, match="DOCUMENT_MULTI_INDEXER_ENABLED") as refused:
        pba.brain_documents(_params(pin), brain=FakeBrain(general_only=True).client())
    assert refused.value.type == "BrainIndexerMissing" and refused.value.non_retryable


def test_refuses_when_a_routed_pack_run_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    _, _, pin = _ready(monkeypatch)
    with pytest.raises(ApplicationError, match="packs it routed it to") as refused:
        pba.brain_documents(_params(pin), brain=FakeBrain(routed_status="failed").client())
    assert refused.value.type == "BrainIndexerFailed" and refused.value.non_retryable


def test_counts_the_packs_the_router_chose(monkeypatch: pytest.MonkeyPatch) -> None:
    _, _, pin = _ready(monkeypatch)
    answer = pba.brain_documents(_params(pin), brain=FakeBrain().client())
    assert answer["routed_packs"] == {"ai_personal_history": answer["submitted_count"]}
    assert answer["no_pack_count"] == 0


def test_held_batch_reads_exactly_the_recorded_documents_and_keys_an_empty_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    plan, _, pin = _ready(monkeypatch)
    layout = bh.submitted_layout(plan, 2, pin)
    empty = pba.held_batch(_params(pin), brain=FakeBrain().client())
    assert empty["batch_key"].startswith(pba.BATCH_PREFIX) and empty["candidate_count"] == 0
    held = {
        "source_document:a": {"total": 3, "objectMeta": {"record_locator": layout[0].record_locator, "chunk_id": layout[0].chunk_id}},
        "source_document:b": {"total": 0, "objectMeta": {"record_locator": layout[1].record_locator, "chunk_id": layout[1].chunk_id}},
    }
    recorded = [[layout[0].chunk_id, "source_document:a"], [layout[1].chunk_id, "source_document:b"]]
    brain = FakeBrain(held=held)
    batch = pba.held_batch(_params(pin, documents=recorded), brain=brain.client())
    assert (batch["candidate_count"], batch["document_count"]) == (3, 2)
    assert batch["batch_key"] != empty["batch_key"]
    again = pba.held_batch(_params(pin, documents=list(reversed(recorded))), brain=FakeBrain(held=held).client())
    assert again["batch_key"] == batch["batch_key"]
    assert [unquote(r.url.path) for r in brain.requests] == ["/v1/documents/source_document:a/held", "/v1/documents/source_document:b/held"]
    # A recorded document that is another chunk's (or another plan's) is refused, never counted.
    swapped = [[layout[0].chunk_id, "source_document:b"]]
    with pytest.raises(ApplicationError, match="is not chunk"):
        pba.held_batch(_params(pin, documents=swapped), brain=FakeBrain(held=held).client())
