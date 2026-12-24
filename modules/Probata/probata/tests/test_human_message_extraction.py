"""Actual reused semantic pack on fictional turns, with no provider or DB network access."""

import json
from datetime import UTC, datetime

import pytest

from server.analysis import chat_semantic
from server.analysis import human_message_extraction as extraction


def turns():
    return [
        {
            "source_id": f"message:fixture-{i}",
            "raw_id": f"sms_raw:fixture-{i}",
            "thread_id": "thread:fixture",
            "source_version": "fixture-version",
            "revision": "f" * 64,
            "actor": f"person:fixture-{i}",
            "actor_revision": "r1",
            "date": datetime(2026, 1, 1, 15, i, tzinfo=UTC),
            "body": text,
        }
        for i, text in enumerate(("I saw the meeting yesterday.", "Alex said it was cancelled."), 1)
    ]


def test_preview_reuses_pack_retains_exact_message_source_and_speaker(monkeypatch):
    calls = []

    def synthetic_reply(_model, messages, **kwargs):
        calls.append(kwargs["route"])
        assert "numbered participant is distinct" in messages[0]["content"]
        data = json.loads(messages[1]["content"].rsplit("\n", 1)[-1])
        if "checks" in data:
            assert {check["participant"] for check in data["checks"]} == {1, 2}
            return json.dumps({"proposals": [{"id": check["id"], "status": "agree"} for check in data["checks"]]})
        primary = data["primary"]
        assert [piece["participant"] for piece in primary] == [1, 2]
        assert "person:fixture" not in json.dumps(data)
        return json.dumps(
            {
                "proposals": [
                    {
                        "row": primary[0]["id"],
                        "quote": "I saw the meeting yesterday.",
                        "form": "observation",
                        "knowledge_basis": "firsthand",
                        "times": [
                            {
                                "row": primary[0]["id"],
                                "text": "yesterday",
                                "clock": "occurrence",
                                "precision": "relative",
                            }
                        ],
                    },
                    {
                        "row": primary[0]["id"],
                        "quote": "I saw the meeting yesterday.",
                        "form": "claimed_event",
                        "knowledge_basis": "firsthand",
                    },
                    {
                        "row": primary[1]["id"],
                        "quote": "Alex said it was cancelled.",
                        "form": "reported_statement",
                        "knowledge_basis": "reported",
                    },
                    {"row": primary[0]["id"], "quote": "A fabricated meeting happened.", "form": "claimed_event"},
                ]
            }
        )

    monkeypatch.setattr(chat_semantic.llm, "chat", synthetic_reply)
    settings = {
        kind: {"provider": "fixture", "model": "fixture"}
        for kind in ("extraction", "omission", "classification", "attribution")
    }
    result = extraction.preview_message_readings(turns(), settings)
    assert result["status"] == "preview" and result["model_calls"] == len(calls) == 6
    assert len(result["candidates"]) == 3
    observation, event, reported = result["candidates"]
    assert event["candidate_type"] == "event_candidate"
    assert event["status"] == "preview" and event["occurred"] == {"precision": "unknown"}
    assert observation["anchor"]["source_id"] == "message:fixture-1"
    assert observation["anchor"]["raw_id"] == "sms_raw:fixture-1"
    assert observation["anchor"]["source_version"] == "fixture-version"
    assert observation["times"][0]["source"]["exact_text"] == "yesterday"
    assert observation["occurred"] == {"precision": "unknown"}
    assert reported["reporter"]["actor"] == "person:fixture-2"
    assert reported["roles"]["speaker"] == "reported_speaker_unspecified"
    assert reported["attribution_check"] == "agree"
    assert any("invalid source reference" in issue for issue in result["issues"])


def test_unavailable_provider_returns_no_typed_candidate(monkeypatch):
    monkeypatch.setattr(chat_semantic.llm, "chat", lambda *_a, **_kw: pytest.fail("No route should be called"))
    result = extraction.preview_message_readings(turns(), {})
    assert result["candidates"] == [] and result["model_calls"] == 0
    assert any("model route unavailable" in issue for issue in result["issues"])


def test_requires_source_pins_and_conversation_order():
    rows = turns()
    with pytest.raises(ValueError, match="source order"):
        extraction.message_window(list(reversed(rows)))
    rows[0]["source_version"] = None
    with pytest.raises(ValueError, match="exact message"):
        extraction.message_window(rows)
