"""The publish guard: a generation becomes current only on Matt's own commit for that run and file.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates; owner 11:13 "final commit to stores
stops at me"). The review journal's lookup route (GET /v1/reviews/decisions/{id}) is answered
by an httpx MockTransport; what is checked is unit_catalog.require_owner_commit's own rules.
"""

from __future__ import annotations

import httpx
import pytest
from temporalio.exceptions import ApplicationError

from casebible_index.investigation import unit_catalog

pytestmark = pytest.mark.asyncio
DECISION = "dec_" + "a" * 32
REQUEST = {"commit_decision_id": DECISION, "workflow_id": "package-process-run", "file_key": "fkey"}
STORED = {
    "decision_id": DECISION,
    "workflow_id": "package-process-run",
    "pause": "commit",
    "file_key": "fkey",
    "actor_kind": "owner",
    "payload": {"commit": True, "file_key": "fkey"},
}


@pytest.fixture
def journal(monkeypatch):
    """Answer the lookup with whatever the test puts in ``answer``; record the paths asked for."""
    state = {"status": 200, "body": dict(STORED), "paths": []}
    real = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        state["paths"].append(request.url.path)
        return httpx.Response(state["status"], json=state["body"])

    def client(*args, **kwargs):
        return real(*args, transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client)
    monkeypatch.setenv("PROPRIA_PLACEMENT_PLATFORM_URL", "http://platform-api.test")
    return state


async def test_matts_commit_for_this_run_and_file_is_accepted(journal):
    assert await unit_catalog.require_owner_commit(REQUEST) == DECISION
    assert journal["paths"] == [f"/v1/reviews/decisions/{DECISION}"]


@pytest.mark.parametrize("change", [
    {"actor_kind": "test_client"},
    {"actor_kind": "agent"},
    {"pause": "chunks"},
    {"payload": {"reject": True}},
    {"workflow_id": "package-process-other"},
    {"file_key": "other"},
])
async def test_anything_but_matts_commit_for_this_file_is_refused(journal, change):
    journal["body"] = {**STORED, **change}
    with pytest.raises(ApplicationError) as refused:
        await unit_catalog.require_owner_commit(REQUEST)
    assert refused.value.type == "PublishNotCommitted" and refused.value.non_retryable


P2_APPROVE = {**STORED, "pause": "chunks", "payload": {"approve": True, "file_key": "fkey", "plan_revision": 1}}


async def test_matts_p2_approve_is_an_ai_chats_commit(journal):
    """Task aichat-p2 (parent ruling (B), 2026-11-23): an AI chat publishes on Matt's own P2 approve."""
    journal["body"] = dict(P2_APPROVE)
    assert await unit_catalog.require_owner_commit(REQUEST) == DECISION


@pytest.mark.parametrize("change", [
    {"actor_kind": "test_client"},
    {"actor_kind": "agent"},
    {"payload": {"approve": False, "file_key": "fkey"}},
    {"payload": {"approve": True, "reject": True, "file_key": "fkey"}},
    {"payload": {"file_key": "fkey", "corrections": []}},
    {"workflow_id": "package-process-other"},
    {"file_key": "other"},
    {"pause": "metadata"},
])
async def test_a_p2_decision_that_is_not_matts_approve_for_this_file_is_refused(journal, change):
    journal["body"] = {**P2_APPROVE, **change}
    with pytest.raises(ApplicationError) as refused:
        await unit_catalog.require_owner_commit(REQUEST)
    assert refused.value.type == "PublishNotCommitted" and refused.value.non_retryable


async def test_no_decision_unstored_decision_and_unreachable_journal(journal):
    with pytest.raises(ApplicationError) as missing:
        await unit_catalog.require_owner_commit({**REQUEST, "commit_decision_id": ""})
    assert missing.value.non_retryable and journal["paths"] == []
    journal["status"] = 404
    with pytest.raises(ApplicationError) as unstored:
        await unit_catalog.require_owner_commit(REQUEST)
    assert unstored.value.non_retryable
    journal["status"] = 503
    with pytest.raises(ApplicationError) as down:
        await unit_catalog.require_owner_commit(REQUEST)
    assert not down.value.non_retryable, "an unavailable journal is retried, never a commit"
