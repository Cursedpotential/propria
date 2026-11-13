"""AI-chat exports and transcripts as context-only packages (ADR-0101; package rule 2026-11-13).

> _Byline: Claude Code · Opus 5.5 · 2026-11-04; one package per shared export 2026-11-13_

AI chats are the owner's conversations with AI. They are context, never evidence: every
package carries ``identity['context_only'] = True``. Packages have kind ``ai_conversation``.

Package rule (owner, 2026-11-13, ``modules/Consignatio/docs/decisions/2026-11-13-packages-originals-dedup.md``):
a package is a unit of dependency. A shared JSON export whose conversations live in one file
(ChatGPT or Claude ``conversations.json``, a ZIP holding one, a Perplexity GDPR export) is ONE
package: the export file plus one entry per conversation, each a record pointer
(``json:/[i]``, ``json:/conversations/[i]``, ``zip:/<member>#json:/[i]``). Conversations are
split later in processing (decoders, Chonkie), never at packaging. A loose transcript file
(Markdown, text, HTML, a one-conversation JSON) is its own package. A Chat Memo text export is
still split into ``lines:<a>-<b>`` packages, one per conversation (not yet brought under the rule).

The format is decided by content, never by folder or file name (owner, 2026-09-18). Every
candidate is sniffed from its first 16 KiB through the SourceReader. A file name only
supplies a platform hint when the content names none. Records of a shared export are
enumerated only within the reader's bounded parse limit; a larger export gets a finding.

Rules are ported, not new. Sources:
- ``modules/Consignatio/casebible/tools/comm_timeline_mvp/elt/ai_chat_signature_probe.py``
  (speaker markers, clip-source hosts, Perplexity watermark, JSON roles, chat-memo header);
- ``modules/Consignatio/Intake/backend/src/casebible_index/routing.py`` (``sniff_ai_chat``);
- ``modules/Probata/probata/modules/engine/sourceformat/ai.go`` (paired Markdown headings);
- ``modules/Probata/probata/server/vendored/chatminer/parsers`` and
  ``server/tools/parsers/ai_chat`` (ChatGPT share, Gemini Chrome, Gemini Markdown, Custom GPT,
  Perplexity GDPR, Gemini JSON detection scores);
- ``modules/Consignatio/docs/wiki/plugins/case-bible.md`` (format ids, dated_export_md
  multi_topic_risk, work_product is not a transcript);
- ``modules/Consignatio/docs/LOG.md`` 2026-09-18 21:25 EDT (file name patterns).
"""
from __future__ import annotations
import json
import re
import unicodedata
from pathlib import PurePosixPath
from ..models import Evidence, Package, PackageMember
from ..paths import stable_id
from ..reader import ReadLimit
from .base import uri

HEAD_BYTES = 16384
PLATFORMS = ('chatgpt', 'claude', 'gemini', 'perplexity', 'qwen', 'venice', 'unknown')
TEXT_EXT = ('.md', '.markdown', '.txt')
HTML_EXT = ('.html', '.htm')
JSON_EXT = ('.json',)
WORK_PRODUCT_EXT = ('.docx',)
SIDECAR_SUFFIX = '.sidecar.md'

# --- file-name platform hints (LOG.md 2026-09-18 21:25 EDT). Hints never decide the format. ---
NAME_HINTS = [
    (re.compile(r'^chat-memo_.*\.txt$', re.I), 'chatgpt'),
    (re.compile(r'^ChatGPT - ', re.I), 'chatgpt'),
    (re.compile(r'^gemini_.+_.+\.md$', re.I), 'gemini'),
    (re.compile(r'^Google_Gemini_.+\.md$', re.I), 'gemini'),
    (re.compile(r'^(?:Gemini - |Gem=|Gemini Content)', re.I), 'gemini'),
    (re.compile(r'^Claude - .+\.md$', re.I), 'claude'),
    (re.compile(r'^Claude-Conversation-.+\.txt$', re.I), 'claude'),
    (re.compile(r'Perplexity Playground', re.I), 'perplexity'),
    (re.compile(r'^chat-export-\d+\.json$', re.I), 'qwen'),
    (re.compile(r'venice', re.I), 'venice'),
]
EXPORT_NAMES = ('conversations.json', 'conversations.zip')
DATED_EXPORT_NAME = re.compile(r'-\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2}\.md$', re.I)

# --- speaker markers for plain transcripts (signature probe, verbatim) ---
_OWNER = r"(?:you said|user|human|me|prompt|matt|question|you)"
_ASSIST = (r"(?:chatgpt said|gemini said|claude said|assistant|chatgpt|claude|gemini|bard|copilot|perplexity|"
           r"deepseek|grok|qwen|gpt-?4o?|model|answer|response|ai)")
