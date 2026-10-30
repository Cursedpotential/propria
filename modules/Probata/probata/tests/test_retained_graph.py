"""Verify candidate/source preservation and safe retry without a live store.

Inputs: U12's exact recorded result. Outputs: unittest assertions; no network,
models or canonical data writes. Live persistence is a separate integration gate.
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import replace
from pathlib import Path
import unittest

from server.analysis.retained_graph import GraphConflict, LaneMapping, ResultPin, RetainedGraph, prepare

RAW = (Path(__file__).parent / "fixtures" / "retained-graph-result-u12.json").read_bytes()
PIN = ResultPin(
    "wb_graph_early_20261024",
    "synthetic-collection",
    "fixture://u12/retained-graph-result",
    "8f7722de386bfe0ae8c936edb690850823472894",
    hashlib.sha256(RAW).hexdigest(),
    "fixture-generation-1",
    "1",
)
MAPPING = LaneMapping("evidence", "isolated-test-only", "go-kimi-k3", "retained-window/v2", "synthetic-map-v1")


class PreparationTests(unittest.TestCase):
    def test_exact_u12_bytes_and_all_candidates_accounted(self):
        self.assertEqual(PIN.result_sha256, "4da86e437d11f052cbb7ff45ad9474a41c2d3533957e254f0f4873d3c5772141")
        plan = prepare(PIN, RAW, MAPPING)
        body = json.loads(RAW)
        self.assertEqual(len(plan["rows"]), 8)
        for row in plan["rows"]:
            family, ordinal = row["locator"].strip("/").split("/")
            self.assertEqual(row["candidate"], body[family][int(ordinal)])
        self.assertEqual(len({r["id"] for r in plan["rows"]}), 8)

    def test_exact_u12_per_unit_coverage_and_provenance_survive(self):
        body = json.loads(RAW)
        metadata = prepare(PIN, RAW, MAPPING)["metadata"]
        self.assertEqual(
            metadata,
            {
                k: v
                for k, v in body.items()
                if k not in ("people", "places", "organizations", "events", "statements", "relationships")
            },
        )
        self.assertEqual(
            metadata["outcomes"],
            [
                {"unit_id": "unit:a", "status": "processed", "shown_codepoints": 114, "total_codepoints": 114},
                {"unit_id": "unit:b", "status": "processed", "shown_codepoints": 32, "total_codepoints": 32},
                {"unit_id": "unit:c", "status": "processed", "shown_codepoints": 31, "total_codepoints": 31},
            ],
        )
        self.assertEqual(metadata["model_id"], "fixture-kimi")
        self.assertEqual(metadata["attempts"], 1)
        self.assertNotIn("units", metadata)
        self.assertNotIn("reason", metadata)

    def test_partial_reason_retry_and_per_unit_failure_are_preserved(self):
        body = json.loads(RAW)
        body.update(status="partial", reason="result_support_budget", attempts=2, ungrounded=1)
        body["outcomes"][1].update(status="partial", code="prefix_only", shown_codepoints=12)
        body["outcomes"][2].update(status="failed", code="provider_failed", shown_codepoints=0)
        raw = json.dumps(body).encode()
        plan = prepare(replace(PIN, result_sha256=hashlib.sha256(raw).hexdigest()), raw, MAPPING)
        for key in ("outcomes", "reason", "status", "attempts", "ungrounded", "family_coverage", "model_id"):
            self.assertEqual(plan["metadata"][key], body[key])

    def test_null_and_nonobject_candidates_remain_unsupported_and_exact(self):
        body = json.loads(RAW)
        values = [None, "unparsed account", 42, False, ["unparsed account"]]
        body["relationships"] = values
        raw = json.dumps(body).encode()
        plan = prepare(replace(PIN, result_sha256=hashlib.sha256(raw).hexdigest()), raw, MAPPING)
        rows = [r for r in plan["rows"] if r["family"] == "relationships"]
        self.assertEqual([r["candidate"] for r in rows], values)
        self.assertTrue(all(r["status"] == "unsupported" and r["reason"] == "candidate is not an object" for r in rows))

    def test_missing_mapping_retains_every_candidate_without_inventing_lane(self):
        plan = prepare(PIN, RAW, None)
        self.assertTrue(all(r["status"] == "unmapped" for r in plan["rows"]))
        self.assertIsNone(plan["pin"]["mapping"])

    def test_denial_modality_relative_time_and_repeated_support_survive(self):
        plan = prepare(PIN, RAW, MAPPING)
        claims = [r["candidate"] for r in plan["rows"] if r["family"] == "relationships"]
        self.assertEqual(len(claims), 3)
        self.assertTrue(any(c["qualifiers"]["negation"] for c in claims))
        self.assertTrue(any(c["qualifiers"]["modality"] for c in claims))
        self.assertTrue(any(c["qualifiers"]["time"] for c in claims))
        self.assertTrue(any(len(c["source_spans"]) > 1 for c in claims))
        self.assertTrue(all(s["time"]["kind"] == "unknown" for c in claims for s in c["source_spans"]))

    def test_result_version_generation_collection_and_lane_are_independent_pins(self):
        original = prepare(PIN, RAW, MAPPING)
        self.assertEqual(original, prepare(PIN, RAW, MAPPING))
        for pin in (
            replace(PIN, result_version="successor"),
            replace(PIN, generation="2"),
            replace(PIN, collection_id="different"),
            replace(PIN, scope="other"),
            replace(PIN, collection_revision="2"),
        ):
            other = prepare(pin, RAW, MAPPING)
            self.assertNotEqual(original["id"], other["id"])
            self.assertTrue(set(r["id"] for r in original["rows"]).isdisjoint(r["id"] for r in other["rows"]))
        self.assertNotEqual(original["id"], prepare(PIN, RAW, replace(MAPPING, lane="sat-temporal"))["id"])

    def test_collection_revision_requires_exact_positive_int64_string(self):
        from dataclasses import asdict

        fields = asdict(PIN)
        del fields["collection_revision"]
        with self.assertRaises(TypeError):
            ResultPin(**fields)
        for value in (
            None,
            True,
            1,
            1.0,
            "",
            "0",
            "01",
            "+1",
            "-1",
            "1.0",
            "1e0",
            " 1",
            "1\n",
            "١",
            "９",
            "9223372036854775808",
            "9" * 3000,
        ):
            with self.subTest(value=repr(value)[:50]), self.assertRaises(ValueError):
                replace(PIN, collection_revision=value)
        for value in ("1", "9007199254740992", "9007199254740993", "9223372036854775807"):
            plan = prepare(replace(PIN, collection_revision=value), RAW, MAPPING)
            self.assertEqual(plan["pin"]["collection_revision"], value)
        lower = prepare(replace(PIN, collection_revision="9007199254740992"), RAW, MAPPING)
        higher = prepare(replace(PIN, collection_revision="9007199254740993"), RAW, MAPPING)
        self.assertNotEqual(lower["id"], higher["id"])

    def test_wrong_result_mapping_and_missing_families_fail(self):
        with self.assertRaises(ValueError):
            prepare(PIN, RAW + b" ", MAPPING)
        with self.assertRaises(ValueError):
            prepare(PIN, RAW, replace(MAPPING, extractor="semantica"))
        body = json.loads(RAW)
        del body["relationships"]
        raw = json.dumps(body).encode()
        with self.assertRaises(ValueError):
            prepare(replace(PIN, result_sha256=hashlib.sha256(raw).hexdigest()), raw, MAPPING)

    def test_unsupported_event_remains_accounted(self):
        body = json.loads(RAW)
        body["events"].append({"record_id": "unknown-time", "date": None})
        raw = json.dumps(body).encode()
        plan = prepare(replace(PIN, result_sha256=hashlib.sha256(raw).hexdigest()), raw, MAPPING)
        event = next(r for r in plan["rows"] if r["family"] == "events")
        self.assertEqual(event["status"], "unsupported")
        self.assertEqual(event["candidate"]["date"], None)


class ReadbackTests(unittest.TestCase):
    def setUp(self):
        self.plan = prepare(PIN, RAW, MAPPING)
        self.adapter = RetainedGraph(None, MAPPING)

    def test_missing_constraint_fails_before_connection_or_write(self):
        self.adapter._read = lambda *args: []
        with self.assertRaisesRegex(ValueError, "constraint"):
            self.adapter.project(self.plan)

    def test_existing_conflict_never_rewrites(self):
        self.adapter._check_constraint = lambda: None
        self.adapter._read = lambda *args: [{"payload": "different"}]
        with self.assertRaises(GraphConflict):
            self.adapter.project(self.plan)

    def test_existing_exact_result_reconciles_without_write(self):
        from server.analysis.retained_graph import _json

        self.adapter._check_constraint = lambda: None
        self.adapter._read = lambda *args: [{"payload": _json(self.plan)}]
        self.adapter.verify = lambda plan: {"status": "independently verified"}
        self.assertEqual(self.adapter.project(self.plan)["status"], "independently verified")

    def test_corrupt_identity_fails_before_read(self):
        altered = copy.deepcopy(self.plan)
        altered["rows"][0]["id"] = "forged"
        with self.assertRaisesRegex(ValueError, "identities"):
            self.adapter.project(altered)

    def test_legacy_and_missing_revision_plans_refused_before_io(self):
        for version in ("retained-graph/v1", "retained-graph/v2"):
            altered = copy.deepcopy(self.plan)
            altered["pin"]["adapter"] = version
            with self.assertRaisesRegex(ValueError, "unsupported graph adapter"):
                self.adapter.project(altered)
        altered = copy.deepcopy(self.plan)
        del altered["pin"]["collection_revision"]
        with self.assertRaisesRegex(ValueError, "collection_revision"):
            self.adapter.project(altered)

    def test_cross_revision_page_and_inspect_refused_before_candidate_read(self):
        from server.analysis.retained_graph import _json

        reads = []

        def read(query, args):
            reads.append(query)
            return [{"payload": _json(self.plan)}]

        self.adapter._read = read
        for method in ("page", "inspect"):
            with self.subTest(method=method), self.assertRaisesRegex(ValueError, "authorized immutable"):
                if method == "page":
                    self.adapter.page(replace(PIN, collection_revision="2"), self.plan["id"])
                else:
                    self.adapter.inspect(
                        replace(PIN, collection_revision="2"), self.plan["id"], self.plan["rows"][0]["id"]
                    )
        self.assertEqual(len(reads), 2)
        self.assertTrue(all("HAS_CANDIDATE" not in query for query in reads))

    def test_legacy_page_and_inspect_are_not_relabeled(self):
        from server.analysis.retained_graph import _json

        for version in ("retained-graph/v1", "retained-graph/v2"):
            legacy = copy.deepcopy(self.plan)
            legacy["pin"].pop("collection_revision")
            legacy["pin"]["adapter"] = version
            self.adapter._read = lambda *args: [{"payload": _json(legacy)}]
            with self.assertRaisesRegex(ValueError, "authorized immutable"):
                self.adapter.page(PIN, self.plan["id"])
            with self.assertRaisesRegex(ValueError, "authorized immutable"):
                self.adapter.inspect(PIN, self.plan["id"], self.plan["rows"][0]["id"])

    def test_page_bounds_and_wrong_selection_rejected(self):
        for limit in (0, 101, True):
            with self.assertRaises(ValueError):
                self.adapter.page(PIN, self.plan["id"], limit=limit)
        self.adapter._read = lambda *args: []
        with self.assertRaisesRegex(ValueError, "authorized"):
            self.adapter.page(PIN, self.plan["id"])

    def test_unknown_commit_with_unavailable_readback_does_not_retry_write(self):
        writes = []

        class Session:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def write_transaction(self, function):
                writes.append(function)
                raise TimeoutError("unknown commit")

        class Driver:
            def session(self, **kwargs):
                return Session()

        self.adapter.driver = Driver()
        self.adapter._check_constraint = lambda: None
        self.adapter._read = lambda *args: []
        receipt = self.adapter.project(self.plan)
        self.assertEqual(receipt["status"], "unknown")
        self.assertEqual(len(writes), 1)

    def test_page_rejects_row_that_differs_from_committed_result(self):
        from server.analysis.retained_graph import _json

        calls = iter(
            [
                [{"payload": _json(self.plan)}],
                [{"total": 8, "remaining": 8}],
                [{"payload": _json({**self.plan["rows"][0], "reason": "changed"})}],
            ]
        )
        self.adapter._read = lambda *args: next(calls)
        with self.assertRaisesRegex(GraphConflict, "page differs"):
            self.adapter.page(PIN, self.plan["id"], limit=1)


if __name__ == "__main__":
    unittest.main()
