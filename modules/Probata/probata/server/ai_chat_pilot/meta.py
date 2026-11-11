"""The Brain document ``meta`` for one chunk: provenance keys, validated against the Brain's own rules.

Byline: Claude Code · Opus 5.5 · 2026-11-11

The Brain keeps caller meta only when keys match ``^[a-z][a-z0-9_]{0,63}$``, values are booleans, finite numbers or
strings of at most 256 characters, and there are at most 16 entries (fork ``src/policy/source-meta.ts``). Outside
strict mode it DROPS the rest silently, so this module refuses anything the Brain would drop: a lost
``package_id`` would cut the fact's way back to its source. No arrays: the turn ids ride as first/last/count plus a
joined list when it fits, and every turn's header is inside the chunk text.
"""

from __future__ import annotations

import math
import re
from typing import Any

from server.ai_chat_pilot.models import Chunk, ChunkPlan, Conversation

MAX_KEYS = 16
MAX_VALUE_CHARS = 256
KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
PIPELINE = "ai_chat_pilot/1"


class MetaError(ValueError):
    """Meta the Brain would silently drop."""


def validate_meta(meta: dict[str, Any]) -> dict[str, Any]:
    """Return ``meta`` unchanged if the Brain keeps every entry; raise ``MetaError`` naming each violation."""
    problems: list[str] = []
    if len(meta) > MAX_KEYS:
        problems.append(f"{len(meta)} keys, the Brain keeps {MAX_KEYS}")
    for key, value in meta.items():
        if not KEY_RE.match(key):
            problems.append(f"key {key!r} is not snake_case")
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            if not math.isfinite(value):
                problems.append(f"{key} is not a finite number")
            continue
        if isinstance(value, str):
            if len(value) > MAX_VALUE_CHARS:
                problems.append(f"{key} is {len(value)} chars, the Brain keeps {MAX_VALUE_CHARS}")
            continue
        problems.append(f"{key} is a {type(value).__name__}, the Brain keeps only scalars")
    if problems:
        raise MetaError("; ".join(problems))
    return meta


def joined_turn_ids(turn_ids: list[str]) -> str:
    """Comma-joined turn ids when they fit one meta value, else ``<first>..<last>`` (the headers carry each turn)."""
    joined = ",".join(turn_ids)
    if len(joined) <= MAX_VALUE_CHARS:
        return joined
    span = f"{turn_ids[0]}..{turn_ids[-1]}"
    if len(span) > MAX_VALUE_CHARS:
        raise MetaError(f"turn ids {turn_ids[0]!r}..{turn_ids[-1]!r} exceed {MAX_VALUE_CHARS} chars even as a range")
    return span


def chunk_meta(conv: Conversation, plan: ChunkPlan, chunk: Chunk) -> dict[str, Any]:
    """The 16-or-fewer provenance keys for one chunk document: container, package, chunk, its turns, the chunker and
    the chunking generation. ``pack_chars`` is not a key (it is folded into ``generation_id``) so the bag stays at 16."""
    meta: dict[str, Any] = {
        "container_id": conv.container_id,
        "package_id": conv.package_id,
        "chunk_id": chunk.chunk_id,
        "chunk_ordinal": chunk.ordinal,
        "chunk_count": len(plan.chunks),
        "turn_first": chunk.turn_first,
        "turn_last": chunk.turn_last,
        "turn_count": len(chunk.turn_ids),
        "turn_ids": joined_turn_ids(chunk.turn_ids),
        "chunker": plan.chunker,
        "chunker_version": plan.chunker_version,
        "generation_id": plan.generation_id,
        "pipeline": PIPELINE,
        "context_only": True,
    }
    if conv.platform:
        meta["platform"] = conv.platform
    if conv.record_pointer and len(conv.record_pointer) <= MAX_VALUE_CHARS:
        meta["record_pointer"] = conv.record_pointer
    return validate_meta(meta)
