"""Offset-preserving legal citation extraction for AI-chat spans.

Structure parsing only — never citator verification, authority assertion, or court-safe status.
Maps cleaned parser spans back to unmodified native character coordinates across Unicode
punctuation, collapsed whitespace, repeated identical citations, and fenced draft text.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

_CHAR_SUB = {
    "\u00a0": " ",
    "\u2007": " ",
    "\u202f": " ",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
    "_": " ",
}

_FALLBACK_REPORTER = re.compile(
    r"\b(?P<volume>\d{1,4})\s+"
    r"(?P<reporter>U\.S\.|S\.\s*Ct\.|L\.\s*Ed\.(?:\s*2d)?|"
    r"F\.(?:2d|3d|4th|Supp\.(?:\s*[23]d)?)?|"
    r"Mich\.(?:\s*App\.)?|N\.W\.(?:2d)?|"
    r"A\.(?:2d|3d)|P\.(?:2d|3d)|S\.E\.(?:2d)?|S\.W\.(?:2d)?)\s+"
    r"(?P<page>\d{1,5})"
    r"(?:\s*\((?P<paren>[^()\r\n]{2,40})\))?"
)
_CASE_NAME_PREFIX = re.compile(
    r"([A-Z][A-Za-z0-9'’.-]+(?:\s+(?:of|the|for|in|re|ex|rel\.|&|[A-Z][A-Za-z0-9'’.-]+)){0,6}\s+v\.\s+"
    r"[A-Z][A-Za-z0-9'’.-]+(?:\s+(?:of|the|for|in|&|[A-Z][A-Za-z0-9'’.-]+)){0,6}),?\s*$"
)
_STATUTE_OR_RULE = re.compile(
    r"\b(?:(?:MCL|M\.C\.L\.A?\.|MCR|M\.C\.R\.|MRE|M\.R\.E\.)\s+\d+(?:\.\d+[A-Za-z0-9().-]*)?|"
    r"\d{1,3}\s+U\.S\.C\.?\s*§+\s*\d+[A-Za-z0-9().-]*|"
    r"\d{1,3}\s+C\.F\.R\.?\s*§+\s*\d+(?:\.\d+)?[A-Za-z0-9().-]*)"
)
_PARTIAL_CASE = re.compile(
    r"\b([A-Z][A-Za-z0-9'’.-]+(?:\s+[A-Z][A-Za-z0-9'’.-]+){0,3}\s+v\.\s+"
    r"[A-Z][A-Za-z0-9'’.-]+(?:\s+[A-Z][A-Za-z0-9'’.-]+){0,3})\b"
)
_YEAR_RE = re.compile(r"\b((?:17|18|19|20)\d{2})\b")


def clean_with_offset_map(native_text: str) -> tuple[str, list[tuple[int, int]]]:
    """Normalize text for citation parsing while retaining exact (orig_start, orig_end) map."""
    cleaned_chars: list[str] = []
    offset_map: list[tuple[int, int]] = []
    i = 0
    n = len(native_text)
    pending_space_start: int | None = None
    pending_space_end: int | None = None

    while i < n:
        ch = native_text[i]
        # Skip markdown fence markers without discarding inside text; treat as boundary space.
        if ch in "`~":
            j = i
            while j < n and native_text[j] == ch:
                j += 1
            if j - i >= 3:
                if cleaned_chars and pending_space_start is None:
                    pending_space_start, pending_space_end = i, j
                elif pending_space_start is not None:
                    pending_space_end = j
                i = j
                continue
        if ch.isspace() or ch in "\u00a0\u2007\u202f":
            j = i + 1
            while j < n and (native_text[j].isspace() or native_text[j] in "\u00a0\u2007\u202f"):
                j += 1
            if cleaned_chars:
                if pending_space_start is None:
                    pending_space_start, pending_space_end = i, j
                else:
                    pending_space_end = j
            i = j
            continue
        if pending_space_start is not None:
            cleaned_chars.append(" ")
            offset_map.append((pending_space_start, pending_space_end or pending_space_start + 1))
            pending_space_start = None
            pending_space_end = None
        mapped = _CHAR_SUB.get(ch, ch)
        cleaned_chars.append(mapped)
        offset_map.append((i, i + 1))
        i += 1

    return "".join(cleaned_chars), offset_map


def _map_cleaned_span(
    c_start: int,
    c_end: int,
    offset_map: Sequence[tuple[int, int]],
    native_text: str,
) -> tuple[int, int] | None:
    if not (0 <= c_start < c_end <= len(offset_map)):
        return None
    orig_start = offset_map[c_start][0]
    orig_end = offset_map[c_end - 1][1]
    if not (0 <= orig_start < orig_end <= len(native_text)):
        return None
    slice_text = native_text[orig_start:orig_end]
    lead = len(slice_text) - len(slice_text.lstrip())
    trail = len(slice_text) - len(slice_text.rstrip())
    orig_start += lead
    orig_end -= trail
    if orig_start >= orig_end:
        return None
    return orig_start, orig_end


def _inside_allowed(start: int, end: int, allowed_ranges: Sequence[tuple[int, int]] | None) -> bool:
    if allowed_ranges is None:
        return True
    return any(lo <= start and end <= hi for lo, hi in allowed_ranges)


def _overlaps(start: int, end: int, seen: Sequence[tuple[int, int]]) -> bool:
    return any(not (end <= s or start >= e) for s, e in seen)


def _eyecite_items(cleaned: str):
    try:
        from eyecite import get_citations
    except ImportError:
        return None, "deterministic_fallback"
    return get_citations(cleaned), "eyecite"


def _extend_with_case_name(native_text: str, local_start: int) -> int:
    prefix = native_text[max(0, local_start - 160):local_start]
    match = _CASE_NAME_PREFIX.search(prefix)
    if match:
        return max(0, local_start - 160) + match.start(1)
    return local_start


def extract_legal_citations(
    native_text: str,
    *,
    base_offset: int = 0,
    source_role: str = "unknown",
    turn_id: str = "",
    conversation_id: str = "",
    field_pointer: str = "",
    allowed_ranges: Sequence[tuple[int, int]] | None = None,
    use_eyecite: bool = True,
) -> list[dict[str, Any]]:
    """Extract legal citations with exact reopened native offsets and unverified status."""
    cleaned, offset_map = clean_with_offset_map(native_text)
    results: list[dict[str, Any]] = []
    occupied: list[tuple[int, int]] = []

    eyecite_found, backend = _eyecite_items(cleaned) if use_eyecite else (None, "deterministic_fallback")

    if eyecite_found is not None:
        for item in eyecite_found:
            groups = getattr(item, "groups", {}) or {}
            meta = getattr(item, "metadata", None)
            reporter = groups.get("reporter")
            volume = groups.get("volume")
            page = groups.get("page")
            year = getattr(meta, "year", None) if meta is not None else None
            court = getattr(meta, "court", None) if meta is not None else None
            raw_matched = str(getattr(item, "matched_text", lambda: "")() if callable(getattr(item, "matched_text", None)) else (getattr(item, "matched_text", None) or str(item)))
            try:
                normalized = str(item.corrected_citation())
            except Exception:
                normalized = raw_matched
            span = item.span() if callable(getattr(item, "span", None)) else None
            mapped: tuple[int, int] | None = None
            parse_status = "parsed_unverified" if reporter else "unresolved"
            if isinstance(span, tuple) and len(span) == 2 and all(type(x) is int for x in span):
                mapped = _map_cleaned_span(span[0], span[1], offset_map, native_text)
            if mapped is None:
                # Try exact unique match on cleaned text only; abstain on ambiguity.
                hits = [m.span() for m in re.finditer(re.escape(raw_matched), cleaned)] if raw_matched else []
                if len(hits) == 1:
                    mapped = _map_cleaned_span(hits[0][0], hits[0][1], offset_map, native_text)
                else:
                    parse_status = "ambiguous_span"
            if mapped is not None:
                local_start, local_end = mapped
                local_start = _extend_with_case_name(native_text, local_start)
                if not _inside_allowed(local_start, local_end, allowed_ranges):
                    continue
                if _overlaps(local_start, local_end, occupied):
                    continue
                occupied.append((local_start, local_end))
                as_written = native_text[local_start:local_end]
                results.append({
                    "citation_as_written": as_written,
                    "normalized": normalized,
                    "reporter": str(reporter) if reporter else None,
                    "volume": str(volume) if volume else None,
                    "page": str(page) if page else None,
                    "year": str(year) if year else None,
                    "court": str(court) if court else None,
                    "validated": bool(reporter),
                    "known_reporter": bool(reporter),
                    "is_citator_verified": False,
                    "court_safe": False,
                    "verification_status": "unverified",
                    "parse_status": parse_status,
                    "parser_backend": backend,
                    "source_role": source_role,
                    "conversation_id": conversation_id,
                    "turn_id": turn_id,
                    "field_pointer": field_pointer,
                    "local_start": local_start,
                    "local_end": local_end,
                    "start": base_offset + local_start,
                    "end": base_offset + local_end,
                })
            else:
                results.append({
                    "citation_as_written": raw_matched,
                    "normalized": normalized,
                    "reporter": str(reporter) if reporter else None,
                    "volume": str(volume) if volume else None,
                    "page": str(page) if page else None,
                    "year": str(year) if year else None,
                    "court": str(court) if court else None,
                    "validated": False,
                    "known_reporter": bool(reporter),
                    "is_citator_verified": False,
                    "court_safe": False,
                    "verification_status": "unverified",
                    "parse_status": "ambiguous_span",
                    "parser_backend": backend,
                    "source_role": source_role,
                    "conversation_id": conversation_id,
                    "turn_id": turn_id,
                    "field_pointer": field_pointer,
                    "local_start": None,
                    "local_end": None,
                    "start": None,
                    "end": None,
                })
    else:
        for match in _FALLBACK_REPORTER.finditer(cleaned):
            mapped = _map_cleaned_span(match.start(), match.end(), offset_map, native_text)
            if mapped is None:
                continue
            local_start, local_end = _extend_with_case_name(native_text, mapped[0]), mapped[1]
            if not _inside_allowed(local_start, local_end, allowed_ranges) or _overlaps(local_start, local_end, occupied):
                continue
            occupied.append((local_start, local_end))
            paren = match.group("paren") or ""
            ym = _YEAR_RE.search(paren)
            as_written = native_text[local_start:local_end]
            results.append({
                "citation_as_written": as_written,
                "normalized": f"{match.group('volume')} {match.group('reporter')} {match.group('page')}",
                "reporter": match.group("reporter"),
                "volume": match.group("volume"),
                "page": match.group("page"),
                "year": ym.group(1) if ym else None,
                "court": None,
                "validated": True,
                "known_reporter": True,
                "is_citator_verified": False,
                "court_safe": False,
                "verification_status": "unverified",
                "parse_status": "parsed_unverified",
                "parser_backend": backend,
                "source_role": source_role,
                "conversation_id": conversation_id,
                "turn_id": turn_id,
                "field_pointer": field_pointer,
                "local_start": local_start,
                "local_end": local_end,
                "start": base_offset + local_start,
                "end": base_offset + local_end,
            })

    # Supplemental non-overlapping Michigan statutory/rule & partial case mentions (always unverified/unresolved).
    for pattern, parse_status in ((_STATUTE_OR_RULE, "unresolved_statute_or_rule"), (_PARTIAL_CASE, "unresolved")):
        for match in pattern.finditer(cleaned):
            mapped = _map_cleaned_span(match.start(), match.end(), offset_map, native_text)
            if mapped is None:
                continue
            local_start, local_end = mapped
            if not _inside_allowed(local_start, local_end, allowed_ranges) or _overlaps(local_start, local_end, occupied):
                continue
            occupied.append((local_start, local_end))
            as_written = native_text[local_start:local_end]
            results.append({
                "citation_as_written": as_written,
                "normalized": match.group(0),
                "reporter": None,
                "volume": None,
                "page": None,
                "year": None,
                "court": None,
                "validated": False,
                "known_reporter": False,
                "is_citator_verified": False,
                "court_safe": False,
                "verification_status": "unverified",
                "parse_status": parse_status,
                "parser_backend": backend,
                "source_role": source_role,
                "conversation_id": conversation_id,
                "turn_id": turn_id,
                "field_pointer": field_pointer,
                "local_start": local_start,
                "local_end": local_end,
                "start": base_offset + local_start,
                "end": base_offset + local_end,
            })

    results.sort(key=lambda item: (item["local_start"] if item["local_start"] is not None else 10**9))
    return results
