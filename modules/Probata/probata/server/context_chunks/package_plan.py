"""One file's P2 chunk plan: conversation segments, Chonkie NeuralChunker cuts snapped to turns, and Matt's corrections.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 task S6, stages S3a segment and S3b chunk)

This module is the pure part of ``package_chunk_plan_activity`` (server/temporal/package_chunk_plan_activities.py): it
holds no network, database or model handle of its own. The model comes in as ``spans_fn`` (normally
``server.context_chunks.chunker.neural_text_spans``), the rows come in already read, and the plan goes out as a plain
JSON document that the Activity stores in the platform store and names by ``plan_ref``.

What a plan is (E1 §2b S3a/S3b, §2c P2):

- **Turns.** Every retained row with text becomes a turn, keyed by its ordinal. Rows without text (structural rows,
  empty system and tool messages) are counted, never chunked. A turn carries its role, its raw speaker identifier, the
  speaker Matt or P1 named for it, and its date with where the date came from. No turn text is stored in the plan:
  the text stays in the published generation and is read back by reference (``rebuild_chunk``; the P2 screen reads
  it through ``GET /api/review/runs/{workflow_id}/chunk-plan/text``). Since 2026-11-23 a turn also carries
  ``position``, its 0-based place in its conversation; the ordinal stays the key (``turn_positions`` covers older
  plans).
- **Conversation order.** Within a conversation, turns follow the native parent chain (each row's
  ``parent_native_ids``, else the export's own ``source_row.parent`` against ``mapping_key``), visited depth first with
  children in ordinal order. The native clocks of the 2025-12-20 ChatGPT export disagree with its parent chain in 24
  places (checked 2026-11-16), so clocks never order turns. When there is no chain, or it is incomplete or cyclic, the
  order falls back to ordinal (the parser's storage order) and the plan says so per conversation.
- **Segments.** For AI chats the conversation is the segment (E1 §2b: "conversation boundaries already exist for AI
  chats"). Matt can split, merge or move segment boundaries at P2, only inside one conversation.
- **Chunks.** Chonkie's NeuralChunker cuts each segment's text (turns joined by a blank line) through bounded
  windows. Each cut is snapped to the nearest turn edge (a cut in the first half of a turn moves to its start, a cut in
  the second half to the next turn's start), so chunks hold whole turns. A chunk above ``max_chunk_chars`` is packed
  again at turn edges; one turn longer than that is cut inside the turn at the model's own cuts, else at whitespace.
  A first plan then merges chunks shorter than ``min_chunk_chars`` (4,000) with their neighbours, because the model
  cuts every few paragraphs and snapping alone gives about one chunk per turn. Every segment start is a chunk start;
  a chunk never crosses a segment. Matt's own boundary corrections are never merged away.
- **Identity.** A segment ID hashes the generation, the conversation and its turn range; a chunk ID hashes the
  generation, the segment, the chunker recipe and the chunk's turn range (E1 §2b S3b). An unchanged chunk keeps its
  ID across plan revisions.

P2 correction grammar. E1 §2c and the review API fix the kinds and scopes; the targets and values are defined here.
A correction that does not fit is not applied: it is listed in the plan's ``corrections.refused`` with the reason,
the plan revision still advances, and P2 waits again with the refusal visible in the stored plan.

=================  ==========  ===============================  ==================================================
kind               scope       target                           value
=================  ==========  ===============================  ==================================================
chunk_boundary     item        ``chunk:<chunk_id>``             ``{"split_before": "turn:<ordinal>"}``,
                                                                ``{"merge_next": true}`` or
                                                                ``{"end_after": "turn:<ordinal>"}``
segment_boundary   item        ``segment:<segment_id>``         the same three forms, inside one conversation
speaker            item        ``turn:<ordinal>``               the named person (a string, or ``{"person": ...}``)
speaker            identifier  the raw identifier               the named person; every turn from that identifier
occurred_at        item        ``turn:<ordinal>`` or            an ISO 8601 time with offset, or
                               ``chunk:<chunk_id>``             ``{"value": <iso or null>, "precision": <text>}``
occurred_at        file        the file key                     the same; fills every turn that has no date
route_label        item        ``conversation:<id>``            ``"keep"`` or ``"leave_behind"``
created_work       item        the created work's ID            any object; recorded as given (created works are
                                                                not in this plan, so the target cannot be checked)
=================  ==========  ===============================  ==================================================

Relevance marks take ``chunk:``, ``segment:`` or ``conversation:`` targets, or the file key. An assistant turn is
never credited to a person (WORK-PRODUCTS.md P3 rule, applied here as well): such speaker corrections are refused.
A boundary correction that would leave a chunk above ``max_chunk_chars`` is refused.
"""

from __future__ import annotations

import bisect
import copy
import hashlib
import itertools
import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

CONTRACT = "package-chunk-plan/v1"
# E1 §2b S3b: "chunks of 16,000 characters or fewer"; each chunk later becomes one Brain document (E1 §2h).
MAX_CHUNK_CHARS = 16000
# A first plan merges chunks below this size (merge_small). Claude's default, 2026-11-16, for Matt to veto; B6 tunes it.
MIN_CHUNK_CHARS = 4000
SEGMENTER = "conversation-v1"
SEPARATOR = "\n\n"
ORDER_TREE = "native-parent-chain"
ORDER_ORDINAL = "ordinal"
ROUTE_LABELS = frozenset({"keep", "leave_behind"})
RELEVANCE = frozenset({"relevant", "irrelevant", "unmarked"})
ASSISTANT_ROLES = frozenset({"assistant"})

