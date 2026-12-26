"""Source-bound local-model adapter contract tests with no model download."""
import hashlib
import unittest
from pathlib import Path

from server.analysis.message_mentions import entity_labels, extract_message_mentions, load_schema
from server.analysis.message_mentions_eval import score

SCHEMA = load_schema(Path(__file__).resolve().parents[1] / "registry/schemas/message_mentions.v1.schema.json")


def row(body, identifier="message:synthetic"):
    return {"id": identifier, "body": body, "source": {"record": "raw:synthetic", "version": "fixture-v1"},
            "thread": "thread:synthetic", "date": "2026-01-01T12:00:00Z", "direction": "sent",
            "sender_id": "person:synthetic"}


class FakeExtractor:
    def __init__(self, mentions):
        self.mentions = mentions

    def extract_entities_long(self, body, labels, **kwargs):
        assert labels == entity_labels(SCHEMA)
        assert kwargs["include_spans"] and kwargs["include_confidence"]
        return {"entities": {**{k: [] for k in labels}, **self.mentions}}


def extract(rows, mentions):
    return extract_message_mentions(rows, extractor=FakeExtractor(mentions), schema=SCHEMA,
                                    model="test", revision="a" * 40, threshold=0.5)


class TestMessageMentions(unittest.TestCase):
    def test_repeated_and_unicode_mentions_keep_offsets(self):
        receipt, = extract([row("Sam 😊 Sam")], {"person": [
            {"text": "Sam", "start": 0, "end": 3, "confidence": .9},
            {"text": "Sam", "start": 6, "end": 9, "confidence": .8},
        ]})
        self.assertEqual([m["cp_start"] for m in receipt["mentions"]], [0, 6])
        self.assertEqual(receipt["source"]["version"], "fixture-v1")
        self.assertEqual(receipt["body_sha256"], hashlib.sha256("Sam 😊 Sam".encode()).hexdigest())
        self.assertNotIn("events", receipt)
        self.assertEqual(receipt["review_state"], "candidate")

    def test_activity_is_only_a_mention(self):
        receipt, = extract([row("I might leave")], {"activity_trigger": [
            {"text": "leave", "start": 8, "end": 13, "confidence": .9},
        ]})
        self.assertEqual(receipt["mentions"][0]["role"], "activity_trigger")
        self.assertNotIn("events", receipt)

    def test_empty_and_neutral_distinct_messages(self):
        receipts = extract([row(""), row("OK", "message:second")], {})
        self.assertEqual([r["mentions"] for r in receipts], [[], []])

    def test_bad_span_rejected(self):
        for mention in [
            {"text": "Sam", "start": 1, "end": 4, "confidence": .9},
            {"text": "Sam", "start": 0, "end": 3, "confidence": float("nan")},
            {"text": "Sam", "start": 0, "end": 3, "confidence": .1},
        ]:
            with self.subTest(mention=mention), self.assertRaises(ValueError):
                extract([row("Sam")], {"person": [mention]})

    def test_missing_pin_and_duplicate_message_rejected(self):
        missing = row("Sam")
        del missing["source"]["version"]
        with self.assertRaises(ValueError):
            extract([missing], {})
        with self.assertRaises(ValueError):
            extract([row("Sam"), row("Sam")], {})

    def test_unrecognized_model_label_rejected(self):
        with self.assertRaises(ValueError):
            extract([row("Sam")], {"unrecognized": []})

    def test_eval_counts_exact_offset_and_repeated_mentions(self):
        source = row("Sam Sam")
        receipts = extract([source], {"person": [
            {"text": "Sam", "start": 4, "end": 7, "confidence": .9},
        ]})
        fixtures = [{"input": source, "expected": [
            {"role": "person", "exact_text": "Sam", "cp_start": 0, "cp_end": 3},
            {"role": "person", "exact_text": "Sam", "cp_start": 4, "cp_end": 7},
        ]}]
        metrics = score(fixtures, receipts)["micro"]
        self.assertEqual((metrics["tp"], metrics["fp"], metrics["fn"]), (1, 0, 1))

    def test_eval_rejects_mismatched_revision_and_missing_record(self):
        source = row("Sam")
        receipt, = extract([source], {})
        fixture = {"input": source, "expected": []}
        with self.assertRaises(ValueError):
            score([fixture], [])
        receipt["body_sha256"] = "wrong"
        with self.assertRaises(ValueError):
            score([fixture], [receipt])


if __name__ == "__main__":
    unittest.main()
