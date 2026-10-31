"""Verify U01 exact v2 contribution openings against U03's real cross-format producer.

Inputs: synthetic official JSON and rendered HTML. Outputs: local receipts.
Effects: isolated test files and model-free extraction; no providers or databases.
"""

import copy
import json
import os
import socket
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from urllib.request import url2pathname
from uuid import uuid4

from tests.test_portable_master_profiles import NOW, A, browser_html, native_chat, raw, source

from server.analysis.portable_master.compose import compose
from server.analysis.portable_master.crossformat import consolidate
from server.analysis.portable_master.files import load_context, publish
from server.analysis.portable_master.native import decode, inventory_native
from server.analysis.portable_master.reopen import MasterInvalid
from server.analysis.retained_extraction import open_retained_component, run_retained_page
from server.analysis.retained_extraction_contracts import RetainedPageRequest, RetainedSourceRef


class RetainedContributionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1] / ".local/u01-contributions" / uuid4().hex
        native = compose(decode(source("native", "chatgpt-official-json"), raw(native_chat())), created_at=NOW)
        self.html = browser_html()
        self.draft, _, separate = consolidate(
            native, decode(source("html", "browser-role-html"), self.html), created_at=NOW
        )
        self.assertFalse(separate)
        self.units = {u["id"]: u for u in self.draft.records["units"]}
        self.mapping = next(
            m
            for m in self.draft.mappings
            if m["contract"] == "ai-master-locator/v2" and self.units[m["unit_id"]]["content"][0].get("text") == A
        )
        self.unit = self.units[self.mapping["unit_id"]]

    def request(self):
        receipt = publish(self.draft, self.root / "masters")
        package = Path(receipt["package_path"])
        request = RetainedPageRequest(
            "synthetic-v2-operation",
            RetainedSourceRef(
                package.relative_to(self.root / "masters").as_posix(),
                self.draft.manifest["master_id"],
                self.draft.manifest["generation"],
                receipt["manifest_digest"]["value"],
                receipt["manifest_digest"]["byte_length"],
            ),
            "semantica",
            [self.unit["id"]],
            "LIVE",
        )
        return request, package

    def test_current_crossformat_mapping_opens_exact_contribution_and_extracts_once(self):
        opened = open_retained_component(self.unit, self.mapping, self.units)
        inventory = inventory_native(self.html, "browser-role-html")
        self.assertEqual(opened, inventory[self.mapping["native_locator"]])
        self.assertNotEqual(opened, self.unit["extensions"]["propria.native"])
        self.assertIsNone(self.mapping["conversation_id"])
        request, package = self.request()
        with (
            patch.dict(
                os.environ,
                {"AI_MASTER_ROOT": str(self.root / "masters"), "AI_CONTENT_ROOT": str(self.root / "results")},
            ),
            patch.object(socket.socket, "connect", side_effect=AssertionError("no network")),
        ):
            receipt = run_retained_page(request)
            self.assertEqual(run_retained_page(request), receipt)
        self.assertEqual((receipt["status"], receipt["processed"]), ("success", 1))
        result = json.loads(Path(url2pathname(urlsplit(receipt["result_ref"]).path)).read_bytes())
        mappings = result["support"][self.unit["id"]]["native_component_locators"]
        self.assertIn(self.mapping, mappings)
        self.assertNotIn(A, json.dumps(receipt))
        self.assertTrue(load_context(package)["units"])

    def test_missing_exact_contribution_cannot_fall_back_to_primary_native_value(self):
        unit = copy.deepcopy(self.unit)
        unit["extensions"]["propria.contributions"] = []
        self.assertIn("propria.native", unit["extensions"])
        with self.assertRaisesRegex(MasterInvalid, "missing or ambiguous"):
            open_retained_component(unit, self.mapping, self.units)

    def test_malformed_or_missing_shared_text_is_rejected_without_fabricated_offsets(self):
        for kind in ("range", "missing", "duplicate"):
            unit = copy.deepcopy(self.unit)
            contribution = next(
                c
                for c in unit["extensions"]["propria.contributions"]
                if c["source_ref"]["source_id"] == self.mapping["source_version_id"]
            )
            if kind == "duplicate":
                unit["extensions"]["propria.contributions"].append(copy.deepcopy(contribution))
            else:
                part = next(p for s in contribution["text_slots"] for p in s["parts"] if "unit_id" in p)
                if kind == "range":
                    part["content_index"] = -1
                else:
                    part["unit_id"] = "missing-shared-unit"
            with self.subTest(kind=kind), self.assertRaises(MasterInvalid):
                open_retained_component(unit, self.mapping, self.units)

    def test_unknown_resolver_is_unsupported_extraction_while_context_remains_readable(self):
        self.mapping["native_resolver"] = "unknown/v9"
        request, package = self.request()
        self.assertTrue(load_context(package)["units"])
        with patch.dict(
            os.environ, {"AI_MASTER_ROOT": str(self.root / "masters"), "AI_CONTENT_ROOT": str(self.root / "results")}
        ):
            receipt = run_retained_page(request)
        self.assertEqual((receipt["status"], receipt["unsupported"]), ("unsupported", 1))
        result = json.loads(Path(url2pathname(urlsplit(receipt["result_ref"]).path)).read_bytes())
        self.assertEqual(result["outcomes"][0]["code"], "invalid_native_mapping")


if __name__ == "__main__":
    unittest.main()
