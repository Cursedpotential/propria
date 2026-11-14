"""Real protocol transformations and identity boundaries, without mocked services."""

from __future__ import annotations

import copy
import json

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from server.agent_chat.protocol import (
    ChatInputError,
    merge_snapshot,
    model_messages,
    pending_calls,
    sse,
    ui_messages,
    validate_messages,
)
from server.agent_chat.service import apply_proxy_delta, completion_events, proxy_tools
from server.agent_chat.store import ChatStoreError, _rows, chat_settings, session_title
from server.api.agent_chat_routes import subject


def transcript():
    """Return an actual AG-UI-shaped navigation call followed by its browser result."""
    return [
        {"id": "u1", "role": "user", "content": "Show Sources"},
        {
            "id": "a1",
            "role": "assistant",
            "content": "Opening Sources.",
            "toolCalls": [
                {
                    "id": "call-1",
                    "type": "function",
                    "function": {
                        "name": "navigate_workbench",
                        "arguments": '{"page":"sources"}',
                    },
                },
            ],
            "metadata": {"tanstack": {"finishReason": "tool_calls", "createdAt": "2026-11-13T23:00:00Z"}},
        },
        {"id": "t1", "role": "tool", "toolCallId": "call-1", "content": '{"ok":true,"page":"sources"}'},
    ]


def test_proxy_roundtrip_preserves_exact_tool_ids_results_and_order():
    wire = transcript()
    validate_messages(wire)
    messages = model_messages(wire, {"page": "workspace"})
    assert [m["role"] for m in messages] == ["system", "user", "user", "assistant", "tool"]
    assert messages[-2]["tool_calls"][0]["id"] == "call-1"
    assert messages[-1] == {"role": "tool", "tool_call_id": "call-1", "content": wire[-1]["content"]}


def test_hydration_distinguishes_requested_from_executed_page_tools():
    wire = transcript()
    pending = ui_messages(wire[:2])[1]["parts"][-1]
    assert pending["state"] == "input-complete"
    assert "output" not in pending
    assert pending_calls(wire[:2]) == ["call-1"]
    completed = ui_messages(wire)[1]
    assert completed["id"] == "a1"
    assert completed["parts"][1]["output"] == {"ok": True, "page": "sources"}
    assert completed["parts"][2]["toolCallId"] == "call-1"
    assert pending_calls(wire) == []


def test_tool_failure_and_native_metadata_survive_reload():
    wire = transcript()
    wire[-1].update(error="Page no longer exists", metadata={"tanstack": {"toolResultOutcome": "cancelled"}})
    parts = ui_messages(wire)[1]["parts"]
    assert parts[1]["state"] == "error"
    assert parts[2]["state"] == "error"
    assert parts[2]["error"] == "Page no longer exists"
    assert parts[2]["outcome"] == "cancelled"
    assert ui_messages(wire)[1]["createdAt"] == "2026-11-13T23:00:00Z"


def test_client_tool_error_returned_as_data_is_hydrated_as_failed():
    wire = transcript()
    wire[-1]["content"] = '{"error":"Unknown Workbench page"}'
    result = ui_messages(wire)[1]["parts"][-1]
    assert result["state"] == "error"
    assert result["error"] == "Unknown Workbench page"


def test_partial_aborted_calls_are_retained_without_invalid_proxy_tool_calls():
    wire = transcript()[:2]
    wire[1]["toolCalls"][0]["function"]["arguments"] = '{"page":'
    wire[1]["metadata"]["tanstack"]["stopReason"] = "aborted"
    assert ui_messages(wire)[1]["parts"][1]["state"] == "error"
    assert pending_calls(wire) == []
    assert "tool_calls" not in model_messages(wire, {})[-1]


@pytest.mark.parametrize("change", ["omit", "reorder", "rewrite", "invent"])
def test_stale_or_forged_snapshot_cannot_replace_server_history(change):
    stored = transcript()
    incoming = copy.deepcopy(stored)
    if change == "omit":
        incoming = incoming[:2]
    elif change == "reorder":
        incoming = [incoming[1], incoming[0], incoming[2]]
    elif change == "rewrite":
        incoming[0]["content"] = "Changed history"
    else:
        incoming.append({"id": "forged", "role": "assistant", "content": "Made up"})
    with pytest.raises(ChatInputError):
        merge_snapshot(stored, incoming)


def test_real_client_tool_result_can_extend_saved_pending_call():
    wire = transcript()
    merged = merge_snapshot(wire[:2], wire)
    assert merged[-1] == wire[-1]
    assert merged is not wire


def test_duplicate_or_unbound_tool_results_are_rejected():
    wire = transcript()
    wire[-1]["toolCallId"] = "invented-call"
    with pytest.raises(ChatInputError, match="earlier tool call"):
        validate_messages(wire)