SpansFn = Callable[[str], list[tuple[int, int]]]
Beat = Callable[[str], None]


class PlanInputError(ValueError):
    """The rows or the stored plan cannot make a plan; the message names what is wrong. Never retried."""


def canonical(value: Any) -> str:
    """Deterministic JSON for hashing: sorted keys, no spaces, Unicode kept. Inputs: JSON value. Effects: none."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value: Any) -> str:
    """SHA-256 of ``canonical(value)``; used for plan, segment and chunk identity, never as custody. Effects: none."""
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def parse_time(value: Any) -> datetime | None:
    """Parse an ISO 8601 time that carries an offset; anything else (naive, epoch, text) gives None. Effects: none."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


# --------------------------------------------------------------------------------------------- turns from rows
@dataclass(frozen=True)
class RowText:
    """One text turn read from a published row: what the plan keeps, plus the text it never stores."""

    turn: dict[str, Any]
    text: str


def _fields(row: dict[str, Any]) -> dict[str, Any]:
    native = row.get("native") or {}
    fields = native.get("fields") if isinstance(native, dict) else None
    return fields if isinstance(fields, dict) else {}


def _metadata(row: dict[str, Any]) -> dict[str, Any]:
    locator = row.get("locator") or {}
    metadata = locator.get("native_metadata") if isinstance(locator, dict) else None
    return metadata if isinstance(metadata, dict) else {}


def conversation_of(row: dict[str, Any]) -> str | None:
    """The native conversation identity of a row (native field, else the locator's metadata), or None."""
    value = _fields(row).get("conversation_id") or _metadata(row).get("conversation_id")
    return value if isinstance(value, str) and value else None


def _base_time(row: dict[str, Any]) -> tuple[str | None, str]:
    """The row's own date and where it came from: occurred_at, else raw_time, else nothing (never invented)."""
    if row.get("occurred_at") is not None:
        return str(row["occurred_at"]), "row occurred_at (parser)"
    if row.get("raw_time") is not None:
        return str(row["raw_time"]), "row raw_time (native value, not normalised)"
    return None, "no date in the row"


def _parent_key(row: dict[str, Any], by_mapping: dict[str, str]) -> str | None:
    parents = row.get("parent_native_ids") or []
    if parents:
        return str(parents[0])
    source_row = _metadata(row).get("source_row")
    parent = source_row.get("parent") if isinstance(source_row, dict) else None
    if isinstance(parent, str) and parent in by_mapping:
        return by_mapping[parent]
    return None


def conversation_order(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], str]:
    """Order one conversation's rows along the native parent chain, depth first, children by ordinal.

    Inputs: every row of one conversation (with or without text). Outputs: the ordered rows and the method used,
    ``native-parent-chain`` or, when there is no chain or it does not reach every row exactly once, ``ordinal`` (the
    parser's storage order). Effects: none.
    """
    by_native = {str(r["native_id"]): r for r in rows}
    by_mapping = {
        str(m): str(r["native_id"]) for r in rows if isinstance((m := _metadata(r).get("mapping_key")), str) and m
    }
    children: dict[str | None, list[dict[str, Any]]] = {}
    for row in rows:
        parent = _parent_key(row, by_mapping)
        if parent is not None and parent not in by_native:
            parent = None
        children.setdefault(parent, []).append(row)
    has_chain = any(key is not None for key in children)
    ordered: list[dict[str, Any]] = []
    seen: set[str] = set()
    stack = sorted(children.get(None, []), key=lambda r: r["ordinal"], reverse=True)
    while stack and has_chain:
        row = stack.pop()
        key = str(row["native_id"])
        if key in seen:
            break
        seen.add(key)
        ordered.append(row)
        stack.extend(sorted(children.get(key, []), key=lambda r: r["ordinal"], reverse=True))
    if has_chain and len(ordered) == len(rows) and len(seen) == len(rows):
        return ordered, ORDER_TREE
    return sorted(rows, key=lambda r: r["ordinal"]), ORDER_ORDINAL