_PRE = r"^[ \t]{0,3}(?:#{1,6}[ \t]*)?(?:>[ \t]*)?(?:[-*][ \t]*)?(?:\*\*|__)?[ \t]*(?:[^\x00-\x7F][ \t]*)*"
_TS = r"(?:[ \t]*\([^)\n]{0,48}\))?(?:[ \t]*\[[^\]\n]{0,48}\])?"
_POST_INLINE = r"[ \t]*(?:\*\*|__)?[ \t]*[:：]"
_POST_HEAD = r"[ \t]*(?:\*\*|__)?[ \t]*[:：]?[ \t]*$"
OWNER_MARK = re.compile(f"{_PRE}{_OWNER}{_TS}(?:{_POST_INLINE}|{_POST_HEAD})", re.I | re.M)
ASSIST_MARK = re.compile(f"{_PRE}({_ASSIST}){_TS}(?:{_POST_INLINE}|{_POST_HEAD})", re.I | re.M)

CLIP_SRC = re.compile(
    rb'(?:^|\n)\s*(?:source|url|link|permalink)\s*:\s*["\'<]?https?://(?:www\.)?'
    rb'((?:gemini|bard)\.google\.com|chatgpt\.com|chat\.openai\.com|claude\.ai|'
    rb'(?:www\.|playground\.)?perplexity\.ai|copilot\.microsoft\.com|grok\.com|x\.com/i/grok|'
    rb'chat\.qwen\.ai|venice\.ai|chat\.deepseek\.com|poe\.com|you\.com)', re.I)
PPLX = re.compile(rb'r2cdn\.perplexity\.ai|LLM served by Perplexity', re.I)
JSON_ROLE = re.compile(rb'"role"\s*:\s*"(?:user|assistant|system|human|model)"', re.I)
JSON_CONTENT = re.compile(rb'"(?:content|text|parts)"\s*:', re.I)
GEMINI_JSON_AUTHOR = re.compile(rb'"author"\s*:\s*"(?:user|model|gemini)"')

# --- chatminer detectors (score >= 0.5 to match, as in chatminer's registry threshold) ---
SHARE_HEADER = re.compile(r"\*\*User:\*\*\s+(.+?)\s*\(([^)]+)\)", re.I)
SHARE_LINK = re.compile(r"https://chatgpt\.com/c/[a-f0-9-]+", re.I)
SHARE_RESPONSE = re.compile(r"\*\*(?:Response|ChatGPT\s+said|Assistant):\*\*", re.I)
SHARE_CONTINUE = re.compile(r"\[Continue Conversation\]", re.I)
CHROME_HEADER = re.compile(r"^\s*#?\s*Google\s+Gemini\b", re.I | re.M)
CHROME_EXPORTED = re.compile(r"Exported\s+on:\s+(\d{1,2}/\d{1,2}/\d{4},?\s+\d{1,2}:\d{2}:\d{2}\s*(?:AM|PM)?)", re.I)
CHROME_TOTAL = re.compile(r"Total\s+Messages:\s*(\d+)", re.I)
CUSTOM_GPT_ROLE = re.compile(r"^(You asked|ChatGPT Replied):$", re.I)
GEMINI_MD_ROLE = re.compile(r"^\*\*(You|Gemini|Model|Assistant|User)(?::\*\*|\*\*:)\s*$", re.I)

# --- Go engine paired-heading Markdown detector (sourceformat/ai.go) ---
AI_HEADING = re.compile(r'^(?:#{1,6}\s+)(Prompt|Response|Human|Assistant):?\s*$')
GEMINI_LABEL = re.compile(r'^\*\*(You|Gemini):\*\*\s*(.*)$')

EXPORTED_ON = re.compile(r'^Exported on:', re.I | re.M)
H1 = re.compile(r'^#\s+(.+?)\s*$', re.M)
FM_TITLE = re.compile(r'^title\s*:\s*(.+?)\s*$', re.I | re.M)
CHAT_MEMO_TITLE = re.compile(r'^Title: (.*)$')
CHAT_MEMO_URL = re.compile(r'^URL: (.*)$')

HOST_PLATFORM = {'gemini.google.com': 'gemini', 'bard.google.com': 'gemini', 'chatgpt.com': 'chatgpt',
                 'chat.openai.com': 'chatgpt', 'claude.ai': 'claude', 'perplexity.ai': 'perplexity',
                 'www.perplexity.ai': 'perplexity', 'playground.perplexity.ai': 'perplexity',
                 'chat.qwen.ai': 'qwen', 'venice.ai': 'venice'}
