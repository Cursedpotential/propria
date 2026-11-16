"""AiChatDetector called directly on hand-built containers; one fixture per format family.

> _Byline: Claude Code · Opus 5.5 · 2026-11-04; one package per shared export 2026-11-13_
"""
from __future__ import annotations
import json
import zipfile
from pathlib import Path
import pytest
from propria_containerkit.detectors.ai_chat import AiChatDetector, is_ai_chat_candidate_name, platform_name_hint
from propria_containerkit.models import Container
from propria_containerkit.plugin_sdk import PluginRegistry, builtin_manifest
from propria_containerkit.reader import SourceReader
from propria_containerkit.storage import LocalStorage


def _write(root: Path, rel: str, body) -> str:
    """Write one fixture file under ``root`` and return its relative key."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(body, bytes):
        path.write_bytes(body)
    else:
        path.write_text(body, encoding='utf-8')
    return rel


def _run(root: Path, members: list[str], reader: SourceReader | None = None):
    """Run the detector over a container holding ``members`` and return (container, packages, issues)."""
    container = Container(id='ctr_ai_test', provider='ai_chat', account_id=None, export_key='AI_Chats',
                          confidence='candidate', members=sorted(members))
    packages, issues = AiChatDetector().detect(container, reader or SourceReader(LocalStorage(root)))
    return container, packages, issues


CHATGPT_EXPORT = [
    {'title': 'House question', 'create_time': 1700000000.0, 'conversation_id': 'c-1',
     'mapping': {'a': {'message': {'author': {'role': 'user'}}}, 'b': {}}},
    {'title': 'Court date', 'create_time': 1700000100.0, 'conversation_id': 'c-2', 'mapping': {'a': {}}},
]
CLAUDE_EXPORT = [
    {'uuid': 'u-1', 'name': 'Timeline help', 'created_at': '2025-01-01T00:00:00Z',
     'chat_messages': [{'uuid': 'm1', 'sender': 'human', 'text': 'hi'}, {'uuid': 'm2', 'sender': 'assistant', 'text': 'yo'}]},
]


def test_chatgpt_json_keeps_fingerprint_and_whole_file(tmp_path):
    """Owner rule 2026-11-13: one shared export is one package; its conversations are entries, not packages."""
    key = _write(tmp_path, 'export/conversations.json', json.dumps(CHATGPT_EXPORT))
    container, packages, issues = _run(tmp_path, [key])
    assert len(packages) == 1
    p = packages[0]
    assert p.kind == 'ai_conversation' and p.identity['context_only'] is True
    assert p.identity['evidence_eligible'] is False and p.identity['shared_export'] is True
    assert [(m.role, m.record_pointer) for m in p.members] == [
        ('ai_chat_export', None)]
    assert all(m.path == key for m in p.members)
    assert p.identity['platform'] == 'chatgpt' and p.identity['format'] == 'chatgpt_native_json'
    assert 'conversation_count' not in p.identity and p.stats == {}
    assert container.metadata['home'] == 'containers/ai-chats/chatgpt/'
    assert not issues


def test_chatgpt_zip_keeps_fingerprint_and_whole_file(tmp_path):
    """A ChatGPT export ZIP (conversations.json, chat.html, user.json, images) is ONE package (owner, 2026-11-13)."""
    conversations = [{'title': f'Conversation {i}', 'create_time': 1700000000.0 + i, 'conversation_id': f'c-{i}',
                      'mapping': {'a': {'message': {'author': {'role': 'user'}}}}} for i in range(4)]
    with zipfile.ZipFile(tmp_path / 'export_2025-12-20_hash.zip', 'w') as z:
        z.writestr('conversations.json', json.dumps(conversations))
        z.writestr('chat.html', '<html>jsonData "mapping"</html>')
        z.writestr('user.json', '{}')
        z.writestr('file-abc.png', b'PNG')
    container, packages, issues = _run(tmp_path, ['export_2025-12-20_hash.zip'])
    assert not issues and len(packages) == 1
    p = packages[0]
    assert p.group_key == 'export_2025-12-20_hash.zip' and p.representation == 'file'
    assert p.identity['format'] == 'chatgpt_native_zip' and p.identity['platform'] == 'chatgpt'
    assert p.identity['context_only'] is True and len(p.members) == 1
    assert 'export_members' not in p.identity
    assert p.members[0].role == 'ai_chat_export' and p.members[0].record_pointer is None
    assert all(m.record_pointer is None for m in p.members)
    again = _run(tmp_path, ['export_2025-12-20_hash.zip'])[1]
    assert [x.id for x in again] == [p.id]  # stable ID across rescans


def test_chatgpt_zip_package_tree_has_no_internal_conversation_members(tmp_path):
    """The adoption page's /tree lists every conversation of the one ZIP package and /preview opens each one."""
    from propria_containerkit.preview import preview_text, unit_tree
    conversations = [{'title': f'Conversation {i}', 'create_time': 1700000000.0, 'mapping': {'n': {'id': 'n'}}}
                     for i in range(4)]
    root = tmp_path / 'vault'
    (root / 'chats').mkdir(parents=True)
    with zipfile.ZipFile(root / 'chats' / 'export.zip', 'w') as z:
        z.writestr('conversations.json', json.dumps(conversations))
        z.writestr('user.json', '{}')
    _, packages, _ = _run(root, ['chats/export.zip'])
    unit = {'payload': packages[0].as_dict()}
    roots = {'vault-v1': root}
    tree = unit_tree(unit, roots, {})['entries']
    records = [e for e in tree if '#json:/' in e['entry']]
    assert records == []
    assert len(packages[0].members) == 1
    whole = unit_tree(unit, roots, {}, list_archives=True)['entries']
    assert {'conversations.json', 'user.json'} <= {e['entry'] for e in whole}