def turns_from_rows(rows: Iterable[dict[str, Any]]) -> tuple[list[RowText], dict[str, Any]]:
    """Turn published rows into ordered text turns, grouped by conversation in order of first appearance.

    Inputs: the generation's rows (ContextRecord JSON). Outputs: the text turns (conversation-grouped, each group in
    conversation order) and counts ``{rows, text_turns, skipped_without_text, conversations, order}``. Effects: none.
    Raises PlanInputError when a row with text has no native conversation identity (the parser adapter must supply
    it; the plan never guesses a grouping) or when two rows share an ordinal.
    """
    groups: dict[str, list[dict[str, Any]]] = {}
    total, skipped, ordinals = 0, 0, set()
    for row in rows:
        total += 1
        if row["ordinal"] in ordinals:
            raise PlanInputError(f"two rows share ordinal {row['ordinal']}")
        ordinals.add(row["ordinal"])
        conversation = conversation_of(row)
        text = row.get("content")
        if conversation is None:
            if isinstance(text, str) and text:
                raise PlanInputError(
                    f"row {row['ordinal']} has text but no native conversation identity; extend its parser adapter"
                )
            skipped += 1
            continue
        groups.setdefault(conversation, []).append(row)
    out: list[RowText] = []
    orders: dict[str, str] = {}
    for conversation, members in groups.items():
        ordered, method = conversation_order(members)
        orders[conversation] = method
        position = 0
        for row in ordered:
            text = row.get("content")
            if not isinstance(text, str) or not text:
                skipped += 1
                continue
            fields = _fields(row)
            raw = fields.get("speaker") or fields.get("sender_name") or fields.get("author_name") or row.get("role")
            occurred, source = _base_time(row)
            out.append(
                RowText(
                    turn={
                        "ordinal": row["ordinal"],
                        # 0-based place in the conversation after ordering (text turns only). Shown to Matt;
                        # ``ordinal`` (the parser's storage order) stays the key every correction targets.
                        "position": position,
                        "conversation_id": conversation,
                        "message_id": str(
                            fields.get("message_id") or _metadata(row).get("mapping_key") or row["native_id"]
                        ),
                        "native_id": str(row["native_id"]),
                        "role": row.get("role") or fields.get("source_role") or "unknown",
                        "raw_speaker": str(raw) if raw else "unknown",
                        "base_occurred_at": occurred,
                        "base_time_source": source,
                        "branch_id": row.get("branch_id"),
                        "chars": len(text),
                    },
                    text=text,
                )
            )
            position += 1
    counts = {
        "rows": total,
        "text_turns": len(out),
        "skipped_without_text": skipped,
        "conversations": len(groups),
        "order": orders,
    }
    return out, counts


# --------------------------------------------------------------------------------------------- reading a plan back
# Byline: Claude Code · Opus 5.5 · 2026-11-23 (task p2text: P2 shows conversation positions and real chunk text).
def turn_positions(turns: Iterable[dict[str, Any]]) -> dict[int, int]:
    """Each turn's 0-based place in its conversation, keyed by ordinal.

    Inputs: a stored plan's ``turns`` (conversation-grouped, each group in conversation order). Output: ordinal ->
    position. Effects: none. A plan written since 2026-11-23 stores ``position`` on every turn and that value is used;
    an older plan has none, and the position is the turn's index among its conversation's turns in the plan's own
    order, which is the same number (segment corrections never reorder turns).
    """
    turns = list(turns)
    if turns and all(isinstance(t.get("position"), int) for t in turns):
        return {t["ordinal"]: t["position"] for t in turns}
    counters: dict[str, int] = {}
    out: dict[int, int] = {}
    for turn in turns:
        conversation = turn["conversation_id"]
        out[turn["ordinal"]] = counters.get(conversation, 0)
        counters[conversation] = out[turn["ordinal"]] + 1
    return out


def rebuild_chunk(chunk: dict[str, Any], texts: dict[int, str]) -> tuple[str, list[dict[str, int]]]:
    """Rebuild one chunk's exact text from its turns' text, the way the plan measured it, and where each piece sits.

    Inputs: a stored plan chunk (``turn_ordinals``, ``start_offset``, ``end_offset``, ``chars``) and the text of at
    least its turns, keyed by ordinal (the published generation's ``content``). ``start_offset`` is a code-point
    offset inside the chunk's first turn and ``end_offset`` one inside its last turn (exclusive); every turn between
    them is whole. The pieces are joined by ``SEPARATOR``. Output: the text and one piece per turn,
    ``{ordinal, turn_start, turn_end, chunk_start, chunk_end}`` (half-open code-point offsets in the turn and in the
    chunk text; the separators belong to no turn). Effects: none. Raises PlanInputError when a turn's text is
    missing, an offset runs outside its turn, or the text is not ``chars`` long (the generation changed under the plan).
    """
    ordinals = chunk["turn_ordinals"]
    parts: list[str] = []
    pieces: list[dict[str, int]] = []
    cursor = 0
    for i, ordinal in enumerate(ordinals):
        text = texts.get(ordinal)
        if not isinstance(text, str):
            raise PlanInputError(f"chunk {chunk['chunk_id']}: no text for turn {ordinal}")
        lo = chunk["start_offset"] if i == 0 else 0
        hi = chunk["end_offset"] if i == len(ordinals) - 1 else len(text)
        if not 0 <= lo < hi <= len(text):
            raise PlanInputError(f"chunk {chunk['chunk_id']}: offsets {lo}..{hi} run outside turn {ordinal}")
        parts.append(text[lo:hi])
        pieces.append(
            {"ordinal": ordinal, "turn_start": lo, "turn_end": hi, "chunk_start": cursor, "chunk_end": cursor + hi - lo}
        )
        cursor += hi - lo + len(SEPARATOR)
    joined = SEPARATOR.join(parts)
    if not ordinals or len(joined) != chunk["chars"]:
        raise PlanInputError(
            f"chunk {chunk['chunk_id']}: rebuilt {len(joined)} characters, the plan recorded {chunk['chars']}"
        )
    return joined, pieces


