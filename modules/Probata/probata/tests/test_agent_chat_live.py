"""Opt-in real existing-service checks; purge only each check's exact probe record.

Run on the VPS devbox with existing connection settings and
AGENT_CHAT_LIVE_TEST=1. No new database/container or model substitute. Parent-authorized
probe cleanup is constrained by both the generated session ID and generated owner UID.
"""

from __future__ import annotations

import asyncio
import copy
import os
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest

from server.agent_chat.service import prepare_run, run_stream
from server.agent_chat.store import SessionConflict, SessionNotFound, open_store, session_public

pytestmark = pytest.mark.skipif(
    os.environ.get("AGENT_CHAT_LIVE_TEST") != "1",
    reason="Set AGENT_CHAT_LIVE_TEST=1 with existing propria.platform settings on the VPS devbox",
)


@asynccontextmanager
async def probe_session(title):
    """Create one scoped live-test session and purge/read back only its exact ID and owner in finally."""
    owner = "agent-chat-probe:" + uuid4().hex
    async with open_store() as store:
        row = await store.create(owner, title, {"test": True})
        ident = row["session_id"]
        try:
            yield owner, store, row
        finally:
            removed = await store.query(
                "DELETE type::record('agent_chat_session', $id) "
                "WHERE owner_uid=$owner AND session_id=$id RETURN BEFORE;",
                {"id": ident, "owner": owner},
            )
            assert [record["session_id"] for record in removed] == [ident]
            with pytest.raises(SessionNotFound):
                await store.get(owner, ident)


def test_real_store_roundtrip_owner_isolation_revision_conflict_and_retained_tool_history():
    """Exercise actual SurrealDB writes/readback/CAS with an isolated probe subject and exact cleanup."""

    async def check():
        async with probe_session("Agent Chat live persistence probe") as (owner, store, row):
            ident = row["session_id"]
            original = copy.deepcopy(row)
            with pytest.raises(SessionNotFound):
                await store.get(owner + ":other", ident)
            assert [r["session_id"] for r in await store.list(owner)] == [ident]
            assert await store.list(owner + ":other") == []
            row = await store.claim(
                row,
                "probe-run",
                [
                    {"id": "probe-user", "role": "user", "content": "Open Sources"},
                ],
                {"page": "workspace"},
            )
            with pytest.raises(SessionConflict):
                await store.claim(original, "stale-probe", [], {})
            row["messages"].append(
                {
                    "id": "probe-assistant",
                    "role": "assistant",
                    "content": "Opening Sources.",
                    "toolCalls": [
                        {
                            "id": "probe-call",
                            "type": "function",
                            "function": {
                                "name": "navigate_workbench",
                                "arguments": '{"page":"sources"}',
                            },
                        }
                    ],
                    "metadata": {"tanstack": {"finishReason": "tool_calls"}},
                }
            )
            await store.save(row, status="awaiting_tools")
            pending = await store.get(owner, ident)
            assert session_public(pending)["messages"][-1]["parts"][-1]["state"] == "input-complete"
            wire = copy.deepcopy(pending["messages"])
            wire.append(
                {
                    "id": "probe-result",
                    "role": "tool",
                    "toolCallId": "probe-call",
                    "content": '{"ok":true,"page":"sources"}',
                }
            )
            continued = await prepare_run(
                store,
                owner,
                {
                    "threadId": ident,
                    "runId": "probe-continue",
                    "messages": wire,
                    "tools": [],
                    "forwardedProps": {"context": {"page": "sources"}},
                },
            )
            await store.save(continued, status="complete")
            saved = await store.get(owner, ident)
            assert saved["context"] == {"page": "sources"}
            assert saved["messages"][-1]["toolCallId"] == "probe-call"
            assert session_public(saved)["messages"][-1]["parts"][-1]["state"] == "complete"

    asyncio.run(check())


def test_real_expired_partial_tool_run_recovers_without_execution_and_can_resume():
    """Expire a scoped probe lease and verify canonical abort, stale-writer refusal and retry."""

    async def check():
        async with probe_session("Agent Chat crashed lease probe") as (owner, store, row):
            row = await store.claim(
                row,
                "crashed-probe",
                [
                    {"id": "u-crash", "role": "user", "content": "Show Sources"},
                ],
                {},
            )
            row["messages"].append(
                {
                    "id": "a-crash",
                    "role": "assistant",
                    "content": "Opening",
                    "toolCalls": [
                        {
                            "id": "partial-call",
                            "type": "function",
                            "function": {
                                "name": "navigate_workbench",
                                "arguments": '{"page":',
                            },
                        }
                    ],
                    "metadata": {"tanstack": {"runId": "crashed-probe"}},
                }
            )
            await store.save(row)
            stale_writer = copy.deepcopy(row)
            await store.query(
                "UPDATE type::record('agent_chat_session', $id) SET lease_until=0, revision=revision+1 "
                "WHERE owner_uid=$owner AND revision=$revision RETURN AFTER;",
                {"id": row["session_id"], "owner": owner, "revision": row["revision"]},
            )
            # This snapshot still contains the partial call; recovery must happen
            # before ordinary pending-call validation can reject the retry.
            with pytest.raises(SessionConflict, match="lease expired"):
                await prepare_run(
                    store,
                    owner,
                    {
                        "threadId": row["session_id"],
                        "runId": "retry",
                        "messages": row["messages"],
                        "tools": [],
                        "forwardedProps": {},
                    },
                )
            recovered = await store.get(owner, row["session_id"])
            assert recovered["status"] == "cancelled"
            assert recovered["messages"][-1]["toolCalls"][0]["function"]["arguments"] == '{"page":'
            assert recovered["messages"][-1]["metadata"]["tanstack"]["stopReason"] == "aborted"
            assert session_public(recovered)["messages"][-1]["parts"][-1]["state"] == "error"
            with pytest.raises(SessionConflict):
                await store.save(stale_writer)
            messages = copy.deepcopy(recovered["messages"])
            messages.append({"id": "u-retry", "role": "user", "content": "Try again"})
            resumed = await prepare_run(
                store,
                owner,
                {
                    "threadId": row["session_id"],
                    "runId": "resumed",
                    "messages": messages,
                    "tools": [],
                    "forwardedProps": {},
                },
            )
            assert resumed["status"] == "running"
            await store.save(resumed, status="complete")

    asyncio.run(check())


@pytest.mark.skipif(
    os.environ.get("AGENT_CHAT_LIVE_MODEL_TEST") != "1",
    reason="Set AGENT_CHAT_LIVE_MODEL_TEST=1 to call the existing LiteLLM proxy",
)
def test_real_proxy_stream_persists_completion_before_refresh():
    """Run an actual proxy completion through the service and read its durable UI transcript."""

    async def check():
        async with probe_session("Agent Chat live model probe") as (owner, store, row):
            claimed = await prepare_run(
                store,
                owner,
                {
                    "threadId": row["session_id"],
                    "runId": uuid4().hex,
                    "messages": [{"id": uuid4().hex, "role": "user", "content": "Say hello in one sentence."}],
                    "tools": [],
                    "forwardedProps": {},
                },
            )
            frames = [frame async for frame in run_stream(store, claimed, [])]
            assert any('"type": "TEXT_MESSAGE_CONTENT"' in frame for frame in frames)
            assert '"type": "RUN_FINISHED"' in frames[-1]
            saved = await store.get(owner, row["session_id"])
            assert saved["status"] == "complete"
            assert saved["messages"][-1]["content"].strip()
            assert session_public(saved)["messages"][-1]["parts"][0]["content"].strip()

    asyncio.run(check())
