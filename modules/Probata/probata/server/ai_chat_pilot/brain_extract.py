"""Unit 4: post one chunk to the Brain's document route in sync mode and return the document it made.

Byline: Claude Code · Opus 5.5 · 2026-11-11
"""

from __future__ import annotations

from typing import Any

from server.ai_chat_pilot.meta import chunk_meta
from server.ai_chat_pilot.models import BrainEndpoint, Chunk, ChunkPlan, Conversation, ExtractResult
from server.ai_chat_pilot.transport import join_url, read_secret, request_json
from server.context_chunks.brain_handoff import AI_CONTEXT_VERTICAL, ROUTED_INDEXERS

DOC_TEXT_CAP = 512_000  # fork src/documents/dto/ingest-document.dto.ts DOC_TEXT_HARD_CAP
KIND = "ai_chat"
RECORDER = "ai_chat_pilot"


class BrainChunkingError(RuntimeError):
    """The Brain cut a chunk document into more than one chunk (it would overlap its own cuts)."""


def origin_uri(conv: Conversation, chunk: Chunk) -> str:
    """Pointer back to the turns: ``propria://containers/<ctr>/packages/<pkg>#turns=<first>-<last>``."""
    return f"propria://containers/{conv.container_id}/packages/{conv.package_id}#turns={chunk.turn_first}-{chunk.turn_last}"


def build_document_request(conv: Conversation, plan: ChunkPlan, chunk: Chunk) -> dict[str, Any]:
    """The exact ``POST /v1/ingest/document`` body for one chunk (no secret in it; safe to print in a dry run).

    ``indexers: 'auto'`` lets the Brain's router pick the domain packs for the chunk. ``mode: 'sync'`` runs every
    chunk through extraction inside the request with no triage (background mode leaves
    events and stories unread, BRAIN-DEEP-DIVE section 3.2). ``occurredAt`` is the chunk's first dated turn, which the
    Brain uses as the facts' ``validFrom``. ``meta`` carries container, package, chunk and turn provenance.
    """
    if len(chunk.text) > DOC_TEXT_CAP:
        raise ValueError(f"chunk {chunk.chunk_id} is {len(chunk.text)} chars, over the Brain's {DOC_TEXT_CAP}")
    title = (conv.title or conv.package_id)[:400] + f" · chunk {chunk.ordinal + 1}/{len(plan.chunks)}"
    return {
        "kind": KIND,
        "text": chunk.text,
        "originUri": origin_uri(conv, chunk),
        "title": title[:512],
        "meta": chunk_meta(conv, plan, chunk),
        "occurredAt": chunk.occurred_at,
        "contextRef": {"vertical": AI_CONTEXT_VERTICAL, "recorder": RECORDER},
        "indexers": ROUTED_INDEXERS,
        "mode": "sync",
    }


def brain_headers(brain: BrainEndpoint) -> dict[str, str]:
    """Auth and routing headers; the key is read from its file now and never returned anywhere else."""
    headers = dict(brain.extra_headers)
    if brain.key_file:
        key = read_secret(brain.key_file)
        headers[brain.auth_header] = f"{brain.auth_scheme} {key}".strip() if brain.auth_scheme else key
    return headers


def brain_extract(brain: BrainEndpoint, conv: Conversation, plan: ChunkPlan, chunk: Chunk) -> ExtractResult:
    """Send one chunk to the Brain as a document, synchronously, and return its document id and commit counts.

    Inputs: the Brain endpoint, the conversation and chunk plan it came from, the chunk. Output: ``ExtractResult``
    (document id, whether the Brain deduplicated it, its chunk count, committed fact/entity/edge ids, counts, the raw
    answer). Side effects: the Brain stores the document, extracts and commits facts in its tenant (context only).
    Safe to retry: the Brain deduplicates by content hash, and rendering is deterministic, so a re-post of the same
    chunk is a no-op that returns the same document id. Raises ``BrainChunkingError`` when a new document came back
    as more than one Brain chunk, so the run stops before stamping.
    """
    body = build_document_request(conv, plan, chunk)
    answer = request_json(
        "POST",
        join_url(brain.base_url, brain.document_route),
        body=body,
        headers=brain_headers(brain),
        timeout_s=brain.timeout_s,
    )
    document_id = answer.get("documentId")
    if not document_id:
        raise RuntimeError(f"chunk {chunk.chunk_id}: the Brain answered without a documentId: {str(answer)[:300]}")
    deduplicated = bool(answer.get("deduplicated"))
    chunk_count = int(answer.get("chunkCount") or 0)
    if not deduplicated and chunk_count != 1:
        raise BrainChunkingError(
            f"chunk {chunk.chunk_id} ({chunk.char_count} chars) became {chunk_count} Brain chunks; lower pack_chars"
        )
    committed = answer.get("committed") or {}
    return ExtractResult(
        chunk_id=chunk.chunk_id,
        document_id=str(document_id),
        deduplicated=deduplicated,
        chunk_count=chunk_count,
        fact_ids=[str(x) for x in committed.get("factIds") or []],
        entity_ids=[str(x) for x in committed.get("entityIds") or []],
        edge_ids=[str(x) for x in committed.get("edgeIds") or []],
        counts=dict(answer.get("counts") or {}),
        raw=answer,
    )
