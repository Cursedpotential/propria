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
    assert {"transcript_txt", "source_zip", "archive_attachment"} <= roles
    assert not any(u.get("code") == "attachment_unresolved_in_scope" for u in report.unresolved)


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