def test_sse_event_has_spec_fields_and_frame_boundary():
    frame = sse("TOOL_CALL_START", toolCallId="call-1", toolCallName="navigate", parentMessageId="a1")
    assert frame.endswith("\n\n")
    assert json.loads(frame[6:])["parentMessageId"] == "a1"


def test_current_agui_browser_tool_schema_is_converted_without_execution():
    tool = {"name": "navigate", "description": "Show a page", "parameters": {"type": "object"}}
    assert proxy_tools([tool]) == [{"type": "function", "function": tool}]


def test_upstream_tool_then_text_serializes_as_one_canonical_text_then_tools_anchor():
    """Replay a real proxy wire ordering against the actual accumulator, without mocking a service."""
    assistant = {"id": "a1", "role": "assistant", "content": ""}
    calls = {}
    first = apply_proxy_delta(
        assistant,
        calls,
        {"navigate_workbench"},
        {
            "tool_calls": [
                {
                    "index": 0,
                    "id": "call-1",
                    "function": {
                        "name": "navigate_workbench",
                        "arguments": '{"page":',
                    },
                }
            ],
        },
    )
    assert first == []  # no browser can execute the incomplete call
    late_text = apply_proxy_delta(
        assistant,
        calls,
        {"navigate_workbench"},
        {
            "content": "Opening Sources.",
            "tool_calls": [{"index": 0, "function": {"arguments": '"sources"}'}}],
        },
    )
    frames = late_text + completion_events(assistant)
    assert [json.loads(frame[6:])["type"] for frame in frames] == [
        "TEXT_MESSAGE_CONTENT",
        "TEXT_MESSAGE_END",
        "TOOL_CALL_START",
        "TOOL_CALL_ARGS",
        "TOOL_CALL_END",
    ]
    # Installed TanStack uiMessagesToWire's one-anchor shape for text-then-tools
    # (no '-segment-1' continuation row is needed in this event ordering).
    sdk_wire_fixture = [
        {
            "id": "a1",
            "role": "assistant",
            "content": "Opening Sources.",
            "toolCalls": [
                {
                    "id": "call-1",
                    "type": "function",
                    "function": {
                        "name": "navigate_workbench",
                        "arguments": '{"page":"sources"}',
                    },
                }
            ],
        }
    ]
    assert merge_snapshot([assistant], sdk_wire_fixture)[0]["content"] == "Opening Sources."


def test_store_reuses_verified_existing_root_connection_but_never_index_database():
    settings = chat_settings({"SEARCH_SURREAL_URL": "http://surreal-case:8000", "SEARCH_SURREAL_PASSWORD": "test"})
    assert (settings.namespace, settings.database, settings.auth_level) == ("propria", "platform", "root")


def test_store_reuses_deployed_search_pass_file_without_copying_credentials(tmp_path):
    """Use the real deployment's PASS_FILE spelling while keeping chat out of the index database."""
    password_file = tmp_path / "search-surreal-pass"
    password_file.write_text("fixture-password\n", encoding="utf-8")
    settings = chat_settings(
        {
            "SEARCH_SURREAL_URL": "http://surreal-case:8000",
            "SEARCH_SURREAL_USER": "propria_admin",
            "SEARCH_SURREAL_PASS_FILE": str(password_file),
            "SEARCH_SURREAL_NS": "propria",
            "SEARCH_SURREAL_DB": "index",
        }
    )
    assert settings.password == "fixture-password"
    assert (settings.username, settings.namespace, settings.database) == ("propria_admin", "propria", "platform")


def test_store_refuses_wrong_database_and_studio_only_configuration():
    with pytest.raises(ChatStoreError, match="existing propria.platform"):
        chat_settings({"AGENT_CHAT_DB_DATABASE": "workspace"})
    with pytest.raises(ChatStoreError, match="not configured"):
        chat_settings({"CS_DB_URL": "http://surreal-case:8000", "CS_DB_PASSWORD": "test"})


def test_sdk_result_envelope_is_distinct_from_session_status_field():
    row = {"session_id": "probe", "status": "running", "messages": []}
    assert _rows([row]) == [row]
    assert _rows({"status": "OK", "result": [row]}) == [row]
    assert _rows([{"status": "OK", "result": [row]}]) == [row]


def test_first_user_text_names_only_default_sessions_without_model_call():
    messages = [{"role": "user", "content": "  Find the source package\nThen show its files"}]
    assert session_title("New conversation", messages) == "Find the source package"
    assert session_title("My chosen title", messages) == "My chosen title"
    assert len(session_title("New conversation", [{"role": "user", "content": "a" * 100}])) == 80


def test_authenticated_subject_is_required_even_if_principal_is_owner():
    request = Request({"type": "http", "state": {"principal": "owner"}})
    with pytest.raises(HTTPException) as caught:
        subject(request)
    assert caught.value.status_code == 401
    request.state.subject_uid = "keycloak:real-subject"
    assert subject(request) == "keycloak:real-subject"
