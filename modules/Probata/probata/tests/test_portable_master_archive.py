"""Exercise real ZIP entry reads and cold closures using retained synthetic packages."""

from __future__ import annotations

import copy
import json
import os
import stat
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from server.analysis.portable_master.archive import (
    decode_members,
    discover_attachments,
    package_draft,
    read_zip,
    verify_zip,
)
from server.analysis.portable_master.compose import compose, conversation_key
from server.analysis.portable_master.files import load_context, publish
from server.analysis.portable_master.reopen import reopen

ROOT = Path(__file__).resolve().parents[1] / ".local/u03-archive" / uuid4().hex
NOW = "2026-10-21T16:00:00Z"
SOURCE = {"id": "source:synthetic-zip-v1", "platform": "chatgpt", "native_ids": {"account": "synthetic"}}


def chat(cid="one", pointer="file-service://file-alpha"):
    return {
        "id": cid,
        "unknown": {"keep": [False, 4]},
        "mapping": {
            "root": {"parent": None, "message": None},
            "turn": {
                "parent": "root",
                "message": {"author": {"role": "user"}, "content": {"parts": ["Repeated", {"asset_pointer": pointer}]}},
            },
            "repeat": {
                "parent": "turn",
                "message": {"author": {"role": "assistant"}, "content": {"parts": ["Repeated"]}},
            },
        },
    }


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / self._testMethodName
        self.root.mkdir(parents=True)
        self.path = self.root / "original.zip"
        self.source = copy.deepcopy(SOURCE)

    def write(self, entries=None):
        entries = (
            entries
            if entries is not None
            else [
                ("conversations.json", json.dumps([chat(), chat("two")]).encode()),
                ("user.json", b'{"uninterpreted":{"metadata":true}}'),
                ("assets/file-alpha-report.txt", b"Complete generated work\nTHE END"),
                ("unknown.bin", b"\x00\xff\x10"),
                ("empty-dir/", b""),
            ]
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(self.path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.comment = b"native package comment\xff"
                for name, data in entries:
                    archive.writestr(name, data)
        return read_zip(self.source, self.path)

    def save(self, draft):
        receipt = publish(draft, self.root / "store")
        return receipt, reopen(Path(receipt["package_path"]), receipt["manifest_digest"])

    def conversations(self, snapshot):
        exports, outcomes = decode_members(snapshot)
        groups = {}
        for export in exports:
            groups.setdefault(conversation_key(export), []).append(export)
        masters, receipts, bindings = [], [], []
        for group in groups.values():
            attachments = []
            for export in group:
                items, observations = discover_attachments(snapshot, export)
                attachments.extend(items)
                bindings.extend(observations)
            draft = compose(group, created_at=NOW, attachments=attachments)
            receipt = publish(draft, self.root / "store")
            # Context opening must work even when an attachment is unavailable.
            view = load_context(Path(receipt["package_path"]))
            self.assertGreater(len(view["units"]), 0)
            if all(a["status"] == "stored" for a in draft.manifest["assets"]):
                masters.append(reopen(Path(receipt["package_path"]), receipt["manifest_digest"]))
            receipts.append(receipt)
        return masters, receipts, bindings, outcomes

    def test_whole_multiconversation_zip_shared_assets_and_unknown_sidecars(self):
        snapshot = self.write()
        receipt, package = self.save(package_draft(snapshot, created_at=NOW))
        masters, conv_receipts, bindings, _ = self.conversations(snapshot)
        report = verify_zip(self.path, self.source, package, masters)
        self.assertTrue(report["retention_complete"], report)
        self.assertTrue(report["known_conversations_complete"], report)
        self.assertTrue(report["known_attachment_bindings_complete"], report)
        self.assertEqual(report["checked_entries"], 5)
        self.assertFalse(report["quarantine_authorized"])
        self.assertEqual(len(masters), 2)
        self.assertTrue(all(row["status"] == "resolved" for row in bindings))
        shared = masters[0].manifest["assets"][0]
        self.assertIn(shared["id"], package.asset_bytes)
        self.assertTrue(
            os.path.samefile(
                Path(receipt["package_path"]) / shared["path"], Path(conv_receipts[0]["package_path"]) / shared["path"]
            )
        )
        self.assertTrue(
            os.path.samefile(
                Path(conv_receipts[1]["package_path"]) / shared["path"],
                Path(conv_receipts[0]["package_path"]) / shared["path"],
            )
        )
        # Archive-only retained unknown bytes are part of the package, not lost.
        self.assertIn(b"\x00\xff\x10", package.asset_bytes.values())

    def test_one_conversation_does_not_cover_the_multiconversation_package(self):
        snapshot = self.write()
        _, package = self.save(package_draft(snapshot, created_at=NOW))
        masters, _, _, _ = self.conversations(snapshot)
        report = verify_zip(self.path, self.source, package, masters[:1])
        self.assertTrue(report["retention_complete"])
        self.assertFalse(report["known_conversations_complete"])

    def test_duplicate_names_preserve_both_bytes_and_block_ambiguous_pointer(self):
        snapshot = self.write(
            [
                ("conversations.json", json.dumps(chat(pointer="file-service://same.txt")).encode()),
                ("same.txt", b"First"),
                ("same.txt", b"Second"),
            ]
        )
        _, package = self.save(package_draft(snapshot, created_at=NOW))
        self.assertIn(b"First", package.asset_bytes.values())
        self.assertIn(b"Second", package.asset_bytes.values())
        exports, _ = decode_members(snapshot)
        attachments, observations = discover_attachments(snapshot, exports[0])
        self.assertIsNone(attachments[0]["data"])
        self.assertEqual(observations[0]["candidate_entries"], [1, 2])
        self.assertEqual(observations[0]["status"], "unresolved")
        receipt = publish(compose(exports, created_at=NOW, attachments=attachments), self.root / "store")
        self.assertTrue(load_context(Path(receipt["package_path"]))["readIssues"])

    def test_missing_asset_keeps_context_readable(self):
        snapshot = self.write([("conversations.json", json.dumps(chat()).encode())])
        exports, _ = decode_members(snapshot)
        attachments, observations = discover_attachments(snapshot, exports[0])
        self.assertEqual(observations[0]["status"], "unresolved")
        receipt = publish(compose(exports, created_at=NOW, attachments=attachments), self.root / "store")
        self.assertEqual(len(load_context(Path(receipt["package_path"]))["units"]), 4)

    def test_malicious_names_and_symlink_bytes_never_extract_or_bind(self):
        link = zipfile.ZipInfo("file-alpha")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        snapshot = self.write(
            [
                ("conversations.json", json.dumps(chat()).encode()),
                ("../escape", b"not extracted"),
                (link, b"/etc/passwd"),
            ]
        )
        _, package = self.save(package_draft(snapshot, created_at=NOW))
        exports, _ = decode_members(snapshot)
        attachments, observations = discover_attachments(snapshot, exports[0])
        self.assertIsNone(attachments[0]["data"])
        self.assertEqual(observations[0]["candidate_entries"], [])
        self.assertFalse((self.root.parent / "escape").exists())
        self.assertIn(b"/etc/passwd", package.asset_bytes.values())

    def test_unreadable_member_does_not_hide_available_siblings(self):
        self.write()
        original_open = zipfile.ZipFile.open

        def broken_open(archive, member, *args, **kwargs):
            if isinstance(member, zipfile.ZipInfo) and member.filename == "unknown.bin":
                raise zipfile.BadZipFile("synthetic unreadable member")
            return original_open(archive, member, *args, **kwargs)

        with patch.object(zipfile.ZipFile, "open", broken_open):
            snapshot = read_zip(self.source, self.path)
        self.assertEqual(len(snapshot.members), 5)
        self.assertIsNone(snapshot.members[3].data)
        receipt = publish(package_draft(snapshot, created_at=NOW), self.root / "store")
        view = load_context(Path(receipt["package_path"]))
        self.assertEqual(len(view["units"]), 6)
        self.assertTrue(any("unreadable member" in issue for issue in view["readIssues"]))
        exports, _ = decode_members(snapshot)
        self.assertEqual(len(exports), 2)

    def test_independent_inventory_detects_omitted_unknown_member(self):
        snapshot = self.write()
        snapshot.members = [member for member in snapshot.members if member.metadata["filename"] != "unknown.bin"]
        _, package = self.save(package_draft(snapshot, created_at=NOW))
        report = verify_zip(self.path, self.source, package, [])
        self.assertFalse(report["retention_complete"])
        self.assertIn("independent ZIP member inventory differs", report["errors"])

    def test_independent_bytes_detect_same_length_replacement(self):
        snapshot = self.write()
        snapshot.members[3].data = b"bad"
        _, package = self.save(package_draft(snapshot, created_at=NOW))
        report = verify_zip(self.path, self.source, package, [])
        self.assertFalse(report["retention_complete"])
        self.assertTrue(any("bytes differ" in issue for issue in report["errors"]))

    def test_independent_metadata_check_distinguishes_boolean_from_integer(self):
        snapshot = self.write()
        snapshot.members[0].metadata["index"] = False
        _, package = self.save(package_draft(snapshot, created_at=NOW))
        report = verify_zip(self.path, self.source, package, [])
        self.assertFalse(report["retention_complete"])
        self.assertIn("entry 0: native metadata differs", report["errors"])

    def test_malformed_transcript_retained_but_not_semantically_complete(self):
        snapshot = self.write([("conversations.json", b"{broken JSON"), ("user.json", b"{}")])
        exports, outcomes = decode_members(snapshot)
        self.assertFalse(exports)
        self.assertEqual(outcomes[0]["status"], "unparsed")
        _, package = self.save(package_draft(snapshot, created_at=NOW))
        report = verify_zip(self.path, self.source, package, [])
        self.assertTrue(report["retention_complete"])
        self.assertFalse(report["known_conversations_complete"])

    def test_duplicate_transcript_names_have_distinct_source_versions(self):
        snapshot = self.write(
            [
                ("conversations.json", json.dumps(chat("one", "none")).encode()),
                ("conversations.json", json.dumps(chat("two", "none")).encode()),
            ]
        )
        exports, _ = decode_members(snapshot)
        self.assertEqual(len({export.source["id"] for export in exports}), 2)
        self.assertEqual({export.source["extensions"]["propria.zip-entry"]["index"] for export in exports}, {0, 1})

    def test_native_attachment_metadata_and_generated_download_links(self):
        value = chat()
        message = value["mapping"]["turn"]["message"]
        message["metadata"] = {
            "attachments": [{"id": "file-alpha", "name": "My original.txt", "mime_type": "text/plain"}]
        }
        message["content"]["parts"].append("[Download](sandbox:/mnt/data/generated.py)")
        snapshot = self.write(
            [
                ("conversations.json", json.dumps(value).encode()),
                ("file-alpha-doc.txt", b"native attachment"),
                ("generated.py", b"print('complete')"),
            ]
        )
        exports, _ = decode_members(snapshot)
        attachments, observations = discover_attachments(snapshot, exports[0])
        self.assertEqual(len(attachments), 3)
        self.assertTrue(all(item["status"] == "resolved" for item in observations))
        self.assertTrue(any(item["name"] == "My original.txt" for item in attachments))
        self.assertTrue(any(item["data"] == b"print('complete')" for item in attachments))

    def test_entry_budget_is_explicit_and_blocks_complete_coverage(self):
        with patch("server.analysis.portable_master.archive.MAX_FILES", 20):
            snapshot = self.write()
            self.assertEqual(len(snapshot.members), 2)
            self.assertTrue(snapshot.issues)
        _, package = self.save(package_draft(snapshot, created_at=NOW))
        self.assertFalse(verify_zip(self.path, self.source, package, [])["retention_complete"])

    def test_unknown_native_parent_author_shapes_preserved(self):
        value = chat()
        value["mapping"]["turn"]["parent"] = ["unknown shape"]
        value["mapping"]["turn"]["message"]["author"] = "unknown author"
        snapshot = self.write([("conversations.json", json.dumps(value).encode())])
        exports, outcomes = decode_members(snapshot)
        self.assertEqual(outcomes[0]["status"], "decoded")
        draft = compose(exports, created_at=NOW)
        unit = next(
            unit
            for unit in draft.records["units"]
            if unit["extensions"]["propria.coordinate"]["native_node_id"] == "turn"
        )
        self.assertEqual(unit["extensions"]["propria.native"]["parent"], ["unknown shape"])
        self.assertNotIn("parent_id", unit)

    def test_context_read_survives_cold_open_without_original_archive(self):
        snapshot = self.write()
        receipt, _ = self.save(package_draft(snapshot, created_at=NOW))
        # Preserve the source; move it to a new retained name instead of deleting.
        self.path.rename(self.root / "retained-original.zip")
        master = reopen(Path(receipt["package_path"]), receipt["manifest_digest"])
        self.assertEqual(len(master.records["units"]), 6)
        self.assertIn(b"\x00\xff\x10", master.asset_bytes.values())

    def test_independent_binding_check_detects_dropped_native_occurrence(self):
        snapshot = self.write()
        _, package = self.save(package_draft(snapshot, created_at=NOW))
        masters, _, _, _ = self.conversations(snapshot)
        masters[0].manifest["assets"][0]["occurrences"] = []
        report = verify_zip(self.path, self.source, package, masters)
        self.assertTrue(report["known_conversations_complete"])
        self.assertFalse(report["known_attachment_bindings_complete"])

    def test_independent_binding_check_detects_wrong_asset_bytes(self):
        snapshot = self.write()
        _, package = self.save(package_draft(snapshot, created_at=NOW))
        masters, _, _, _ = self.conversations(snapshot)
        masters[0].asset_bytes[masters[0].manifest["assets"][0]["id"]] = b"wrong bytes"
        report = verify_zip(self.path, self.source, package, masters)
        self.assertFalse(report["known_attachment_bindings_complete"])

    def test_same_chat_repeated_in_one_log_keeps_both_native_contributions(self):
        first, second = chat(), chat()
        second["mapping"]["repeat"]["message"]["content"]["parts"] = ["Variant retained"]
        snapshot = self.write(
            [("conversations.json", json.dumps([first, second]).encode()), ("file-alpha-report.txt", b"Generated")]
        )
        _, package = self.save(package_draft(snapshot, created_at=NOW))
        masters, _, _, _ = self.conversations(snapshot)
        self.assertEqual(len(masters), 1)
        report = verify_zip(self.path, self.source, package, masters)
        self.assertTrue(report["known_conversations_complete"], report)
        self.assertTrue(report["known_attachment_bindings_complete"], report)


if __name__ == "__main__":
    print("Retained synthetic storage:", ROOT, flush=True)
    unittest.main(verbosity=2)
