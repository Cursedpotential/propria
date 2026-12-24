"""Standalone human-message staging must not require an AI claim or publish before P3."""

from contextlib import nullcontext
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import pytest
from pydantic import TypeAdapter, ValidationError

from server.analysis import claim_assessment
from server.analysis import message_stretch_review as review
from server.analysis.message_discourse import DiscourseReceipt, pin_discourse_run
from server.api.message_sentiment_routes import StandaloneStretchReviewInput, StretchReviewInput
from server.case_management import service

MATTER = UUID("de2af027-de3e-48fd-940f-68f12264e152")
REVISION = "a" * 64
THREAD = "thread:synthetic"
ACTOR = "owner:fixture"


@pytest.fixture
def completed_run(monkeypatch):
    rows = []
    turns = []
    for index, body in enumerate(("May we meet at noon?", "Yes, noon works."), 1):
        date = datetime(2026, 1, 1, 12, index, tzinfo=UTC)
        row = {
            "message_id": f"message:test{index}",
            "thread_id": THREAD,
            "raw_id": f"sms_raw:test{index}",
            "speaker": f"person:test{index}",
            "platform": "sms",
            "said_at": date.isoformat(),
            "body": body,
            "source_version": "fixture-version",
            "date": date,
        }
        rows.append(row)
        turns.append(
            {
                "id": row["message_id"],
                "source_id": row["message_id"],
                "raw_id": row["raw_id"],
                "thread_id": THREAD,
                "body": body,
                "source_version": row["source_version"],
                "actor": row["speaker"],
                "actor_revision": "1",
                "revision": REVISION,
            }
        )
    pin = pin_discourse_run(rows, "fixture-model", "fixture-decision")
    receipt = DiscourseReceipt(
        run_id=pin["run_id"],
        recipe=pin["recipe"],
        model=pin["model"],
        decision_model=pin["decision_model"],
        thread_id=THREAD,
        cutoff=rows[-1]["said_at"],
        inputs=[
            {key: row[key] for key in ("message_id", "raw_id", "platform", "said_at", "source_version")} for row in rows
        ],
        chunks=[
            {
                "window_start": 1,
                "target_start": 1,
                "target_end": 2,
                "stretches": [
                    {
                        "start": 1,
                        "end": 2,
                        "description": "The speakers agree on noon.",
                        "polarity": "positive",
                        "tone": "matter-of-fact",
                        "conversation_type": "agreeing",
                        "outcome": "accepted",
                    }
                ],
            }
        ],
    )
    written = []

    class FixtureDB:
        def query(self, query, _bindings):
            if query.startswith("SELECT payload"):
                return SimpleNamespace(first=lambda: {"payload": written[-1]["candidates"][0]["content"]["payload"]})
            if query.startswith("SELECT VALUE matter_ref"):
                return SimpleNamespace(first=lambda: str(MATTER))
            raise AssertionError("Unexpected query")

    def save(_db, query, bindings):
        assert query == review.SAVE_CANDIDATES
        written.append(bindings)

    monkeypatch.setattr(review, "analysis_connection", lambda **kw: nullcontext(FixtureDB()))
    monkeypatch.setattr(review, "read_selection", lambda _selection: rows)
    monkeypatch.setattr(review, "_read_turns", lambda _db, _ids: turns)
    monkeypatch.setattr(review, "_checked_query", save)
    monkeypatch.setattr(service, "get_matter", lambda matter_id: SimpleNamespace(id=matter_id))
    return receipt, written, turns


def test_standalone_scope_gate_rejects_before_candidate_write(completed_run):
    receipt, written, _turns = completed_run
    with pytest.raises(ValueError, match="Owner must approve"):
        review.stage_message_stretch(receipt, None, "message:test1", REVISION, matter_id=MATTER)
    assert written == []


def test_standalone_exact_pin_pending_and_repeat_identity(completed_run, monkeypatch):
    receipt, written, turns = completed_run
    monkeypatch.setattr(
        claim_assessment, "read_assessment", lambda *_: pytest.fail("Standalone cannot require an AI claim")
    )
    opts = {"matter_id": MATTER, "approved_by": ACTOR, "stretch_start": 1}
    candidate = review.stage_message_stretch(receipt, None, "message:test2", REVISION, **opts)
    assert candidate == review.stage_message_stretch(receipt, None, "message:test2", REVISION, **opts)
    item = written[0]["candidates"][0]["content"]
    assert item["candidate_type"] == "behavior_observation"
    assert item["status"] == "pending" and item["matter_ref"] == str(MATTER)
    assert item["exact_text"] == turns[1]["body"]
    assert [anchor["locator"] for anchor in item["anchors"]] == [turn["raw_id"] for turn in turns]
    assert written[0]["message_pins"] == item["payload"]["message_pins"]
    assert item["payload"]["scope_approval"] == {
        "matter_id": str(MATTER),
        "approved_by": ACTOR,
        "selection_run": receipt.run_id,
    }
    assert "comparison_candidate" not in item["payload"]


def test_standalone_rejects_stale_pin_and_unknown_anchor(completed_run):
    receipt, written, _turns = completed_run
    opts = {"matter_id": MATTER, "approved_by": ACTOR, "stretch_start": 1}
    with pytest.raises(ValueError, match="changed"):
        review.stage_message_stretch(receipt, None, "message:test2", "b" * 64, **opts)
    with pytest.raises(ValueError, match="outside this run"):
        review.stage_message_stretch(receipt, None, "message:wrong", REVISION, **opts)
    assert written == []


def test_original_comparison_path_preserves_candidate_identity(completed_run, monkeypatch):
    receipt, written, _turns = completed_run
    claim = "b" * 64
    monkeypatch.setattr(
        claim_assessment,
        "read_assessment",
        lambda *_: {"messages": [{"source_id": "message:test1", "revision": REVISION, "thread_id": THREAD}]},
    )
    candidate = review.stage_message_stretch(receipt, claim, "message:test1", REVISION)
    assert candidate == review.key([receipt.run_id, 1, 2, claim])
    assert written[0]["candidates"][0]["content"]["payload"]["comparison_candidate"] == claim


def test_request_union_requires_explicit_scope_and_rejects_ambiguous_request():
    adapter = TypeAdapter(StretchReviewInput | StandaloneStretchReviewInput)
    source = {"source_id": "message:test1", "revision": REVISION}
    assert isinstance(adapter.validate_python({**source, "comparison_candidate": "b" * 64}), StretchReviewInput)
    standalone = {**source, "matter_id": str(MATTER), "approve_source_scope": True}
    assert isinstance(adapter.validate_python(standalone), StandaloneStretchReviewInput)
    for invalid in (
        {**standalone, "approve_source_scope": False},
        {**source, "matter_id": str(MATTER)},
        {**standalone, "comparison_candidate": "b" * 64},
    ):
        with pytest.raises(ValidationError):
            adapter.validate_python(invalid)
