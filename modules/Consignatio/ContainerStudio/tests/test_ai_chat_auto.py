"""The registered ai_chat provider in auto and explicit scans (owner 2026-11-04: "Both").

> _Byline: Claude Code · Opus 5.5 · 2026-11-04; one package per export 2026-11-13_
"""
from __future__ import annotations

import json

from propria_containerkit.detectors import DETECTORS
from propria_containerkit.engine import discover
from propria_containerkit.storage import LocalStorage
from test_ai_chat_detector import CHATGPT_EXPORT, CLAUDE_EXPORT


def test_ai_chat_is_a_registered_provider():
    assert "ai_chat" in DETECTORS


def test_auto_scan_of_an_all_chat_folder_becomes_an_ai_chat_container(tmp_path):
    root = tmp_path / "AI_Chats"
    root.mkdir()
    (root / "conversations.json").write_text(json.dumps(CHATGPT_EXPORT), encoding="utf-8")
    report = discover(LocalStorage(root))
    assert [c.provider for c in report.containers] == ["ai_chat"]
    container = report.containers[0]
    assert container.metadata["home"] == "containers/ai-chats/unknown/"
    assert len(report.packages) == 1
    assert len(report.packages[0].members) == 1
    assert "conversation_count" not in report.packages[0].identity
    assert all(p.kind == "ai_conversation" and p.identity["context_only"] for p in report.packages)
    assert not any(u.get("code") == "unclassified_source" for u in report.unresolved)


def test_auto_scan_of_a_mixed_folder_stays_generic_and_says_so(tmp_path):
    root = tmp_path / "Court"
    root.mkdir()
    (root / "conversations.json").write_text(json.dumps(CLAUDE_EXPORT), encoding="utf-8")
    (root / "order.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    report = discover(LocalStorage(root))
    assert [c.provider for c in report.containers] == ["generic"]
    assert [p.kind for p in report.packages] == ["ai_conversation"]
    mixed = next(u for u in report.unresolved if u.get("code") == "ai_chats_in_mixed_folder")
    assert mixed["conversations"] == 1 and mixed["paths"] == ["order.pdf"]
    assert "home" not in report.containers[0].metadata


def test_a_folder_without_chats_gets_no_ai_chats_home(tmp_path):
    root = tmp_path / "Court"
    root.mkdir()
    (root / "order.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    (root / "notes.txt").write_text("hearing moved to Friday", encoding="utf-8")
    report = discover(LocalStorage(root))
    assert [c.provider for c in report.containers] == ["generic"]
    assert "home" not in report.containers[0].metadata and not report.packages


def test_explicit_generic_scan_is_not_resniffed(tmp_path):
    root = tmp_path / "AI_Chats"
    root.mkdir()
    (root / "conversations.json").write_text(json.dumps(CHATGPT_EXPORT), encoding="utf-8")
    report = discover(LocalStorage(root), provider="generic")
    assert [c.provider for c in report.containers] == ["generic"] and not report.packages


def test_explicit_ai_chat_scan_is_one_scope(tmp_path):
    root = tmp_path / "chats"
    root.mkdir()
    (root / "conversations.json").write_text(json.dumps(CHATGPT_EXPORT), encoding="utf-8")
    (root / "notes.docx").write_bytes(b"PK\x03\x04")
    report = discover(LocalStorage(root), provider="ai_chat")
    assert [c.provider for c in report.containers] == ["ai_chat"]
    assert sorted(report.containers[0].members) == ["conversations.json", "notes.docx"]
    assert len(report.packages) == 1 and len(report.packages[0].members) == 1
    assert report.packages[0].members[0].record_pointer is None


def test_known_providers_are_not_resniffed(phone_files):
    report = discover(LocalStorage(phone_files))
    assert {c.provider for c in report.containers} == {"phone"}
    assert not any(p.kind == "ai_conversation" for p in report.packages)
