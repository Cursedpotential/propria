"""Verify declared native profiles and cross-format contributions with synthetic sources."""

from __future__ import annotations

import json
import copy
import unittest
from pathlib import Path
from uuid import uuid4

from server.analysis.portable_master.compose import compose
from server.analysis.portable_master.crossformat import consolidate
from server.analysis.portable_master.files import publish, restore_draft
from server.analysis.portable_master.native import decode, inventory_native, resolve_locator, verify_export
from server.analysis.portable_master.reopen import MasterInvalid, reopen

ROOT = Path(__file__).resolve().parents[1] / ".local/u03-profiles" / uuid4().hex
NOW = "2026-10-21T17:00:00Z"
A = "Please prepare the complete project timeline."
B = "Include the source links and all dates."
C = "Here is the timeline with source citations."
H = "A browser-only note with a retained detail."
M = "A Markdown-only observation with exact provenance."
P = "A print-only correction that was absent from the export."
ROWS = [("user", A), ("assistant", "Yes."), ("user", B), ("assistant", "Yes."), ("assistant", C)]


def raw(value):
    return json.dumps(value, ensure_ascii=False).encode()


def source(name, fmt, platform="chatgpt", account="account-a"):
    return {
        "id": "source:" + name,
        "platform": platform,
        "format": fmt,
        "native_ids": {"account": account} if account else {},
    }


def native_chat():
    nodes = {"root": {"parent": None, "message": None}}
    parent = "root"
    for index, (role, text) in enumerate(ROWS):
        key = "node-" + str(index)
        nodes[key] = {
            "parent": parent,
            "message": {"author": {"role": role}, "content": {"parts": [text]}, "metadata": {"native_field": index}},
        }
        parent = key
    nodes["tool"] = {
        "parent": parent,
        "message": {
            "author": {"role": "tool"},
            "content": {"parts": [{"tool_result": {"file": "generated.txt", "answer": 42}}]},
        },
    }
    return {"id": "native-conversation", "title": "Synthetic", "mapping": nodes, "unique_metadata": {"keep": True}}


def browser_html(rows=None):
    return (
        '<!doctype html><html><head><title>Plugin copy</title><meta name="exporter" content="fixture" /></head><body>'
        + "".join(
            f'<article data-message-author-role="{role}" data-extra="kept"><p>{text}</p></article>'
            for role, text in (rows or [*ROWS, ("assistant", H)])
        )
        + '<script type="application/json">{"unknown_native":true}</script><!--retain comment--></body></html>'
    ).encode()


def markdown(rows=None):
    return (
        "# Browser plugin copy\n"
        + "".join(
            ("Human: " if role == "user" else "Assistant: ") + text + "\n"
            for role, text in (rows or [*ROWS, ("assistant", M)])
        )
    ).encode()


def print_input(kind="print_text"):
    receipt = source("print", "print-role-pages")
    receipt["extensions"] = {
        "propria.extraction": {
            "tool": "synthetic-print-export",
            "representation": kind,
            "original_locator": "fixture:print-page-1",
            "uncertainty": "unreviewed",
        }
    }
    text = "".join(role.title() + ": " + text + "\n" for role, text in [*ROWS, ("assistant", P)])
    return receipt, raw({"exporter": "synthetic-print", "pages": [{"page": 1, "text": text, "rotation": 0}]})