LABEL_PLATFORM = {'chatgpt': 'chatgpt', 'chatgpt said': 'chatgpt', 'gpt4': 'chatgpt', 'gpt-4': 'chatgpt',
                  'gpt4o': 'chatgpt', 'gpt-4o': 'chatgpt', 'claude': 'claude', 'claude said': 'claude',
                  'gemini': 'gemini', 'gemini said': 'gemini', 'bard': 'gemini', 'perplexity': 'perplexity',
                  'qwen': 'qwen'}


def normalized_name(path: str) -> str:
    """Return the file's base name without leading invisible or space characters.

    Input: a relative path. Output: the base name. The case-bible wiki records exporters that
    prefix ``Gemini - ...`` names with invisible Unicode; those are stripped before matching.
    """
    name = PurePosixPath(path).name
    i = 0
    while i < len(name) and (unicodedata.category(name[i]) in ('Cf', 'Zs') or name[i] == '﻿'):
        i += 1
    return name[i:]


def platform_name_hint(path: str) -> str | None:
    """Return the platform a confirmed AI-chat file-name pattern implies, or None.

    Input: a relative path. Output: one of PLATFORMS or None. Side effects: none. A hint only
    names the platform when the content does not; it never decides that a file is a chat.
    Includes the Takeout ``My Activity/Gemini Apps`` folder (LOG.md 2026-09-18).
    """
    if '/my activity/gemini apps/' in '/' + path.lower():
        return 'gemini'
    name = normalized_name(path)
    for rx, platform in NAME_HINTS:
        if rx.search(name):
            return platform
    return None


def is_ai_chat_candidate_name(path: str) -> bool:
    """True when the path matches a confirmed AI-chat export name (for grouping, not format).

    Input: a relative path. Output: bool. Covers the platform-hint patterns, an official
    ``conversations.json`` / ``conversations.zip`` export and ``*-YYYY-MM-DD-HH-MM-SS.md`` dated
    exports. Pick this for a path-only grouping pass; the detector still sniffs the bytes.
    """
    name = normalized_name(path).lower()
    return platform_name_hint(path) is not None or name in EXPORT_NAMES or bool(DATED_EXPORT_NAME.search(name))


def _head(reader, key: str, n: int = HEAD_BYTES) -> bytes:
    """Read at most ``n`` bytes from the start of one source object through the reader's store."""
    with reader.store.open(key) as handle:
        return handle.read(n)


def _zip_member_head(reader, key: str, member: str, n: int = HEAD_BYTES) -> bytes:
    """Read at most ``n`` decompressed bytes of one ZIP member, never extracting the archive."""
    with reader.zip_open(key) as archive:
        with archive.open(member) as raw:
            return raw.read(n)


def _is_json_doc(head: bytes) -> bool:
    """True when the bytes open as a JSON array or object (after a BOM and whitespace)."""
    return head.lstrip(b"\xef\xbb\xbf \t\r\n")[:1] in (b"[", b"{")


def classify_json(head: bytes) -> tuple[str, str, str, bool] | None:
    """Classify a JSON head as (format, platform, why, shared_export) or None.

    Inputs: up to 16 KiB of bytes. ``shared_export`` is True when the file holds many
    conversations addressed by record pointers. Order follows the signature probe, then the
    chatminer Perplexity GDPR and Gemini JSON detectors, then the generic role/content array.
    """
    if not _is_json_doc(head):
        return None
    h = head
    if b'"mapping"' in h and (b'"author"' in h or b'"create_time"' in h):
        return 'chatgpt_native_json', 'chatgpt', 'mapping+author/create_time', True
    if b'"chat_messages"' in h and b'"sender"' in h:
        return 'claude_conversations_json', 'claude', 'chat_messages+sender', True
    if b'"header"' in h and (b'"Gemini Apps"' in h or b'"Bard"' in h or b'"Gemini"' in h) and b'"time"' in h:
        return 'gemini_activity_json', 'gemini', 'header Gemini/Bard + time', False
    if b'"conversations"' in h and b'"uuid"' in h and b'"answers"' in h:
        return 'perplexity_gdpr_json', 'perplexity', 'conversations[] with uuid+answers', True
    if (b'"runSettings"' in h and (b'"chunkedPrompt"' in h or b'"models/' in h)) or (
            b'"chunkedPrompt"' in h and b'"chunks"' in h):
        # Google AI Studio prompt export: one conversation per file (sample scan of vault-v1/Google AI Studio, 2026-11-05).
        # App-builder / code-assistant histories open with chunkedPrompt.chunks and put runSettings after a large
        # transcript, past the 16 KiB head (14 such files in that folder; Claude Code · Opus 5.5).
        return 'gemini_ai_studio_json', 'gemini', 'runSettings / chunkedPrompt.chunks (Google AI Studio)', False
    if b'"messages"' in h and GEMINI_JSON_AUTHOR.search(h) and b'"content"' in h:
        return 'gemini_json', 'gemini', 'messages[] author user/model/gemini + content', False
    if JSON_ROLE.search(h) and JSON_CONTENT.search(h):
        return 'ai_generic_json', 'unknown', 'role+content turn array', False
    return None


