"""Line rules that strip agent-transcript noise out of memory text (one source for every cleaner).

Byline: Claude Code · Opus 5.5 · 2026-11-09. The tag, tool-output and stub rules moved here unchanged
from ``ingest_filter.py`` (2026-09-14/26); the transcript-record, encoded-data and escaped-dump rules
are new (owner, 2026-11-09: Muse's memsearch audit came back full of raw Codex JSONL and base64).

This file has no imports outside the standard library, so the same bytes run in three places:
``memsearch.ingest_filter`` (before chunks are embedded), the ContextForge ``MemoryNoiseFilter``
plugin (``Propria/modules/Probata/probata/deploy/docker/contextforge/plugins/noise_rules.py``, a
byte-identical copy; ``UPSTREAM.json`` beside it records this file's SHA-256) and anything else that
cleans memory text. Change it here, then copy it there.

``clean_text(text)`` returns the cleaned text; it never raises and an all-noise input returns "".
``is_tool_heading(heading)`` tells a caller that holds a chunk's heading separately (a search hit)
that the whole chunk is a tool call or tool output record.
"""

from __future__ import annotations

import json
import re

_NOISE_BLOCK_RE = re.compile(
    r"<(system-reminder|shell_metadata|task-notification|command-[a-z-]+|local-command-[a-z-]+"
    r"|environment_context|user_instructions|permissions instructions)>.*?</\1>",
    re.S,
)
# Tool calls appear at line start ("[Tool: bash ...]") or inline after narration
# ("[Assistant]: [Tool: bash ...]") - the inline form was 1,255 surviving rows on 2026-09-14.
_TOOL_RE = re.compile(r"^\s*(\[Assistant\]:\s*)?\[Tool[: ]")
# Exported transcripts ("## Record 77 | tool | custom_tool_call_output | source line 283"): a heading that
# names a tool call or its output opens a tool block, closed by the next heading like "[Tool: ...]" is.
_TOOL_KINDS = r"(custom_tool_call|custom_tool_call_output|function_call|function_call_output|tool_use|tool_result)"
_TOOL_HEADING_RE = re.compile(r"^\s*(#{1,6}\s+)?Record \d+ \| \w+ \| " + _TOOL_KINDS + r"\b")
# A dumped content-part list ('[{"type": "input_text", "text": "Script completed...') is tool output.
_PART_LIST_RE = re.compile(r'^\s*\[\{\s*"type"\s*:\s*"(input_text|output_text|text)"')
_BOUNDARY_RE = re.compile(r"^\s*(\[Tool[: ]|\[User\]:|\[Assistant\]:|#{1,6} |[-*] |=== Turn|<!--)")
_STUB_RE = re.compile(r"^\s*- Memory summary unavailable")
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")  # terminal colour codes in captured tool output

# A run of 100+ base64/base64url characters with the letter mix of encoded bytes: attachments,
# encrypted reasoning, image data. 100, not more, because search hits arrive trimmed (often to
# 200-400 characters). 64-character hex hashes and identifiers are below it, and long paths or
# snake_case names fail the mix test (encoded data is roughly 40% upper case and 15% digits).
_ENCODED_RE = re.compile(r"[A-Za-z0-9+/_-]{100,}={0,2}")
_ENCODED_MIN_UPPER = 0.2
_ENCODED_MIN_DIGITS = 0.05
_ENCODED_MOSTLY_UPPER = 0.35
# Paths with upper-case file names pass the mix test; their separators give them away (base64 has
# about 1.6% "/" and no "-"/"_"; base64url about 3% "-"/"_"). Checked 2026-11-09 against every
# memsearch journal: what is left matching is JWTs and encoded payloads.
_ENCODED_MAX_SLASH = 0.04
_ENCODED_MAX_DASH = 0.04
ENCODED_MARKER = "[encoded data removed]"


def _replace_encoded(match: re.Match[str]) -> str:
    """Replace a run that looks like encoded bytes; leave paths and long names alone."""
    run = match.group(0)
    size = len(run)
    upper = sum(c.isupper() for c in run) / size
    digits = sum(c.isdigit() for c in run) / size
    looks_encoded = (
        upper >= _ENCODED_MIN_UPPER
        # Zero-heavy binary encodes to mostly "A" with few digits; nothing else is 35% capitals.
        and (digits >= _ENCODED_MIN_DIGITS or upper >= _ENCODED_MOSTLY_UPPER)
        and run.count("/") / size <= _ENCODED_MAX_SLASH
        and (run.count("-") + run.count("_")) / size <= _ENCODED_MAX_DASH
    )
    return ENCODED_MARKER if looks_encoded else run

# A session-log record pasted as one line: Codex rollouts ({"timestamp":..,"type":"response_item",
# "payload":..}) and Claude Code transcripts ({"type":"user","message":..}).
_RECORD_START_RE = re.compile(r'^\s*\{\s*"(timestamp|type|parentUuid|isSidechain|uuid|sessionId)"\s*:')
_RECORD_MIN_CHARS = 200
# A JSON-escaped dump split across lines (a file body inside a string): many literal "\n" escapes.
_ESCAPED_MIN_CHARS = 1000
_ESCAPED_MIN_NEWLINES = 20
# "\r\n" written out as text, with one or more backslashes (JSON escaping can double them).
_ESCAPED_CRLF_RE = re.compile(r"\\+r\\+n")
_ESCAPED_QUOTE_RE = re.compile(r'\\+"')  # \" written out as text
_ESCAPED_LF_RE = re.compile(r"\\+n(?![a-z])")  # \n written out as text (not \name, \node)
# Minified code or data: a very long line with almost no spaces.
_DENSE_MIN_CHARS = 2000
_DENSE_MAX_SPACE_RATIO = 0.02

