"""Read retained AI topic chunks with bounded, independently checked source scope.

Inputs: keyword query, service/source filters and query-bound cursor. Outputs:
snippets and original-index locators. Effects: Weaviate reads only, no PostgreSQL,
embedding, extraction, index creation or writes. Choose for the existing October 2
topic collection; master-composition search requires U03's verified mapping.
Schema provenance: ai-chat-topic-chunks-20261002/server/ai_chat_chunks/store.py.
Byline: Codex, 2026-10-21.
"""

from __future__ import annotations

import base64
import json
import math
import re
from typing import Any
from uuid import UUID

import httpx

from app.config import settings
from app.service import imported

SERVICES = frozenset({"chatgpt", "claude", "gemini", "perplexity", "chat_memo"})
FIELDS = (
    "text record_kind service conversation_id conversation_title first_turn last_turn "
    "source_key source_sha256 source_version_id matter_id conversation_digest chunk_index "
    "topics _additional { id score }"
)


def _vectors(value: Any) -> dict[str, list]:
    """Validate bounded returned named or single/multi vectors without guessing property arrays.

    Input: actual Weaviate vector metadata. Output: numeric vectors. Effects: none.
    Use only for returned vectors, never classify ordinary numeric source fields as embeddings.
    """
    if value is None or value == []:
        return {}
    if isinstance(value, list):
        value = {"_default": value}
    if not isinstance(value, dict) or len(value) > 16:
        raise ValueError("invalid returned vectors")
    count = 0
    for name, vector in value.items():
        if (
            not isinstance(name, str)
            or not name
            or len(name) > 128
            or not isinstance(vector, list)
        ):
            raise ValueError("invalid vector identity")
        rows = vector if vector and isinstance(vector[0], list) else [vector]
        dimensions = len(rows[0]) if rows else 0
        if dimensions > 8192:
            raise ValueError("vector dimension bound exceeded")
        for row in rows:
            if not isinstance(row, list) or len(row) != dimensions:
                raise ValueError("inconsistent multivector dimensions")
            count += len(row)
            if count > 262144 or any(
                type(n) not in (int, float) or not math.isfinite(n) for n in row
            ):
                raise ValueError("invalid or over-budget vector data")
    return value


async def inspect_object(
    object_id: str,
    *,
    source_version_id: str | None = None,
    index_conversation_digest: str | None = None,
) -> dict[str, Any]:
    """Read one exact scoped AI index object and its actual numeric vectors.

    Inputs: UUID and optional expected source-version/index-generation bindings.
    Output: properties, validated vectors and honest index-native source range.
    Effects: one bounded Weaviate read, no provider/PG/write. Pick on explicit
    Inspect; a changed binding fails rather than silently inspecting a replacement.
    """
    try:
        if str(UUID(object_id)) != object_id.lower():
            raise ValueError("noncanonical UUID")
    except (ValueError, AttributeError):
        raise imported.ImportedError("Invalid AI index object identity.", 422) from None
    for expected in (source_version_id, index_conversation_digest):
        if expected is not None and (
            not isinstance(expected, str) or not expected or len(expected) > 200
        ):
            raise imported.ImportedError("Invalid expected index binding.", 422)
    collection = settings.ai_topic_weaviate_class
    if not re.fullmatch(r"[A-Z][A-Za-z0-9_]{0,127}", collection):
        raise imported.ImportedError(
            "AI topic search collection is not configured safely."
        )
    matter = imported.live_matter()
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                f"{settings.imported_weaviate_url.rstrip('/')}/v1/objects/{collection}/{object_id}?include=vector"
            )
        if response.status_code != 200 or len(response.content) > 8 * 1024 * 1024:
            raise ValueError("object unavailable or over budget")
        obj = response.json()
        props = obj["properties"]
        if (
            obj.get("id") != object_id
            or obj.get("class") != collection
            or not isinstance(props, dict)
            or props.get("matter_id") != matter
            or props.get("record_kind") != "ai_chat_chunk"
            or (
                source_version_id is not None
                and props.get("source_version_id") != source_version_id
            )
            or (
                index_conversation_digest is not None
                and props.get("conversation_digest") != index_conversation_digest
            )
        ):
            raise ValueError("out of scope or changed object")
        json.dumps(props, allow_nan=False)
        vectors = _vectors(obj.get("vectors") or obj.get("vector"))
        item = _item({**props, "_additional": {"id": object_id}}, "")
        return {
            "collection": collection,
            "object_id": object_id,
            "properties": props,
            "vectors": vectors,
            "item": item,
            "origin": "ai",
            "promotion_policy": "forbidden",
        }
    except (
        httpx.HTTPError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
    ):
        raise imported.ImportedError(
            "AI object inspection is unavailable or its source binding changed. Retry the search."
        ) from None