def classify_html(head: bytes) -> tuple[str, str, str] | None:
    """Classify an HTML head as (format, platform, why) or None (signature probe rules)."""
    low = head.lower()
    if b"jsonData" in head and b'"mapping"' in head:
        return 'chatgpt_chat_html', 'chatgpt', 'jsonData + mapping'
    if (b"gemini apps" in low or b">bard<" in low or b"bard</" in low) and b"mdl-" in low:
        return 'gemini_activity_html', 'gemini', 'takeout activity html + Gemini/Bard'
    return None


def _go_markdown_family(text: str) -> str | None:
    """Port of ``detectAIMarkdown`` (engine sourceformat/ai.go): paired role headings with bodies.

    Input: decoded text. Output: 'chatgpt', 'claude', 'gemini' or None. Headings inside fenced
    code are ignored; a reply must follow a user turn with a body, and families never mix.
    """
    role = ''
    body = False
    complete_user = False
    family = ''
    fence = ''
    for line in text.split('\n'):
        stripped = line.strip()
        if stripped.startswith('```') or stripped.startswith('~~~'):
            marker = stripped[:3]
            if fence == '':
                fence = marker
                if role:
                    body = True
            elif fence == marker:
                fence = ''
            continue
        if fence:
            continue
        match = AI_HEADING.match(stripped)
        gemini = GEMINI_LABEL.match(stripped)
        if match or gemini:
            if role in ('Prompt', 'Human', 'You'):
                complete_user = body
            if role in ('Response', 'Assistant', 'Gemini') and complete_user and body:
                return family
            if gemini:
                new_role, inline = gemini.group(1), gemini.group(2)
            else:
                new_role, inline = match.group(1), ''
            new_family = 'chatgpt' if new_role in ('Prompt', 'Response') else (
                'gemini' if new_role in ('You', 'Gemini') else 'claude')
            if family and new_family != family:
                return None
            family = new_family
            if new_role in ('Response', 'Assistant', 'Gemini') and not complete_user:
                return None
            role = new_role
            body = inline.strip() != ''
        elif stripped and role:
            body = True
    if role in ('Response', 'Assistant', 'Gemini') and complete_user and body:
        return family
    return None


def _label_platform(text: str) -> str | None:
    """Return the platform named by most assistant speaker labels in a transcript, or None."""
    counts: dict[str, int] = {}
    for m in ASSIST_MARK.finditer(text):
        platform = LABEL_PLATFORM.get(m.group(1).lower())
        if platform:
            counts[platform] = counts.get(platform, 0) + 1
    return max(counts, key=counts.get) if counts else None


