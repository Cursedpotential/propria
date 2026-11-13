"""AI-chat source files as indivisible context packages.

Codex · GPT-6 · 2026-11-13. Discovery uses names/metadata only. Pure format
classifiers remain available to processing callers; the detector never opens
ZIPs, parses JSON, splits text, or emits internal record pointers.
"""
from __future__ import annotations
import re
import unicodedata
from pathlib import PurePosixPath
from ..models import Evidence, Package, PackageMember
from ..paths import stable_id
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
    exports. Pick this for a path-only grouping pass; contents remain uninspected until processing.
    """
    name = normalized_name(path).lower()
    return platform_name_hint(path) is not None or name in EXPORT_NAMES or bool(DATED_EXPORT_NAME.search(name))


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
    """Propose whole source-file packages from indexed names; never read their bodies.

    Owner correction 2026-11-13: the ZIP/export is the package. Conversations
    are processing output, never discovery members or internal source links.
    """
    name = 'ai_chat'
    version = '1.0.0'
    capabilities = {'package_kinds': ['ai_conversation'], 'context_only': True,
                    'shared_export_record_pointers': False, 'one_package_per_shared_export': True,
                    'head_bytes': 0, 'platforms': list(PLATFORMS), 'auto_rules': False}

    def detect(self, container, reader):
        """Group whole files and explicitly named sidecars without opening any source."""
        packages, issues = [], []
        sidecars = [p for p in container.members if p.lower().endswith(SIDECAR_SUFFIX)]
        for path in sorted(container.members):
            if path in sidecars:
                continue
            if path.lower().endswith(WORK_PRODUCT_EXT):
                issues.append({'code': 'ai_work_product_not_transcript', 'path': path, 'basis': 'file_extension'})
                continue
            if container.provider != 'ai_chat' and not is_ai_chat_candidate_name(path):
                continue
            platform = platform_name_hint(path) or 'unknown'
            members = [PackageMember(uri(reader, path), 'ai_chat_export', path)]
            companion = path + SIDECAR_SUFFIX
            if companion in sidecars:
                members.append(PackageMember(uri(reader, companion), 'sidecar_note', companion))
            packages.append(Package(
                id=stable_id('pkg', container.id, 'ai_chat_export', path),
                container_id=container.id, kind='ai_conversation', group_key=path,
                confidence='candidate', members=members, representation='file',
                identity={'platform': platform, 'platform_basis': 'filename_hint',
                          'title': normalized_name(path), 'context_only': True,
                          'evidence_eligible': False, 'content_not_inspected': True},
                stats={}, evidence=[Evidence('indexed_file_path', path, 'Whole source file; contents not inspected', .5)]))
        platforms = sorted({p.identity['platform'] for p in packages})
        container.metadata['ai_chat_platforms'] = platforms
        home = platforms[0] if len(platforms) == 1 else ('mixed' if platforms else 'unknown')
        container.metadata['home'] = 'containers/ai-chats/' + home + '/'
        for path in sidecars:
            if path[:-len(SIDECAR_SUFFIX)] not in container.members:
                issues.append({'code': 'sidecar_without_source', 'path': path})
        return packages, issues