# --------------------------------------------------------------------------------------------- the plan state
class PlanState:
    """A plan being built or corrected: turns, segments and chunk starts, plus Matt's overrides.

    Positions are ``(turn index, character offset in that turn)`` over the plan's ordered turn list; offset 0 is a
    turn's start. Segments are inclusive turn-index ranges inside one conversation. Every segment start is a chunk
    start. Inputs: the identity pieces that feed segment and chunk IDs. Effects: none (pure, in memory).
    """

    def __init__(self, turns: list[dict[str, Any]], identity: list[str], recipe: str, max_chars: int):
        self.turns = turns
        self.identity = identity
        self.recipe = recipe
        self.max_chars = max_chars
        self.index = {t["ordinal"]: i for i, t in enumerate(turns)}
        self.segments: list[list[int]] = []
        self.starts: set[tuple[int, int]] = set()
        self.overrides: dict[str, Any] = {
            "speaker_items": {},
            "speaker_identifiers": {},
            "occurred_items": {},
            "occurred_fill": None,
            "route_labels": {},
            "created_works": {},
            "relevance": {},
        }
        self.p1: dict[str, Any] = {"decision_id": "", "device_timezone": None, "identifier_people": {}}

    # ----- geometry
    def seg_end(self, seg: int) -> tuple[int, int]:
        """The position just after a segment: the start of the turn after its last turn."""
        return (self.segments[seg][1] + 1, 0)

    def chunk_ranges(self) -> list[tuple[int, tuple[int, int], tuple[int, int]]]:
        """Every chunk as (segment, start position, end position exclusive), in plan order."""
        out = []
        ordered = sorted(self.starts)
        for seg, (first, last) in enumerate(self.segments):
            begin = bisect.bisect_left(ordered, (first, 0))
            finish = bisect.bisect_left(ordered, (last + 1, 0))
            inner = ordered[begin:finish]
            for k, start in enumerate(inner):
                end = inner[k + 1] if k + 1 < len(inner) else (last + 1, 0)
                out.append((seg, start, end))
        return out

    def pieces(self, start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int, int]]:
        """The (turn index, from, to) character pieces a range covers."""
        out = []
        index, offset = start
        while (index, offset) < end and index < len(self.turns):
            stop = end[1] if index == end[0] else self.turns[index]["chars"]
            if stop > offset:
                out.append((index, offset, stop))
            index, offset = index + 1, 0
        return out

    def size(self, start: tuple[int, int], end: tuple[int, int]) -> int:
        """Characters of a range's text as rendered: its pieces joined by a blank line."""
        parts = self.pieces(start, end)
        return sum(b - a for _, a, b in parts) + len(SEPARATOR) * max(0, len(parts) - 1)

    def oversize(self) -> list[tuple[tuple[int, int], int]]:
        """Chunks whose text is longer than the plan's maximum, as (start, size)."""
        return [(s, n) for _, s, e in self.chunk_ranges() if (n := self.size(s, e)) > self.max_chars]

    # ----- ids
    def segment_id(self, seg: int) -> str:
        first, last = self.segments[seg]
        key = [
            *self.identity,
            self.turns[first]["conversation_id"],
            self.turns[first]["ordinal"],
            self.turns[last]["ordinal"],
        ]
        return "seg_" + digest(key)[:32]

    def chunk_id(self, seg: int, start: tuple[int, int], end: tuple[int, int]) -> str:
        first_index, start_offset, last_index, end_offset = self._edges(start, end)
        key = [
            *self.identity,
            self.segment_id(seg),
            self.recipe,
            self.turns[first_index]["ordinal"],
            start_offset,
            self.turns[last_index]["ordinal"],
            end_offset,
        ]
        return "chk_" + digest(key)[:32]

    def _edges(self, start: tuple[int, int], end: tuple[int, int]) -> tuple[int, int, int, int]:
        parts = self.pieces(start, end)
        return parts[0][0], parts[0][1], parts[-1][0], parts[-1][2]

    # ----- effective labels
    def speaker(self, turn: dict[str, Any]) -> tuple[str | None, str]:
        """The turn's named speaker and where the name came from; ``unresolved: <raw id>`` when nobody named it."""
        item = self.overrides["speaker_items"].get(str(turn["ordinal"]))
        if item:
            return item["person"], f"P2 decision {item['decision_id']} (this turn)"
        ident = self.overrides["speaker_identifiers"].get(turn["raw_speaker"])
        if ident:
            return ident["person"], f"P2 decision {ident['decision_id']} (every turn from {turn['raw_speaker']})"
        person = self.p1["identifier_people"].get(turn["raw_speaker"])
        if person:
            return person, f"P1 decision {self.p1['decision_id']} (identifier_person)"
        return None, f"unresolved: {turn['raw_speaker']}"

    def occurred(self, turn: dict[str, Any]) -> tuple[str | None, str | None, str]:
        """The turn's date, its precision when Matt gave one, and where it came from."""
        item = self.overrides["occurred_items"].get(str(turn["ordinal"]))
        if item:
            return item["value"], item.get("precision"), f"P2 decision {item['decision_id']} (item)"
        if turn["base_occurred_at"] is not None:
            return turn["base_occurred_at"], None, turn["base_time_source"]
        fill = self.overrides["occurred_fill"]
        if fill:
            return (
                fill["value"],
                fill.get("precision"),
                f"P2 decision {fill['decision_id']} (file, fills missing dates)",
            )
        return None, None, turn["base_time_source"]

    # ----- the stored document
    def document(self) -> dict[str, Any]:
        """The plan's turns, segments and chunks as stored, with the speaker and dates on each chunk (P2)."""
        turns = []
        for turn in self.turns:
            speaker, speaker_source = self.speaker(turn)
            occurred, precision, time_source = self.occurred(turn)
            turns.append(
                {
                    **turn,
                    "speaker": speaker,
                    "speaker_source": speaker_source,
                    "occurred_at": occurred,
                    "occurred_precision": precision,
                    "time_source": time_source,
                }
            )
        segments = []
        for seg, (first, last) in enumerate(self.segments):
            conversation = self.turns[first]["conversation_id"]
            segments.append(
                {
                    "segment_id": self.segment_id(seg),
                    "conversation_id": conversation,
                    "first_ordinal": self.turns[first]["ordinal"],
                    "last_ordinal": self.turns[last]["ordinal"],
                    "turn_count": last - first + 1,
                    "route_label": self.overrides["route_labels"].get(conversation),
                }
            )
        chunks = []
        for number, (seg, start, end) in enumerate(self.chunk_ranges()):
            first_index, start_offset, last_index, end_offset = self._edges(start, end)
            members = [turns[i] for i in range(first_index, last_index + 1)]
            times = [(parse_time(t["occurred_at"]), t["occurred_at"]) for t in members]
            known = sorted((p, raw) for p, raw in times if p is not None)
            speakers: list[str] = []
            for t in members:
                label = t["speaker"] or t["speaker_source"]
                if label not in speakers:
                    speakers.append(label)
            chunks.append(
                {
                    "chunk_id": self.chunk_id(seg, start, end),
                    "index": number,
                    "segment_id": self.segment_id(seg),
                    "conversation_id": self.turns[first_index]["conversation_id"],
                    "first_ordinal": self.turns[first_index]["ordinal"],
                    "start_offset": start_offset,
                    "last_ordinal": self.turns[last_index]["ordinal"],
                    "end_offset": end_offset,
                    "turn_ordinals": [t["ordinal"] for t in members],
                    "chars": self.size(start, end),
                    "speakers": speakers,
                    "roles": sorted({t["role"] for t in members}),
                    "occurred_from": known[0][1] if known else None,
                    "occurred_to": known[-1][1] if known else None,
                    "turns_without_date": sum(1 for p, _ in times if p is None),
                }
            )
        return {
            "turns": turns,
            "segments": segments,
            "chunk_starts": [[self.turns[i]["ordinal"], off] for i, off in sorted(self.starts)],
            "chunks": chunks,
            "overrides": copy.deepcopy(self.overrides),
            "p1": copy.deepcopy(self.p1),
        }

    @classmethod
    def from_document(cls, plan: dict[str, Any], identity: list[str], recipe: str, max_chars: int) -> PlanState:
        """Rebuild the state of a stored plan so a P2 decision can be applied to it. Effects: none.

        Raises PlanInputError when the stored plan is not a ``package-chunk-plan/v1`` document or names turns,
        segments or chunk starts it does not hold.
        """
        if plan.get("contract") != CONTRACT:
            raise PlanInputError(f"stored plan is not a {CONTRACT} document")
        keep = (
            "ordinal", "conversation_id", "message_id", "native_id", "role", "raw_speaker",
            "base_occurred_at", "base_time_source", "branch_id", "chars",
        )  # fmt: skip
        # ``position`` came in on 2026-11-23. A plan stored before then has none and is rebuilt without it, so its
        # re-rendered document stays byte-identical (brain_handoff checks that); readers use ``turn_positions``.
        if plan["turns"] and all("position" in t for t in plan["turns"]):
            keep = (*keep, "position")
        turns = [{k: t[k] for k in keep} for t in plan["turns"]]
        state = cls(turns, identity, recipe, max_chars)
        try:
            state.segments = [
                [state.index[s["first_ordinal"]], state.index[s["last_ordinal"]]] for s in plan["segments"]
            ]
            state.starts = {(state.index[o], off) for o, off in plan["chunk_starts"]}
        except KeyError as missing:
            raise PlanInputError(f"stored plan names ordinal {missing} that it does not hold") from None
        state.overrides = copy.deepcopy(plan["overrides"])
        state.p1 = copy.deepcopy(plan["p1"])
        return state