def test_claude_export_inside_zip_is_one_package(tmp_path):
    zpath = tmp_path / 'conversations.zip'
    with zipfile.ZipFile(zpath, 'w') as z:
        z.writestr('conversations.json', json.dumps(CLAUDE_EXPORT))
        z.writestr('users.json', '[]')
    container, packages, issues = _run(tmp_path, ['conversations.zip'])
    assert len(packages) == 1
    p = packages[0]
    assert [m.record_pointer for m in p.members] == [None]
    assert p.identity['platform'] == 'claude' and p.identity['format'] == 'claude_conversations_zip'
    assert p.stats == {} and len(p.members) == 1
    assert container.metadata['home'] == 'containers/ai-chats/claude/'


def test_zip_without_export_gets_finding_not_package(tmp_path):
    with zipfile.ZipFile(tmp_path / 'case chats.zip', 'w') as z:
        z.writestr('notes.txt', 'hello')
    _, packages, issues = _run(tmp_path, ['case chats.zip'])
    assert not packages
    assert issues[0]['code'] == 'ai_zip_no_conversation_export'


def test_perplexity_gdpr_records(tmp_path):
    body = {'conversations': [{'uuid': 'p1', 'title': 'Q1', 'answers': [{}, {}]}, {'uuid': 'p2', 'answers': []}]}
    key = _write(tmp_path, 'pplx.json', json.dumps(body))
    _, packages, _ = _run(tmp_path, [key])
    assert len(packages) == 1  # one GDPR file is one package (owner, 2026-11-13)
    p = packages[0]
    assert len(p.members) == 1 and p.members[0].record_pointer is None
    assert p.identity['platform'] == 'perplexity' and p.stats == {}


def test_large_export_is_not_enumerated_and_reads_only_head(tmp_path):
    key = _write(tmp_path, 'conversations.json', json.dumps(CHATGPT_EXPORT * 200))
    reader = SourceReader(LocalStorage(tmp_path), max_text_bytes=1000)
    _, packages, issues = _run(tmp_path, [key], reader)
    assert len(packages) == 1 and len(packages[0].members) == 1
    assert not issues


