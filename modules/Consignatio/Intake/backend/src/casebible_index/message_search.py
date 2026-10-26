"""Search the message-event collections. One unit, one job: read.

Collections: MsgEvents20260918 and ProfferMsgEvents20261002 by default.

> Byline: Claude Code · Opus 5.5 · 2026-10-26 (owner option A: messages lane in the SuperIndex API)

The SuperIndex API had chunk, image and filesystem lanes but none over individual messages, which
live in Proffer's message-event collections. This unit queries each configured collection with the
same operator the chunk lane uses (hybrid BM25 + the ``text_nim`` named vector, or keyword), merges
the hits by score and keeps, on every hit, the collection it came from and the locators that open
the source (``vault_key``, ``catalog_path``, ``zip_member_path``,
``pg_schema``/``pg_table``/``pg_row_id``, source hashes).

Both collections hold the same schema; they are different generations, and the same message often
appears in several backups and in both collections, each copy with its own ``dedup_key``. By default
(``collapse``) copies with the same second-level ``sort_ts`` and the same body become one hit whose
``occurrences`` list every copy's collection, object id and locators, so no occurrence or provenance
is dropped and independent copies stay distinguishable. ``collapse=false`` returns the raw rows.
Dates filter on ``sort_ts``, the one date populated in both collections
(``occurred_at`` is empty in MsgEvents20260918). A query embedding is supplied by the caller; this
unit never embeds. No message body appears in an error.
"""

from __future__ import annotations

import json
import math
import re
from datetime import UTC, datetime
from typing import Literal

import httpx
from pydantic import BaseModel, Field

DEFAULT_COLLECTIONS = ("MsgEvents20260918", "ProfferMsgEvents20261002")

HIT_FIELDS = (
    "body sender recipients participants direction platform service source_format record_kind "
    "event_kind conversation_id conversation_title contact_name counterparty_phone custodian "
    "owner_line source_device sort_ts occurred_at ts_original timestamp_certainty disclosure_tier "
    "provenance_class origin_system vault_key catalog_path zip_member_path pg_schema pg_table "
    "pg_row_id original_object_id source_object_sha256 content_sha256 dedup_key attachments"
)


class MessageSearchRequest(BaseModel):
    """A bounded message query: text, mode and optional sender/platform/direction/dates.

    Filters match stored values exactly. ``direction`` and ``platform`` are set only in
    MsgEvents20260918, so filtering on them leaves out ProfferMsgEvents20261002 rows.
    """

    query: str = Field(min_length=1, max_length=4096)
    limit: int = Field(default=20, ge=1, le=100)
    mode: Literal["hybrid", "keyword"] = "hybrid"
    sender: str | None = Field(default=None, max_length=256)
    platform: str | None = Field(default=None, max_length=64)
    direction: Literal["sent", "received"] | None = None
    after: datetime | None = None
    before: datetime | None = None
    collapse: bool = True


class MessageOccurrence(BaseModel):
    """One stored copy of a message: where it is indexed and the locators that open its source."""

    collection: str
    object_id: str
    score: float
    source_format: str = ""
    vault_key: str = ""
    catalog_path: str = ""
    zip_member_path: str = ""
    pg_schema: str = ""
    pg_table: str = ""
    pg_row_id: str = ""
    original_object_id: str = ""
    dedup_key: str = ""


class MessageHit(BaseModel):
    """One message event with the collection it came from and the locators that open its source."""

    collection: str
    object_id: str
    score: float
    body: str = ""
    sender: str = ""
    recipients: list[str] = Field(default_factory=list)
    participants: list[str] = Field(default_factory=list)
    direction: str = ""
    platform: str = ""
    service: str = ""
    source_format: str = ""
    record_kind: str = ""
    event_kind: str = ""
    conversation_id: str = ""
    conversation_title: str = ""
    contact_name: str = ""
    counterparty_phone: str = ""
    custodian: str = ""
    owner_line: str = ""
    source_device: str = ""
    sort_ts: str | None = None
    occurred_at: str | None = None
    ts_original: str = ""
    timestamp_certainty: str = ""
    disclosure_tier: str = ""
    provenance_class: str = ""
    origin_system: str = ""
    vault_key: str = ""
    catalog_path: str = ""
    zip_member_path: str = ""
    pg_schema: str = ""
    pg_table: str = ""
    pg_row_id: str = ""
    original_object_id: str = ""
    source_object_sha256: str = ""
    content_sha256: str = ""
    dedup_key: str = ""
    attachments: str = ""
    occurrences: list[MessageOccurrence] = Field(default_factory=list)


class MessageSearchResponse(BaseModel):
    """Merged hits across the queried collections, plus which collections were queried."""

    query: str
    collections: list[str]
    slot: str | None
    score_basis: str
    hits: list[MessageHit]


class MessageSearchError(RuntimeError):
    pass


def _date(value: datetime) -> str:
    """RFC 3339 for Weaviate; a date without a zone is read as UTC."""
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).isoformat()


