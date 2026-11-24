"""Manual AI export contracts using real files and HTTP validation, without a second DB.

> _Byline: Claude Code · Opus 5.5 · 2026-11-13 (one package per selected export)_
"""
from __future__ import annotations

import hashlib
import json
import zipfile
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app, location_identity
from propria_containerkit.detectors import DETECTORS
from propria_containerkit.grouping import group_containers
from propria_containerkit.manual_ai import reassemble_selected_ai_chat, selected_json_paths
from propria_containerkit.models import InventoryRow
from propria_containerkit.workspace import WorkspaceConfig


def conversation(name="one"):
    return {
        "id": name, "title": name, "create_time": None, "current_node": "missing",
        "mapping": {
            "null_node": None,
            "root": {"message": None, "children": ["orphan"]},
            "orphan": {"parent": "missing", "children": ["orphan"],
                       "message": {"author": {"role": "unknown"},
                                   "content": {"parts": []}, "native_extra": {"keep": True}}},
        },
        "native_extra": ["preserve", 1],
    }


def export_folder(tmp_path, records=None):
    folder = tmp_path / "export"
    folder.mkdir()
    raw = json.dumps(records if records is not None else [conversation(), conversation("two")])
    (folder / "conversations.json").write_text(raw, encoding="utf-8")
    (folder / "rendered.md").write_text("# Human\nPrompt\n# Assistant\nAnswer\n")
    with zipfile.ZipFile(folder / "conversations.zip", "w") as archive:
        archive.writestr("conversations.json", raw)
    rows = []
    for path in sorted(folder.iterdir()):
        data = path.read_bytes()
        rows.append(InventoryRow(
            uri="b2://salem-data/export/" + path.name, path=path.name, size=len(data),
            version_id="version-" + path.name,
            metadata={"sha1": hashlib.sha1(data).hexdigest()},
        ))
    return folder, rows


def detect(folder, rows, paths=None):
    return reassemble_selected_ai_chat(
        rows, selected_paths=paths if paths is not None else ["conversations.json"],
        opener=lambda path: (folder / path).open("rb"),
        identity=location_identity("vault-v1", "transcript/mattsalem85"),
        root_name="mattsalem85", scope="archive/vault/v1/transcript/mattsalem85/",
    )


def test_selected_json_keeps_zip_and_companions_without_duplicate_packages(tmp_path):
    folder, rows = export_folder(tmp_path)
    before = {path.name: path.read_bytes() for path in folder.iterdir()}
    report, stats = detect(folder, rows)
    container = report.containers[0]
    assert len(report.packages) == 1  # one selected export is one package (owner, 2026-11-13)
    assert container.members == sorted(before)
    assert container.archives == ["conversations.zip"]
    assert report.inventory == rows
    assert stats["objects_read"] == 1
    assert stats["record_counts"] == {"conversations.json": 2}
    assert {member.path for package in report.packages for member in package.members} == {
        "conversations.json"
    }
    # Whole export: the one selected file is the single member; no per-record members from the detector.
    assert [(m.role, m.record_pointer) for m in report.packages[0].members] == [
        ("ai_chat_export", None)
    ]
    for package in report.packages:
        assert package.kind == "ai_conversation"
        assert package.selection == "pending"
        assert package.identity["context_only"] is True
        assert package.identity["evidence_eligible"] is False
        assert package.identity["conversation_count"] == 2
        assert {m.metadata["version_id"] for m in package.members} == {"version-conversations.json"}
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == before
    again, _ = detect(folder, rows)
    assert [p.id for p in again.packages] == [p.id for p in report.packages]
    existing = group_containers(
        sorted(before), provider="generic",
        source_identity=location_identity("vault-v1", "transcript/mattsalem85"),
        root_name="mattsalem85",
    ).containers[0]
    assert container.id == existing.id
    # Owner 2026-11-04 ("Both"): auto scans sniff AI chats too; explicit selection stays a separate route.
    assert "ai_chat" in DETECTORS


