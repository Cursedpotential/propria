"""Verify U01 with retained synthetic files and the real model-free extractor.

Inputs: U03 fixture plus controlled failures. Outputs: unittest assertions and
retained files under .local/u01-verification. Effects: isolated file writes only;
no cleanup, database, provider, live workflow, graph or production operations.
"""

from __future__ import annotations

import asyncio
import copy
import json
import os
import socket
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from urllib.request import url2pathname
from uuid import uuid4

from temporalio.converter import DataConverter
from temporalio.exceptions import ApplicationError
from temporalio.testing import ActivityEnvironment
from tests.test_portable_master_reopen import fixture, save

from server.analysis import ai_content
from server.analysis import retained_result_io
from server.analysis.portable_master.reopen import MasterInvalid, digest, reopen
from server.analysis.retained_extraction import _ground_page, run_retained_page
from server.analysis.retained_extraction_contracts import RetainedPageRequest, RetainedSourceRef
from server.temporal.entity_event_activities import extract_retained_semantica_activity
from server.tools.extractors.entity_events import semantica_extractor
from server.tools.extractors.entity_events.pages import Message

RUN_ROOT = Path(__file__).resolve().parents[1] / ".local" / "u01-verification" / uuid4().hex
SECRET = "Alice Smith met Bob Jones. PRIVATE-SYNTHETIC-BODY-321"