def _where(request: MessageSearchRequest) -> str | None:
    operands: list[str] = []
    for path, value in (
        ("sender", request.sender),
        ("platform", request.platform),
        ("direction", request.direction),
    ):
        if value:
            operands.append(
                f'{{path: ["{path}"], operator: Equal, valueText: {json.dumps(value)}}}'
            )
    if request.after:
        operands.append(
            '{path: ["sort_ts"], operator: GreaterThanEqual, '
            f"valueDate: {json.dumps(_date(request.after))}}}"
        )
    if request.before:
        operands.append(
            '{path: ["sort_ts"], operator: LessThan, '
            f"valueDate: {json.dumps(_date(request.before))}}}"
        )
    if not operands:
        return None
    if len(operands) == 1:
        return operands[0]
    return "{operator: And, operands: [" + ", ".join(operands) + "]}"


def _occurrence(hit: MessageHit) -> MessageOccurrence:
    return MessageOccurrence(**{k: getattr(hit, k) for k in MessageOccurrence.model_fields})


def collapse_copies(hits: list[MessageHit]) -> list[MessageHit]:
    """Merge copies sharing a second-level ``sort_ts`` and body; keep each copy as an occurrence.

    Input: hits sorted by score, highest first. Output: one hit per message, the best-scoring copy's
    fields plus ``occurrences`` for all copies. A hit with no body or no time is never merged.
    """
    merged: dict[tuple[str, str], MessageHit] = {}
    out: list[MessageHit] = []
    for hit in hits:
        body = " ".join(hit.body.split())
        key = ((hit.sort_ts or "")[:19], body)
        if not body or not key[0]:
            out.append(hit.model_copy(update={"occurrences": [_occurrence(hit)]}))
            continue
        if key in merged:
            merged[key].occurrences.append(_occurrence(hit))
            continue
        first = hit.model_copy(update={"occurrences": [_occurrence(hit)]})
        merged[key] = first
        out.append(first)
    return out


def parse_collections(raw: str) -> tuple[str, ...]:
    """Read a comma-separated collection list (``INTAKE_MESSAGE_COLLECTIONS``); blank = defaults."""
    names = tuple(n.strip() for n in raw.split(",") if n.strip()) or DEFAULT_COLLECTIONS
    for name in names:
        if not re.fullmatch(r"[A-Z][A-Za-z0-9_]*", name):
            raise ValueError("Explicit valid message collection names required")
    return names


async def search_messages(
    base_url: str,
    collections: tuple[str, ...],
    request: MessageSearchRequest,
    *,
    vector: list[float] | None = None,
    dimensions: int | None = None,
    api_key: str = "",
    slot: str = "text_nim",
    transport: httpx.AsyncBaseTransport | None = None,
) -> MessageSearchResponse:
    """Query every message collection with one operator and return the top hits merged by score.

    Inputs: Weaviate base URL, collection names, a validated request and (hybrid) the query vector.
    Output: up to ``request.limit`` hits, highest score first, each naming its collection.
    Side effects: one GraphQL read per collection. Pick this over chunk search for single messages.
    """
    collections = parse_collections(",".join(collections))
    query_text = json.dumps(request.query, ensure_ascii=True)
    if request.mode == "hybrid":
        if vector is None or (dimensions is not None and len(vector) != dimensions):
            raise ValueError("Query embedding dimension mismatch")
        if not all(math.isfinite(v) for v in vector) or not any(vector):
            raise ValueError("Query embedding must be finite and nonzero")
        operator = (
            f"hybrid: {{query: {query_text}, alpha: 0.7, "
            f"vector: {json.dumps(vector, allow_nan=False)}, "
            f"targetVectors: [{json.dumps(slot)}]}}"
        )
    else:
        operator = f"bm25: {{query: {query_text}}}"
    where = _where(request)
    fetch = min(100, request.limit * 4) if request.collapse else request.limit
    args = f"limit: {fetch}, {operator}" + (f", where: {where}" if where else "")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    hits: list[MessageHit] = []
    try:
        async with httpx.AsyncClient(
            timeout=45.0, headers=headers, transport=transport, follow_redirects=False
        ) as client:
            for collection in collections:
                graphql = (
                    f"{{ Get {{ {collection}({args}) "
                    f"{{ {HIT_FIELDS} _additional {{id score}} }} }} }}"
                )
                response = await client.post(
                    base_url.rstrip("/") + "/v1/graphql", json={"query": graphql}
                )
                response.raise_for_status()
                body = response.json()
                if body.get("errors"):
                    raise MessageSearchError(f"Weaviate rejected the message query on {collection}")
                for row in body["data"]["Get"][collection] or []:
                    hits.append(
                        MessageHit(
                            collection=collection,
                            object_id=row["_additional"]["id"],
                            score=float(row["_additional"]["score"]),
                            **{k: row[k] for k in row if k != "_additional" and row[k] is not None},
                        )
                    )
    except MessageSearchError:
        raise
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        raise MessageSearchError("Message search service unavailable or incompatible") from exc
    hits.sort(key=lambda h: h.score, reverse=True)
    if request.collapse:
        hits = collapse_copies(hits)
    return MessageSearchResponse(
        query=request.query,
        collections=list(collections),
        slot=slot if request.mode == "hybrid" else None,
        score_basis=(
            "weaviate_hybrid_per_collection"
            if request.mode == "hybrid"
            else "weaviate_bm25_per_collection"
        ),
        hits=hits[: request.limit],
    )
