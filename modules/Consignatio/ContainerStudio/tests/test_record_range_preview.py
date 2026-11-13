"""A record-range package (one conversation inside a ZIP's conversations.json) lists its whole ZIP on request and
previews just its own record.

> _Byline: Claude Code · Opus 5.5 · 2026-11-12 (Matt's adoption review: see the ZIP and each conversation)_
"""
import json
import zipfile

import pytest

from propria_containerkit.preview import preview_text, unit_tree


@pytest.fixture
def export(tmp_path):
    root = tmp_path / "vault"
    (root / "chats").mkdir(parents=True)
    archive = root / "chats" / "export.zip"
    conversations = [{"title": f"Conversation {i}", "mapping": {"n": {"id": "n"}}} for i in range(3)]
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("conversations.json", json.dumps(conversations))
        z.writestr("user.json", json.dumps({"id": "u"}))
        z.writestr("chat.html", "<html></html>")
    unit = {"payload": {"members": [{"uri": archive.as_uri(), "path": "chats/export.zip", "role": "ai_chat_transcript",
                                     "record_pointer": "zip:/conversations.json#json:/[1]"}]}}
    return unit, {"vault-v1": root}


def test_tree_lists_the_record_and_on_request_the_whole_zip(export):
    unit, roots = export
    own = unit_tree(unit, roots, {})["entries"]
    assert [(e["entry"], e["kind"], e["path"]) for e in own] == [
        ("conversations.json#json:/[1]", "text", "chats/export.zip/conversations.json record [1]")]
    whole = unit_tree(unit, roots, {}, list_archives=True)["entries"]
    entries = {e["entry"]: e["kind"] for e in whole}
    assert entries == {"": "archive", "chat.html": "html", "conversations.json": "text",
                       "conversations.json#json:/[1]": "text", "user.json": "text"}


def test_record_entry_previews_only_that_record(export):
    unit, roots = export
    page = preview_text(unit, "chats/export.zip", "conversations.json#json:/[1]", 1, roots, {})
    assert page["kind"] == "text" and page["pages"] == 1 and page["record_pointer"] == "json:/[1]"
    assert json.loads(page["text"])["title"] == "Conversation 1"
    whole = preview_text(unit, "chats/export.zip", "conversations.json", 1, roots, {})
    assert json.loads(whole["text"])[2]["title"] == "Conversation 2"
    with pytest.raises(KeyError):
        preview_text(unit, "chats/export.zip", "conversations.json#json:/[7]", 1, roots, {})


def test_rows_found_under_a_retired_mount_open_through_its_alias(export, monkeypatch, tmp_path):
    """A saved file:///mnt/b2-vault-v1/... row opens from the folder that now holds the same files (2026-11-13).

    Byline: Claude Code · Opus 5.5 · 2026-11-13
    """
    from propria_containerkit.preview import locate
    _unit, roots = export
    root = roots["vault-v1"]
    monkeypatch.setenv("CS_MOUNT_ALIASES_JSON", '{"/mnt/b2-vault-v1": "%s"}' % root.as_posix())
    unit = {"payload": {"members": [{"uri": "file:///mnt/b2-vault-v1/chats/export.zip", "path": "chats/export.zip",
                                     "role": "ai_chat_transcript",
                                     "record_pointer": "zip:/conversations.json#json:/[2]"}]}}
    assert locate("file:///mnt/b2-vault-v1/chats/export.zip", roots, {}) == (root / "chats" / "export.zip").resolve()
    page = preview_text(unit, "chats/export.zip", "conversations.json#json:/[2]", 1, roots, {})
    assert json.loads(page["text"])["title"] == "Conversation 2"
    monkeypatch.delenv("CS_MOUNT_ALIASES_JSON")
    with pytest.raises(PermissionError):
        locate("file:///mnt/b2-vault-v1/chats/export.zip", roots, {})
