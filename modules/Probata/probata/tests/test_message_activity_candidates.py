"""Bounded fictional activity-review tests; never open private input."""

import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from server.analysis.message_activity_candidates import assemble_review, extract_activity_candidates, run_local_review
from server.analysis.message_mentions import load_schema, extract_message_mentions

ROOT = Path(__file__).resolve().parents[1]
MENTIONS = load_schema(ROOT / "registry/schemas/message_mentions.v1.schema.json")
REVIEW = load_schema(ROOT / "registry/schemas/message_activity_review.v1.schema.json")


def row(body, id="message:synthetic", date="2026-01-01T12:00:00Z"):
    return {
        "id": id,
        "body": body,
        "source": {"record": "raw:synthetic", "version": "fixture-v1"},
        "thread": "thread:synthetic",
        "direction": "sent",
        "date": date,
        "sender_id": "person:fixture",
    }


def receipt(source, values):
    class Model:
        def extract_entities_long(self, body, labels, **kwargs):
            result = {key: [] for key in labels}
            for role, text, start in values:
                result[role].append({"text": text, "start": start, "end": start + len(text), "confidence": 0.9})
            return {"entities": result}

    return extract_message_mentions(
        [source], extractor=Model(), schema=MENTIONS, model="synthetic", revision="a" * 40, threshold=0.5
    )[0]