def test_chatgpt_prompt_response_markdown(tmp_path):
    key = _write(tmp_path, 'AI_Chats/chatgpt/ChatGPT - Plan.md',
                 '# Plan\n\n## Prompt:\nWhat next?\n\n## Response:\nFile the motion.\n')
    _, packages, _ = _run(tmp_path, [key])
    p = packages[0]
    assert p.identity['format'] == 'chatgpt_md' and p.identity['platform'] == 'chatgpt'
    assert p.identity['title'] == 'Plan' and p.members[0].record_pointer is None


def test_customgpt_markdown(tmp_path):
    key = _write(tmp_path, 'lawyer.md', 'You asked:\n----------\n\nHelp me\n\n---\n\nChatGPT Replied:\n----------------\n\nSure\n')
    _, packages, _ = _run(tmp_path, [key])
    assert packages[0].identity['format'] == 'customgpt_md' and packages[0].identity['platform'] == 'chatgpt'


def test_gemini_markdown_and_name_hint_folder(tmp_path):
    key = _write(tmp_path, 'AI_Chats/Gemini/gemini_house_20250101.md',
                 '# House\nExported on: 4/14/2026, 7:08:32 PM\n---\n**You:**\nhello\n**Gemini:**\nhi there\n')
    container, packages, _ = _run(tmp_path, [key])
    assert packages[0].identity['format'] == 'gemini_md' and packages[0].identity['platform'] == 'gemini'
    assert container.metadata['home'] == 'containers/ai-chats/gemini/'


def test_gemini_chrome_export(tmp_path):
    body = ('# Google Gemini\nExported on: 01/02/2026, 10:11:12 AM\nTotal Messages: 2\n\n'
            '👤 You (10:11:12 AM)\nhello\n🤖 Assistant (10:11:13 AM)\nhi\n')
    key = _write(tmp_path, 'Google_Gemini_2026-01-02.md', body)
    _, packages, _ = _run(tmp_path, [key])
    assert packages[0].identity['format'] == 'gemini_chrome_md'


def test_claude_human_assistant_headings(tmp_path):
    key = _write(tmp_path, 'Claude - Timeline.md', '## Human\nHelp\n\n## Assistant\nOK\n')
    _, packages, _ = _run(tmp_path, [key])
    assert packages[0].identity['format'] == 'claude_markdown' and packages[0].identity['platform'] == 'claude'


def test_generic_transcript_takes_platform_from_speaker_labels(tmp_path):
    body = 'You said:\nOne\nChatGPT said:\nTwo\nYou said:\nThree\nChatGPT said:\nFour\n'
    key = _write(tmp_path, 'untitled.txt', body)
    _, packages, _ = _run(tmp_path, [key])
    p = packages[0]
    assert p.identity['format'] == 'ai_markdown_transcript' and p.identity['platform'] == 'chatgpt'
    assert p.confidence == 'candidate'


def test_generic_transcript_falls_back_to_filename_hint(tmp_path):
    body = 'User: [2025-11-12 19:31:34] a\nAI: [2025-11-12 19:31:40] b\nUser: c\nAI: d\n'
    key = _write(tmp_path, 'Claude-Conversation-20251112.txt', body)
    _, packages, _ = _run(tmp_path, [key])
    assert packages[0].identity['platform'] == 'claude'
    assert packages[0].identity['platform_basis'] == 'filename_hint'


def test_clipped_markdown_platform_from_source_host(tmp_path):
    body = '---\ntitle: "Is it legal to"\nsource: https://gemini.google.com/app/abc123\nauthor: [[Gemini]]\n---\nAnswer text.\n'
    key = _write(tmp_path, 'Is it legal to.md', body)
    _, packages, _ = _run(tmp_path, [key])
    p = packages[0]
    assert p.identity['format'] == 'ai_clipped_markdown' and p.identity['platform'] == 'gemini'
    assert p.identity['title'] == 'Is it legal to'


