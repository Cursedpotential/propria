"""Exercise actual U09 stages through registered U01 wrappers on synthetic retained files.

Inputs: copied U03 fixture. Outputs: retained test receipts. Effects: isolated local
files only, no providers/DB; run on VPS with pinned Chonkie and Temporal SDK.
"""

import asyncio
import hashlib
import json
import os
import shutil
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from temporalio import activity
from temporalio.converter import DataConverter
from temporalio.exceptions import ApplicationError

from server.analysis import ai_context, ai_context_segments
from server.temporal import portable_ai_activities as acts


class PortableActivityTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1] / ".local/u01-portable" / uuid4().hex
        self.package = self.root / "masters/package"
        fixture = Path(__file__).parent / "fixtures/u09-portable-master"
        shutil.copytree(fixture, self.package)
        manifest = json.loads((self.package / "manifest.json").read_bytes())
        self.params = acts.PortableAIParams(
            "portable-ai-context/v1",
            "synthetic-stages",
            acts.PortableMasterRef(self.package.as_uri(), manifest["master_id"], 1),
            "LIVE",
        )
        self.env = patch.dict(
            os.environ,
            {"AI_CONTEXT_ROOT": str(self.root / "outputs"), "AI_CONTEXT_MASTER_ROOT": str(self.root / "masters")},
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_actual_three_stage_pipeline_retains_partial_and_exact_retry_bytes(self):
        # Only the new synthetic copy is altered; the source fixture remains intact.
        (self.package / "assets/shared.txt").write_bytes(b"synthetic corrupt companion")
        with patch.object(ai_context_segments, "default_segmenter", return_value=None) as provider:
            tagged = acts.portable_ai_scan_tag_activity(self.params)
            self.assertFalse(tagged["coverage"]["full_body_scan"])
            self.assertEqual(tagged["status"], "partial")
            self.params.scan_tag_ref = tagged["bundle_ref"]
            with patch.object(
                ai_context_segments, "_sentence_spans", side_effect=AssertionError("split must not chunk")
            ):
                split = acts.portable_ai_split_activity(self.params)
            self.params.split_ref = split["bundle_ref"]
            chunk = acts.portable_ai_chunk_activity(self.params)
            self.assertEqual(provider.call_count, 1)
            before = {p: p.read_bytes() for p in (self.root / "outputs").rglob("*.json")}
            again = [f(self.params) for f in acts.PORTABLE_AI_ACTIVITIES]
            self.assertEqual(again, [tagged, split, chunk])
            self.assertEqual(provider.call_count, 1)
            self.assertTrue(all(p.read_bytes() == raw for p, raw in before.items()))
        rows = []
        for receipt in again:
            self.assertEqual(receipt["status"], "partial")
            self.assertNotIn("Tool result", json.dumps(receipt))
            self.assertNotIn("records", receipt)
            raw = ai_context._portable_path(asdict(self.params), receipt["stage"]).read_bytes()
            rows.append({"receipt": receipt, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        (self.root / "actual-receipts.json").write_text(json.dumps(rows, indent=2) + "\n")
        output = os.environ.get("U01_PORTABLE_RECEIPT_OUT")
        if output:
            Path(output).write_text(json.dumps(rows, indent=2) + "\n")
        self.assertGreater(chunk["counts"]["chunks"], 0)

    def test_scan_does_not_split_or_chunk(self):
        with (
            patch.object(ai_context_segments, "default_segmenter", return_value=None),
            patch.object(ai_context_segments, "split_records", side_effect=AssertionError("scan must not split")),
            patch.object(ai_context_segments, "chunk_split_records", side_effect=AssertionError("scan must not chunk")),
        ):
            acts.portable_ai_scan_tag_activity(self.params)

    def test_invalid_contract_mode_and_foreign_predecessor_fail_without_provider(self):
        with patch.object(
            ai_context_segments, "default_segmenter", side_effect=AssertionError("provider must not run")
        ):
            for params in (
                replace(self.params, contract_version="future/v9"),
                replace(self.params, operating_mode="DEV"),
            ):
                with self.assertRaises(ApplicationError) as caught:
                    acts.portable_ai_scan_tag_activity(params)
                self.assertTrue(caught.exception.non_retryable)
            with self.assertRaises(ApplicationError) as caught:
                acts.portable_ai_split_activity(replace(self.params, scan_tag_ref="file:///foreign.json"))
            self.assertTrue(caught.exception.non_retryable)

    def test_wire_conversion_preserves_dataclass_and_registration(self):
        async def convert():
            payloads = await DataConverter.default.encode([asdict(self.params)])
            return (await DataConverter.default.decode(payloads, [acts.PortableAIParams]))[0]

        self.assertEqual(asyncio.run(convert()), self.params)
        self.assertEqual(
            [activity._Definition.from_callable(f).name for f in acts.PORTABLE_AI_ACTIVITIES],
            ["portable_ai_scan_tag_activity", "portable_ai_split_activity", "portable_ai_chunk_activity"],
        )

    def test_unexpected_error_is_sanitized_and_retryable(self):
        with (
            patch.object(ai_context, "portable_scan_tag", side_effect=RuntimeError("private body secret")),
            self.assertRaises(ApplicationError) as caught,
        ):
            acts.portable_ai_scan_tag_activity(self.params)
        self.assertNotIn("private body", str(caught.exception))
        self.assertFalse(caught.exception.non_retryable)

    def test_unexpected_receipt_body_is_rejected(self):
        with (
            patch.object(ai_context, "portable_scan_tag", return_value={"records": ["private body"]}),
            self.assertRaises(ApplicationError) as caught,
        ):
            acts.portable_ai_scan_tag_activity(self.params)
        self.assertTrue(caught.exception.non_retryable)
        self.assertNotIn("private body", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