class ActivityReviewTests(unittest.TestCase):
    def test_missed_action_recovered_and_separate_time(self):
        source = row("I left work at 5:30 and stopped at the store with Ana.")
        candidate = receipt(
            source,
            [
                ("activity_trigger", "left work", 2),
                ("place", "work", 7),
                ("place", "store", 39),
                ("person", "Ana", 50),
                ("time", "5:30", 15),
            ],
        )
        events = extract_activity_candidates(source, candidate, MENTIONS)
        self.assertEqual([event["action"] for event in events], ["left work", "stopped"])
        self.assertEqual([event["status"] for event in events], ["reported", "reported"])
        self.assertEqual(events[1]["candidate_basis"], "lexical_hint")
        self.assertTrue(any(role["exact_text"] == "5:30" and role["role"] == "time" for role in events[0]["roles"]))
        self.assertFalse(any(role["role"] == "time" for role in events[1]["roles"]))
        self.assertTrue(any(role["role"] == "companion" and role["exact_text"] == "Ana" for role in events[1]["roles"]))
        self.assertTrue(all(event["occurrence_resolved"] is False for event in events))

    def test_questions_denials_and_plans_are_not_occurrences(self):
        for body, action, status in [
            ("Are you going to the park?", "going to the park", "question"),
            ("I wasn't at the shop.", "wasn't at the shop", "denied"),
            ("I'll pick Sam up tomorrow.", "pick Sam up", "planned"),
            ("If I arrive tonight I'll call.", "arrive", "conditional"),
            ("I cancelled the meeting.", "cancelled", "cancelled"),
        ]:
            with self.subTest(body):
                source = row(body)
                found = receipt(source, [("activity_trigger", action, body.index(action))])
                events = extract_activity_candidates(source, found, MENTIONS)
                self.assertEqual(events[0]["status"], status)
                self.assertTrue(all(e["occurrence_resolved"] is False for e in events))

    def test_model_empty_explicit_whereabouts_question_denial_and_present(self):
        for body, status, place, role in [
            ("Are you going to the park?", "question", "park", "destination"),
            ("I wasn't at the shop.", "denied", "shop", "location"),
            ("I'm at work now.", "ongoing", "work", "location"),
            ("I was at school earlier.", "reported", "school", "location"),
            ("I am on my way home.", "ongoing", "home", "destination"),
        ]:
            with self.subTest(body):
                source = row(body)
                result = extract_activity_candidates(source, receipt(source, []), MENTIONS)
                self.assertEqual(len(result), 1)
                self.assertEqual(result[0]["status"], status)
                self.assertTrue(any(r["exact_text"] == place and r["role"] == role for r in result[0]["roles"]))
                self.assertFalse(result[0]["occurrence_resolved"])

    def test_future_cancellation_and_negative_opinion_not_completed(self):
        for body, action, status in [
            ("I plan to cancel the meeting.", "cancel", "planned"),
            ("I don't like working late.", "working", "unclear"),
            ("I told her she left.", "left", "reported"),
        ]:
            with self.subTest(body):
                source = row(body)
                found = receipt(source, [("activity_trigger", action, body.index(action))])
                event = extract_activity_candidates(source, found, MENTIONS)[0]
                self.assertEqual(event["status"], status)
                if "told" in body:
                    self.assertFalse(any(role["role"] == "actor" for role in event["roles"]))

    def test_merged_model_action_does_not_collapse_distinct_actions(self):
        source = row("I left work and stopped at the store.")
        found = receipt(source, [("activity_trigger", "left work and stopped", 2)])
        result = extract_activity_candidates(source, found, MENTIONS)
        self.assertEqual([event["action"] for event in result], ["left", "stopped"])

    def test_no_duplicate_or_mutated_pins(self):
        source = row("Sam left.")
        result = receipt(source, [("person", "Sam", 0)])
        with self.assertRaises(ValueError):
            assemble_review([source, source], [result], MENTIONS)
        with self.assertRaises(ValueError):
            assemble_review([source], [], MENTIONS)
        for bad in [
            dict(result, body_sha256="b" * 64),
            dict(result, source={"record": "raw:synthetic", "version": "stale"}),
            dict(
                result,
                mentions=[{"role": "person", "exact_text": "Sam", "cp_start": 1, "cp_end": 4, "confidence": 0.9}],
            ),
        ]:
            with self.assertRaises(ValueError):
                assemble_review([source], [bad], MENTIONS)

    def test_timestamp_sort_empty_and_repeated_mentions(self):
        first = row("Sam called Sam yesterday.", "message:first", "2026-01-01T11:00:00-01:00")
        second = row("", "message:second", "2026-01-01T12:01:00Z")
        found = receipt(first, [("person", "Sam", 0), ("person", "Sam", 11), ("activity_trigger", "called Sam", 4)])
        result = assemble_review([second, first], [receipt(second, []), found], MENTIONS)
        Draft202012Validator(REVIEW).validate(result)
        self.assertEqual(
            result["coverage"], {"selected": 2, "processed": 2, "failed": 0, "empty": 1, "events": 1, "mentions": 3}
        )
        self.assertEqual([x["mention_receipt"]["message_id"] for x in result["records"]], [first["id"], second["id"]])
        self.assertFalse(result["evidence_promoted"])
        self.assertEqual(result["source_kind"], "human_messaging")
        self.assertEqual(len(result["records"][0]["mention_receipt"]["mentions"]), 3)

    def test_nanosecond_order_is_not_lost(self):
        first = row("", "message:z", "2026-01-01T12:00:00.000000001Z")
        second = row("", "message:a", "2026-01-01T12:00:00.000000002Z")
        result = assemble_review([second, first], [receipt(second, []), receipt(first, [])], MENTIONS)
        self.assertEqual([x["mention_receipt"]["message_id"] for x in result["records"]], [first["id"], second["id"]])

    def test_ambiguous_fragment_not_completed(self):
        source = row("Alex at the café with José 😊 tomorrow.")
        found = receipt(
            source,
            [
                ("person", "Alex", 0),
                ("person", "José", source["body"].index("José")),
                ("place", "café", source["body"].index("café")),
            ],
        )
        result = assemble_review([source], [found], MENTIONS)
        self.assertEqual(result["records"][0]["events"], [])
        self.assertEqual(result["coverage"]["mentions"], 3)

    def test_one_model_failure_does_not_abort_other_sources(self):
        class Model:
            def extract_entities_long(self, body, labels, **kwargs):
                if body.startswith("fail"):
                    raise ValueError("synthetic failure")
                return {"entities": {key: [] for key in labels}}

        rows = [row("fail test", "message:bad"), row("I left work.", "message:good"), row("", "message:empty")]
        result = run_local_review(
            rows,
            source_failures=[],
            extractor=Model(),
            mention_schema=MENTIONS,
            model="synthetic",
            revision="a" * 40,
            threshold=0.5,
        )
        Draft202012Validator(REVIEW).validate(result)
        self.assertEqual(result["coverage"]["selected"], 3)
        self.assertEqual(result["coverage"]["processed"], 2)
        self.assertEqual(result["coverage"]["failed"], 1)
        self.assertEqual(result["coverage"]["empty"], 1)
        self.assertEqual(result["failures"][0]["message_id"], "message:bad")

    def test_schema_and_fictional_fixture_roundtrip(self):
        fixtures = json.loads((ROOT / "tests/fixtures/message_mentions_cpu.json").read_text())
        rows = [f["input"] for f in fixtures]
        receipts = [
            receipt(f["input"], [(m["role"], m["exact_text"], m["cp_start"]) for m in f["expected"]]) for f in fixtures
        ]
        result = assemble_review(rows, receipts, MENTIONS)
        Draft202012Validator(REVIEW).validate(result)
        self.assertEqual(result["coverage"]["processed"], 8)
        self.assertEqual(result["coverage"]["empty"], 2)
        for record in result["records"]:
            src = next(r for r in rows if r["id"] == record["mention_receipt"]["message_id"])
            for event in record["events"]:
                for span in [event["anchor"], event["context"], *event["roles"]]:
                    self.assertEqual(src["body"][span["cp_start"] : span["cp_end"]], span["exact_text"])


if __name__ == "__main__":
    unittest.main()