async def neighbors(
    object_id: str,
    vector_name: str,
    *,
    source_version_id: str | None = None,
    index_conversation_digest: str | None = None,
) -> dict[str, Any]:
    """Find bounded AI neighbors using the stored object's selected vector space.

    Inputs: exact object/source binding and a returned vector name. Output: at most
    ten same-matter AI hits and literal distances. Effects: scoped object read
    and one Weaviate nearObject query. No embedding/provider or similarity-based
    source consolidation. Pick for neighborhood navigation, not a visual map.
    """
    inspected = await inspect_object(
        object_id,
        source_version_id=source_version_id,
        index_conversation_digest=index_conversation_digest,
    )
    return await _neighbor_page(inspected, vector_name)


async def _neighbor_page(inspected: dict, vector_name: str, *, include_vectors: bool = False) -> dict:
    """Read independently scoped neighbors of an already inspected index object.

    Inputs: checked object, actual vector name and optional numeric return. Output:
    at most ten neighbors. Effects: one bounded Weaviate read. Reuse for numeric
    navigation and map input without dispatching an embedder or changing sources.
    """
    object_id = inspected["object_id"]
    if vector_name not in inspected["vectors"] or not inspected["vectors"][vector_name]:
        raise imported.ImportedError("The selected stored vector is unavailable.", 422)
    filters = {"matter_id": imported.live_matter(), "record_kind": "ai_chat_chunk"}
    where = (
        "{operator:And,operands:["
        + ",".join(_equal(k, v) for k, v in filters.items())
        + "]}"
    )
    target = (
        ""
        if vector_name == "_default"
        else f",targetVectors:[{json.dumps(vector_name)}]"
    )
    fields = FIELDS.replace("id score", "id distance")
    if include_vectors:
        if vector_name != "_default" and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", vector_name):
            raise imported.ImportedError("The vector name cannot be projected safely.", 422)
        vector_field = "vector" if vector_name == "_default" else f"vectors {{ {vector_name} }}"
        fields = fields.replace("id distance", f"id distance {vector_field}")
    collection = inspected["collection"]
    graph = f"{{Get{{{collection}(limit:11,nearObject:{{id:{json.dumps(object_id)}{target}}},where:{where}){{{fields}}}}}}}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                f"{settings.imported_weaviate_url.rstrip('/')}/v1/graphql",
                json={"query": graph},
            )
        payload = response.json()
        if response.status_code != 200 or payload.get("errors") or len(response.content) > 8 * 1024 * 1024:
            raise ValueError("neighbor query rejected")
        rows = payload["data"]["Get"][collection] or []
        if not isinstance(rows, list) or len(rows) > 11:
            raise ValueError("invalid neighbor page")
        items, seen = [], {object_id}
        for row in rows:
            if not isinstance(row, dict) or any(
                row.get(k) != v for k, v in filters.items()
            ):
                raise ValueError("neighbor escaped source scope")
            key = row["_additional"]["id"]
            distance = row["_additional"].get("distance")
            if type(distance) not in (int, float) or not math.isfinite(distance):
                raise ValueError("invalid vector distance")
            if key not in seen:
                item = {**_item(row, ""), "distance": distance}
                if include_vectors:
                    raw = row["_additional"].get("vector") if vector_name == "_default" else row["_additional"].get("vectors", {}).get(vector_name)
                    selected = _vectors({vector_name: raw})[vector_name]
                    if not selected or isinstance(selected[0], list):
                        raise ValueError("map requires one complete vector per object")
                    item["vector"] = selected
                items.append(item)
                seen.add(key)
        return {
            "collection": collection,
            "object_id": object_id,
            "vector_name": vector_name,
            "items": items[:10],
            "origin": "ai",
            "promotion_policy": "forbidden",
        }
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise imported.ImportedError(
            "AI vector neighbors are unavailable. Retry the neighborhood query."
        ) from None


async def vector_map(object_id: str, vector_name: str, *, source_version_id: str | None = None,
                     index_conversation_digest: str | None = None) -> dict[str, Any]:
    """Project one scoped stored-vector neighborhood into a source-linked 2D map.

    Inputs: anchor UUID, returned single-vector space and expected source/index
    bindings. Output: bounded coordinates plus exact per-point index locators.
    Effects: Weaviate reads and bounded local PCA only; no embedding/provider,
    PG bodies, consolidation or writes. Choose for the visual map, not a global
    corpus layout. A read is live and does not claim a collection snapshot.
    """
    from app.service.ai_vector_projection import project

    inspected = await inspect_object(object_id, source_version_id=source_version_id,
                                     index_conversation_digest=index_conversation_digest)
    vector = inspected["vectors"].get(vector_name)
    if not vector or isinstance(vector[0], list):
        raise imported.ImportedError("Choose a stored single-vector space for the map.", 422)
    nearby = await _neighbor_page(inspected, vector_name, include_vectors=True)
    items = [inspected["item"], *[{k: v for k, v in item.items() if k != "vector"} for item in nearby["items"]]]
    vectors = [vector, *[item["vector"] for item in nearby["items"]]]
    try:
        coordinates = project(vectors)
    except (ValueError, ArithmeticError):
        raise imported.ImportedError("The stored vectors cannot be projected consistently. Retry the map.") from None
    return {"contract": "ai-vector-map/v1", "collection": inspected["collection"], "anchor_id": object_id,
            "vector_name": vector_name, "projection": {key: value for key, value in coordinates.items() if key != "points"},
            "points": [{"object_id": item["object_id"], "x": xy[0], "y": xy[1], "item": item}
                       for item, xy in zip(items, coordinates["points"], strict=True)],
            "origin": "ai", "promotion_policy": "forbidden"}