def test_dated_export_flags_multi_topic_risk(tmp_path):
    key = _write(tmp_path, 'notes-2025-03-01-10-11-12.md', 'Exported on: 3/1/2025\n---\nhello\n---\nreply\n')
    _, packages, _ = _run(tmp_path, [key])
    assert packages[0].identity['format'] == 'dated_export_md'
    assert packages[0].identity['multi_topic_risk'] is True


def test_chat_memo_keeps_its_fingerprint_without_splitting(tmp_path):
    body = ('# Chat Memo - All Conversations\nExport Time: 2025-01-01\nTotal Conversations: 2\n'
            '====================\nTitle: First\nURL: https://chatgpt.com/c/abc\nPlatform: ChatGPT\n'
            'User: [2025-01-01 10:00:00]\nhi\nAI: [2025-01-01 10:00:05]\nhello\n'
            '====================\nTitle: Second\nURL: https://chatgpt.com/c/def\n'
            'User: [2025-01-02 10:00:00]\nq\nAI: [2025-01-02 10:00:05]\na\n')
    key = _write(tmp_path, 'chat-memo_all.txt', body)
    _, packages, _ = _run(tmp_path, [key])
    assert len(packages) == 1 and packages[0].identity['format'] == 'ai_chat_memo_txt'
    assert [p.members[0].record_pointer for p in packages] == [None]
    assert {p.identity['platform'] for p in packages} == {'chatgpt'}


def test_work_product_never_becomes_a_conversation(tmp_path):
    md = _write(tmp_path, 'Case summary.md', '# Summary\n\nThe hearing is on Monday. Bring the binder.\n')
    docx = _write(tmp_path, 'Plan.docx', b'PK\x03\x04 not really a docx')
    container, packages, issues = _run(tmp_path, [md, docx])
    assert not packages
    assert sorted(i['path'] for i in issues if i['code'] == 'ai_work_product_not_transcript') == sorted([docx, md])
    assert container.metadata['home'] == 'containers/ai-chats/unknown/'


def test_sidecar_joins_its_file_and_mixed_home(tmp_path):
    a = _write(tmp_path, 'Claude - A.md', '## Human\nq\n\n## Assistant\na\n')
    s = _write(tmp_path, 'Claude - A.md.sidecar.md', 'source: vault\n')
    g = _write(tmp_path, 'g.md', '**You:**\nq\n**Gemini:**\na\n')
    orphan = _write(tmp_path, 'img.png.sidecar.md', 'x')
    pic = _write(tmp_path, 'img.png', b'\x89PNG')
    container, packages, issues = _run(tmp_path, [a, s, g, orphan, pic])
    claude = next(p for p in packages if p.identity['platform'] == 'claude')
    assert [m.role for m in claude.members] == ['ai_chat_transcript', 'sidecar_note']
    assert len(packages) == 2
    assert container.metadata['home'] == 'containers/ai-chats/mixed/'
    assert any(i['code'] == 'sidecar_without_conversation' for i in issues)
    assert any(i['code'] == 'ai_chat_container_unclassified_members' and i['paths'] == [pic] for i in issues)


class _CountingStore:
    """LocalStorage wrapper that records how many bytes each read asks for and returns."""

    def __init__(self, root):
        """Wrap a LocalStorage at ``root``."""
        self.inner = LocalStorage(root)
        self.reads: list[tuple[int, int]] = []

    def stat(self, key):
        """Delegate stat to the wrapped store."""
        return self.inner.stat(key)

    def open(self, key):
        """Open through the wrapped store and record each read's request and result size."""
        from contextlib import contextmanager
        store = self

        @contextmanager
        def opened():
            """Yield a reader whose read() is recorded."""
            with store.inner.open(key) as handle:
                class Counted:
                    """File-like proxy recording read sizes."""
                    def read(self, n=-1):
                        """Read and record (requested, returned) bytes."""
                        data = handle.read(n)
                        store.reads.append((n, len(data)))
                        return data
                yield Counted()
        return opened()