class RetainedExecutionTests(unittest.TestCase):
    def setUp(self):
        self.root = RUN_ROOT / self._testMethodName
        self.closure = self.root / "masters" / "conversation-1"
        self.manifest, self.records, _ = fixture(self.closure)
        self.records["units"][0]["content"][0]["text"] = SECRET
        save(self.closure, self.manifest, self.records)
        pin = digest((self.closure / "manifest.json").read_bytes())
        self.request = RetainedPageRequest(
            "operation-1",
            RetainedSourceRef("conversation-1", self.manifest["master_id"], 1, pin["value"], pin["byte_length"]),
            "semantica",
            ["unit:0", "unit:2"],
            "LIVE",
        )
        self.env = patch.dict(
            os.environ, {"AI_MASTER_ROOT": str(self.root / "masters"), "AI_CONTENT_ROOT": str(self.root / "results")}
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def result(self, receipt):
        return json.loads(Path(url2pathname(urlsplit(receipt["result_ref"]).path)).read_bytes())

    def test_u03_native_locator_mapping_selects_exact_published_unit(self):
        from tests.test_portable_master_consolidation import node, raw, source

        from server.analysis.portable_master.compose import compose
        from server.analysis.portable_master.files import load_context, publish
        from server.analysis.portable_master.native import decode

        native = {"id": "11111111-2222-3333-4444-555555555555", "mapping": {"n1": node(SECRET)}}
        draft = compose(decode(source(), raw(native)), created_at="2026-10-21T12:00:00Z")
        published_root = self.root / "composed"
        published = publish(draft, published_root)
        package = Path(published["package_path"])
        available = load_context(package)
        mapping = [
            row
            for row in available["manifest"]["extensions"]["propria.locators"]
            if row["source_version_id"] == "source:one" and row["native_locator"] == "/mapping/n1"
        ]
        self.assertEqual(len(mapping), 1)
        row = mapping[0]
        self.assertEqual((row["contract"], row["precision"]), ("ai-master-locator/v1", "native_component"))
        pin = published["manifest_digest"]
        request = RetainedPageRequest(
            "native-operation",
            RetainedSourceRef(
                package.relative_to(published_root).as_posix(),
                row["master_id"],
                row["generation"],
                pin["value"],
                pin["byte_length"],
            ),
            "semantica",
            [row["unit_id"]],
            "LIVE",
        )
        with patch.dict(os.environ, {"AI_MASTER_ROOT": str(published_root)}):
            receipt = ActivityEnvironment().run(extract_retained_semantica_activity, request)
        self.assertEqual((receipt["status"], receipt["processed"]), ("success", 1))
        support = self.result(receipt)["support"][row["unit_id"]]
        self.assertEqual(support["branch_id"], row["branch_id"])
        self.assertEqual(support["native_component_locators"], [row])
        self.assertEqual(support["text_origin"], "retained_content_projection")
        self.assertIn({"source_id": "source:one", "locator": "/mapping/n1"}, support["source_refs"])
        self.assertFalse(published["production_storage"])

    def test_unmapped_native_node_is_an_explicit_unsupported_unit(self):
        self.records["units"][0]["kind"] = "chat.node"
        save(self.closure, self.manifest, self.records)
        pin = digest((self.closure / "manifest.json").read_bytes())
        self.request.source.manifest_sha256, self.request.source.manifest_bytes = pin["value"], pin["byte_length"]
        result = run_retained_page(self.request)
        self.assertEqual((result["status"], result["processed"], result["unsupported"]), ("partial", 1, 1))

    def test_real_direct_activity_roundtrip_reader_and_grounding(self):
        with (
            patch("sqlalchemy.create_engine", side_effect=AssertionError("no PG")),
            patch.object(socket.socket, "connect", side_effect=AssertionError("no network")),
        ):
            direct = run_retained_page(self.request)
        with patch.object(semantica_extractor, "extract_page", side_effect=AssertionError("must reuse commit")):
            repeated = ActivityEnvironment().run(extract_retained_semantica_activity, self.request)
        self.assertEqual(direct, repeated)
        self.assertEqual(direct["status"], "success")
        self.assertEqual(direct["processed"], 2)
        self.assertGreater(direct["entities"], 0)
        bundle = self.result(direct)
        master = reopen(self.closure, digest((self.closure / "manifest.json").read_bytes()))
        units = {unit["id"]: unit for unit in master.records["units"]}
        for person in bundle["page"]["people"]:
            for mention in person["mentions"]:
                for span in mention["source_spans"]:
                    unit = units[span["unit_id"]]
                    self.assertEqual(unit["content"][0]["text"][span["start"] : span["end"]], mention["text"])
                    self.assertEqual(span["source_refs"], unit["source_refs"])
        self.assertEqual(bundle["support"]["unit:2"]["branch_id"], "branch:alternative")
        self.assertEqual(bundle["classification"], "ai_context")
        self.assertNotIn(SECRET, json.dumps(direct))
        self.assertNotIn("Alice Smith", json.dumps(direct))
        self.assertNotIn(SECRET, json.dumps(asdict(self.request)))
        raw = Path(url2pathname(urlsplit(direct["result_ref"]).path)).read_bytes()
        self.assertEqual(digest(raw)["value"], direct["result_sha256"])
        self.assertEqual(len(raw), direct["result_bytes"])

    def test_empty_duplicate_and_overbudget_selection_are_rejected(self):
        for units in ([], ["unit:0", "unit:0"], [f"unit:{i}" for i in range(201)]):
            self.request.unit_ids = units
            with self.subTest(units=len(units)), self.assertRaises(MasterInvalid):
                run_retained_page(self.request)

    def test_dev_or_unknown_mode_fails_before_read_tool_or_persistence(self):
        for mode in ("DEV", "", "TEST", "REAL", "unknown"):
            self.request.operating_mode = mode
            with (
                self.subTest(mode=mode),
                patch("server.analysis.retained_extraction.reopen") as reader,
                patch.object(semantica_extractor, "extract_page") as extract,
                patch.object(retained_result_io, "_save") as writer,
                self.assertRaises(MasterInvalid),
            ):
                run_retained_page(self.request)
            reader.assert_not_called()
            extract.assert_not_called()
            writer.assert_not_called()
            with self.assertRaises(ApplicationError) as raised:
                ActivityEnvironment().run(extract_retained_semantica_activity, self.request)
            self.assertTrue(raised.exception.non_retryable)
            self.assertIn("isolated DEV result storage is not implemented", str(raised.exception))

    def test_foreign_extractor_support_is_not_reported_as_success(self):
        fake = {
            "extractor": "semantica",
            "messages": 2,
            "extractor_version": "fixture",
            "people": [{"mentions": [{"record_id": "not-selected", "text": "Alice"}]}],
            "places": [],
            "organizations": [],
            "events": [],
        }
        with patch.object(semantica_extractor, "extract_page", return_value=fake):
            result = run_retained_page(self.request)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(self.result(result)["page"], {})

    def test_overlapping_literal_occurrences_keep_both_offsets(self):
        page = {
            "extractor": "semantica",
            "messages": 1,
            "people": [{"mentions": [{"record_id": "u", "text": "Ana Ana"}]}],
            "places": [],
            "organizations": [],
            "events": [],
        }
        _ground_page(page, [Message("u", 0, None, "Ana Ana Ana")], {"u": {"unit_id": "u"}})
        spans = page["people"][0]["mentions"][0]["source_spans"]
        self.assertEqual([(span["start"], span["end"]) for span in spans], [(0, 7), (4, 11)])

    def test_temporal_converter_preserves_typed_nested_reference(self):
        async def roundtrip():
            encoded = await DataConverter.default.encode([self.request])
            self.assertNotIn(SECRET.encode(), encoded[0].data)
            decoded = await DataConverter.default.decode(encoded, [RetainedPageRequest])
            self.assertEqual(decoded[0], self.request)
            receipt = ActivityEnvironment().run(extract_retained_semantica_activity, decoded[0])
            encoded_result = await DataConverter.default.encode([receipt])
            self.assertNotIn(SECRET.encode(), encoded_result[0].data)
            self.assertEqual(receipt["status"], "success")

        asyncio.run(roundtrip())

    def test_reply_loss_after_committed_effect_reopens_without_reexecution(self):
        original = retained_result_io._save

        def commit_then_lose_reply(*args, **kwargs):
            original(*args, **kwargs)
            raise OSError("synthetic reply loss")

        with patch.object(retained_result_io, "_save", side_effect=commit_then_lose_reply), self.assertRaises(OSError):
            run_retained_page(self.request)
        with patch.object(semantica_extractor, "extract_page", side_effect=AssertionError("must not run")):
            result = run_retained_page(self.request)
        self.assertEqual(result["status"], "success")

    def test_partial_selection_reports_unsupported_unit_without_losing_success(self):
        self.records["units"][2]["content"].append({"type": "text", "media_type": "text/plain", "text": "Second block"})
        save(self.closure, self.manifest, self.records)
        pin = digest((self.closure / "manifest.json").read_bytes())
        self.request.source.manifest_sha256, self.request.source.manifest_bytes = pin["value"], pin["byte_length"]
        result = run_retained_page(self.request)
        self.assertEqual((result["status"], result["processed"], result["unsupported"]), ("partial", 1, 1))
        self.assertEqual(self.result(result)["outcomes"][1]["status"], "unsupported")

    def test_failure_isolation_and_no_source_text_in_failure_receipt(self):
        with patch.object(semantica_extractor, "extract_page", side_effect=RuntimeError(SECRET)):
            failed = run_retained_page(self.request)
        self.assertEqual((failed["status"], failed["failed"]), ("failed", 2))
        self.assertNotIn(SECRET, json.dumps(failed))
        self.request.request_id = "independent-operation"
        good = run_retained_page(self.request)
        self.assertEqual(good["status"], "success")
        self.assertEqual(self.result(failed)["status"], "failed")

    def test_reused_operation_with_different_selection_is_rejected(self):
        run_retained_page(self.request)
        self.request.unit_ids = ["unit:1"]
        with self.assertRaises(MasterInvalid):
            run_retained_page(self.request)

    def test_stale_pin_missing_unit_and_path_escape_fail_before_tool(self):
        cases = []
        stale = copy.deepcopy(self.request)
        stale.source.generation = 2
        cases.append(stale)
        missing = copy.deepcopy(self.request)
        missing.unit_ids = ["absent"]
        cases.append(missing)
        escape = copy.deepcopy(self.request)
        escape.source.closure = "../other"
        cases.append(escape)
        wrong_digest = copy.deepcopy(self.request)
        wrong_digest.source.manifest_sha256 = "f" * 64
        cases.append(wrong_digest)
        with patch.object(semantica_extractor, "extract_page") as extract:
            for request in cases:
                with self.subTest(request=asdict(request)), self.assertRaises(MasterInvalid):
                    run_retained_page(request)
            extract.assert_not_called()

    def test_invalid_activity_failure_is_nonretryable_and_sanitized(self):
        self.request.source.master_id = SECRET
        with self.assertRaises(ApplicationError) as raised:
            ActivityEnvironment().run(extract_retained_semantica_activity, self.request)
        self.assertTrue(raised.exception.non_retryable)
        self.assertNotIn(SECRET, str(raised.exception))

    def test_tampered_committed_result_fails_instead_of_rerunning(self):
        result = run_retained_page(self.request)
        path = Path(url2pathname(urlsplit(result["result_ref"]).path))
        # Corrupt only this isolated synthetic result; preserve original bytes.
        original = path.read_bytes()
        (path.parent / "before-tamper.json").write_bytes(original)
        path.chmod(0o600)
        path.write_bytes(original.replace(b'"success"', b'"failure"'))
        with patch.object(semantica_extractor, "extract_page") as extract:
            with self.assertRaises(ai_content.ContentInvalid):
                run_retained_page(self.request)
            extract.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
