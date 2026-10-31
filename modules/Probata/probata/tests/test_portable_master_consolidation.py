"""Prove native consolidation using synthetic exports and isolated retained files."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from uuid import uuid4

from server.analysis.portable_master.compose import compose, conversation_key
from server.analysis.portable_master.files import load_context, publish, restore_draft
from server.analysis.portable_master.native import decode, inventory_json, verify_export
from server.analysis.portable_master.reopen import (
    ComponentObservation,
    MasterInvalid,
    compare_components,
    quarantine_plan,
    reopen,
)

ROOT = Path(__file__).resolve().parents[1] / ".local/u03-consolidation" / uuid4().hex
NOW = "2026-10-21T12:00:00Z"
CID = "11111111-2222-3333-4444-555555555555"


def source(name="one", fmt="chatgpt-official-json", account="account-a"):
    return {
        "id": "source:" + name,
        "format": fmt,
        "platform": "chatgpt",
        "availability": "active",
        "native_ids": {"account": account} if account else {},
    }


def node(text, parent=None, role="user"):
    return {
        "parent": parent,
        "children": [],
        "message": {
            "id": "native-message",
            "author": {"role": role},
            "content": {"parts": [text]},
            "metadata": {"unknown": [False, None, 3]},
        },
        "extra": {"future": True},
    }


def original():
    return {
        "id": CID,
        "title": "Synthetic",
        "custom": {"untouched": [1, 2]},
        "mapping": {
            "root": {"parent": None, "children": ["u1", "system"], "message": None},
            "u1": node("Repeated", "root"),
            "u2": node("Repeated", "u1"),
            "system": node("", "root", "system"),
            "tool": {**node("Result", "u1", "tool"), "tool": {"arguments": {"x": 1}, "result": [1, 2, 3]}},
        },
    }


def raw(value):
    return json.dumps(value).encode()


def attachment(sid="one", name="generated.txt", data=b"Complete generated work\nTHE END"):
    return {
        "source_ref": {"source_id": "source:" + sid, "locator": "/mapping/tool/files/0"},
        "node_locator": "/mapping/tool",
        "name": name,
        "media_type": "text/plain",
        "data": data,
    }


class ConsolidationTests(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / self._testMethodName
        self.bytes = raw(original())
        self.exports = decode(source(), self.bytes)

    def build(self, exports=None, **kwargs):
        draft = compose(exports or self.exports, created_at=NOW, **kwargs)
        receipt = publish(draft, self.root)
        return draft, receipt, reopen(Path(receipt["package_path"]), receipt["manifest_digest"])

    def test_native_nodes_tools_unknowns_and_empty_system_survive(self):
        draft, receipt, master = self.build()
        expected = inventory_json(self.bytes)
        observations = []
        for item in master.records["inventory"]:
            ref = item["source_ref"]
            cov = next(r for r in master.records["coverage"] if r["inventory_id"] == item["id"])
            observations.append(
                ComponentObservation(
                    item["id"], ref, cov["targets"][0], "/extensions/propria.native", expected[ref["locator"]]
                )
            )
        self.assertTrue(compare_components(master, observations)["passed"])
        self.assertTrue(verify_export(master, "source:one", self.bytes, "chatgpt-official-json")["passed"])
        self.assertEqual(len(master.records["units"]), 6)
        self.assertEqual(len([u for u in master.records["units"] if u.get("native_role") == "system"]), 1)
        self.assertNotIn("original_digest", draft.manifest["sources"][0])
        self.assertFalse(
            quarantine_plan(master, {"passed": True, "manifest_digest": receipt["manifest_digest"]})[
                "quarantine_authorized"
            ]
        )

    def test_complementary_json_unions_shared_native_nodes_once(self):
        other = {
            "id": CID,
            "mapping": {"u2": original()["mapping"]["u2"], "extra": node("New turn", "tool", "assistant")},
        }
        exports = self.exports + decode(source("two"), raw(other))
        _, _, master = self.build(exports)
        repeated = [u for u in master.records["units"] if u["content"][0].get("text") == "Repeated"]
        self.assertEqual(len(repeated), 2)
        shared = next(u for u in repeated if u["extensions"]["propria.coordinate"]["native_node_id"] == "u2")
        self.assertEqual(len(shared["source_refs"]), 2)
        self.assertTrue(any(u["content"][0].get("text") == "New turn" for u in master.records["units"]))

    def test_json_plus_markdown_reconstructs_every_character(self):
        text = f"Link: https://chatgpt.com/c/{CID}\n\nNew user turn\n\n**Response:**\nA complete new response\n\n[Continue Conversation](https://chatgpt.com/c/{CID})\nTAIL\n"
        exports = self.exports + decode(source("md", "chatgpt-share-markdown"), text.encode())
        draft, _, master = self.build(exports)
        md = [
            (int(r["locator"].split(":")[1]), u["extensions"]["propria.native"])
            for u in master.records["units"]
            for r in u["source_refs"]
            if r["source_id"] == "source:md"
        ]
        self.assertEqual("".join(v for _, v in sorted(md)), text)
        self.assertTrue(verify_export(master, "source:md", text.encode(), "chatgpt-share-markdown")["passed"])
        self.assertEqual(len(draft.manifest["sources"]), 2)
        self.assertTrue(
            any("no native turn IDs" in i for i in draft.manifest["extensions"]["propria.composition"]["issues"])
        )

    def test_uncertain_account_never_merges(self):
        uncertain = decode(source("unknown", account=None), self.bytes)
        self.assertNotEqual(conversation_key(self.exports[0]), conversation_key(uncertain[0]))
        self.assertRaises(MasterInvalid, compose, self.exports + uncertain, created_at=NOW)
        separate = compose(uncertain, created_at=NOW)
        self.assertNotEqual(separate.manifest["master_id"], compose(self.exports, created_at=NOW).manifest["master_id"])

    def test_different_accounts_never_merge(self):
        self.assertRaises(
            MasterInvalid, compose, self.exports + decode(source("two", account="other"), self.bytes), created_at=NOW
        )

    def test_native_conflict_retains_both_variants(self):
        changed = {"id": CID, "mapping": {"u1": node("Different revision", "root")}}
        _, _, master = self.build(self.exports + decode(source("two"), raw(changed)))
        variants = [
            u for u in master.records["units"] if u["extensions"]["propria.coordinate"]["native_node_id"] == "u1"
        ]
        self.assertEqual(len(variants), 2)
        self.assertTrue(all(len(u["extensions"]["propria.conflict"]) == 2 for u in variants))
        child = next(
            u for u in master.records["units"] if u["extensions"]["propria.coordinate"]["native_node_id"] == "u2"
        )
        self.assertNotIn("parent_id", child)
        self.assertEqual(len(child["extensions"]["propria.parents"]), 2)

    def test_shared_asset_bytes_have_two_occurrences_one_object(self):
        exports = self.exports + decode(source("two"), self.bytes)
        draft, receipt, master = self.build(exports, attachments=[attachment(), attachment("two", "download.txt")])
        self.assertEqual(len(master.asset_bytes), 1)
        asset = master.manifest["assets"][0]
        self.assertEqual(len(asset["occurrences"]), 2)
        member = Path(receipt["package_path"]) / asset["path"]
        pool = self.root / "objects" / asset["digest"]["value"]
        self.assertTrue(os.path.samefile(member, pool))
        self.assertEqual(len(draft.assets), 1)

    def test_same_name_different_bytes_stay_distinct(self):
        exports = self.exports + decode(source("two"), self.bytes)
        draft, _, _ = self.build(exports, attachments=[attachment(), attachment("two", data=b"Other bytes")])
        self.assertEqual(len(draft.assets), 2)

    def test_missing_asset_does_not_block_context_storage_or_reading(self):
        draft = compose(self.exports, created_at=NOW, attachments=[attachment(data=None)])
        receipt = publish(draft, self.root)
        view = load_context(Path(receipt["package_path"]))
        self.assertEqual(len(view["units"]), 6)
        self.assertTrue(any("Attachment unavailable" in i for i in view["readIssues"]))
        self.assertRaises(MasterInvalid, reopen, Path(receipt["package_path"]), receipt["manifest_digest"])

    def test_unavailable_asset_can_be_resolved_in_new_generation(self):
        first = compose(self.exports, created_at=NOW, attachments=[attachment(data=None)])
        old = publish(first, self.root)
        restored = restore_draft(Path(old["package_path"]))
        second = compose(self.exports, created_at=NOW, previous=restored, attachments=[attachment()])
        receipt = publish(second, self.root)
        master = reopen(Path(receipt["package_path"]), receipt["manifest_digest"])
        self.assertEqual(receipt["generation"], 2)
        self.assertEqual(len(master.asset_bytes), 1)
        self.assertEqual(load_context(Path(old["package_path"]))["manifest"]["assets"][0]["status"], "unresolved")

    def test_bad_asset_bytes_do_not_hide_available_context(self):
        _, receipt, master = self.build(attachments=[attachment()])
        package = Path(receipt["package_path"])
        (package / master.manifest["assets"][0]["path"]).write_bytes(b"synthetic corrupted file")
        view = load_context(package)
        self.assertEqual(len(view["units"]), 6)
        self.assertTrue(any("Attachment read issue" in i for i in view["readIssues"]))

    def test_publisher_rejects_unsafe_asset_path_before_writes(self):
        draft = compose(self.exports, created_at=NOW, attachments=[attachment()])
        draft.manifest["assets"][0]["path"] = "../outside"
        self.assertRaises(MasterInvalid, publish, draft, self.root)
        self.assertFalse(self.root.exists())

    def test_incremental_rich_reimport_reuses_unchanged_files(self):
        _, receipt, _ = self.build(attachments=[attachment()])
        resumed = restore_draft(Path(receipt["package_path"]))
        replay = compose(self.exports, created_at=NOW, previous=resumed, attachments=[attachment()])
        self.assertFalse(replay.changed)
        self.assertEqual(publish(replay, self.root)["objects_created"], 0)
        new = decode(source("two"), raw({"id": CID, "mapping": {"new": node("Richer", "u2", "assistant")}}))
        richer = compose(new, created_at="2026-10-21T13:00:00Z", previous=resumed)
        second = publish(richer, self.root)
        self.assertEqual(second["generation"], 2)
        self.assertGreater(second["objects_reused"], 0)
        self.assertEqual(len(reopen(Path(receipt["package_path"]), receipt["manifest_digest"]).records["units"]), 6)
        self.assertEqual(len(richer.changed_unit_ids), 2)

    def test_changed_source_version_is_rejected_without_overwrite(self):
        first, _, _ = self.build()
        changed = original()
        changed["mapping"]["u1"]["message"]["content"]["parts"] = ["new bytes"]
        self.assertRaises(MasterInvalid, compose, decode(source(), raw(changed)), created_at=NOW, previous=first)

    def test_added_members_require_new_source_version(self):
        first, _, _ = self.build()
        changed = original()
        changed["mapping"]["new"] = node("Additional")
        self.assertRaises(MasterInvalid, compose, decode(source(), raw(changed)), created_at=NOW, previous=first)

    def test_independent_inventory_detects_producer_omission(self):
        _, _, master = self.build()
        master.records["units"][:] = [
            u for u in master.records["units"] if u["extensions"]["propria.coordinate"]["native_node_id"] != "system"
        ]
        self.assertFalse(verify_export(master, "source:one", self.bytes, "chatgpt-official-json")["passed"])

    def test_partial_publication_retries_without_generation_overwrite(self):
        from unittest.mock import patch

        from server.analysis.portable_master import files

        draft = compose(self.exports, created_at=NOW)
        original_retain = files._retain

        def fail_manifest(path, data):
            if path.name == "manifest.json":
                raise OSError("synthetic interrupted manifest publication")
            original_retain(path, data)

        with patch.object(files, "_retain", side_effect=fail_manifest):
            self.assertRaises(OSError, publish, draft, self.root)
        receipt = publish(draft, self.root)
        self.assertEqual(receipt["objects_created"], 0)
        self.assertEqual(len(reopen(Path(receipt["package_path"]), receipt["manifest_digest"]).records["units"]), 6)

    def test_exact_locator_contract_roundtrips(self):
        draft, receipt, master = self.build()
        maps = master.manifest["extensions"]["propria.locators"]
        self.assertEqual(maps, draft.mappings)
        row = next(m for m in maps if m["native_locator"] == "/mapping/tool")
        self.assertEqual(row["source_version_id"], "source:one")
        self.assertEqual(row["generation"], receipt["generation"])
        self.assertEqual(row["conversation_id"], CID)
        self.assertTrue(row["branch_id"])
        self.assertEqual(row["precision"], "native_component")

    def test_multiconversation_export_stays_separate(self):
        two = original()
        two["id"] = "another-chat"
        exports = decode(source(), raw([original(), two]))
        self.assertEqual(len(exports), 2)
        self.assertRaises(MasterInvalid, compose, exports, created_at=NOW)
        masters = [compose([e], created_at=NOW) for e in exports]
        self.assertNotEqual(masters[0].manifest["master_id"], masters[1].manifest["master_id"])

    def test_native_cycle_preserved_without_false_parent_graph(self):
        value = original()
        value["mapping"]["u1"]["parent"] = "u2"
        _, _, master = self.build(decode(source(), raw(value)))
        self.assertTrue(any("cycle" in i for i in master.manifest["extensions"]["propria.composition"]["issues"]))
        native = next(
            u["extensions"]["propria.native"]
            for u in master.records["units"]
            if u["extensions"]["propria.coordinate"]["native_node_id"] == "u1"
        )
        self.assertEqual(native["parent"], "u2")

    def test_mapping_insertion_order_does_not_reverse_native_ancestry(self):
        value = original()
        value["mapping"] = dict(reversed(list(value["mapping"].items())))
        _, _, master = self.build(decode(source(), raw(value)))
        orders = {u["id"]: u["order"] for u in master.records["units"]}
        for unit in master.records["units"]:
            if "parent_id" in unit:
                self.assertLess(orders[unit["parent_id"]], unit["order"])


if __name__ == "__main__":
    print("Retained synthetic storage:", ROOT, flush=True)
    unittest.main(verbosity=2)
