"""Exercise the existing candidate and decision transactions through a strict synthetic I/O fixture."""

from contextlib import nullcontext
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import pytest

from server.analysis import claim_assessment
from server.analysis import human_message_review as review
from server.analysis.human_message_extraction import _reading
from server.case_management import service

MATTER = UUID("7d2af027-de3e-48fd-940f-68f12264e152")
ACTOR = "fixture-owner"
TASKS = {"extraction": {"model": "fixture", "provider": "fixture"}}


@pytest.fixture
def fixture(monkeypatch):
    turns = [
        {
            "source_id": f"message:test{i}",
            "id": f"message:test{i}",
            "raw_id": f"sms_raw:test{i}",
            "revision": "a" * 64,
            "source_version": "fixture-version",
            "actor": f"person:test{i}",
            "actor_revision": "1",
            "thread_id": "thread:test",
            "body": body,
            "date": datetime(2026, 1, 1, 13, i, tzinfo=UTC),
        }
        for i, body in enumerate(("I saw the meeting yesterday.", "Alex called later."), 1)
    ]
    saved = {}
    decisions = {}
    publications = []
    runs = set()
    calls = []

    class DB:
        def query(self, sql, args):
            if "FROM ONLY $candidate" in sql:
                result = saved.get(str(args["candidate"]))
            elif "FROM ONLY $id" in sql:
                result = saved.get(str(args["id"]))
            elif sql.startswith("SELECT * FROM review_decision"):
                result = [decisions[args["key"]]] if args["key"] in decisions else []
            else:
                raise AssertionError(f"Unexpected query: {sql}")
            return SimpleNamespace(first=lambda: result)

    def save(_db, sql, args):
        assert "BEGIN TRANSACTION" in sql and "COMMIT TRANSACTION" in sql
        assert "message_changed" in sql
        calls.append(sql)
        if sql == review.SAVE_CANDIDATES:
            if str(args["run"]) not in runs:
                runs.add(str(args["run"]))
                for item in args["candidates"]:
                    saved.setdefault(str(item["id"]), {**item["content"], "id": item["id"]})
        elif sql == claim_assessment.PUBLISH_DECISION:
            assert [pin["id"] for pin in args["message_pins"]] == [turn["source_id"] for turn in turns]
            assert not args["related"] and not args["people"]
            row = saved[str(args["candidate"])]
            row.update(status=args["status"], decision=args["decision"], published_target=args["claim"])
            decisions[args["action"]["request_key"]] = {**args["action"], "id": args["decision"]}
            publications.append(args)
        else:
            raise AssertionError("Unexpected mutation")

    monkeypatch.setattr(review, "analysis_connection", lambda **kw: nullcontext(DB()))
    monkeypatch.setattr(claim_assessment, "analysis_connection", lambda **kw: nullcontext(DB()))
    monkeypatch.setattr(review, "_read_turns", lambda _db, _ids: turns)
    monkeypatch.setattr(review, "_checked_query", save)
    monkeypatch.setattr(claim_assessment, "_checked_query", save)
    monkeypatch.setattr(service, "get_matter", lambda matter_id: SimpleNamespace(id=matter_id))
    sample = {
        "unit": [0, 0, len(turns[0]["body"]), "observation"],
        "form": "observation",
        "speaker": "turn_author",
        "subject": "unspecified",
        "recipient": "unspecified",
        "knowledge_basis": "firsthand",
        "uncertainty": "explicit",
        "qualifiers": [],
        "times": [{"source": [0, 18, 27], "clock": "occurrence", "precision": "relative", "relative_to": None}],
    }
    event = {**sample, "unit": [0, 0, len(turns[0]["body"]), "event_candidate"], "form": "claimed_event"}
    monkeypatch.setattr(
        review,
        "preview_message_readings",
        lambda selected, _tasks: {
            "recipe": review.RECIPE,
            "status": "preview",
            "issues": [],
            "model_calls": 0,
            "candidates": [_reading(selected, sample), _reading(selected, event)],
        },
    )
    req = review.prepare_preview([turn["source_id"] for turn in turns], MATTER, ACTOR, TASKS)
    receipt = review.preview_activity(req)
    return turns, receipt, saved, publications, runs, calls


def test_preview_is_text_free_and_candidate_stage_explicit_idempotent(fixture):
    turns, receipt, saved, publications, runs, _calls = fixture
    assert all(turn["body"] not in str(receipt) for turn in turns)
    assert not saved and not publications
    reopened = review.reopen_preview(receipt)
    assert reopened["candidates"][0]["statement"] == turns[0]["body"]
    ids = [candidate["preview_id"] for candidate in receipt["candidates"]]
    with pytest.raises(ValueError, match="approve"):
        review.stage_preview(receipt, ids, "")
    assert not saved
    candidate_ids = review.stage_preview(receipt, ids, ACTOR)
    assert candidate_ids == review.stage_preview(receipt, list(reversed(ids)), ACTOR)
    assert len(saved) == 2 and len(runs) == 1 and not publications
    assert {row["candidate_type"] for row in saved.values()} == {"assertion", "event_candidate"}
    assert all(row["status"] == "pending" and row["matter_ref"] == str(MATTER) for row in saved.values())
    assert all(row["anchors"][0]["version_id"] == "fixture-version" for row in saved.values())


def test_stale_source_rejects_before_candidate_transaction(fixture):
    turns, receipt, saved, publications, _runs, calls = fixture
    turns[0]["revision"] = "b" * 64
    with pytest.raises(ValueError, match="source selection changed"):
        review.stage_preview(receipt, [receipt["candidates"][0]["preview_id"]], ACTOR)
    assert not calls and not saved and not publications


def test_p3_dispatch_claim_and_event_keep_edit_and_replay(fixture):
    turns, receipt, saved, publications, _runs, _calls = fixture
    ids = review.stage_preview(receipt, [candidate["preview_id"] for candidate in receipt["candidates"]], ACTOR)
    by_type = {saved[str(review.record_id("analysis_candidate", cid))]["candidate_type"]: cid for cid in ids}
    assert set(by_type) == {"assertion", "event_candidate"}
    for index, kind in enumerate(("assertion", "event_candidate"), 1):
        action = "accept" if kind == "assertion" else "edit"
        command = {
            "body": {
                "request_key": str(UUID(int=index)),
                "action": action,
                **({"edited": "Reviewed attributed event account"} if action == "edit" else {}),
            },
            "owner": ACTOR,
            "time": datetime.now(UTC).isoformat(),
        }
        claim_assessment._apply_decision(by_type[kind], command)
        claim_assessment._apply_decision(by_type[kind], command)
    assert [p["item_table"] for p in publications] == ["claim", "event"]
    claim, event = [p["claim_content"] for p in publications]
    assert claim["quote"] == turns[0]["body"] and claim["stance"] == "uncertain"
    assert claim["occurred"] == {"precision": "unknown"} and claim["said_at"]
    assert event["occurred"] == {"precision": "unknown"} and event["resolution_state"] == "unresolved"
    assert event["description"] == "Reviewed attributed event account" and event["rev"] == 2
    assert publications[1]["prior_content"]["rev"] == 1
    assert all(p["message_pins"] for p in publications)