def classify_text(head: bytes, path: str) -> tuple[str, str | None, str, dict] | None:
    """Classify a Markdown/text/HTML head as (format, platform or None, why, extra identity) or None.

    Inputs: up to 16 KiB and the path (the path is used only for the case-bible
    ``dated_export_md`` name rule). Order: Chat Memo, ChatGPT share, Gemini Chrome, Custom GPT,
    paired Markdown headings (Go engine), Gemini Markdown labels, dated export, generic speaker
    markers, then single-answer clippings. Returns None for text with no chat delimiters.
    """
    text = head.decode('utf-8', 'replace')
    if (b"Chat Memo" in head and b"Total Conversations:" in head) or \
       (b"Total Conversations:" in head and b"Platform:" in head and b"URL:" in head):
        return 'ai_chat_memo_txt', None, 'chat-memo header (Total Conversations/Platform/URL)', {'shared_export': True}
    share = (.4 if SHARE_HEADER.search(text) else 0) + (.3 if SHARE_LINK.search(text) else 0) + \
            (.2 if SHARE_RESPONSE.search(text) else 0) + (.1 if SHARE_CONTINUE.search(text) else 0)
    if share >= .5:
        return 'chatgpt_share_md', 'chatgpt', f'chatgpt share header/link score {share:.1f}', {}
    chrome = (.4 if CHROME_HEADER.search(text) else 0) + (.3 if CHROME_EXPORTED.search(text) else 0) + \
             (.1 if CHROME_TOTAL.search(text) else 0) + (.2 if '🤖' in text and ('👤' in text or '🧑' in text) else 0)
    if chrome >= .5:
        return 'gemini_chrome_md', 'gemini', f'Google Gemini export header score {chrome:.1f}', {}
    lines = [x.strip() for x in text.split('\n')]
    roles = {m.group(1).lower() for x in lines if (m := CUSTOM_GPT_ROLE.match(x))}
    if roles == {'you asked', 'chatgpt replied'}:
        return 'customgpt_md', 'chatgpt', 'You asked: / ChatGPT Replied: markers', {}
    family = _go_markdown_family(text)
    if family == 'chatgpt':
        return 'chatgpt_md', 'chatgpt', 'paired ## Prompt / ## Response headings', {}
    if family == 'claude':
        return 'claude_markdown', 'claude', 'paired ## Human / ## Assistant headings', {}
    if family == 'gemini':
        return 'gemini_md', 'gemini', 'paired **You:** / **Gemini:** labels', {}
    gem = {m.group(1).lower() for x in lines if (m := GEMINI_MD_ROLE.match(x))}
    if gem & {'you', 'user'} and gem & {'gemini', 'model', 'assistant'}:
        return 'gemini_md', 'gemini', '**You:** / **Gemini:** role lines', {}
    owners, assists = len(OWNER_MARK.findall(text)), len(ASSIST_MARK.findall(text))
    dated_name = bool(DATED_EXPORT_NAME.search(normalized_name(path)))
    bare_turns = EXPORTED_ON.search(text) and sum(1 for x in lines if x == '---') >= 2 and not (owners or assists)
    if dated_name or bare_turns:
        why = 'dated export file name' if dated_name else "bare '---' turns with Exported on: and no other markers"
        return 'dated_export_md', None, why, {'multi_topic_risk': True}
    if owners >= 2 and assists >= 2:
        return 'ai_markdown_transcript', _label_platform(text), f'markers owner={owners} assistant={assists}', {}
    m = CLIP_SRC.search(head)
    if m:
        host = m.group(1).decode('ascii', 'replace').lower()
        return 'ai_clipped_markdown', HOST_PLATFORM.get(host, 'unknown'), 'front-matter source host ' + host, {}
    if PPLX.search(head):
        return 'ai_clipped_markdown', 'perplexity', 'perplexity watermark', {}
    return None


def _title_from_text(head: bytes) -> str | None:
    """Return a front-matter ``title:`` or the first ``# H1`` from a text head, else None."""
    text = head.decode('utf-8', 'replace')
    m = FM_TITLE.search(text) if text.lstrip().startswith('---') else None
    m = m or H1.search(text)
    return m.group(1).strip().strip('"\'') if m else None


def _platform_from_url(url: str) -> str | None:
    """Map a conversation URL's host to a platform, or None."""
    m = re.match(r'https?://([^/\s]+)', url or '')
    return HOST_PLATFORM.get(m.group(1).lower()) if m else None


