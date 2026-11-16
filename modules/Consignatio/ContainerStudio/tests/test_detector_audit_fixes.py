"""Regressions from the 2026-11-04 detector audit against the live vault-v1 containers.

> _Byline: Claude Code · Opus 5.5 · 2026-11-04_
"""
from __future__ import annotations

import zipfile

from propria_containerkit.engine import discover
from propria_containerkit.grouping import group_containers
from propria_containerkit.storage import LocalStorage


def test_named_pdf_and_html_export_folder_are_thread_anchors(tmp_path):
    root = tmp_path / "Phone Records"
    root.mkdir()
    (root / "+18102630686 - Mandy.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    adam = root / "+18102801581 - Adam"
    (adam / "attachments").mkdir(parents=True)
    (adam / "index.html").write_text("<html><h1>Adam</h1></html>", encoding="utf-8")
    (adam / "attachments" / "A.pluginPayloadAttachment").write_bytes(b"x")
    report = discover(LocalStorage(root), provider="phone")
    by_number = {c.export_key: c.id for c in report.containers}
    packaged = {p.container_id for p in report.packages}
    assert by_number["+18102630686"] in packaged and by_number["+18102801581"] in packaged
    assert not any(u.get("code") == "no_thread_anchor" for u in report.unresolved)


def test_named_txt_and_zip_join_the_thread(tmp_path):
    root = tmp_path / "Phone Records"
    root.mkdir()
    (root / "+19062044529 - Jake.txt").write_text("Conversation\n[Attachment(s): IMG_1.PNG]", encoding="utf-8")
    with zipfile.ZipFile(root / "+19062044529 - Jake.zip", "w") as z:
        z.writestr("attachments/IMG_1.PNG", b"png")
    report = discover(LocalStorage(root), provider="phone")
    package = report.packages[0]
    roles = {m.role for m in package.members}
    assert {"transcript_txt", "source_zip"} <= roles
    assert all(m.record_pointer is None for m in package.members)
    # HARD RULE (2026-11-16, S5): ZIP entries are never listed on the package; only the entry count is kept.
    archive = next(m for m in package.members if m.role == "source_zip")
    assert "archive_members" not in archive.metadata and package.stats["zip_entries"] == 1
    assert not any(u.get("code") == "archive_not_verified" for u in report.unresolved)


def test_snapchat_export_in_a_mixed_folder_keeps_only_its_own_files():
    keys = ["mydata~1756503501136/index.html", "mydata~1756503501136/json/chat_history.json",
            "AI Prompt for Legal Assist.docx", "Motion draft.pdf"]
    result = group_containers(keys, provider="auto", source_identity="t", root_name="Court & Legal Project")
    snap = next(c for c in result.containers if c.provider == "snapchat")
    assert sorted(snap.members) == ["mydata~1756503501136/index.html", "mydata~1756503501136/json/chat_history.json"]
    beside = next(c for c in result.containers if c.provider == "generic")
    assert sorted(beside.members) == ["AI Prompt for Legal Assist.docx", "Motion draft.pdf"]


def test_a_scan_of_the_export_itself_still_takes_its_loose_files():
    keys = ["json/chat_history.json", "html/chat_history.html", "index.html"]
    result = group_containers(keys, provider="auto", source_identity="t", root_name="mydata~1756503501136")
    assert [c.provider for c in result.containers] == ["snapchat"] and len(result.containers[0].members) == 3


def test_snapchat_2025_onclick_subpages_become_conversations(tmp_path):
    """2025 exports link per-user pages with onclick buttons, not href (Snap_Export_2025-04-25, 2026-11-05)."""
    root = tmp_path / "Snap_Export_2025-04-25"
    (root / "html" / "chat_history").mkdir(parents=True)
    (root / "index.html").write_text("<html><a href='html/chat_history.html'>Chats</a></html>", encoding="utf-8")
    buttons = "".join(f"<button class=\"single_chat\" onclick=\"window.location.href = 'chat_history/subpage_{u}.html';\">Chat History with {u}</button>"
                      for u in ("brynnvenable", "brandimay95"))
    (root / "html" / "chat_history.html").write_text(f"<html>{buttons}</html>", encoding="utf-8")
    for u in ("brynnvenable", "brandimay95"):
        (root / "html" / "chat_history" / f"subpage_{u}.html").write_text("<html>chat</html>", encoding="utf-8")
    report = discover(LocalStorage(root))
    assert [c.provider for c in report.containers] == ["snapchat"]
    # HARD RULES (2026-11-16 02:05, S5b): the chat page and its folder of subpages are one package; index.html is
    # its own. The onclick subpages are found and present.
    by_key = {p.group_key: p for p in report.packages}
    assert set(by_key) == {"index.html", "html/chat_history.html"}
    chats = by_key["html/chat_history.html"]
    assert chats.kind == "human_conversation" and len(chats.members) == 3 and chats.stats["subpages"] == 2
    assert "counterparts" not in chats.stats
    assert not any(u.get("code") == "subpages_unresolved_in_scope" for u in report.unresolved)
    chat_index = next(s for s in report.containers[0].metadata["index_summary"] if s["kind"] == "chat_history")
    assert (chat_index["expected_count"], chat_index["present_count"]) == (2, 2)


def test_google_ai_studio_prompt_without_extension_is_an_ai_conversation(tmp_path):
    """AI Studio saves prompts as extensionless JSON with runSettings + chunkedPrompt (Google AI Studio, 2026-11-05)."""
    import json
    root = tmp_path / "Google AI Studio"
    root.mkdir()
    prompt = {"runSettings": {"model": "models/gemini-3.1-pro-preview", "temperature": 1.0},
              "chunkedPrompt": {"chunks": [{"text": "hi", "role": "user"}, {"text": "hello", "role": "model"}]}}
    (root / "Analyzing DupeGuru File Data").write_text(json.dumps(prompt, indent=2), encoding="utf-8")
    report = discover(LocalStorage(root))
    assert [c.provider for c in report.containers] == ["ai_chat"]
    package = report.packages[0]
    assert package.kind == "ai_conversation" and package.identity["platform"] == "gemini"
    assert package.identity["format"] == "gemini_ai_studio_json"


def test_ai_studio_app_builder_history_opens_with_chunked_prompt(tmp_path):
    """Code-assistant histories put chunkedPrompt first and runSettings past the head (Google AI Studio, 2026-11-05)."""
    import json
    root = tmp_path / "Google AI Studio"
    root.mkdir()
    turns = json.dumps([{"id": 0, "author": "user", "payload": {"type": "text", "text": "x" * 20000}}])
    doc = {"chunkedPrompt": {"chunks": [{"text": turns, "role": "user"}]},
           "runSettings": {"model": "models/gemini-3-flash"}}
    (root / "Code Assistant history").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    report = discover(LocalStorage(root))
    assert [c.provider for c in report.containers] == ["ai_chat"]
    assert report.packages[0].identity["format"] == "gemini_ai_studio_json"


def test_formatted_phone_number_names_the_thread(tmp_path):
    """'+1 (810) 353-3592 2.pdf' is the +18103533592 thread (vault-v1/Call Data, 2026-11-05)."""
    root = tmp_path / "Call Data"
    root.mkdir()
    (root / "+1 (810) 353-3592 2.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    report = discover(LocalStorage(root))
    phone = [c for c in report.containers if c.provider == "phone"]
    assert [c.export_key for c in phone] == ["+18103533592"]
    assert any(p.container_id == phone[0].id for p in report.packages)
