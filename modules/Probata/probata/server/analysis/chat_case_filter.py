"""Partition approved AI-chat pieces into case-relevant spans and excluded code/technical chatter.

All offsets are half-open character intervals relative to the unmodified native piece text.
Excluded spans are recorded as versioned metadata refs only — never raw text in public logs.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

HUMAN_ROLES = frozenset({"human", "user"})

_FENCE_LINE = re.compile(r"(?m)^[ \t]*(```|~~~)([^\r\n]*)\r?$")
_CODE_LANGS = frozenset({
    "python", "py", "go", "golang", "ts", "tsx", "typescript", "js", "jsx", "javascript",
    "rust", "rs", "sql", "surql", "surrealql", "sh", "bash", "zsh", "fish", "pwsh",
    "powershell", "ps1", "json", "jsonc", "yaml", "yml", "toml", "xml", "html", "css",
    "scss", "dockerfile", "makefile", "diff", "patch", "c", "cpp", "h", "hpp", "java",
    "kt", "kotlin", "ruby", "rb", "php", "ini", "env", "conf", "hcl", "tf",
})
_LEGAL_DRAFT_LANGS = frozenset({"markdown", "md", "text", "txt", ""})

_CODE_SIGNATURES = re.compile(
    r"(?:^\s*(?:def |async def |class |import |from \S+ import |func |package |SELECT\b|DEFINE TABLE\b|"
    r"CREATE TABLE\b|INSERT INTO\b|UPDATE \S+ SET\b|git |docker |kubectl |uv run |pytest\b|"
    r"npm |pnpm |pip |ssh |curl )|Traceback \(most recent call last\):|\{\s*\"[A-Za-z0-9_]+\"\s*:)",
    re.MULTILINE,
)

_TECH_CHATTER = re.compile(
    r"\b(?:docker|container|kubernetes|k8s|coolify|tailscale|traefik|nginx|ssh|postgres|postgresql|"
    r"surrealdb|surql|redis|dragonfly|fastapi|temporal|pydantic|pytest|ruff|mypy|git|github|"
    r"npm|pnpm|uv|pip|venv|virtualenv|localhost|port\s+\d+|traceback|stack\s*trace|regex|"
    r"linter|linting|compile|build\s+failed|schema\s+migration|api\s+key|bearer\s+token|"
    r"dockerfile|compose\.ya?ml|json\s+schema|ci/cd|workflow\s+queue|poller|sandbox|"
    r"deploy(?:ment|ed)?|server\s+restart|endpoint|http\s*[45]\d\d)\b",
    re.IGNORECASE,
)

_CASE_OR_LEGAL = re.compile(
    r"\b(?:custody|parenting|visitation|exchange|pickup|drop[\s-]?off|court|judge|hearing|"
    r"motion|affidavit|declaration|brief|order|stipulation|subpoena|foia|mediation|"
    r"friend of the court|foc|cps|police|sheriff|trooper|attorney|lawyer|counsel|"
    r"opposing|plaintiff|defendant|petitioner|respondent|witness|testimony|evidence|"
    r"exhibit|statute|case\s+law|precedent|hearsay|mcl|mcr|mre|u\.s\.c\.|mich\.|f\.(?:2d|3d|4th)|"
    r"school|doctor|hospital|therap(?:y|ist)|counselor|child|son|daughter|katrina|"
    r"rent|mortgage|lease|bank|payment|paid|owed|threat|harass|allege|alleged|"
    r"denied|admitted|recalled|remember|saw|heard|told\s+me|texted|called\s+me|"
    r"strategy|playbook|vulnerabilit(?:y|ies)|theory|draft|letter|notice|recording|transcript)\b"
    r"|\b[A-Z][A-Za-z'’-]+\s+v\.\s+[A-Z][A-Za-z'’-]+",
    re.IGNORECASE,
)

_LINE_BREAK = re.compile(r"(?<=[.!?])\s+|\r?\n+")


def _is_fenced_code(lang: str, body: str) -> bool:
    normalized_lang = lang.strip().lower().split()[0] if lang.strip() else ""
    if normalized_lang in _CODE_LANGS:
        return True
    if normalized_lang not in _LEGAL_DRAFT_LANGS:
        return True
    has_code = bool(_CODE_SIGNATURES.search(body))
    has_case = bool(_CASE_OR_LEGAL.search(body))
    if has_code and not has_case:
        return True
    if has_code and len(body) > 0:
        # Pure stack traces or code with incidental identifier words
        lines = [line for line in body.splitlines() if line.strip()]
        code_lines = sum(1 for line in lines if _CODE_SIGNATURES.search(line) or line.strip().startswith(("//", "#", "import ", "from ")))
        if lines and code_lines / len(lines) >= 0.4 and not re.search(r"\b(?:v\.|MCL|MCR|MRE|F\.\d|U\.S\.|Mich\.|Court|Motion|Affidavit)\b", body):
            return True
    return False


def _fenced_blocks(text: str) -> list[tuple[int, int, str, str]]:
    """Return (start, end, lang, body) for each fenced block in text."""
    blocks: list[tuple[int, int, str, str]] = []
    pos = 0
    while pos < len(text):
        open_m = _FENCE_LINE.search(text, pos)
        if not open_m:
            break
        marker = open_m.group(1)
        lang = open_m.group(2)
        body_start = open_m.end() + (1 if open_m.end() < len(text) and text[open_m.end():open_m.end() + 1] == "\n" else 0)
        close_pos = body_start
        close_end = len(text)
        while close_pos < len(text):
            next_m = _FENCE_LINE.search(text, close_pos)
            if not next_m:
                break
            if next_m.group(1) == marker and not next_m.group(2).strip():
                close_end = next_m.end()
                if close_end < len(text) and text[close_end:close_end + 1] == "\n":
                    close_end += 1
                blocks.append((open_m.start(), close_end, lang, text[body_start:next_m.start()]))
                pos = close_end
                break
            close_pos = next_m.end() + 1
        else:
            blocks.append((open_m.start(), len(text), lang, text[body_start:]))
            break
    return blocks


def _split_prose_segment(text: str, start: int, end: int) -> list[tuple[int, int, bool, str]]:
    """Return (a, b, excluded, reason) sub-spans for a non-fenced region."""
    segment = text[start:end]
    if not segment.strip():
        return []
    spans: list[tuple[int, int, bool, str]] = []
    cursor = 0
    pieces: list[tuple[int, int]] = []
    for match in _LINE_BREAK.finditer(segment):
        if segment[cursor:match.start()].strip():
            pieces.append((cursor, match.start()))
        cursor = match.end()
    if segment[cursor:].strip():
        pieces.append((cursor, len(segment)))

    for rel_a, rel_b in pieces:
        raw = segment[rel_a:rel_b]
        a = start + rel_a + (len(raw) - len(raw.lstrip()))
        b = start + rel_a + len(raw.rstrip())
        if a >= b:
            continue
        clause = text[a:b]
        excluded = bool(_TECH_CHATTER.search(clause)) and not bool(_CASE_OR_LEGAL.search(clause))
        reason = "Non-case technical or software chatter" if excluded else "Case-relevant or contextual prose"
        if spans and spans[-1][2] == excluded and text[spans[-1][1]:a].isspace():
            prev_a, _, _, prev_reason = spans[-1]
            spans[-1] = (prev_a, b, excluded, prev_reason)
        else:
            spans.append((a, b, excluded, reason))
    return spans


def partition_piece_spans(
    pieces: Sequence[Mapping[str, Any]],
    *,
    citation: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Classify piece intervals without modifying source text or shifting native offsets."""
    occurrence_id = str((citation or {}).get("occurrence_id") or "")
    version_id = str((citation or {}).get("version_id") or "")
    human_case_spans: list[dict[str, Any]] = []
    assistant_case_spans: list[dict[str, Any]] = []
    fenced_draft_spans: list[dict[str, Any]] = []
    exclusions: list[dict[str, Any]] = []
    omitted_source_refs: list[dict[str, str]] = []
    spans_by_piece: dict[int, list[dict[str, Any]]] = {}

    for index, piece in enumerate(pieces):
        text = str(piece.get("text") or "")
        role = str(piece.get("role") or "unknown")
        piece_base = int(piece.get("start") or 0)
        turn_id = str(piece.get("turn_id") or "")
        conversation_id = str(piece.get("conversation_id") or "")
        field_pointer = str(piece.get("field_pointer") or "")
        piece_entries: list[dict[str, Any]] = []

        cursor = 0
        for f_start, f_end, lang, body in _fenced_blocks(text):
            if cursor < f_start:
                for a, b, excluded, reason in _split_prose_segment(text, cursor, f_start):
                    _record_span(
                        index, piece_base, a, b, role, turn_id, conversation_id, field_pointer,
                        occurrence_id, version_id, excluded, reason,
                        "technical_chatter" if excluded else ("human_case" if role in HUMAN_ROLES else "assistant_case"),
                        None, piece_entries, human_case_spans, assistant_case_spans, fenced_draft_spans,
                        exclusions, omitted_source_refs,
                    )
            is_code = _is_fenced_code(lang, body)
            _record_span(
                index, piece_base, f_start, f_end, role, turn_id, conversation_id, field_pointer,
                occurrence_id, version_id, is_code,
                f"Excluded fenced code/config block ({lang.strip() or 'untagged'})" if is_code else "Fenced draft/document block",
                "fenced_code_block" if is_code else "fenced_draft",
                lang.strip() or None, piece_entries, human_case_spans, assistant_case_spans, fenced_draft_spans,
                exclusions, omitted_source_refs,
            )
            cursor = f_end
        if cursor < len(text):
            for a, b, excluded, reason in _split_prose_segment(text, cursor, len(text)):
                _record_span(
                    index, piece_base, a, b, role, turn_id, conversation_id, field_pointer,
                    occurrence_id, version_id, excluded, reason,
                    "technical_chatter" if excluded else ("human_case" if role in HUMAN_ROLES else "assistant_case"),
                    None, piece_entries, human_case_spans, assistant_case_spans, fenced_draft_spans,
                    exclusions, omitted_source_refs,
                )
        spans_by_piece[index] = piece_entries

    return {
        "human_case_spans": human_case_spans,
        "assistant_case_spans": assistant_case_spans,
        "fenced_draft_spans": fenced_draft_spans,
        "exclusions": exclusions,
        "omitted_source_refs": omitted_source_refs,
        "spans_by_piece": spans_by_piece,
        "counts": {
            "eligible_human_spans": len(human_case_spans),
            "eligible_assistant_spans": len(assistant_case_spans) + len(fenced_draft_spans),
            "fenced_draft_spans": len(fenced_draft_spans),
            "excluded_non_case_spans": len(exclusions),
        },
    }