_ROLE_PREFIX = {"user": "[User]: ", "assistant": "[Assistant]: "}
_TEXT_PART_TYPES = {"text", "input_text", "output_text"}
# User-role messages the harness injects (project instructions), not things the owner said.
_INJECTED_PREFIXES = ("# AGENTS.md instructions", "<INSTRUCTIONS>")


def _parts_text(content: object) -> str:
    """Join the plain-text parts of a message's content (a string or a list of typed parts)."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    texts = [p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") in _TEXT_PART_TYPES]
    return "\n".join(t for t in texts if isinstance(t, str) and t)


def _record_message(record: dict) -> str:
    """Return a session-log record as "[User]: ..." / "[Assistant]: ...", or "" for anything else.

    Tool calls, tool output, reasoning, encrypted payloads and session metadata are dropped; only
    what the owner and the assistant said survives.
    """
    payload = record.get("payload")
    if isinstance(payload, dict) and payload.get("type") == "message":  # Codex rollout
        role, content = payload.get("role"), payload.get("content")
    elif isinstance(record.get("message"), dict):  # Claude Code transcript
        role, content = record["message"].get("role"), record["message"].get("content")
    else:
        return ""
    prefix = _ROLE_PREFIX.get(role)
    text = _NOISE_BLOCK_RE.sub("", _parts_text(content)).strip() if prefix else ""
    if not text or text.startswith(_INJECTED_PREFIXES):
        return ""
    return prefix + text


def _clean_record_line(line: str) -> str | None:
    """Rewrite or drop a pasted session-log record; None means the line is not one."""
    if len(line) < _RECORD_MIN_CHARS or not _RECORD_START_RE.match(line):
        return None
    try:
        record = json.loads(line)
    except ValueError:
        return ""  # a record cut off mid-line by a file split: nothing recoverable
    return _record_message(record) if isinstance(record, dict) else ""


def is_tool_heading(heading: str) -> bool:
    """True when a chunk heading names a tool call or tool output record (the whole chunk is noise)."""
    return bool(_TOOL_HEADING_RE.match(heading or ""))


def _is_dump_line(line: str) -> bool:
    """True for a dumped content-part list, a JSON-escaped file dump or a minified line."""
    if _PART_LIST_RE.match(line):
        return True
    # Escaped CRLF ("\r\n" as text) twice in one line is a file body inside a string, even when a
    # search hit is trimmed to a few hundred characters; prose never carries it.
    crlf = len(_ESCAPED_CRLF_RE.findall(line))
    quotes = len(_ESCAPED_QUOTE_RE.findall(line))
    if crlf >= 2 or (crlf and quotes >= 2):
        return True
    # A piece of a JSON string holding code: "\n" escapes and "\"" escapes together.
    if len(_ESCAPED_LF_RE.findall(line)) >= 2 and quotes >= 2:
        return True
    if len(line) >= _ESCAPED_MIN_CHARS and line.count("\\n") >= _ESCAPED_MIN_NEWLINES:
        return True
    return len(line) >= _DENSE_MIN_CHARS and line.count(" ") / len(line) < _DENSE_MAX_SPACE_RATIO


def clean_lines(text: str) -> list[str]:
    """Clean *text* line by line, keeping one output line per input line ("" for a dropped one).

    Keeping the line count lets memsearch clean a whole file BEFORE chunking it, with chunk line
    numbers still pointing at the original file: a very long line split into pieces by the
    chunker no longer looks like a record or a dump, so it must be judged whole. A pasted record
    kept as "[User]: ..." / "[Assistant]: ..." is joined onto its one line.
    """
    text = _ANSI_RE.sub("", (text or "").replace("\r", ""))
    text = _NOISE_BLOCK_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    out, in_tool = [], False
    for line in text.split("\n"):
        record = _clean_record_line(line)
        if record is not None:
            line = record.replace("\n", " ")
            if not line:
                out.append("")
                continue
        elif _is_dump_line(line):
            out.append("")
            continue
        if _BOUNDARY_RE.match(line) or _TOOL_HEADING_RE.match(line):
            in_tool = bool(_TOOL_RE.match(line) or _TOOL_HEADING_RE.match(line))
        if in_tool or _STUB_RE.match(line):
            out.append("")
            continue
        out.append(_ENCODED_RE.sub(_replace_encoded, line))
    return out


def clean_text(text: str) -> str:
    """Drop system-tag blocks, terminal colour codes, '[Tool: ...]' lines (also inline after
    '[Assistant]:') plus the tool output under them (until the next [User]/[Assistant]/heading/
    bullet/anchor line), failed-summary stubs, pasted session-log records (kept only as the
    user's and assistant's words), JSON-escaped and minified dumps, and runs of encoded data."""
    return re.sub(r"\n{3,}", "\n\n", "\n".join(clean_lines(text))).strip()
