"""Verify read-only BFF vector inspection/neighborhoods against isolated Weaviate data.

Inputs: explicit service URL, U09 synthetic collection and receipt output path.
Outputs: actual inspection/neighbor readbacks and scope rejection receipt. Effects:
synthetic schema/upserts/reads only; no deletes, case data, model or PG operation.
Choose for transport proof; fixed vectors do not establish semantic quality.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

from app.service import ai_topic_search as search

from server.context_chunks.store import ChunkStore, _text, _texts


async def verify(base_url: str, collection: str, output: Path) -> dict:
    """Seed controlled objects and call actual inspection/neighborhood domain methods.

    Inputs: owned synthetic class/base/output. Output: retained proof. Effects:
    explicit isolated Weaviate writes followed by BFF reads; temporary process-only
    settings bind the synthetic matter, never a persisted alternate case identity.
    """
    if not re.fullmatch(r"WbU09VectorInspect202610(?:21|23)[A-Za-z0-9]*", collection):
        raise ValueError("an isolated U09 verification class is required")
    text_fields = [
        "text",
        "record_kind",
        "service",
        "conversation_id",
        "conversation_title",
        "source_key",
        "source_sha256",
        "source_version_id",
        "matter_id",
        "conversation_digest",
    ]
    properties = [
        _text(name, "word" if name == "text" else "field") for name in text_fields
    ]
    properties += [_texts("topics")]
    properties += [
        {"name": name, "dataType": ["int"]}
        for name in ("first_turn", "last_turn", "chunk_index")
    ]
    store = ChunkStore(
        base_url,
        collection,
        vector_name="text_fixture",
        properties=properties,
        description="U09 retained synthetic vector inspection test; no case corpus",
    )
    schema_added = store.ensure_collection()
    matter = "11111111-1111-4111-8111-111111111111"
    ids = {
        name: str(uuid5(NAMESPACE_URL, collection + "/" + name))
        for name in ("source", "neighbor", "other", "foreign", "human")
    }
    objects = []
    for name, vector in (
        ("source", [1.0, 0.0]),
        ("neighbor", [0.95, 0.05]),
        ("other", [0.0, 1.0]),
        ("foreign", [1.0, 0.0]),
        ("human", [1.0, 0.0]),
    ):
        props = {
            "text": "Synthetic " + name + " retained conversation",
            "conversation_title": "Synthetic " + name,
            "record_kind": "human_message" if name == "human" else "ai_chat_chunk",
            "service": "chatgpt",
            "conversation_id": "native:" + name,
            "source_key": "b2://synthetic/" + name + ".json",
            "source_version_id": ids[name],
            "matter_id": "foreign-synthetic-matter" if name == "foreign" else matter,
            "conversation_digest": "synthetic-index-generation-1",
            "first_turn": 0,
            "last_turn": 1,
            "chunk_index": 0,
            "topics": ["synthetic"],
        }
        objects.append(
            {
                "id": ids[name],
                "class": collection,
                "properties": props,
                "vectors": {"text_fixture": vector},
            }
        )
    store.upsert(objects)
    with (
        patch.object(search.settings, "ai_topic_weaviate_class", collection),
        patch.object(search.settings, "imported_weaviate_url", base_url),
        patch.object(search.imported, "live_matter", lambda: matter),
    ):
        inspected = await search.inspect_object(
            ids["source"],
            source_version_id=ids["source"],
            index_conversation_digest="synthetic-index-generation-1",
        )
        assert inspected["vectors"] == {"text_fixture": [1.0, 0.0]}, inspected
        adjacent = await search.neighbors(
            ids["source"], "text_fixture", source_version_id=ids["source"]
        )
        assert {item["object_id"] for item in adjacent["items"]} == {
            ids["neighbor"],
            ids["other"],
        }, adjacent
        assert adjacent["items"][0]["object_id"] == ids["neighbor"]
        mapped = await search.vector_map(ids["source"], "text_fixture", source_version_id=ids["source"],
                                         index_conversation_digest="synthetic-index-generation-1")
        assert mapped["projection"]["point_count"] == 3, mapped
        assert {point["object_id"] for point in mapped["points"]} == {ids["source"], ids["neighbor"], ids["other"]}
        assert all(point["item"]["locator"]["source_version_id"] == point["object_id"] for point in mapped["points"])
        rejected = []
        for name in ("foreign", "human"):
            try:
                await search.inspect_object(ids[name])
            except search.imported.ImportedError:
                rejected.append(name)
            else:
                raise AssertionError("out of scope object was accepted")
        try:
            await search.inspect_object(
                ids["source"], source_version_id="changed-source"
            )
        except search.imported.ImportedError:
            rejected.append("changed-source")
        else:
            raise AssertionError("changed source binding was accepted")
    receipt = {
        "passed": True,
        "collection": collection,
        "schema_added": schema_added,
        "retained_object_count": store.count(),
        "inspected": inspected,
        "neighbors": adjacent,
        "map": mapped,
        "rejected": rejected,
        "limits": [
            "Five synthetic objects and fixed2D vectors; no semantic quality claim",
            "Actual Weaviate1.38 reads through BFF domain methods; no HTTP deployment claim",
            "No PG, provider, source consolidation, delete or quarantine operation",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {
        "passed": True,
        "collection": collection,
        "neighbors": len(adjacent["items"]),
        "rejected": rejected,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(verify(args.base_url, args.collection, args.output))))