def _record_span(
    piece_index: int,
    piece_base: int,
    local_start: int,
    local_end: int,
    role: str,
    turn_id: str,
    conversation_id: str,
    field_pointer: str,
    occurrence_id: str,
    version_id: str,
    excluded: bool,
    reason: str,
    category: str,
    language: str | None,
    piece_entries: list[dict[str, Any]],
    human_case_spans: list[dict[str, Any]],
    assistant_case_spans: list[dict[str, Any]],
    fenced_draft_spans: list[dict[str, Any]],
    exclusions: list[dict[str, Any]],
    omitted_source_refs: list[dict[str, str]],
) -> None:
    abs_start = piece_base + local_start
    abs_end = piece_base + local_end
    entry = {
        "piece_index": piece_index,
        "conversation_id": conversation_id,
        "turn_id": turn_id,
        "field_pointer": field_pointer,
        "source_role": role,
        "local_start": local_start,
        "local_end": local_end,
        "start": abs_start,
        "end": abs_end,
        "char_length": local_end - local_start,
        "excluded": excluded,
        "category": category,
        "reason": reason,
        "language": language,
    }
    piece_entries.append(entry)
    if excluded:
        ledger_entry = {
            "occurrence_id": occurrence_id,
            "version_id": version_id,
            "conversation_id": conversation_id,
            "turn_id": turn_id,
            "field_pointer": field_pointer,
            "source_role": role,
            "start": abs_start,
            "end": abs_end,
            "local_start": local_start,
            "local_end": local_end,
            "char_length": local_end - local_start,
            "category": category,
            "reason": reason,
        }
        exclusions.append(ledger_entry)
        if occurrence_id and version_id:
            omitted_source_refs.append({
                "namespace": "analysis",
                "database": "main",
                "item_id": f"analysis_source:{occurrence_id}#turn={turn_id}:char={abs_start},{abs_end}",
                "revision_id": version_id,
            })
        return
    if category == "fenced_draft":
        fenced_draft_spans.append(entry)
    elif role in HUMAN_ROLES:
        human_case_spans.append(entry)
    elif role == "assistant":
        assistant_case_spans.append(entry)


def allowed_ranges_for_piece(
    partitioned: Mapping[str, Any],
    piece_index: int,
    *,
    include_fenced_drafts: bool = True,
) -> list[tuple[int, int]]:
    """Return non-excluded local (start, end) ranges for one piece."""
    entries = partitioned.get("spans_by_piece", {}).get(piece_index, [])
    ranges: list[tuple[int, int]] = []
    for entry in entries:
        if entry["excluded"]:
            continue
        if not include_fenced_drafts and entry["category"] == "fenced_draft":
            continue
        ranges.append((entry["local_start"], entry["local_end"]))
    return ranges