def _equal(name: str, value: str) -> str:
    """Encode one exact GraphQL text filter without interpolating caller syntax.

    Inputs: internal field name and value. Output: filter clause. Effects: none.
    Choose over hand-quoting query or source identifiers.
    """
    return f"{{path:[{json.dumps(name)}],operator:Equal,valueText:{json.dumps(value)}}}"


def _cursor(scope: list[Any], offset: int) -> str:
    """Encode a continuation bound to the complete search and collection scope.

    Inputs: scope and next raw offset. Output: opaque cursor. Effects: none.
    This is pagination state, never an authorization or snapshot token.
    """
    return (
        base64.urlsafe_b64encode(json.dumps([scope, offset]).encode())
        .decode()
        .rstrip("=")
    )


def _offset(cursor: str | None, scope: list[Any]) -> int:
    """Reject a changed or malformed search continuation before upstream I/O.

    Inputs: optional cursor and current scope. Output: bounded offset. Effects:
    none. Choose over allowing paging from a different query/filter combination.
    """
    if cursor is None:
        return 0
    try:
        previous, offset = json.loads(
            base64.b64decode(
                cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True
            )
        )
        if previous != scope or type(offset) is not int or not 0 <= offset <= 1000:
            raise ValueError()
        return offset
    except (ValueError, TypeError, UnicodeError):
        raise imported.ImportedError(
            "Search changed or cursor expired. Search again.", 422
        ) from None


def _item(row: dict[str, Any], query: str) -> dict[str, Any]:
    """Carry index-native provenance without inventing a master or exact-match turn.

    Inputs: independently scoped row and query. Output: snippet/inspection item.
    Effects: none. Distinct repeated turns keep their object identities; identical
    text is never a deduplication key. Missing locators remain visibly unavailable.
    """
    additional = row.get("_additional") or {}
    object_id = additional.get("id")
    if not isinstance(object_id, str) or not object_id:
        raise ValueError("missing object identity")
    score = float(additional.get("score") or 0)
    if not math.isfinite(score):
        raise ValueError("invalid score")
    first, last = row.get("first_turn"), row.get("last_turn")
    has_range = type(first) is int and type(last) is int and 0 <= first <= last
    version = row.get("source_version_id")
    uri = row.get("source_key")
    conversation = row.get("conversation_id")
    digest = row.get("conversation_digest")
    locator = None
    if has_range and all(
        isinstance(v, str) and v for v in (version, uri, conversation, digest)
    ):
        locator = {
            "contract": "ai-topic-source/v1",
            "source_version_id": version,
            "source_uri": uri,
            "source_sha256": row.get("source_sha256") or None,
            "conversation_id": conversation,
            "index_conversation_digest": digest,
            "first_turn": first,
            "last_turn": last,
            "precision": "indexed_turn_range",
            "master_generation": None,
            "branch_id": None,
            "exact_match_turn": None,
            "origin": "ai",
            "promotion_policy": "forbidden",
        }
    return {
        "object_id": object_id,
        "title": row.get("conversation_title") or "Untitled conversation",
        "body": imported._snippet(row.get("text") or "", query),
        "service": row.get("service"),
        "topics": row.get("topics") or [],
        "score": score,
        "source_version_id": version or None,
        "source_uri": uri or None,
        "locator": locator,
        "open_unavailable_reason": None
        if locator
        else "The indexed source range is incomplete.",
    }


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
    offset = _offset(cursor, scope)
    where = (
        "{operator:And,operands:["
        + ",".join(_equal(k, v) for k, v in filters.items())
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
            item = _item(row, query)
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
        "next_cursor": _cursor(scope, next_offset)
        if more and next_offset <= 1000
        else None,
        "window_limit_reached": more and next_offset > 1000,
        "note": "Keyword results from indexed AI topics. Source ranges are available when indexed; "
        "exact master-turn and branch mapping is not supplied by this index. AI content remains context.",
    }