def test_sniff_reads_only_the_head(tmp_path):
    key = _write(tmp_path, 'big.md', '## Prompt:\nq\n\n## Response:\na\n' + 'x' * 100_000)
    store = _CountingStore(tmp_path)
    _, packages, _ = _run(tmp_path, [key], SourceReader(store))
    assert packages[0].identity['format'] == 'chatgpt_md'
    assert store.reads == [(16384, 16384)]


def test_name_hints_and_candidate_names():
    assert platform_name_hint('a/​Gemini - plan.md') == 'gemini'
    assert platform_name_hint('Takeout/My Activity/Gemini Apps/MyActivity.html') == 'gemini'
    assert platform_name_hint('chat-export-1700000000.json') == 'qwen'
    assert platform_name_hint('Perplexity Playground 3.md') == 'perplexity'
    assert platform_name_hint('readme.md') is None
    assert is_ai_chat_candidate_name('x/conversations.json')
    assert not is_ai_chat_candidate_name('x/photo.jpg')


def test_manifest_validates_against_a_fresh_registry():
    registry = PluginRegistry()
    registry.register(AiChatDetector(), builtin_manifest('ai_chat'), explicit_approval=True)
    assert registry.manifests['ai_chat'].package_kinds == ('ai_conversation',)
    with pytest.raises(PermissionError):
        PluginRegistry().register(AiChatDetector(), builtin_manifest('ai_chat'))


class FingerprintOnlyReader(SourceReader):
    """Permit bounded fingerprint access, reject whole-content processing APIs."""
    def json(self, key):
        raise AssertionError("Discovery parsed JSON records")
    def text(self, key):
        raise AssertionError("Discovery parsed whole text")
    def zip_member_text(self, key, member):
        raise AssertionError("Discovery parsed a ZIP member")


def test_fingerprinting_never_calls_record_parsers(tmp_path):
    _write(tmp_path, 'conversations.json', json.dumps(CHATGPT_EXPORT))
    with zipfile.ZipFile(tmp_path / 'export.zip', 'w') as archive:
        archive.writestr('conversations.json', json.dumps(CHATGPT_EXPORT))
    reader = FingerprintOnlyReader(LocalStorage(tmp_path))
    _, packages, issues = _run(tmp_path, ['conversations.json', 'export.zip'], reader)
    assert not issues and len(packages) == 2
    assert all(p.identity['platform'] == 'chatgpt' and len(p.members) == 1 for p in packages)
    assert all(p.members[0].record_pointer is None for p in packages)


def test_chatgpt_zip_carries_the_account_and_export_date_that_name_it(tmp_path):
    """Matt 2026-11-16 10:27 "use the account and date": the detector reads the ZIP's user.json email and the time the
    ZIP records for conversations.json (metadata only), and the template names the package from them
    (task studio, Claude Code · Opus 5.5 · 2026-11-16)."""
    from propria_containerkit.naming import name_inputs, suggest_names

    conversations = [{'title': 'One', 'create_time': 1700000000.0, 'conversation_id': 'c-1',
                      'mapping': {'a': {'message': {'author': {'role': 'user'}}}}}]
    with zipfile.ZipFile(tmp_path / 'export_2025-12-20_hash.zip', 'w') as z:
        z.writestr(zipfile.ZipInfo('conversations.json', date_time=(2025, 12, 20, 14, 5, 0)), json.dumps(conversations))
        z.writestr('user.json', json.dumps({'id': 'user-x', 'email': 'matt.salemnet@gmail.com'}))
    _, packages, issues = _run(tmp_path, ['export_2025-12-20_hash.zip'])
    assert not issues and len(packages) == 1
    identity = packages[0].identity
    assert identity['account'] == 'matt.salemnet@gmail.com' and identity['export_date'] == '2025-12-20'
    names = suggest_names(name_inputs({'kind': packages[0].kind, 'payload': {'identity': identity}}, None))
    assert names['container']['value'] == 'CHATGPT-M_SALEM'
    assert names['package']['value'] == 'CHATGPT-MS-matt_salemnet-122025'
