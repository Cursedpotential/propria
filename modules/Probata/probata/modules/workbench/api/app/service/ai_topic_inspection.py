"""Inspect one retained AI index object, its stored vectors, neighbors and 2D map.

Inputs: canonical object UUID, expected source/index bindings and a returned vector name.
Outputs: validated properties and vectors, bounded same-matter neighbors and source-linked
map points. Effects: bounded Weaviate reads only; no embedding, PostgreSQL or writes.
Pick these over keyword `search` when anchored on one known index object.
"""

from __future__ import annotations

import json
import math
import re
from typing import Any
from uuid import UUID

import httpx

from app.config import settings
from app.service import imported
from app.service.ai_topic_items import FIELDS, equal_filter, build_item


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
        item = build_item({**props, "_additional": {"id": object_id}}, "")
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
        + ",".join(equal_filter(k, v) for k, v in filters.items())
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
                item = {**build_item(row, ""), "distance": distance}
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
