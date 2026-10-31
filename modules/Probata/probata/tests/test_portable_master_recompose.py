"""Exercise immutable correction cycles on isolated synthetic retained closures."""

from __future__ import annotations

import copy
import unittest
from pathlib import Path
from uuid import uuid4

from server.analysis.portable_master.compose import compose, encoded
from server.analysis.portable_master.crossformat import consolidate
from server.analysis.portable_master.files import publish, restore_draft
from server.analysis.portable_master.native import decode, resolve_locator, verify_export
from server.analysis.portable_master.recompose import head_pin, split_master, undo_split
from server.analysis.portable_master.reopen import MasterInvalid, reopen
from tests.test_portable_master_profiles import NOW, browser_html, native_chat, raw, source


class RecompositionTests(unittest.TestCase):
    """Check source isolation and forward restoration; all writes are synthetic."""

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1] / ".local/u03-recompose" / uuid4().hex
        self.native_source = source("native", "chatgpt-official-json")
        self.html_source = source("html", "browser-role-html")
        self.native_raw, self.html_raw = raw(native_chat()), browser_html()
        self.native = decode(self.native_source, self.native_raw)
        self.html = decode(self.html_source, self.html_raw)
        native_attachment = {
            "source_ref": {"source_id": "source:native", "locator": "attachment:one"},
            "node_locator": "/mapping/node-0",
            "name": "native-only-name.txt",
            "media_type": "text/plain",
            "data": b"shared synthetic bytes",
        }
        html_attachment = {
            "source_ref": {"source_id": "source:html", "locator": "attachment:two"},
            "node_locator": "dom:role/0",
            "name": "html-name.txt",
            "media_type": "text/plain",
            "data": b"shared synthetic bytes",
        }
        initial = compose(self.native, created_at=NOW, attachments=[native_attachment])
        self.base = consolidate(initial, self.html, created_at=NOW, attachments=[html_attachment])[0]
        self.groups = {
            name: [r["id"] for r in self.base.records["inventory"] if r["source_ref"]["source_id"] == "source:" + name]
            for name in ("native", "html")
        }

    def split(self, **kwargs):
        """Prepare fixture correction; inputs: overrides; output: change; effects: none."""
        args = dict(expected_head=head_pin(self.base), operation_id="split-one", created_at=NOW)
        args.update(kwargs)
        return split_master(self.base, self.groups, **args)

    def save(self, draft):
        """Publish and independently reopen fixture; inputs: draft; output: closure; effects: test files."""
        receipt = publish(draft, self.root)
        loaded = reopen(Path(receipt["package_path"]), receipt["manifest_digest"])
        return receipt, loaded

    def test_combine_split_reopen_undo_retains_all_generations_and_assets(self):
        old, _ = self.save(self.base)
        snapshot = encoded([self.base.manifest, self.base.records, self.base.mappings])
        change = self.split()
        saved = [self.save(d) for d in change.drafts]
        for (_, loaded), receipt, data in zip(
            saved, (self.native_source, self.html_source), (self.native_raw, self.html_raw)
        ):
            self.assertTrue(verify_export(loaded, receipt["id"], data, receipt["format"])["passed"])
            self.assertEqual(1, len(loaded.manifest["assets"]))
        resumed = [restore_draft(Path(r["package_path"])) for r, _ in saved]
        self.assertEqual(change.receipt["after"], [head_pin(d) for d in resumed])
        undone = undo_split(
            restore_draft(Path(old["package_path"])),
            resumed,
            change.receipt,
            expected_heads=change.receipt["after"],
            operation_id="undo-one",
            created_at=NOW,
        )
        result = undone.drafts[0]
        self.assertGreater(result.manifest["generation"], max(d.manifest["generation"] for d in resumed))
        self.assertEqual(self.base.records, result.records)
        self.assertEqual(self.base.assets, result.assets)
        new, loaded = self.save(result)
        self.assertTrue(
            verify_export(loaded, self.native_source["id"], self.native_raw, self.native_source["format"])["passed"]
        )
        self.assertTrue(
            verify_export(loaded, self.html_source["id"], self.html_raw, self.html_source["format"])["passed"]
        )
        self.assertGreater(new["objects_reused"], 0)
        for receipt in [old, *[r for r, _ in saved]]:
            reopen(Path(receipt["package_path"]), receipt["manifest_digest"])
        self.assertEqual(snapshot, encoded([self.base.manifest, self.base.records, self.base.mappings]))

    def test_excluded_primary_native_metadata_and_attachment_name_do_not_leak(self):
        html = self.split().drafts[1]
        serialized = encoded([html.manifest, html.records, html.mappings]).decode()
        for forbidden in ("unique_metadata", "native_field", "native-only-name", "source:native", "/mapping/node-"):
            self.assertNotIn(forbidden, serialized)
        for mapping in html.mappings:
            self.assertEqual("ai-master-locator/v2", mapping["contract"])
            old = next(
                m
                for m in self.base.mappings
                if m["source_version_id"] == mapping["source_version_id"]
                and m["native_locator"] == mapping["native_locator"]
            )
            self.assertEqual(resolve_locator(self.base, old), resolve_locator(html, mapping))

    def test_repeated_messages_keep_distinct_locators_and_precise_transitions(self):
        change = self.split()
        for draft in change.drafts:
            repeated = [u for u in draft.records["units"] if any(b.get("text") == "Yes." for b in u["content"])]
            self.assertEqual(2, len(repeated))
            self.assertNotEqual(repeated[0]["id"], repeated[1]["id"])
        self.assertEqual(len(self.base.mappings), len(change.receipt["transitions"]))
        for row in change.receipt["transitions"]:
            target = next(d for d in change.drafts if d.manifest["master_id"] == row["to"]["master_id"])
            self.assertEqual(resolve_locator(self.base, row["from"]), resolve_locator(target, row["to"]))
            self.assertEqual("explicit_migration_required", row["annotation_action"])

    def test_exact_locator_partition_within_one_source(self):
        base = compose(self.native, created_at=NOW)
        ids = [r["id"] for r in base.records["inventory"]]
        change = split_master(
            base,
            {"one": ids[:3], "two": ids[3:]},
            expected_head=head_pin(base),
            operation_id="by-locator",
            created_at=NOW,
        )
        self.assertEqual(len(base.mappings), sum(len(d.mappings) for d in change.drafts))
        for draft in change.drafts:
            self.save(draft)

    def test_retries_identical_and_stale_heads_rejected(self):
        first, replay = self.split(), self.split()
        self.assertEqual(first.receipt, replay.receipt)
        self.assertEqual(first.drafts, replay.drafts)
        self.save(first.drafts[0])  # A partial publication never switches other heads here.
        for draft in replay.drafts:
            self.save(draft)
        stale = copy.deepcopy(head_pin(self.base))
        stale["generation"] += 1
        with self.assertRaisesRegex(MasterInvalid, "stale"):
            self.split(expected_head=stale)

    def test_missing_duplicate_unknown_partition_members_rejected(self):
        for mode in ("missing", "duplicate", "unknown"):
            groups = copy.deepcopy(self.groups)
            if mode == "missing":
                groups["html"].pop()
            elif mode == "duplicate":
                groups["html"].append(groups["native"][0])
            else:
                groups["html"][-1] = "inventory:unknown"
            with self.subTest(mode=mode), self.assertRaises(MasterInvalid):
                split_master(
                    self.base, groups, expected_head=head_pin(self.base), operation_id="invalid", created_at=NOW
                )

    def test_attachment_must_follow_exact_parent_and_shared_bytes_remain_single(self):
        self.assertEqual(1, len(self.base.assets))
        transitions = self.split().receipt["asset_transitions"]
        self.assertEqual(2, len(transitions))
        self.assertEqual(transitions[0]["from"]["asset_id"], transitions[1]["from"]["asset_id"])
        self.assertNotEqual(transitions[0]["to"]["source_ref"], transitions[1]["to"]["source_ref"])
        attachment = next(
            r["id"]
            for r in self.base.records["inventory"]
            if r["component_kind"] == "attachment" and r["source_ref"]["source_id"] == "source:native"
        )
        self.groups["native"].remove(attachment)
        self.groups["html"].append(attachment)
        with self.assertRaisesRegex(MasterInvalid, "exact parent"):
            self.split()

    def test_legacy_ambiguous_attachment_parent_rejected(self):
        asset = self.base.manifest["assets"][0]
        asset["occurrences"][0].pop("parent_ref")
        native_units = [
            u for u in self.base.records["units"] if any(r["source_id"] == "source:native" for r in u["source_refs"])
        ]
        native_units[-1]["content"].append({"type": "asset", "asset_id": asset["id"], "role": "attachment"})
        with self.assertRaisesRegex(MasterInvalid, "ambiguous"):
            self.split()

    def test_undo_rejects_changed_descendants_and_forged_receipt(self):
        change = self.split()
        altered = copy.deepcopy(change.drafts)
        altered[1].manifest["title"] = "Concurrent change"
        with self.assertRaises(MasterInvalid):
            undo_split(
                self.base,
                altered,
                change.receipt,
                expected_heads=[head_pin(d) for d in altered],
                operation_id="undo",
                created_at=NOW,
            )
        forged = copy.deepcopy(change.receipt)
        forged["transitions"] = []
        with self.assertRaisesRegex(MasterInvalid, "receipt differs"):
            undo_split(
                self.base,
                change.drafts,
                forged,
                expected_heads=change.receipt["after"],
                operation_id="undo",
                created_at=NOW,
            )

    def test_repeated_correction_cycle_advances_original_head(self):
        first = self.split()
        undone = undo_split(
            self.base,
            first.drafts,
            first.receipt,
            expected_heads=first.receipt["after"],
            operation_id="undo-one",
            created_at=NOW,
        ).drafts[0]
        second = split_master(
            undone, self.groups, expected_head=head_pin(undone), operation_id="split-two", created_at=NOW
        )
        self.assertGreater(second.drafts[0].manifest["generation"], undone.manifest["generation"])
        self.assertNotEqual(first.drafts[1].manifest["master_id"], second.drafts[1].manifest["master_id"])

    def test_conflicting_native_revisions_survive_split_and_undo(self):
        changed = native_chat()
        changed["mapping"]["node-0"]["message"]["content"]["parts"] = ["Conflicting source revision"]
        second = decode(source("revision", "chatgpt-official-json"), raw(changed))
        base = compose([*self.native, *second], created_at=NOW)
        groups = {
            sid: [r["id"] for r in base.records["inventory"] if r["source_ref"]["source_id"] == sid]
            for sid in ("source:native", "source:revision")
        }
        split = split_master(base, groups, expected_head=head_pin(base), operation_id="conflict", created_at=NOW)
        for draft in split.drafts:
            self.save(draft)
        restored = undo_split(
            base,
            split.drafts,
            split.receipt,
            expected_heads=split.receipt["after"],
            operation_id="undo-conflict",
            created_at=NOW,
        ).drafts[0]
        self.assertEqual(base.records, restored.records)
        self.assertTrue(any(u["extensions"].get("propria.conflict") for u in restored.records["units"]))
        metadata = [r["id"] for r in base.records["inventory"] if r["component_kind"] == "conversation.metadata"]
        messages = [r["id"] for r in base.records["inventory"] if r["id"] not in metadata]
        together = split_master(
            base,
            {"messages": messages, "metadata": metadata},
            expected_head=head_pin(base),
            operation_id="keep-variants-together",
            created_at=NOW,
        ).drafts[0]
        self.assertTrue(any(u["extensions"].get("propria.conflict") for u in together.records["units"]))
        self.assertTrue(any(u.get("parent_id") for u in together.records["units"]))
        with self.assertRaisesRegex(MasterInvalid, "immutable retained output differs"):
            self.save(together)
        alternative = publish(together, self.root / "alternative-plan")
        reopen(Path(alternative["package_path"]), alternative["manifest_digest"])

    def test_broken_v2_contribution_never_falls_back_to_primary(self):
        fused = next(u for u in self.base.records["units"] if len(u["source_refs"]) > 1)
        fused["extensions"]["propria.contributions"] = []
        with self.assertRaisesRegex(MasterInvalid, "exactly one"):
            self.split()

    def test_attachment_parent_change_with_same_source_identity_rejected(self):
        attachment = {
            "source_ref": {"source_id": "source:native", "locator": "attachment:one"},
            "node_locator": "/mapping/node-1",
            "name": "native-only-name.txt",
            "media_type": "text/plain",
            "data": b"shared synthetic bytes",
        }
        with self.assertRaisesRegex(MasterInvalid, "metadata changed"):
            compose(self.native, created_at=NOW, previous=self.base, attachments=[attachment])

    def test_missing_inventory_cannot_silently_discard_retained_contribution(self):
        removed = self.base.records["inventory"].pop(0)
        self.groups["native"].remove(removed["id"])
        self.base.records["coverage"] = [c for c in self.base.records["coverage"] if c["inventory_id"] != removed["id"]]
        with self.assertRaisesRegex(MasterInvalid, "membership disagree"):
            self.split()

    def test_unresolved_attachment_stays_explicit_and_undoable(self):
        attachment = {
            "source_ref": {"source_id": "source:native", "locator": "attachment:missing"},
            "node_locator": "/mapping/node-1",
            "name": "missing.txt",
            "media_type": "text/plain",
            "reason": "synthetic unavailable asset",
        }
        self.base = compose(self.native, created_at=NOW, previous=self.base, attachments=[attachment])
        self.groups["native"] = [
            r["id"] for r in self.base.records["inventory"] if r["source_ref"]["source_id"] == "source:native"
        ]
        change = self.split()
        self.assertTrue(any(a["status"] == "unresolved" for a in change.drafts[0].manifest["assets"]))
        restored = undo_split(
            self.base,
            change.drafts,
            change.receipt,
            expected_heads=change.receipt["after"],
            operation_id="undo-missing",
            created_at=NOW,
        ).drafts[0]
        self.assertEqual(self.base.manifest["assets"], restored.manifest["assets"])


if __name__ == "__main__":
    unittest.main()
