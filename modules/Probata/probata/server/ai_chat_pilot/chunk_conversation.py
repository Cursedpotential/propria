"""Unit 3: cut one conversation into Brain-sized chunks with Chonkie, each chunk keeping its turn ids.

Byline: Claude Code · Opus 5.5 · 2026-11-11
"""

from __future__ import annotations

import hashlib
import json

from server.ai_chat_pilot.models import Chunk, ChunkPlan, Conversation, FacadeEndpoint, Segment
from server.ai_chat_pilot.render import (
    check_spans,
    chunk_id,
    chunk_text,
    is_thinking,
    pack_spans,
    segments_for,
)
from server.ai_chat_pilot.transport import join_url, request_json

DEFAULT_TOOL = "chunking.chonkie-recursive"
# Under the Brain's 12,000-character chunk target (fork src/documents/chunker.ts), so each chunk document is one
# Brain chunk and the Brain never re-cuts it with its own overlap.
DEFAULT_SEGMENT_CHARS = 10_000
DEFAULT_PACK_CHARS = 10_000


def run_chonkie(facade: FacadeEndpoint, tool_id: str, lines: list[str]) -> dict:
    """Run one registry Chonkie tool over the rendered segments; overlap is always 0 (see ``chunk_conversation``)."""
    return request_json(
        "POST",
        join_url(facade.base_url, f"/tools/{tool_id}/run"),
        body={"lines": lines, "overlap": 0, "max_chars": 0},
        timeout_s=facade.timeout_s,
    )


def occurred_at(segments: list[Segment], first: int, last: int, fallback: str | None, package_id: str) -> str:
    """The chunk's own date (it becomes the facts' ``validFrom``): its first dated turn, else the conversation's."""
    for i in range(first, last + 1):
        if segments[i].at:
            return segments[i].at  # type: ignore[return-value]
    if fallback:
        return fallback
    raise ValueError(f"package {package_id}: chunk turns {first}..{last} carry no date and the conversation has none")


def generation_id(
    package_id: str, tool_id: str, chunker_version: str, segment_chars: int, pack_chars: int, chunks: list[Chunk]
) -> str:
    """The chunking run's id: ``gen-`` + 24 hex of SHA-256 over the exact construction and the chunk ids it produced.

    Deterministic on purpose: the same conversation cut the same way is the same generation, so a retried run (and the
    Brain's content-hash dedupe) never splits one chunking into two generations; any change of chunker, settings or
    text gives a new id. It rides on every chunk document's meta for analysis-stage provenance.
    """
    basis = json.dumps(
        [package_id, tool_id, chunker_version, segment_chars, pack_chars, [c.chunk_id for c in chunks]],
        separators=(",", ":"),
    )
    return "gen-" + hashlib.sha256(basis.encode("utf-8")).hexdigest()[:24]


def chunk_conversation(
    conv: Conversation,
    facade: FacadeEndpoint,
    tool_id: str = DEFAULT_TOOL,
    segment_chars: int = DEFAULT_SEGMENT_CHARS,
    pack_chars: int = DEFAULT_PACK_CHARS,
) -> ChunkPlan:
    """Render a conversation turn by turn and cut it into chunks with a registry Chonkie tool.

    Inputs: a ``Conversation``, the tool facade, the Chonkie tool id (default ``chunking.chonkie-recursive``, the
    registry's pick for multi-line messages), ``segment_chars`` (a longer turn is split into headed parts) and
    ``pack_chars`` (consecutive Chonkie chunks are merged up to this size, cutting only where Chonkie cut; 0 posts
    Chonkie's ~1,000-character chunks as they are). Output: ``ChunkPlan`` whose chunks each list their Studio turn
    ids, first/last ordinal, date and deterministic chunk id, plus the thinking turns it left out. Side effects: one
    read-only facade call. Overlap is 0 on purpose: every chunk is its own Brain document, and a turn repeated in two
    documents would make the Brain count the same statement as corroborated by a second source.
    """
    omitted = [
        {"turn_id": t.turn_id, "ordinal": t.ordinal, "role": t.role, "reason": "thinking"}
        for t in conv.turns
        if is_thinking(t)
    ]
    kept = [t for t in conv.turns if not is_thinking(t)]
    segments = segments_for(kept, segment_chars)
    if not segments:
        return ChunkPlan(conv.package_id, conv.container_id, tool_id, "", pack_chars, "", omitted, [])
    answer = run_chonkie(facade, tool_id, [s.text for s in segments])
    spans = pack_spans(check_spans(answer["spans"], len(segments)), segments, pack_chars)
    version = str((answer.get("stats") or {}).get("chunker_version", ""))
    chunks: list[Chunk] = []
    for ordinal, (first, last) in enumerate(spans):
        text = chunk_text(segments, first, last)
        turn_ids: list[str] = []
        for i in range(first, last + 1):
            if segments[i].turn_id not in turn_ids:
                turn_ids.append(segments[i].turn_id)
        chunks.append(
            Chunk(
                chunk_id=chunk_id(conv.package_id, ordinal, text),
                ordinal=ordinal,
                text=text,
                turn_ids=turn_ids,
                turn_first=segments[first].ordinal,
                turn_last=segments[last].ordinal,
                occurred_at=occurred_at(segments, first, last, conv.created_at, conv.package_id),
                char_count=len(text),
            )
        )
    generation = generation_id(conv.package_id, tool_id, version, segment_chars, pack_chars, chunks)
    return ChunkPlan(conv.package_id, conv.container_id, tool_id, version, pack_chars, generation, omitted, chunks)
