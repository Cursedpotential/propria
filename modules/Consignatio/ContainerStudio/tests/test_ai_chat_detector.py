"""Whole-file discovery contract: no source-body reads or internal members.
Codex · GPT-6 · 2026-11-13, owner correction.
"""
import json
import zipfile
import pytest
from propria_containerkit.detectors.ai_chat import AiChatDetector, is_ai_chat_candidate_name, platform_name_hint
from propria_containerkit.models import Container
from propria_containerkit.plugin_sdk import PluginRegistry, builtin_manifest
from propria_containerkit.reader import SourceReader
from propria_containerkit.storage import LocalStorage

class MetadataOnlyStorage(LocalStorage):
    def open(self, *args, **kwargs):
        raise AssertionError("Discovery must not open the file")

def run(root, paths):
    c = Container(id="ctr_test", provider="ai_chat", account_id=None, export_key="exports",
                  confidence="candidate", members=paths)
    packages, issues = AiChatDetector().detect(c, SourceReader(MetadataOnlyStorage(root)))
    return packages, issues

@pytest.mark.parametrize("name", ["conversations.json", "export.zip", "chat-memo_all.txt", "Claude - chat.md", "chat.html"])
def test_whole_files_are_packaged_without_opening_or_parsing(tmp_path, name):
    (tmp_path / name).write_bytes(b"contents intentionally unavailable to discovery")
    packages, _ = run(tmp_path, [name])
    assert len(packages) == 1
    p = packages[0]
    assert len(p.members) == 1 and p.members[0].path == name
    assert p.members[0].record_pointer is None
    assert p.representation == "file"
    assert p.identity["context_only"] and p.identity["content_not_inspected"]
    assert p.stats == {} and "conversation_count" not in p.identity

def test_zip_with_four_conversations_remains_one_file_member(tmp_path):
    path = tmp_path / "export.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("conversations.json", json.dumps([{"id": str(i), "mapping": {}} for i in range(4)]))
        archive.writestr("attachment.png", b"retained attachment")
    before = path.read_bytes()
    packages, _ = run(tmp_path, [path.name])
    assert len(packages) == 1
    assert [(m.path, m.record_pointer) for m in packages[0].members] == [("export.zip", None)]
    assert path.read_bytes() == before

def test_companion_file_stays_with_its_source(tmp_path):
    names = ["conversations.json", "conversations.json.sidecar.md"]
    for name in names:
        (tmp_path / name).write_text("untouched")
    packages, _ = run(tmp_path, names)
    assert len(packages) == 1
    assert [m.path for m in packages[0].members] == names
    assert all(m.record_pointer is None for m in packages[0].members)

def test_name_hints_remain_candidates_not_parsed_content():
    assert is_ai_chat_candidate_name("conversations.json")
    assert platform_name_hint("Claude - chat.md") == "claude"

def test_registered_detector_disables_internal_record_discovery():
    registry = PluginRegistry()
    registry.load_builtin("ai_chat")
    assert registry.providers["ai_chat"].capabilities["shared_export_record_pointers"] is False

CHATGPT_EXPORT = [
    {'title': 'House question', 'create_time': 1700000000.0, 'conversation_id': 'c-1',
     'mapping': {'a': {'message': {'author': {'role': 'user'}}}, 'b': {}}},
    {'title': 'Court date', 'create_time': 1700000100.0, 'conversation_id': 'c-2', 'mapping': {'a': {}}},
]
CLAUDE_EXPORT = [
    {'uuid': 'u-1', 'name': 'Timeline help', 'created_at': '2025-01-01T00:00:00Z',
     'chat_messages': [{'uuid': 'm1', 'sender': 'human', 'text': 'hi'}, {'uuid': 'm2', 'sender': 'assistant', 'text': 'yo'}]},
]