class NativeProfileTests(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / self._testMethodName

    def save(self, draft):
        receipt = publish(draft, self.root)
        return receipt, reopen(Path(receipt["package_path"]), receipt["manifest_digest"])

    def assert_native(self, receipt, data):
        exports = decode(receipt, data)
        draft = compose(exports, created_at=NOW)
        saved, master = self.save(draft)
        self.assertTrue(verify_export(master, receipt["id"], data, receipt["format"])["passed"])
        self.assertEqual(len(master.records["units"]), len(inventory_native(data, receipt["format"])))
        replay = compose(exports, created_at=NOW, previous=restore_draft(Path(saved["package_path"])))
        self.assertFalse(replay.changed)
        return master, exports

    def test_claude_preserves_empty_unknown_tool_and_attachment_fields(self):
        data = raw(
            {
                "uuid": "claude-chat",
                "name": "Chat",
                "unknown": [1, False],
                "chat_messages": [
                    {"uuid": "m1", "sender": "human", "text": "", "attachments": [{"id": "a1", "name": "work.pdf"}]},
                    {"uuid": "m2", "sender": "future-role", "content": [{"type": "tool_use", "input": {"x": 7}}]},
                    {"uuid": "m3", "sender": "assistant", "content": [{"type": "text", "text": "Complete response"}]},
                    None,
                ],
            }
        )
        receipt = source("claude", "claude-ai-json", "claude")
        master, _ = self.assert_native(receipt, data)
        self.assertTrue(any(u.get("native_role") == "future-role" for u in master.records["units"]))
        self.assertTrue(any(u["extensions"]["propria.native"] is None for u in master.records["units"]))

    def test_gemini_preserves_unknown_roles_empty_messages_and_native_id(self):
        data = raw(
            {
                "conversation_id": "gemini-chat",
                "title": "Gemini",
                "messages": [
                    {"id": "m1", "author": "user", "content": "Repeated"},
                    {"id": "m2", "author": "system-new", "content": "", "tool": {"result": [3]}},
                    {"id": "m3", "author": "model", "content": "Repeated"},
                    17,
                ],
            }
        )
        receipt = source("gemini", "gemini-json", "gemini")
        master, _ = self.assert_native(receipt, data)
        self.assertTrue(any(u.get("native_role") == "system-new" for u in master.records["units"]))
        self.assertEqual(len([u for u in master.records["units"] if u["content"][0].get("text") == "Repeated"]), 2)

    def test_claude_jsonl_preserves_nested_tools_malformed_lines_and_blank_lines(self):
        text = (
            json.dumps(
                {
                    "sessionId": "session-one",
                    "type": "assistant",
                    "message": {
                        "role": "assistant",
                        "content": [{"type": "tool_use", "id": "tool", "input": {"k": 1}}],
                    },
                }
            )
            + "\n\n{broken\n"
            + json.dumps({"sessionId": "session-one", "role": "user", "content": ""})
            + "\n"
        )
        self.assert_native(source("code", "claude-code-jsonl", "claude"), text.encode())

    def test_uncertain_native_ids_do_not_merge_accounts_or_exports(self):
        data = raw({"messages": [{"author": "model", "content": C}]})
        first = compose(decode(source("one", "gemini-json", "gemini"), data), created_at=NOW)
        second = compose(decode(source("two", "gemini-json", "gemini"), data), created_at=NOW)
        self.assertNotEqual(first.manifest["master_id"], second.manifest["master_id"])

    def test_native_richer_version_is_incremental_and_conflicts_survive(self):
        initial = {"uuid": "c", "chat_messages": [{"uuid": "m1", "sender": "human", "text": A}]}
        first = compose(decode(source("v1", "claude-ai-json", "claude"), raw(initial)), created_at=NOW)
        second = {
            "uuid": "c",
            "chat_messages": [
                initial["chat_messages"][0],
                {"uuid": "m1", "sender": "human", "text": "Conflicting revision"},
                {"uuid": "m2", "sender": "assistant", "text": C},
            ],
        }
        richer = compose(decode(source("v2", "claude-ai-json", "claude"), raw(second)), previous=first, created_at=NOW)
        self.assertEqual(richer.manifest["generation"], 2)
        self.assertEqual(len([u for u in richer.records["units"] if u["extensions"].get("propria.conflict")]), 2)

    def test_html_dom_retains_unknown_markup_script_comment_and_empty_turn(self):
        data = browser_html([("user", A), ("future-role", ""), ("assistant", C)])
        master, _ = self.assert_native(source("html", "browser-role-html"), data)
        self.assertIn("unknown_native", json.dumps(master.records))
        self.assertIn("retain comment", json.dumps(master.records))
        self.assertTrue(any(u.get("native_role") == "future-role" for u in master.records["units"]))

    def test_independent_claude_inventory_detects_omitted_empty_turn(self):
        receipt = source("c", "claude-ai-json", "claude")
        data = raw({"uuid": "c", "chat_messages": [{"text": "", "sender": "human"}]})
        master, _ = self.assert_native(receipt, data)
        master.records["units"][:] = master.records["units"][:1]
        self.assertFalse(verify_export(master, receipt["id"], data, receipt["format"])["passed"])

    def test_role_markdown_keeps_code_fenced_role_markers_as_content(self):
        data = b"Human: Question\nAssistant: Code follows\n```text\nHuman: not a turn\n```\n"
        exports = decode(source("md", "role-markdown"), data)
        self.assertEqual(len([c for c in exports[0].components if c["kind"] == "chat.message"]), 2)
        self.assert_native(source("md", "role-markdown"), data)

    def test_crossformat_union_factors_overlap_and_preserves_repeated_positions(self):
        inputs = [
            (source("native", "chatgpt-official-json"), raw(native_chat())),
            (source("html", "browser-role-html"), browser_html()),
            (source("markdown", "role-markdown"), markdown()),
            print_input(),
        ]
        base = compose(decode(*inputs[0]), created_at=NOW)
        # Identical attachment bytes supplied by independent sources remain one object.
        generated = b"Complete generated work\nTHE END"
        attachments = [
            {
                "source_ref": {"source_id": "source:html", "locator": "dom:role/5/file"},
                "node_locator": "dom:role/5",
                "name": "generated.txt",
                "media_type": "text/plain",
                "data": generated,
            },
            {
                "source_ref": {"source_id": "source:markdown", "locator": "chars:0:0/file"},
                "node_locator": decode(*inputs[2])[0].components[-1]["locator"],
                "name": "download.txt",
                "media_type": "text/plain",
                "data": generated,
            },
        ]
        combined, observations, separate = consolidate(
            base, [decode(*item)[0] for item in inputs[1:]], created_at=NOW, attachments=attachments
        )
        self.assertFalse(separate, observations)
        receipt, master = self.save(combined)
        for src, data in inputs:
            self.assertTrue(verify_export(master, src["id"], data, src["format"])["passed"], src)
        texts = [b["text"] for u in master.records["units"] for b in u["content"] if b.get("type") == "text"]
        for text in (A, B, C, H, M, P):
            self.assertEqual(texts.count(text), 1, text)
        self.assertEqual(texts.count("Yes."), 2)
        self.assertIn("tool_result", json.dumps(master.records))
        self.assertEqual(len(master.manifest["assets"]), 1)
        self.assertEqual(len(master.manifest["assets"][0]["occurrences"]), 2)
        self.assertTrue(any(m["contract"] == "ai-master-locator/v2" for m in combined.mappings))
        # Complementary full HTML/Markdown/print renderings are not retained.
        stored_rows = b"".join(
            (Path(receipt["package_path"]) / d["path"]).read_bytes()
            for d in master.manifest["record_sets"]
            if d["kind"] == "units"
        )
        self.assertNotIn(inputs[1][1], stored_rows)
        self.assertNotIn(inputs[2][1], stored_rows)
        self.assertNotIn(b"Human: " + A.encode(), stored_rows)
        # Canonical native JSON plus its display text remain; complements add references.
        self.assertEqual(stored_rows.count(A.encode()), 2)
        resumed = restore_draft(Path(receipt["package_path"]))
        replay, _, _ = consolidate(
            resumed, [decode(*item)[0] for item in inputs[1:]], created_at=NOW, attachments=attachments
        )
        self.assertFalse(replay.changed)
        self.assertEqual(publish(replay, self.root)["objects_created"], 0)
        (self.root / "crossformat-readback.json").write_text(
            json.dumps(
                {
                    "receipt": receipt,
                    "observations": observations,
                    "source_coverage": [verify_export(master, src["id"], data, src["format"]) for src, data in inputs],
                },
                indent=2,
            )
        )

    def test_changed_known_source_is_not_silently_reused(self):
        base = compose(decode(source("native", "chatgpt-official-json"), raw(native_chat())), created_at=NOW)
        src = source("html", "browser-role-html")
        first, _, _ = consolidate(base, decode(src, browser_html()), created_at=NOW)
        changed = browser_html([*ROWS, ("assistant", "Different value")])
        self.assertRaises(MasterInvalid, consolidate, first, decode(src, changed), created_at=NOW)

    def test_ocr_and_different_account_remain_separate(self):
        base = compose(decode(source("native", "chatgpt-official-json"), raw(native_chat())), created_at=NOW)
        ocr = print_input("ocr_text")
        foreign = (source("foreign", "browser-role-html", account="another"), browser_html())
        result, _, unresolved = consolidate(base, [decode(*ocr)[0], decode(*foreign)[0]], created_at=NOW)
        self.assertEqual(len(unresolved), 2)
        self.assertFalse(result.changed)

    def test_repeated_short_utterances_alone_do_not_prove_conversation_identity(self):
        base = compose(decode(source("native", "chatgpt-official-json"), raw(native_chat())), created_at=NOW)
        other = decode(
            source("uncertain", "browser-role-html"), browser_html([("assistant", "Yes."), ("assistant", "Yes.")])
        )
        _, report, unresolved = consolidate(base, other, created_at=NOW)
        self.assertEqual(len(unresolved), 1)
        self.assertEqual(report[0]["status"], "separate")

    def test_branch_variants_prevent_automatic_rendered_alignment(self):
        data = native_chat()
        data["mapping"]["branch"] = {
            "parent": "root",
            "message": {"author": {"role": "user"}, "content": {"parts": [A]}},
        }
        base = compose(decode(source("native", "chatgpt-official-json"), raw(data)), created_at=NOW)
        _, _, unresolved = consolidate(
            base, decode(source("html", "browser-role-html"), browser_html()), created_at=NOW
        )
        self.assertEqual(len(unresolved), 1)

    def test_richer_complement_preserves_old_generation_and_adds_delta(self):
        base = compose(decode(source("native", "chatgpt-official-json"), raw(native_chat())), created_at=NOW)
        first, _, _ = consolidate(base, decode(source("html", "browser-role-html"), browser_html()), created_at=NOW)
        receipt, old = self.save(first)
        restored = restore_draft(Path(receipt["package_path"]))
        richer, _, unresolved = consolidate(
            restored,
            decode(source("later", "browser-role-html"), browser_html([*ROWS, ("assistant", H), ("assistant", P)])),
            created_at=NOW,
        )
        self.assertFalse(unresolved)
        second, current = self.save(richer)
        self.assertEqual(second["generation"], receipt["generation"] + 1)
        self.assertEqual(len(current.records["units"]), len(old.records["units"]) + 2)
        self.assertGreater(second["objects_reused"], 0)
        self.assertEqual(reopen(Path(receipt["package_path"]), receipt["manifest_digest"]).records, old.records)

    def test_contribution_tampering_is_detected_independently(self):
        base = compose(decode(source("native", "chatgpt-official-json"), raw(native_chat())), created_at=NOW)
        src, data = source("html", "browser-role-html"), browser_html()
        combined, _, _ = consolidate(base, decode(src, data), created_at=NOW)
        _, master = self.save(combined)
        target = next(
            u
            for u in master.records["units"]
            if u["extensions"].get("propria.contributions")
            and u["extensions"]["propria.contributions"][0]["text_slots"]
        )
        target["extensions"]["propria.contributions"][0]["text_slots"][0]["parts"][0]["end"] = 1
        self.assertFalse(verify_export(master, src["id"], data, src["format"])["passed"])

    def test_native_revision_after_rendered_union_preserves_conflicts_and_v2_maps(self):
        src = source("native", "chatgpt-official-json")
        base = compose(decode(src, raw(native_chat())), created_at=NOW)
        html_source = source("html", "browser-role-html")
        revised = native_chat()
        revised["mapping"]["node-0"]["message"]["content"]["parts"] = ["A different native revision"]
        later = source("later-native", "chatgpt-official-json")
        result, _, unresolved = consolidate(
            base, [*decode(html_source, browser_html()), *decode(later, raw(revised))], created_at=NOW
        )
        self.assertFalse(unresolved)
        self.assertEqual(result.manifest["generation"], 2)
        self.assertEqual(len([u for u in result.records["units"] if u["extensions"].get("propria.conflict")]), 2)
        self.assertTrue(
            all(
                m["contract"] == "ai-master-locator/v2"
                for m in result.mappings
                if m["source_version_id"] == html_source["id"]
            )
        )
        _, master = self.save(result)
        for receipt, data in [(src, raw(native_chat())), (html_source, browser_html()), (later, raw(revised))]:
            self.assertTrue(verify_export(master, receipt["id"], data, receipt["format"])["passed"])

    def test_pinned_reopen_validates_factored_text_closure(self):
        base = compose(decode(source("native", "chatgpt-official-json"), raw(native_chat())), created_at=NOW)
        combined, _, _ = consolidate(base, decode(source("html", "browser-role-html"), browser_html()), created_at=NOW)
        target = next(
            u
            for u in combined.records["units"]
            if u["extensions"].get("propria.contributions")
            and u["extensions"]["propria.contributions"][0]["text_slots"]
        )
        part = target["extensions"]["propria.contributions"][0]["text_slots"][0]["parts"][0]
        part["unit_id"] = "unit:missing"
        receipt = publish(combined, self.root)
        self.assertRaises(MasterInvalid, reopen, Path(receipt["package_path"]), receipt["manifest_digest"])

    def test_invalid_contribution_index_returns_failed_coverage(self):
        base = compose(decode(source("native", "chatgpt-official-json"), raw(native_chat())), created_at=NOW)
        src, data = source("html", "browser-role-html"), browser_html()
        combined, _, _ = consolidate(base, decode(src, data), created_at=NOW)
        _, master = self.save(combined)
        target = next(
            u
            for u in master.records["units"]
            if u["extensions"].get("propria.contributions")
            and u["extensions"]["propria.contributions"][0]["text_slots"]
        )
        target["extensions"]["propria.contributions"][0]["text_slots"][0]["parts"][0]["content_index"] = -1
        self.assertFalse(verify_export(master, src["id"], data, src["format"])["passed"])

    def test_strict_v2_resolver_rejects_absent_duplicate_foreign_and_malformed(self):
        base = compose(decode(source("native", "chatgpt-official-json"), raw(native_chat())), created_at=NOW)
        combined, _, _ = consolidate(base, decode(source("html", "browser-role-html"), browser_html()), created_at=NOW)
        mapping = next(
            m
            for m in combined.mappings
            if m["contract"] == "ai-master-locator/v2" and m["native_locator"] == "dom:role/0"
        )
        expected = inventory_native(browser_html(), "browser-role-html")["dom:role/0"]
        self.assertEqual(resolve_locator(combined, mapping), expected)
        for mode in ("absent", "duplicate", "foreign", "malformed"):
            with self.subTest(mode=mode):
                altered = copy.deepcopy(combined)
                target = next(u for u in altered.records["units"] if u["id"] == mapping["unit_id"])
                self.assertIn("propria.native", target["extensions"])  # fallback would look successful
                contributions = target["extensions"]["propria.contributions"]
                if mode == "absent":
                    contributions.clear()
                elif mode == "duplicate":
                    contributions.append(copy.deepcopy(contributions[0]))
                elif mode == "foreign":
                    contributions[0]["source_ref"]["source_id"] = "source:foreign"
                else:
                    contributions[0]["text_slots"] = [{"path": [], "parts": [{"literal": 17}]}]
                self.assertRaises(MasterInvalid, resolve_locator, altered, mapping)
                receipt = publish(altered, self.root / mode)
                self.assertRaises(MasterInvalid, reopen, Path(receipt["package_path"]), receipt["manifest_digest"])
        native_mapping = next(
            m
            for m in combined.mappings
            if m["contract"] == "ai-master-locator/v1" and m["native_locator"] == "/mapping/node-0"
        )
        self.assertEqual(resolve_locator(combined, native_mapping), native_chat()["mapping"]["node-0"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
