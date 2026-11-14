"""Real proxy-list and AG-UI fixture regressions for saved model selection, without mocked services."""

from __future__ import annotations

import copy

import pytest

from server.agent_chat.models import ChatModelError, configured_model, model_catalog, session_model, validate_model
from server.agent_chat.protocol import merge_snapshot, model_messages, pending_calls
from server.agent_chat.store import SessionConflict, require_model_change_idle, session_public
from server.api.agent_chat_routes import ModelSelection, NewSession, route_error
from server.core.llm import LLMError


def conversation() -> dict:
    """Return a retained AG-UI navigation turn and its actual browser-result wire shape; no effects."""
    return {
        "session_id": "model-selection-protocol-fixture",
        "owner_uid": "model-selection-fixture-subject",
        "title": "Show Sources",
        "created_at": "2026-11-14T08:00:00Z",
        "updated_at": "2026-11-14T08:00:01Z",
        "revision": 7,
        "status": "complete",
        "model": "selected-chat-alias",
        "context": {"page": "sources"},
        "error": None,
        "messages": [
            {"id": "u1", "role": "user", "content": "Show Sources"},
            {
                "id": "a1",
                "role": "assistant",
                "content": "Opening Sources.",
                "toolCalls": [
                    {
                        "id": "call-1",
                        "type": "function",
                        "function": {"name": "open_workspace_module", "arguments": '{"module":"sources"}'},
                    }
                ],
                "metadata": {
                    "tanstack": {
                        "model": "selected-chat-alias",
                        "runId": "original-run",
                        "createdAt": "2026-11-14T08:00:01Z",
                        "finishReason": "tool_calls",
                    }
                },
            },
            {"id": "t1", "role": "tool", "toolCallId": "call-1", "content": '{"opened":true}'},
        ],
    }


def test_openai_compatible_listing_keeps_unknown_capabilities_without_provider_name_guesses():
    """The actual OpenAI listing shape cannot establish chat mode, tools or the real provider."""
    payload = {"object": "list", "data": [{"id": "default", "object": "model", "owned_by": "openai"}]}
    assert model_catalog(payload, "default") == {
        "default_model": "default",
        "models": [{"id": "default", "name": "default", "supports_tools": None}],
    }


def test_supplied_mode_and_tool_metadata_filters_non_chat_without_name_heuristics_or_private_fields():
    """Only proxy-declared modes/capabilities inform the picker; private routing fields stay private."""
    catalog = model_catalog(
        {
            "data": [
                {"id": "looks-like-an-embedding-model"},
                {"id": "not-named-embedding", "model_info": {"mode": "embedding"}},
                {
                    "id": "default",
                    "metadata": {"mode": "chat", "supports_function_calling": True, "provider": "nvidia_nim"},
                    "litellm_params": {"api_key": "private-fixture-sentinel", "model": "private-routing-model"},
                },
                {"id": "plain-chat", "mode": "chat", "supports_function_calling": False},
            ]
        },
        "default",
    )
    assert [model["id"] for model in catalog["models"]] == ["default", "looks-like-an-embedding-model", "plain-chat"]
    selected, unknown, plain = catalog["models"]
    assert selected == {
        "id": "default",
        "name": "default",
        "provider": "nvidia_nim",
        "mode": "chat",
        "supports_tools": True,
    }
    assert unknown["supports_tools"] is None
    assert plain["supports_tools"] is False
    assert "private-fixture-sentinel" not in str(catalog)
    assert "private-routing-model" not in str(catalog)


def test_duplicate_alias_conflicts_stay_unknown_and_selected_alias_is_never_fabricated():
    catalog = model_catalog(
        {
            "data": [
                {"id": "routed", "mode": "embedding", "supports_function_calling": False},
                {"id": "routed", "mode": "chat", "supports_function_calling": True},
            ]
        },
        "missing-default",
    )
    assert catalog == {
        "default_model": "missing-default",
        "models": [{"id": "routed", "name": "routed", "supports_tools": None}],
    }
    assert validate_model("routed", catalog) == "routed"
    for unavailable in ("missing-default", " routed ", "provider/not-listed"):
        with pytest.raises(ChatModelError, match="reload the proxy model list"):
            validate_model(unavailable, catalog)