@pytest.mark.parametrize("paths", [
    [], ["conversations.json", "conversations.json"], ["conversations.zip"],
    ["rendered.md"], ["../conversations.json"], ["/conversations.json"],
    ["folder//conversations.json"], ["./conversations.json"], ["C:/conversations.json"],
    ["folder\\conversations.json"], ["bad\x00.json"],
])
def test_selected_paths_fail_closed(paths):
    with pytest.raises(ValueError):
        selected_json_paths(paths)


@pytest.mark.parametrize("problem", ["absent", "duplicate", "unpinned", "size", "checksum"])
def test_catalog_errors_fail_before_detection(tmp_path, problem):
    folder, rows = export_folder(tmp_path)
    if problem == "absent":
        rows = [row for row in rows if row.path != "conversations.json"]
    elif problem == "duplicate":
        rows = rows + [rows[0]]
    else:
        index = next(i for i, row in enumerate(rows) if row.path == "conversations.json")
        changes = {
            "unpinned": {"version_id": None}, "size": {"size": rows[index].size + 1},
            "checksum": {"metadata": {"sha1": "0" * 40}},
        }
        rows[index] = replace(rows[index], **changes[problem])
    with pytest.raises(ValueError):
        detect(folder, rows)


@pytest.mark.parametrize("records", [
    [], {"mapping": {}}, [conversation(), None], [conversation(), {"mapping": []}],
    [conversation(), {"mapping": {"node": {"message": "invalid"}}}],
])
def test_invalid_export_never_returns_partial_report(tmp_path, records):
    folder, rows = export_folder(tmp_path, records)
    with pytest.raises(ValueError):
        detect(folder, rows)


def test_corrupt_json_fails_closed(tmp_path):
    folder, rows = export_folder(tmp_path)
    path = folder / "conversations.json"
    path.write_text('[{"mapping": {}, "create_time": null}', encoding="utf-8")
    rows = [replace(row, size=path.stat().st_size, metadata={})
            if row.path == path.name else row for row in rows]
    with pytest.raises(ValueError, match="Invalid UTF-8 JSON"):
        detect(folder, rows)


def test_missing_optional_hash_does_not_block_context(tmp_path):
    folder, rows = export_folder(tmp_path)
    report, _ = detect(folder, [replace(row, metadata={}) for row in rows])
    assert len(report.packages) == 1 and report.packages[0].identity["conversation_count"] == 2


def test_http_selection_validation_does_not_open_a_workspace(tmp_path, monkeypatch):
    monkeypatch.delenv("CS_SUPERINDEX_PREFIXES_JSON", raising=False)
    root = tmp_path / "root"
    root.mkdir()
    config = WorkspaceConfig(data_dir=tmp_path / "workspace")
    app = create_app(config=config, scan_roots={"vault-v1": root})
    # No lifespan is entered: invalid inputs must not open any database.
    client = TestClient(app)
    valid = {"root_id": "vault-v1", "subpath": "transcript/mattsalem85",
             "selected_paths": ["conversations.json"]}
    # A valid request on a root with no B2 key prefix refuses before it lists or opens anything (no catalog login exists).
    assert client.post("/api/reassemble/ai-chat", json=valid).status_code == 409
    assert client.post("/api/reassemble/ai-chat", json={**valid, "subpath": ".."}).status_code == 403
    for changes in ({"subpath": ""}, {"subpath": "."}, {"selected_paths": []},
                    {"selected_paths": ["conversations.zip"]}, {"provider": "ai_chat"}):
        assert client.post("/api/reassemble/ai-chat", json={**valid, **changes}).status_code == 422
    assert not config.data_dir.exists()
# Byline: Claude Code · Opus 5.5 · 2026-11-12 (fixtures follow the B2 prefix rename consignatio/ -> archive/)
