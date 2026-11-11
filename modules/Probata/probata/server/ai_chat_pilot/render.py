"""Pure text logic of the pilot: turn headers, long-turn splitting, span packing, chunk ids, header read-back.

Byline: Claude Code · Opus 5.5 · 2026-11-11

Every turn is rendered with a header inside the text (plan Step 12, owner 13:53): ``[#<ordinal> · <date> · <role>]``,
with ``part k/m`` added when one turn is too long for a chunk and is cut. The Brain's document API has no per-turn
fields, so role and date reach the extractor only through this header, and the read-back finds a fact's turn by the
nearest header before its words. Rendering is deterministic (no clock, no run id): the Brain deduplicates by content
hash, so the same conversation must always render to the same bytes.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable

from server.ai_chat_pilot.models import Segment, Turn

SEP = " · "
JOIN = "\n\n"  # between segments inside one chunk
THINKING_ROLES = frozenset({"thinking", "reasoning"})
THINKING_TYPES = frozenset({"thoughts", "thinking", "reasoning", "reasoning_recap"})
HEADER_RE = re.compile(
    r"\[#(?P<ordinal>\d+)(?: part (?P<part>\d+)/(?P<parts>\d+))?(?: · (?P<date>[^·\]]+?))? · (?P<role>[A-Za-z_\-]+)\]"
)


def is_thinking(turn: Turn) -> bool:
    """True for model thinking, which is never sent to the Brain (pack rule: thinking is not a fact)."""
    return turn.role.lower() in THINKING_ROLES or (turn.content_type or "").lower() in THINKING_TYPES


def header_date(at: str | None) -> str | None:
    """``YYYY-MM-DD HH:MM`` from an ISO timestamp, ``YYYY-MM-DD`` from a bare date, None when absent or unreadable."""
    if not at:
        return None
    match = re.match(r"^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}))?", at.strip())
    if not match:
        return None
    return match.group(1) + (" " + match.group(2) if match.group(2) else "")


def header(turn: Turn, part: int = 1, parts: int = 1) -> str:
    """The in-text header of one turn (or one part of it); the date is left out when the export has none."""
    label = f"#{turn.ordinal}" + (f" part {part}/{parts}" if parts > 1 else "")
    date = header_date(turn.at)
    return "[" + SEP.join([label] + ([date] if date else []) + [turn.role]) + "]"


def split_text(text: str, limit: int) -> list[str]:
    """Cut ``text`` into pieces of at most ``limit`` characters, preferring paragraph, then line, then word breaks."""
    if limit <= 0:
        raise ValueError("limit must be positive")
    pieces: list[str] = []
    rest = text
    while len(rest) > limit:
        window = rest[:limit]
        cut = -1
        for sep in ("\n\n", "\n", " "):
            at = window.rfind(sep)
            if at > limit // 2:
                cut = at + len(sep)
                break
        if cut <= 0:
            cut = limit
        pieces.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    if rest or not pieces:
        pieces.append(rest)
    return pieces


def segments_for(turns: Iterable[Turn], max_chars: int) -> list[Segment]:
    """One rendered segment per turn; a turn whose rendering exceeds ``max_chars`` becomes several parts, each with
    its own header naming the same turn. Thinking turns are not passed here (the caller omits them)."""
    out: list[Segment] = []
    for turn in turns:
        whole = header(turn) + "\n" + turn.text
        if len(whole) <= max_chars:
            out.append(Segment(turn.turn_id, turn.ordinal, turn.role, turn.at, 1, 1, whole))
            continue
        # Room for the longest header this turn can get ("part 99/99" bounds it).
        room = max_chars - len(header(turn, 99, 99)) - 1
        bodies = split_text(turn.text, room)
        for k, body in enumerate(bodies, start=1):
            text = header(turn, k, len(bodies)) + "\n" + body
            out.append(Segment(turn.turn_id, turn.ordinal, turn.role, turn.at, k, len(bodies), text))
    return out


def check_spans(spans: list[list[int]], count: int) -> list[tuple[int, int]]:
    """Validate Chonkie's spans with overlap 0: contiguous, in order, covering segments 0..count-1 exactly once."""
    out: list[tuple[int, int]] = []
    expected = 0
    for span in spans:
        first, last = int(span[0]), int(span[1])
        if first != expected or last < first:
            raise ValueError(f"chunker spans are not a partition: got {span}, expected to start at {expected}")
        out.append((first, last))
        expected = last + 1
    if expected != count:
        raise ValueError(f"chunker spans cover {expected} of {count} segments")
    return out


def span_chars(segments: list[Segment], first: int, last: int) -> int:
    """Length of the chunk text that segments ``first..last`` make when joined."""
    return sum(len(segments[i].text) for i in range(first, last + 1)) + len(JOIN) * (last - first)


def pack_spans(spans: list[tuple[int, int]], segments: list[Segment], pack_chars: int) -> list[tuple[int, int]]:
    """Merge consecutive Chonkie spans while the joined text stays within ``pack_chars``; cuts only fall on Chonkie
    boundaries. ``pack_chars <= 0`` keeps Chonkie's spans as they are."""
    if pack_chars <= 0:
        return list(spans)
    packed: list[tuple[int, int]] = []
    for first, last in spans:
        if packed and span_chars(segments, packed[-1][0], last) <= pack_chars:
            packed[-1] = (packed[-1][0], last)
        else:
            packed.append((first, last))
    return packed


def chunk_text(segments: list[Segment], first: int, last: int) -> str:
    """The chunk's text: its segments joined by a blank line."""
    return JOIN.join(segments[i].text for i in range(first, last + 1))


def chunk_id(package_id: str, ordinal: int, text: str) -> str:
    """Deterministic chunk id: package, ordinal and the first 12 hex of the text's SHA-256."""
    return f"{package_id}-c{ordinal:04d}-{hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]}"


def headers_in(text: str) -> list[tuple[int, dict[str, str | None]]]:
    """Every turn header in ``text`` with its character offset, in order."""
    return [(m.start(), m.groupdict()) for m in HEADER_RE.finditer(text)]


def turns_for_span(text: str, span: str) -> list[dict[str, str | None]]:
    """The turn header(s) a verbatim ``span`` sits under in ``text``: for each place the span occurs, the nearest
    header before it. Empty when the span is not found or no header precedes it. Duplicates are removed."""
    if not span:
        return []
    found: list[dict[str, str | None]] = []
    marks = headers_in(text)
    start = text.find(span)
    while start != -1:
        before = [h for offset, h in marks if offset <= start]
        if before and before[-1] not in found:
            found.append(before[-1])
        start = text.find(span, start + 1)
    return found