def test_inconsistent_or_non_boolean_tool_metadata_stays_unknown():
    catalog = model_catalog(
        {
            "data": [
                {"id": "conflicting", "supports_tools": True, "model_info": {"supports_function_calling": False}},
                {"id": "string-flag", "metadata": {"supports_function_calling": "true"}},
            ]
        },
        "default",
    )
    assert [model["supports_tools"] for model in catalog["models"]] == [None, None]


@pytest.mark.parametrize("payload", [None, [], {}, {"data": None}, {"data": [{}]}, {"data": [{"id": ""}]}])
def test_malformed_proxy_listing_reports_an_error_instead_of_a_fake_empty_catalog(payload):
    with pytest.raises(LLMError, match="LiteLLM /models"):
        model_catalog(payload, "default")


def test_an_actually_empty_proxy_listing_remains_empty_without_inserting_default():
    assert model_catalog({"data": []}, "default") == {"default_model": "default", "models": []}


def test_saved_alias_is_in_summary_and_detail_without_changing_transcript_or_previous_execution_metadata():
    row = conversation()
    row["model"] = "next-response-alias"
    original = copy.deepcopy(row)
    summary = session_public(row, detail=False)
    detail = session_public(row)
    assert summary["model"] == detail["model"] == session_model(row) == "next-response-alias"
    assert detail["messages"][1]["metadata"]["tanstack"]["model"] == "selected-chat-alias"
    assert detail["messages"][1]["parts"][-1]["toolCallId"] == "call-1"
    assert detail["messages"][1]["parts"][-1]["content"] == '{"opened":true}'
    assert summary["message_count"] == 2
    assert "messages" not in summary
    assert row == original


def test_legacy_rows_use_configured_default_without_rewriting_saved_history():
    row = conversation()
    row.pop("model")
    original = copy.deepcopy(row)
    assert session_model(row) == session_public(row)["model"] == configured_model()
    assert row == original


def test_legacy_pending_tool_continuation_keeps_its_executed_alias_after_default_changes():
    row = conversation()
    row.pop("model")
    row["status"] = "awaiting_tools"
    original = copy.deepcopy(row)
    assert session_model(row) == "selected-chat-alias"
    assert session_public(row)["model"] == "selected-chat-alias"
    # Actual results extend the saved tool request without changing its metadata.
    merged = merge_snapshot(row["messages"][:2], row["messages"])
    assert pending_calls(merged) == []
    assert model_messages(merged, {})[-1]["tool_call_id"] == "call-1"
    assert row == original


@pytest.mark.parametrize("status", ["running", "awaiting_tools"])
def test_model_selection_locks_entire_response_and_tool_continuation_even_after_result_arrives(status):
    row = conversation()
    row["status"] = status
    original = copy.deepcopy(row)
    with pytest.raises(SessionConflict, match="Finish the current response"):
        require_model_change_idle(row)
    assert row == original


def test_unfinished_tool_history_still_locks_a_mislabelled_idle_row():
    row = conversation()
    row["messages"].pop()
    with pytest.raises(SessionConflict, match="browser-tool continuation"):
        require_model_change_idle(row)


@pytest.mark.parametrize("status,reason", [("cancelled", "aborted"), ("error", "error")])
def test_stopped_partial_tool_turn_allows_next_model_without_losing_reply_or_error(status, reason):
    row = conversation()
    row["status"] = status
    row["error"] = "Response interrupted; partial conversation retained"
    row["messages"].pop()
    row["messages"][-1]["toolCalls"][0]["function"]["arguments"] = '{"module":'
    row["messages"][-1]["metadata"]["tanstack"]["stopReason"] = reason
    original = copy.deepcopy(row)
    require_model_change_idle(row)
    detail = session_public(row)
    assert detail["error"] == original["error"]
    assert detail["messages"][-1]["parts"][0]["content"] == "Opening Sources."
    assert detail["messages"][-1]["parts"][1]["state"] == "error"
    assert row == original


def test_api_models_keep_legacy_creation_optional_and_distinguish_alias_errors_from_conflicts():
    assert NewSession(context={}).model is None
    assert NewSession(context={}, model="default").model == "default"
    assert ModelSelection(model="chosen-alias").model == "chosen-alias"
    assert route_error(ChatModelError("Unavailable alias")).status_code == 422
    assert route_error(SessionConflict("Response running")).status_code == 409
    assert route_error(LLMError("Proxy unavailable")).status_code == 503