# --------------------------------------------------------------------------------------------- neural chunking
def _snap(cut: int, starts: list[int], ends: list[int]) -> int:
    """Turn index a joined-text cut moves to: the cut turn's start in its first half, else the next turn's start."""
    index = max(0, bisect.bisect_right(starts, cut) - 1)
    if cut >= ends[index]:  # inside the separator after the turn
        return index + 1
    return index if cut - starts[index] <= (ends[index] - starts[index]) / 2 else index + 1


def _split_long_turn(text_len: int, inner: list[int], text: str, max_chars: int) -> list[int]:
    """Offsets inside one long turn where chunks start (besides 0): the model's cuts first, else whitespace."""
    out, position = [], 0
    while text_len - position > max_chars:
        limit = position + max_chars
        candidates = [c for c in inner if position < c <= limit]
        if candidates:
            cut = candidates[-1]
        else:
            space = max(
                text.rfind(" ", position + max_chars // 2, limit), text.rfind("\n", position + max_chars // 2, limit)
            )
            cut = space + 1 if space > position else limit
        out.append(cut)
        position = cut
    return out


def build(
    rows: list[RowText],
    identity: list[str],
    recipe: str,
    spans_fn: SpansFn,
    *,
    max_chars: int = MAX_CHUNK_CHARS,
    min_chars: int = MIN_CHUNK_CHARS,
    beat: Beat | None = None,
) -> PlanState:
    """Build the first plan of a file: one segment per conversation, NeuralChunker cuts snapped to turns, packed.

    Inputs: ordered text turns (``turns_from_rows``), the identity pieces, the chunker recipe, ``spans_fn`` (the
    windowed NeuralChunker), the chunk ceiling, the chunk minimum (``merge_small``) and an optional heartbeat.
    Outputs: a PlanState with no overrides.
    Effects: ``spans_fn`` runs model inference once per conversation; nothing else. ValueError from ``spans_fn``
    (a conversation beyond the bounded windows) propagates to the caller.
    """
    state = PlanState([r.turn for r in rows], identity, recipe, max_chars)
    texts = [r.text for r in rows]
    first = 0
    while first < len(rows):
        last = first
        while last + 1 < len(rows) and rows[last + 1].turn["conversation_id"] == rows[first].turn["conversation_id"]:
            last += 1
        if beat:
            beat(f"chunking conversation {rows[first].turn['conversation_id']} ({last - first + 1} turns)")
        state.segments.append([first, last])
        starts, ends, cursor = [], [], 0
        for i in range(first, last + 1):
            starts.append(cursor)
            cursor += len(texts[i])
            ends.append(cursor)
            cursor += len(SEPARATOR)
        joined = SEPARATOR.join(texts[first : last + 1])
        cuts = [left for left, _ in spans_fn(joined) if left > 0]
        boundaries = {first}
        inner: dict[int, list[int]] = {}
        for cut in cuts:
            local = _snap(cut, starts, ends)
            if local <= last - first:
                boundaries.add(first + local)
            turn_local = max(0, bisect.bisect_right(starts, cut) - 1)
            if starts[turn_local] < cut < ends[turn_local]:
                inner.setdefault(first + turn_local, []).append(cut - starts[turn_local])
        # Pack: each snapped chunk is cut again at turn edges, and inside a turn only when one turn is too long.
        ordered = sorted(boundaries) + [last + 1]
        for begin, finish in itertools.pairwise(ordered):
            state.starts.add((begin, 0))
            used = 0
            for i in range(begin, finish):
                length = state.turns[i]["chars"]
                if length > max_chars:
                    if i != begin:
                        state.starts.add((i, 0))
                    for offset in _split_long_turn(length, sorted(inner.get(i, [])), texts[i], max_chars):
                        state.starts.add((i, offset))
                    # The next turn starts a new chunk: the long turn's last part is already near the ceiling.
                    used = max_chars
                    continue
                if used and used + len(SEPARATOR) + length > max_chars:
                    state.starts.add((i, 0))
                    used = 0
                used += (len(SEPARATOR) if used else 0) + length
        first = last + 1
    merge_small(state, min_chars)
    return state


def merge_small(state: PlanState, min_chars: int) -> None:
    """Merge chunks shorter than ``min_chars`` into their neighbours in the same segment, never above the ceiling.

    Why: on the 2025-12-20 ChatGPT export the model cuts about every 900 characters (232 cuts in a 207,895-character
    conversation, measured 2026-11-16), so snapping alone made 143 chunks for 153 turns, close to one per message.
    Walking each segment in order, a chunk below the minimum absorbs the next one while the result fits; a short last
    chunk joins the one before it when that fits. The model's cuts still decide where every remaining boundary falls.
    Inputs: the built state and the minimum. Effects: removes chunk starts from ``state``; segment starts stay.
    """
    if min_chars <= 0:
        return
    changed = True
    while changed:
        changed = False
        for seg in range(len(state.segments)):
            ranges = [(s, e) for g, s, e in state.chunk_ranges() if g == seg]
            for k, (start, end) in enumerate(ranges):
                if state.size(start, end) >= min_chars:
                    continue
                if k + 1 < len(ranges) and state.size(start, ranges[k + 1][1]) <= state.max_chars:
                    state.starts.discard(end)
                    changed = True
                    break
                if k + 1 == len(ranges) and k > 0 and state.size(ranges[k - 1][0], end) <= state.max_chars:
                    state.starts.discard(start)
                    changed = True
                    break


# --------------------------------------------------------------------------------------------- P1 and P2 decisions
def apply_metadata_decision(state: PlanState, decision_id: str, payload: dict[str, Any]) -> None:
    """Carry Matt's P1 decision into the plan: the person behind each raw identifier, and the device timezone.

    Inputs: the stored P1 payload (``corrections[{field, value, target}]``). Outputs: none. Effects: sets
    ``state.p1``. Other P1 fields do not change chunking and stay in the decision record.
    """
    state.p1 = {"decision_id": decision_id, "device_timezone": None, "identifier_people": {}}
    for correction in payload.get("corrections") or []:
        field, value = correction.get("field"), correction.get("value")
        if field == "identifier_person" and correction.get("target") and isinstance(value, str) and value.strip():
            state.p1["identifier_people"][correction["target"]] = value.strip()
        elif field == "device_timezone" and isinstance(value, str) and value.strip():
            state.p1["device_timezone"] = value.strip()


def _turn_target(state: PlanState, target: str) -> int:
    if not target.startswith("turn:"):
        raise PlanInputError(f"target {target!r} is not turn:<ordinal>")
    try:
        ordinal = int(target[len("turn:") :])
    except ValueError:
        raise PlanInputError(f"target {target!r} is not turn:<ordinal>") from None
    if ordinal not in state.index:
        raise PlanInputError(f"turn {ordinal} is not a text turn of this plan")
    return state.index[ordinal]


def _value_turn(state: PlanState, value: Any) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        value = f"turn:{value}"
    if not isinstance(value, str):
        raise PlanInputError("the boundary value must name turn:<ordinal>")
    return _turn_target(state, value)


def _chunk(state: PlanState, target: str) -> tuple[int, int, tuple[int, int], tuple[int, int]]:
    if not target.startswith("chunk:"):
        raise PlanInputError(f"target {target!r} is not chunk:<chunk_id>")
    wanted = target[len("chunk:") :]
    ranges = state.chunk_ranges()
    for k, (seg, start, end) in enumerate(ranges):
        if state.chunk_id(seg, start, end) == wanted:
            return k, seg, start, end
    raise PlanInputError(f"chunk {wanted} is not in this plan revision")


def _segment(state: PlanState, target: str) -> int:
    if not target.startswith("segment:"):
        raise PlanInputError(f"target {target!r} is not segment:<segment_id>")
    wanted = target[len("segment:") :]
    for seg in range(len(state.segments)):
        if state.segment_id(seg) == wanted:
            return seg
    raise PlanInputError(f"segment {wanted} is not in this plan revision")


def _boundary_value(value: Any) -> tuple[str, Any]:
    if not isinstance(value, dict) or len(value) != 1:
        raise PlanInputError(
            'a boundary value is one of {"split_before": ...}, {"merge_next": true}, {"end_after": ...}'
        )
    ((action, argument),) = value.items()
    if action not in {"split_before", "merge_next", "end_after"}:
        raise PlanInputError(f"boundary action {action!r} is not split_before, merge_next or end_after")
    if action == "merge_next" and argument is not True:
        raise PlanInputError("merge_next takes true")
    return action, argument


def _chunk_boundary(state: PlanState, target: str, value: Any) -> None:
    action, argument = _boundary_value(value)
    _, seg, start, end = _chunk(state, target)
    seg_end = state.seg_end(seg)
    if action == "split_before":
        index = _value_turn(state, argument)
        if not start < (index, 0) < end:
            raise PlanInputError("split_before must name a turn inside the chunk, after its first turn")
        state.starts.add((index, 0))
    elif action == "merge_next":
        if end >= seg_end:
            raise PlanInputError(
                "the chunk is the last of its segment; merging across a segment is a segment correction"
            )
        state.starts.discard(end)
    else:
        index = _value_turn(state, argument)
        new_end = (index + 1, 0)
        if new_end <= start or new_end > seg_end:
            raise PlanInputError("end_after must name a turn of the chunk's segment at or after the chunk's start")
        state.starts.difference_update({p for p in state.starts if start < p < new_end})
        if new_end < seg_end:
            state.starts.add(new_end)


def _segment_boundary(state: PlanState, target: str, value: Any) -> None:
    action, argument = _boundary_value(value)
    seg = _segment(state, target)
    first, last = state.segments[seg]
    conversation = state.turns[first]["conversation_id"]
    nxt = seg + 1 if seg + 1 < len(state.segments) else None
    same_next = nxt is not None and state.turns[state.segments[nxt][0]]["conversation_id"] == conversation
    if action == "split_before":
        index = _value_turn(state, argument)
        if not first < index <= last:
            raise PlanInputError("split_before must name a turn inside the segment, after its first turn")
        state.segments[seg : seg + 1] = [[first, index - 1], [index, last]]
        state.starts.add((index, 0))
    elif action == "merge_next":
        if not same_next:
            raise PlanInputError("segments merge only inside one conversation; this is the conversation's last segment")
        assert nxt is not None
        state.segments[seg : seg + 2] = [[first, state.segments[nxt][1]]]
    else:
        index = _value_turn(state, argument)
        union_last = state.segments[nxt][1] if same_next and nxt is not None else last
        if not first <= index <= union_last:
            raise PlanInputError(
                "end_after must name a turn of this segment or of the next one in the same conversation"
            )
        span = 2 if same_next else 1
        if index == union_last:
            state.segments[seg : seg + span] = [[first, union_last]]
        else:
            state.segments[seg : seg + span] = [[first, index], [index + 1, union_last]]
            state.starts.add((index + 1, 0))


def _person(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get("person")
    if not isinstance(value, str) or not value.strip():
        raise PlanInputError('a speaker value is the named person, as a string or {"person": ...}')
    return value.strip()


def _time_value(value: Any) -> dict[str, Any]:
    precision = None
    if isinstance(value, dict):
        precision = value.get("precision")
        value = value.get("value")
    if value is not None and parse_time(value) is None:
        raise PlanInputError("an occurred_at value is an ISO 8601 time with an offset, or null")
    if precision is not None and not isinstance(precision, str):
        raise PlanInputError("precision is text")
    return {"value": value, "precision": precision}


def _apply_one(state: PlanState, decision_id: str, c: dict[str, Any], file_key: str) -> None:
    kind, scope, target, value = c.get("kind"), c.get("scope") or "item", str(c.get("target") or ""), c.get("value")
    if kind == "chunk_boundary":
        _chunk_boundary(state, target, value)
    elif kind == "segment_boundary":
        _segment_boundary(state, target, value)
    elif kind == "speaker":
        person = _person(value)
        if scope == "item":
            index = _turn_target(state, target)
            if state.turns[index]["role"] in ASSISTANT_ROLES:
                raise PlanInputError("an assistant turn is never credited to a person")
            state.overrides["speaker_items"][str(state.turns[index]["ordinal"])] = {
                "person": person,
                "decision_id": decision_id,
            }
        elif scope == "identifier":
            roles = {t["role"] for t in state.turns if t["raw_speaker"] == target}
            if not roles:
                raise PlanInputError(f"no turn of this plan has the raw identifier {target!r}")
            if roles <= ASSISTANT_ROLES:
                raise PlanInputError("an assistant identifier is never credited to a person")
            state.overrides["speaker_identifiers"][target] = {"person": person, "decision_id": decision_id}
        else:
            raise PlanInputError(f"speaker allows scope item or identifier, not {scope!r}")
    elif kind == "occurred_at":
        entry = {**_time_value(value), "decision_id": decision_id}
        if scope == "item":
            if target.startswith("chunk:"):
                _, _, start, end = _chunk(state, target)
                indexes = sorted({i for i, _, _ in state.pieces(start, end)})
            else:
                indexes = [_turn_target(state, target)]
            for index in indexes:
                state.overrides["occurred_items"][str(state.turns[index]["ordinal"])] = entry
        elif scope == "file":
            if target != file_key:
                raise PlanInputError("a file-scope occurred_at targets this file's key")
            state.overrides["occurred_fill"] = entry
        else:
            raise PlanInputError(f"occurred_at allows scope item or file, not {scope!r}")
    elif kind == "route_label":
        if not target.startswith("conversation:"):
            raise PlanInputError(f"target {target!r} is not conversation:<id>")
        conversation = target[len("conversation:") :]
        if conversation not in {t["conversation_id"] for t in state.turns}:
            raise PlanInputError(f"conversation {conversation} is not in this plan")
        if value not in ROUTE_LABELS:
            raise PlanInputError('a route label is "keep" or "leave_behind"')
        state.overrides["route_labels"][conversation] = value
    elif kind == "created_work":
        state.overrides["created_works"][target] = {"value": value, "decision_id": decision_id, "target_checked": False}
    else:
        raise PlanInputError(f"correction kind {kind!r} is not a P2 kind")


def _relevance_target_ok(state: PlanState, target: str, file_key: str) -> bool:
    if target == file_key:
        return True
    if target.startswith("conversation:"):
        return target[len("conversation:") :] in {t["conversation_id"] for t in state.turns}
    try:
        if target.startswith("segment:"):
            _segment(state, target)
            return True
        if target.startswith("chunk:"):
            _chunk(state, target)
            return True
    except PlanInputError:
        return False
    return False


def apply_chunk_decision(
    state: PlanState, decision_id: str, payload: dict[str, Any], file_key: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Apply Matt's P2 decision to the plan, one correction at a time, in the order he sent them.

    Inputs: the plan state (the previous revision), the decision ID and its stored payload (``corrections`` and
    ``relevance``), and the file key. Outputs: (applied, refused) lists of corrections, each with the decision ID and,
    for a refusal, the reason. Effects: changes ``state``. A correction that does not fit the grammar in the module
    docstring, names a target the plan does not hold, or would leave a chunk above the ceiling is refused and leaves
    the plan as it was.
    """
    applied: list[dict[str, Any]] = []
    refused: list[dict[str, Any]] = []
    for correction in payload.get("corrections") or []:
        record = {"decision_id": decision_id, **correction}
        before = (copy.deepcopy(state.segments), set(state.starts), copy.deepcopy(state.overrides))
        try:
            _apply_one(state, decision_id, correction, file_key)
            too_big = state.oversize()
            if too_big:
                raise PlanInputError(
                    f"the correction leaves a chunk of {too_big[0][1]} characters, above the {state.max_chars} ceiling"
                )
            applied.append(record)
        except PlanInputError as reason:
            state.segments, state.starts, state.overrides = before
            refused.append({**record, "reason": str(reason)})
    for mark in payload.get("relevance") or []:
        record = {"decision_id": decision_id, "kind": "relevance", **mark}
        target, value = str(mark.get("target") or ""), mark.get("value")
        if value in RELEVANCE and _relevance_target_ok(state, target, file_key):
            state.overrides["relevance"][target] = {"value": value, "decision_id": decision_id}
            applied.append(record)
        else:
            refused.append(
                {**record, "reason": "relevance needs a target of this plan and relevant, irrelevant or unmarked"}
            )
    return applied, refused
