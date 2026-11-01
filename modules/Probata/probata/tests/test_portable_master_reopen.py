"""Exercise U03 cold reopen with synthetic files retained in isolated test storage.

Run directly with the module root on PYTHONPATH. No test deletes files, contacts a
service, reads original exports or writes a database. Fixtures are contract-level
inputs, not native decoder or production storage integration acceptance.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from server.analysis.portable_master.reopen import (
    ComponentObservation,
    MasterInvalid,
    compare_components,
    digest,
    quarantine_plan,
    reopen,
)

MODULE = Path(__file__).resolve().parents[1]
RUN_ROOT = MODULE / ".local" / "u03-verification" / uuid4().hex


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")


def fixture(root):
    """Write synthetic portable records; return independently held expectations."""
    root.mkdir(parents=True)
    refs = [{"source_id": "source:native", "locator": "/mapping/n" + str(i)} for i in range(3)]
    refs.append({"source_id": "source:browser", "locator": "heading:Assistant:2"})
    bodies = ["Again", "Again", "Tool result", "Complementary browser turn"]
    units = [
        {
            "id": f"unit:{i}",
            "kind": "chat.message",
            "classification": "ai_context",
            "native_role": "user" if i < 2 else "assistant",
            "order": i,
            "content": [{"type": "text", "text": body, "media_type": "text/plain"}],
            "source_refs": [refs[i]],
            "extensions": {"synthetic.native": {"node_id": f"n{i}", "unknown_field": [False, None, 7]}},
        }
        for i, body in enumerate(bodies)
    ]
    units[2].update(parent_id="unit:0", branch_id="branch:alternative", tool_call_id="tool-1")
    units[2]["extensions"]["synthetic.native"]["tool_result"] = {"text": "Done", "code": 0}
    asset_raw = b"Synthetic shared generated file\n"
    asset_refs = [
        {"source_id": "source:native", "locator": "/mapping/n2/files/0"},
        {"source_id": "source:browser", "locator": "link:1"},
    ]
    assets = [
        {
            "id": "asset:shared",
            "status": "stored",
            "media_type": "text/plain",
            "digest": digest(asset_raw),
            "path": "assets/shared.txt",
            "occurrences": [
                {"source_ref": ref, "original_name": name, "role": "attachment"}
                for ref, name in zip(asset_refs, ["generated.txt", "download.txt"])
            ],
        }
    ]
    (root / "assets").mkdir()
    (root / "assets/shared.txt").write_bytes(asset_raw)
    observations = []
    inventory, coverage = [], []
    for i, unit in enumerate(units):
        item_id = f"inventory:turn-{i}"
        target = {"type": "unit", "id": unit["id"]}
        inventory.append(
            {
                "id": item_id,
                "source_ref": refs[i],
                "component_kind": "native-turn",
                "expectation": "Full retained unit including native fields",
            }
        )
        coverage.append(
            {
                "inventory_id": item_id,
                "disposition": "represented",
                "targets": [target],
                "explanation": "Synthetic independently compared turn",
            }
        )
        observations.append(ComponentObservation(item_id, copy.deepcopy(refs[i]), target, "", copy.deepcopy(unit)))
    for i, ref in enumerate(asset_refs):
        item_id = f"inventory:asset-{i}"
        target = {"type": "asset", "id": "asset:shared"}
        inventory.append(
            {
                "id": item_id,
                "source_ref": ref,
                "component_kind": "attachment",
                "expectation": "Exact bytes, occurrence and source name",
            }
        )
        coverage.append(
            {
                "inventory_id": item_id,
                "disposition": "represented",
                "targets": [target],
                "explanation": "Two source occurrences, one object",
            }
        )
        observations.append(ComponentObservation(item_id, copy.deepcopy(ref), target, "", asset_raw))
    records = {"units": units, "inventory": inventory, "coverage": coverage}
    manifest = {
        "schema_version": "0.1.0",
        "master_id": "master:synthetic",
        "generation": 1,
        "title": "Synthetic complementary conversation",
        "created_at": "2026-10-21T09:00:00Z",
        "state": "draft",
        "profiles": ["synthetic.ai-chat:0.1"],
        "classification": "ai_context",
        "formal_evidence": "not_admitted",
        "actors": [],
        "assets": assets,
        "record_sets": [],
        "sources": [
            {
                "id": "source:" + name,
                "kind": "ai_export",
                "platform": "synthetic-ai",
                "format": fmt,
                "classification": "ai_context",
                "availability": "active",
                "original_name": filename,
                "native_ids": {"account": "synthetic-account", "conversation": "c1"},
            }
            for name, fmt, filename in [
                ("native", "json", "multiple-conversations.zip"),
                ("browser", "markdown", "conversation.md"),
            ]
        ],
        "verification": {k: {"status": "pending"} for k in ["input_inventory", "content_coverage", "cold_reopen"]},
        "quarantine": {
            "policy": "redundant_ai_exports_only",
            "state": "blocked",
            "source_ids": ["source:native", "source:browser"],
        },
    }
    save(root, manifest, records)
    return manifest, records, observations


def save(root, manifest, records):
    (root / "records").mkdir(exist_ok=True)
    manifest["record_sets"] = []
    for kind, rows in records.items():
        raw = b"".join(encode(row) + b"\n" for row in rows)
        path = "records/" + kind + ".jsonl"
        (root / path).write_bytes(raw)
        manifest["record_sets"].append(
            {"kind": kind, "format": "jsonl", "path": path, "digest": digest(raw), "record_count": len(rows)}
        )
    (root / "manifest.json").write_bytes(encode(manifest))
    return digest(encode(manifest))


class PortableMasterTests(unittest.TestCase):
    def setUp(self):
        self.root = RUN_ROOT / self._testMethodName
        self.manifest, self.records, self.observations = fixture(self.root)

    def open(self):
        pin = save(self.root, self.manifest, self.records)
        return reopen(self.root, pin)

    def test_complete_cold_reopen_and_exact_comparison(self):
        master = self.open()
        self.assertEqual(len(master.records["units"]), 4)
        self.assertEqual(len(master.asset_bytes), 1)
        self.assertEqual(len(master.manifest["assets"][0]["occurrences"]), 2)
        self.assertTrue(compare_components(master, self.observations)["passed"])
        self.assertEqual(master.records["units"][2]["branch_id"], "branch:alternative")

    def test_fresh_process_needs_no_exports_or_databases(self):
        pin = save(self.root, self.manifest, self.records)
        empty = self.root / "empty-worker"
        empty.mkdir()
        code = (
            "import sys,json; sys.path.insert(0,sys.argv[1]); "
            "from server.analysis.portable_master.reopen import reopen; "
            "m=reopen(sys.argv[2],json.loads(sys.argv[3])); "
            "print(json.dumps([len(m.records['units']),len(m.asset_bytes)]))"
        )
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-c", code, str(MODULE), str(self.root), json.dumps(pin)],
            cwd=empty,
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        self.assertEqual(json.loads(result.stdout), [4, 1])

    def test_equal_text_positions_remain_separate(self):
        master = self.open()
        self.assertEqual(master.records["units"][0]["content"], master.records["units"][1]["content"])
        self.assertNotEqual(master.records["units"][0]["id"], master.records["units"][1]["id"])
        self.records["coverage"][1]["targets"] = [{"type": "unit", "id": "unit:0"}]
        self.assertFalse(compare_components(self.open(), self.observations)["passed"])

    def test_same_counts_and_rehashed_content_do_not_hide_loss(self):
        self.records["units"][3]["content"][0]["text"] = "Wrong complementary content"
        self.assertFalse(compare_components(self.open(), self.observations)["passed"])

    def test_native_tool_field_loss_detected(self):
        self.records["units"][2]["extensions"]["synthetic.native"].pop("tool_result")
        self.assertFalse(compare_components(self.open(), self.observations)["passed"])

    def test_bool_to_integer_change_detected(self):
        self.records["units"][0]["extensions"]["synthetic.native"]["unknown_field"][0] = 0
        self.assertFalse(compare_components(self.open(), self.observations)["passed"])

    def test_whole_zip_cannot_qualify_from_one_conversation(self):
        master = self.open()
        comparison = compare_components(master, self.observations)
        self.assertTrue(comparison["passed"])
        plan = quarantine_plan(master, comparison)
        self.assertEqual(plan["state"], "blocked")
        self.assertFalse(plan["quarantine_authorized"])
        self.assertTrue(any("whole-container" in x for x in plan["blockers"]))

    def test_stale_manifest_pin_rejected(self):
        self.assertRaises(MasterInvalid, reopen, self.root, digest(b"stale"))

    def test_missing_manifest_pin_rejected(self):
        self.assertRaises(MasterInvalid, reopen, self.root, None)

    def test_overflowing_json_number_rejected(self):
        raw = (self.root / "manifest.json").read_bytes().replace(b'"generation": 1', b'"generation": 1e999')
        (self.root / "manifest.json").write_bytes(raw)
        self.assertRaises(MasterInvalid, reopen, self.root, digest(raw))

    def test_component_pointer_checks_occurrence_metadata(self):
        original = copy.deepcopy(self.manifest["assets"][0]["occurrences"])
        old = self.observations[-1]
        self.observations[-1] = ComponentObservation(
            old.inventory_id, old.source_ref, old.target, "/occurrences", original
        )
        self.assertTrue(compare_components(self.open(), self.observations)["passed"])
        self.manifest["assets"][0]["occurrences"][1]["original_name"] = "lost-name.txt"
        self.assertFalse(compare_components(self.open(), self.observations)["passed"])

    def test_record_budget_enforced(self):
        with patch("server.analysis.portable_master.reopen.MAX_RECORDS", 2):
            self.assertRaises(MasterInvalid, self.open)

    def test_tampered_attachment_rejected(self):
        (self.root / "assets/shared.txt").write_bytes(b"different bytes")
        self.assertRaises(MasterInvalid, self.open)

    def test_missing_attachment_rejected_without_deletion(self):
        self.manifest["assets"][0]["path"] = "assets/not-present.txt"
        self.assertRaises(MasterInvalid, self.open)

    def test_external_object_is_not_silently_fetched(self):
        self.manifest["assets"][0].pop("path")
        self.assertRaises(MasterInvalid, self.open)

    def test_paths_cannot_escape_closure(self):
        for path in ("../outside", "C:/outside", "assets\\shared.txt", "assets/../outside", "/outside"):
            with self.subTest(path=path):
                self.manifest["assets"][0]["path"] = path
                self.assertRaises(MasterInvalid, self.open)

    def test_duplicate_json_key_rejected(self):
        raw = b'{"schema_version":"0.1.0","schema_version":"0.1.0"}'
        (self.root / "manifest.json").write_bytes(raw)
        self.assertRaises(MasterInvalid, reopen, self.root, digest(raw))

    def test_budget_enforced(self):
        with patch("server.analysis.portable_master.reopen.MAX_FILE_BYTES", 20):
            self.assertRaises(MasterInvalid, self.open)

    def test_unknown_inventory_component_cannot_be_omitted(self):
        self.assertFalse(compare_components(self.open(), self.observations[:-1])["passed"])

    def test_duplicate_observation_rejected(self):
        self.assertFalse(compare_components(self.open(), self.observations + [self.observations[0]])["passed"])

    def test_missing_occurrence_link_detected(self):
        self.manifest["assets"][0]["occurrences"].pop()
        self.assertFalse(compare_components(self.open(), self.observations)["passed"])

    def test_opaque_material_does_not_pass(self):
        self.records["coverage"][0]["disposition"] = "retained_opaque"
        self.assertFalse(compare_components(self.open(), self.observations)["passed"])

    def test_repeat_read_is_identical_and_readonly(self):
        pin = save(self.root, self.manifest, self.records)
        before = {str(p.relative_to(self.root)): digest(p.read_bytes()) for p in self.root.rglob("*") if p.is_file()}
        first, second = reopen(self.root, pin), reopen(self.root, pin)
        self.assertEqual(first, second)
        after = {str(p.relative_to(self.root)): digest(p.read_bytes()) for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_ai_evidence_downgrade_rejected(self):
        self.records["units"][0]["classification"] = "source_context"
        self.assertRaises(MasterInvalid, self.open)

    def test_parent_cycle_rejected(self):
        self.records["units"][0]["parent_id"] = "unit:2"
        self.assertRaises(MasterInvalid, self.open)


if __name__ == "__main__":
    print("Retained synthetic test storage:", RUN_ROOT, flush=True)
    unittest.main(verbosity=2)