class AiChatDetector:
    """Detect AI-chat conversations in one container; emits only ``ai_conversation`` packages."""
    name = 'ai_chat'
    version = '1.0.0'
    capabilities = {'package_kinds': ['ai_conversation'], 'context_only': True, 'head_bytes': HEAD_BYTES,
                    'shared_export_record_pointers': True, 'one_package_per_shared_export': True,
                    'platforms': list(PLATFORMS), 'auto_rules': False}

    def detect(self, container, reader):
        """Propose the AI-chat packages in ``container``: one per transcript file, one per shared export.

        A shared export (``conversations.json``, a ZIP holding one, a Perplexity GDPR file) is one package whose
        conversations are entries (members with record pointers); see the module docstring.

        Inputs: a Container and a SourceReader. Outputs: (packages, findings). Side effects:
        sets ``container.metadata['home']`` (``containers/ai-chats/<platform>/`` or ``.../mixed/``)
        and ``container.metadata['ai_chat_platforms']``; never writes or moves sources. Work
        product (``.docx`` or text without chat delimiters) gets a finding, never a package.
        ``<file>.sidecar.md`` notes join the package of ``<file>`` as companions.
        """
        packages: list[Package] = []
        issues: list[dict] = []
        sidecars = [p for p in container.members if p.lower().endswith(SIDECAR_SUFFIX)]
        unclassified: list[str] = []
        for path in sorted(container.members):
            low = path.lower()
            if low.endswith(SIDECAR_SUFFIX):
                continue
            try:
                if low.endswith('.zip'):
                    found, notes = self._zip(container, reader, path)
                elif low.endswith(JSON_EXT + TEXT_EXT + HTML_EXT):
                    found, notes = self._file(container, reader, path)
                elif not PurePosixPath(low).suffix and _is_json_doc(_head(reader, path)):
                    # An export saved without an extension (Google AI Studio) is sniffed as JSON by its bytes.
                    found, notes = self._file(container, reader, path, as_json=True)
                elif low.endswith(WORK_PRODUCT_EXT):
                    found, notes = [], [{'code': 'ai_work_product_not_transcript', 'path': path, 'format': 'work_product',
                                         'basis': 'docx is work product (case-bible wiki)'}]
                else:
                    unclassified.append(path)
                    continue
            except Exception as exc:
                found, notes = [], [{'code': 'ai_chat_source_unreadable', 'path': path, 'detail': str(exc)}]
            packages += found
            issues += notes
        by_path = {}
        for pkg in packages:
            by_path.setdefault(pkg.members[0].path, []).append(pkg)
        for path in sorted(sidecars):
            target = path[:-len(SIDECAR_SUFFIX)]
            if target in by_path:
                for pkg in by_path[target]:
                    pkg.members.append(PackageMember(uri(reader, path), 'sidecar_note', path))
            else:
                issues.append({'code': 'sidecar_without_conversation', 'path': path, 'describes': target})
        if unclassified:
            issues.append({'code': 'ai_chat_container_unclassified_members', 'count': len(unclassified),
                           'paths': unclassified[:100], 'classification': 'container_only_until_review'})
        platforms = sorted({p.identity['platform'] for p in packages})
        container.metadata['ai_chat_platforms'] = platforms
        home = platforms[0] if len(platforms) == 1 else ('mixed' if platforms else 'unknown')
        container.metadata['home'] = 'containers/ai-chats/' + home + '/'
        return packages, issues

    def _package(self, container, reader, path, *, fmt, platform, basis, why, title, pointer=None,
                 representation='file', confidence='probable', stats=None, extra=None) -> Package:
        """Build one context-only ``ai_conversation`` package for a file or a record range in it."""
        identity = {'platform': platform or 'unknown', 'platform_basis': basis, 'title': title, 'format': fmt,
                    'context_only': True, 'evidence_eligible': False}
        identity.update(extra or {})
        group = path + ('#' + pointer if pointer else '')
        return Package(id=stable_id('pkg', container.id, 'ai_conversation', path, pointer or ''),
                       container_id=container.id, kind='ai_conversation', group_key=group, confidence=confidence,
                       members=[PackageMember(uri(reader, path), 'ai_chat_transcript', path, record_pointer=pointer)],
                       representation=representation, identity=identity, stats=stats or {},
                       evidence=[Evidence('ai_chat_signature:' + fmt, path, why, .9 if confidence == 'probable' else .6)])

    def _resolve_platform(self, content_platform, path) -> tuple[str, str]:
        """Return (platform, basis): content first, then the file-name hint, else unknown."""
        if content_platform and content_platform != 'unknown':
            return content_platform, 'content'
        hint = platform_name_hint(path)
        if hint:
            return hint, 'filename_hint'
        return 'unknown', 'none'

    def _file(self, container, reader, path, as_json=False):
        """Sniff one loose JSON, text or HTML file and return its packages and findings (``as_json``: no extension)."""
        head = _head(reader, path)
        low = path.lower()
        if as_json or low.endswith(JSON_EXT):
            hit = classify_json(head)
            if not hit:
                return [], [{'code': 'ai_chat_no_signature', 'path': path, 'head_bytes': len(head)}]
            fmt, platform, why, shared = hit
            if shared:
                return self._json_export(container, reader, path, fmt, platform, why)
            platform, basis = self._resolve_platform(platform, path)
            extra = {'activity_log': True} if fmt == 'gemini_activity_json' else {}
            conf = 'candidate' if fmt == 'ai_generic_json' else 'probable'
            return [self._package(container, reader, path, fmt=fmt, platform=platform, basis=basis, why=why,
                                  title=PurePosixPath(path).stem, representation='json', confidence=conf,
                                  extra=extra)], []
        if low.endswith(HTML_EXT):
            hit = classify_html(head)
            if hit and hit[0] == 'chatgpt_chat_html':
                # chat.html renders every conversation of a ChatGPT export: one file, not one chat.
                return [], [{'code': 'ai_export_html_rendering_not_split', 'path': path, 'format': hit[0],
                             'detail': 'ChatGPT chat.html holds every conversation; its conversations.json '
                                       'sibling is the package, with one entry per conversation'}]
            if hit:
                return [self._package(container, reader, path, fmt=hit[0], platform=hit[1], basis='content',
                                      why=hit[2], title=PurePosixPath(path).stem, representation='html',
                                      extra={'activity_log': True})], []
        hit = classify_text(head, path)
        if not hit:
            fmt = 'work_product' if low.endswith(TEXT_EXT) else None
            return [], [{'code': 'ai_work_product_not_transcript' if fmt else 'ai_chat_no_signature', 'path': path,
                         'format': fmt, 'basis': 'no chat-turn delimiters in the first 16 KiB'}]
        fmt, platform, why, extra = hit
        if fmt == 'ai_chat_memo_txt':
            return self._chat_memo(container, reader, path, why)
        platform, basis = self._resolve_platform(platform, path)
        conf = 'candidate' if fmt in ('ai_markdown_transcript', 'ai_clipped_markdown', 'dated_export_md') else 'probable'
        title = _title_from_text(head) or PurePosixPath(normalized_name(path)).stem
        return [self._package(container, reader, path, fmt=fmt, platform=platform, basis=basis, why=why, title=title,
                              representation='html' if low.endswith(HTML_EXT) else 'text', confidence=conf,
                              extra=extra)], []

    def _records(self, data, fmt):
        """Return the conversation list of a shared JSON export and its pointer prefix."""
        if fmt == 'perplexity_gdpr_json':
            return (data.get('conversations') if isinstance(data, dict) else None), 'json:/conversations/'
        return (data if isinstance(data, list) else None), 'json:/'

    def _export_entries(self, reader, path, fmt, *, member=None, data=None):
        """Enumerate a shared export's conversations as entries: members that point at one record each.

        Inputs: the export file (or the ZIP holding it, with ``member`` the JSON inside), its format and optionally
        the parsed JSON. Output: (entries, issues); ``entries`` is None when the records could not be enumerated.
        Each entry is a ``PackageMember`` with the record pointer (``json:/[i]``, ``json:/conversations/[i]``,
        ``zip:/<member>#json:/[i]``) and the conversation's title, native ID, creation time and size in its metadata.
        The whole export is parsed only within the reader's bounded limit (the same limit the Snapchat and Facebook
        detectors use); a larger export gets a finding and no entries.
        """
        try:
            if data is None:
                data = reader.json(path)
        except ReadLimit as exc:
            return None, [{'code': 'ai_export_records_not_enumerated', 'path': path, 'member': member, 'format': fmt,
                           'detail': str(exc), 'needs_streaming': True}]
        records, prefix = self._records(data, fmt)
        if records is None:
            return None, [{'code': 'ai_export_unexpected_shape', 'path': path, 'member': member, 'format': fmt}]
        source = uri(reader, path)
        entries, issues = [], []
        for i, rec in enumerate(records):
            pointer = ('zip:/' + member + '#' if member else '') + prefix + '[' + str(i) + ']'
            if not isinstance(rec, dict):
                issues.append({'code': 'ai_export_record_not_object', 'path': path, 'record_pointer': pointer})
                continue
            if fmt == 'chatgpt_native_json':
                title, cid, created = rec.get('title'), rec.get('conversation_id') or rec.get('id'), rec.get('create_time')
                stats = {'mapping_nodes': len(rec.get('mapping') or {})}
            elif fmt == 'claude_conversations_json':
                title, cid, created = rec.get('name'), rec.get('uuid'), rec.get('created_at')
                stats = {'message_count': len(rec.get('chat_messages') or [])}
            else:
                title, cid, created = rec.get('title'), rec.get('uuid'), rec.get('created_at') or rec.get('created')
                stats = {'answer_count': len(rec.get('answers') or [])}
            entries.append(PackageMember(source, 'ai_chat_transcript', path, record_pointer=pointer,
                                         metadata={'title': title, 'native_conversation_id': cid, 'created': created,
                                                   'record_index': i, 'export_member': member, **stats}))
        if not records:
            issues.append({'code': 'ai_export_empty', 'path': path, 'member': member, 'format': fmt})
        return entries, issues

    def _export_package(self, container, reader, path, *, fmt, platform, why, entries, export_members=None):
        """Build the ONE package of a shared export: the export file itself plus one entry per conversation.

        Package rule (owner, 2026-11-13, ``docs/decisions/2026-11-13-packages-originals-dedup.md``): a package is a
        unit of dependency, and an export whose conversations share one file (``conversations.json``, or the ZIP
        holding it) is one package with its conversations as entries inside it. Conversations are split later in
        processing (decoders, Chonkie), never at packaging. The first member is the export file (role
        ``ai_chat_export``, no record pointer); each conversation follows as an ``ai_chat_transcript`` member with its
        record pointer, so ``/tree`` lists every conversation, ``/preview`` opens each one and the turns route reads
        one conversation by its pointer. Context only, never evidence.
        """
        out_fmt = fmt
        if export_members:
            out_fmt = 'chatgpt_native_zip' if fmt == 'chatgpt_native_json' else fmt.replace('_json', '_zip')
        identity = {'platform': platform or 'unknown', 'platform_basis': 'content',
                    'title': normalized_name(path), 'format': out_fmt, 'context_only': True,
                    'evidence_eligible': False, 'shared_export': True, 'export_members': export_members,
                    'conversation_count': len(entries)}
        members = [PackageMember(uri(reader, path), 'ai_chat_export', path)] + list(entries)
        return Package(id=stable_id('pkg', container.id, 'ai_chat_export', path), container_id=container.id,
                       kind='ai_conversation', group_key=path, confidence='probable', members=members,
                       representation='json_records', identity=identity,
                       stats={'conversation_count': len(entries)},
                       evidence=[Evidence('ai_chat_signature:' + out_fmt, path, why, .9)])

    def _json_export(self, container, reader, path, fmt, platform, why):
        """A loose shared JSON export (``conversations.json``, a Perplexity GDPR file) as one package with entries."""
        entries, issues = self._export_entries(reader, path, fmt)
        if not entries:
            return [], issues
        return [self._export_package(container, reader, path, fmt=fmt, platform=platform, why=why,
                                     entries=entries)], issues

    def _zip(self, container, reader, path):
        """One package for a ZIP export: list its central directory and enumerate each ``conversations.json`` in it.

        Every conversation of every ``conversations.json`` member becomes an entry of the ZIP's one package; the ZIP
        is never split (owner, 2026-11-13). A member that cannot be read or enumerated gets a finding.
        """
        entries, issues, used = [], [], []
        fmt = platform = why = None
        members = [m for m, _, _ in reader.zip_members(path) if PurePosixPath(m).name.lower() == 'conversations.json']
        if not members:
            return [], [{'code': 'ai_zip_no_conversation_export', 'path': path,
                         'detail': 'no conversations.json member; other members are not probed'}]
        for member in members:
            hit = classify_json(_zip_member_head(reader, path, member))
            if not hit or not hit[3]:
                issues.append({'code': 'ai_chat_no_signature', 'path': path, 'member': member})
                continue
            if fmt and hit[0] != fmt:
                issues.append({'code': 'ai_zip_mixed_export_formats', 'path': path, 'member': member,
                               'format': hit[0], 'package_format': fmt})
                continue
            try:
                data = json.loads(reader.zip_member_text(path, member))
            except ReadLimit as exc:
                issues.append({'code': 'ai_export_records_not_enumerated', 'path': path, 'member': member,
                               'format': hit[0], 'detail': str(exc), 'needs_streaming': True})
                continue
            found, notes = self._export_entries(reader, path, hit[0], member=member, data=data)
            issues += notes
            if found:
                fmt, platform, why, _ = hit
                entries += found
                used.append(member)
        if not entries:
            return [], issues
        return [self._export_package(container, reader, path, fmt=fmt, platform=platform, why=why, entries=entries,
                                     export_members=used)], issues

    def _chat_memo(self, container, reader, path, why):
        """Split a Chat Memo text export into line-range packages, one per ``Title:`` block.

        Conversation boundaries follow ``elt_ai_chat_memo_txt_v1.sql``: each ``Title:`` line opens
        a conversation; ``URL:`` names its platform. The file is read only within the reader's limit.
        """
        try:
            text = reader.text(path)
        except ReadLimit as exc:
            return [], [{'code': 'ai_export_records_not_enumerated', 'path': path, 'format': 'ai_chat_memo_txt',
                         'detail': str(exc), 'needs_streaming': True}]
        lines = text.replace('\r', '').split('\n')
        if lines and lines[-1] == '':
            lines.pop()  # a final newline ends the last line; it does not open another
        starts = [i for i, line in enumerate(lines) if CHAT_MEMO_TITLE.match(line)]
        packages = []
        for n, start in enumerate(starts):
            end = (starts[n + 1] if n + 1 < len(starts) else len(lines)) - 1
            title = CHAT_MEMO_TITLE.match(lines[start]).group(1).strip()
            url = next((m.group(1).strip() for x in lines[start:end + 1] if (m := CHAT_MEMO_URL.match(x))), None)
            platform, basis = (_platform_from_url(url), 'content') if _platform_from_url(url) else \
                self._resolve_platform(None, path)
            packages.append(self._package(container, reader, path, fmt='ai_chat_memo_txt', platform=platform,
                                          basis=basis, why=why, title=title,
                                          pointer=f'lines:{start + 1}-{end + 1}', representation='text_record',
                                          stats={'record_index': n},
                                          extra={'url': url, 'shared_export': True}))
        if not starts:
            return [], [{'code': 'ai_export_empty', 'path': path, 'format': 'ai_chat_memo_txt'}]
        return packages, []
