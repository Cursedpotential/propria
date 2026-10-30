"""Read retained AI topic chunks with bounded, independently checked source scope.

Inputs: keyword query, service/source filters and query-bound cursor. Outputs:
snippets and original-index locators. Effects: Weaviate reads only, no PostgreSQL,
embedding, extraction, index creation or writes. Choose for the existing October 2
topic collection; master-composition search requires U03's verified mapping.
Schema provenance: ai-chat-topic-chunks-20261002/server/ai_chat_chunks/store.py.
Byline: Codex, 2026-10-21.
"""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.config import settings
from app.service import imported
from app.service.ai_topic_inspection import inspect_object, neighbors, vector_map  # noqa: F401
from app.service.ai_topic_items import FIELDS, decode_offset, encode_cursor, equal_filter, build_item

SERVICES = frozenset({"chatgpt", "claude", "gemini", "perplexity", "chat_memo"})


async def search(
    query: str,
    *,
    service: str | None = None,
    source_version_id: str | None = None,
    limit: int = 20,
    cursor: str | None = None,
) -> dict[str, Any]:
    """Search one configured AI topic index without depending on extraction or PG bodies.

    Inputs: bounded query/filter/page request. Output: snippets, exact index-source
    ranges and continuation. Effects: one bounded Weaviate BM25 read. Rejects
    out-of-scope readbacks rather than silently displaying another corpus. Use
    human imported search separately for independent message sources.
    """
    query = query.strip()
    if not query or len(query) > 200 or type(limit) is not int or not 1 <= limit <= 50:
        raise imported.ImportedError(
            "Enter 1–200 characters and a page size of 1–50.", 422
        )
    if service is not None and service not in SERVICES:
        raise imported.ImportedError("Unknown AI service filter.", 422)
    if source_version_id is not None and (
        not source_version_id.strip() or len(source_version_id) > 200
    ):
        raise imported.ImportedError("Invalid source version filter.", 422)
    collection = settings.ai_topic_weaviate_class
    if not re.fullmatch(r"[A-Z][A-Za-z0-9_]{0,127}", collection):
        raise imported.ImportedError(
            "AI topic search collection is not configured safely."
        )
    matter = imported.live_matter()
    filters = {"matter_id": matter, "record_kind": "ai_chat_chunk"}
    if service:
        filters["service"] = service
    if source_version_id:
        filters["source_version_id"] = source_version_id
    scope = [collection, filters, query, limit]
    offset = decode_offset(cursor, scope)
    where = (
        "{operator:And,operands:["
        + ",".join(equal_filter(k, v) for k, v in filters.items())
        + "]}"
    )
    graph = (
        f"{{Get{{{collection}(limit:{limit + 1},offset:{offset},"
        f'bm25:{{query:{json.dumps(query)},properties:["text"]}},where:{where}){{{FIELDS}}}}}}}'
    )
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                f"{settings.imported_weaviate_url.rstrip('/')}/v1/graphql",
                json={"query": graph},
            )
        payload = response.json()
        if response.status_code >= 400 or payload.get("errors"):
            raise ValueError("search rejected")
        rows = payload["data"]["Get"][collection] or []
        if not isinstance(rows, list) or len(rows) > limit + 1:
            raise ValueError("invalid page")
        if any(
            not isinstance(row, dict)
            or any(row.get(k) != v for k, v in filters.items())
            for row in rows
        ):
            raise ValueError("out of scope readback")
        more = len(rows) > limit
        items, seen = [], set()
        for row in rows[:limit]:
            item = build_item(row, query)
            if item["object_id"] not in seen:
                seen.add(item["object_id"])
                items.append(item)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise imported.ImportedError(
            "AI topic search is unavailable. Retry the search."
        ) from None
    next_offset = offset + limit
    return {
        "query": query,
        "corpus": "ai_topics",
        "mode": "keyword",
        "collection": collection,
        "items": items,
        "next_cursor": encode_cursor(scope, next_offset)
        if more and next_offset <= 1000
        else None,
        "window_limit_reached": more and next_offset > 1000,
        "note": "Keyword results from indexed AI topics. Source ranges are available when indexed; "
        "exact master-turn and branch mapping is not supplied by this index. AI content remains context.",
    }
