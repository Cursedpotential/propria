"""Verify actual document publication and passage search in an isolated synthetic class.

Inputs: explicit VPS fixture root, Weaviate URL and U09 class. Output: retained
producer/search/sentinel receipt. Effects: synthetic retained files and additive
synthetic class writes only. No provider, PG, deletion or case-corpus operation;
fixed vectors establish transport and exact citations, not semantic quality.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

from app.service import document_passage_search as search

from server.analysis import document_context as producer
from server.context_chunks.store import ChunkStore, _text, _texts


async def verify(base_url: str, collection: str, root: Path) -> dict:
    """Run real stages and BM25 against owned synthetic storage, then read sentinels.

    Inputs: explicit isolated class and task root. Output: durable proof. Effects:
    bounded server files/schema/objects and HTTP reads; no existing class writes.
    """
    if (
        sys.platform == "win32"
        or not re.fullmatch(r"WbU09Narrative20261024[A-Za-z0-9]*", collection)
        or not root.is_absolute()
        or root.is_symlink()
        or "wb-u09-narrative-20261024" not in root.parts
    ):
        raise ValueError(
            "an authorized VPS U09 synthetic fixture root/class is required"
        )
    root.mkdir(parents=True, exist_ok=True)
    text = (
        "# Opening needle 😀\r\n"
        + "Full retained café 漢字 needle paragraph.\r\n\r\n" * 360
        + "# Ending needle 🧭\r\nComplete closing source.\r\n"
    )
    source = root / "source.md"
    if source.exists() and source.read_bytes() != text.encode():
        raise ValueError("synthetic source already differs")
    if not source.exists():
        source.write_bytes(text.encode())
    os.environ.update(
        AI_CONTEXT_SOURCE_ROOT=str(root),
        DOCUMENT_CONTEXT_ROOT=str(root / "derived"),
        CONTEXT_SEARCH_WEAVIATE_URL=base_url,
        CONTEXT_SEARCH_DOCUMENT_COLLECTION=collection,
    )
    properties = [
        _text(name, "word" if name in {"body", "search_text"} else "field")
        for name in (
            "body",
            "search_text",
            "source_version_id",
            "source_format",
            "record_kind",
            "origin_system",
            "extractor",
            "ingest_run_id",
            "embed_model",
        )
    ]
    properties.append(_texts("provenance"))
    seed = ChunkStore(
        base_url,
        collection,
        vector_name="text_nim",
        properties=properties,
        description="U09 retained synthetic document producer/search verification; no case corpus",
    )
    schema = seed.ensure_collection()
    params = {
        "contract_version": producer.VERSION,
        "pipeline_recipe": producer.PIPELINE_RECIPE,
        "source_ref": source.as_uri(),
        "source_version_id": str(uuid5(NAMESPACE_URL, collection + "/source-version")),
        "source_kind": "narrative",
        "source_format": "markdown",
        "title": "Synthetic complete account",
        "attribution": "owner_account",
        "request_id": collection + "-request",
        "source_workflow_id": "context-source:synthetic-original",
        "workflow_id": "context-source:synthetic-original",
    }
    receipts = []
    refs = {
        "retain": "retained_ref",
        "decode": "decoded_ref",
        "scan_tag": "scan_tag_ref",
        "split": "split_ref",
        "chunk": "prepared_ref",
        "embed": "embeddings_ref",
        "publish": "publication_ref",
    }

    class Embedder:
        """Provide deterministic fixed vectors with zero external model calls."""

        model = "synthetic-document-2048"
        batch_size = 2

        def embed(self, texts):
            """Return one ordered nonzero vector per complete synthetic passage."""
            return [[0.25] * 2048 for _ in texts]

    store = producer._store()
    for name in (
        "retain",
        "decode",
        "scan_tag",
        "split",
        "chunk",
        "embed",
        "publish",
        "verify",
    ):
        kwargs = (
            {"segmenter": False}
            if name == "scan_tag"
            else {"embedder": Embedder()}
            if name == "embed"
            else {"store": store}
            if name in {"publish", "verify"}
            else {}
        )
        result = getattr(producer, name)(params, **kwargs)
        receipts.append(result)
        for pin in (
            "pipeline_recipe",
            "generation_ref",
            "chunker_id",
            "source_workflow_id",
        ):
            params[pin] = result[pin]
        if name in refs:
            params[refs[name]] = result["bundle_ref"]
    expected, prepared = producer._objects(params, store)
    sentinel_objects = []
    for name in ("foreign-version", "human-record", "incompatible-extractor"):
        item = deepcopy(expected[0])
        item["id"] = str(uuid5(NAMESPACE_URL, collection + "/" + name))
        item["properties"][
            {
                "foreign-version": "source_version_id",
                "human-record": "record_kind",
                "incompatible-extractor": "extractor",
            }[name]
        ] = "unrelated-synthetic"
        store.add(item)
        sentinel_objects.append(item)
    before = {item["id"]: store.get(item["id"]) for item in sentinel_objects}
    document = {
        "workflow_id": "context-source:synthetic-resumed-attempt",
        "source_workflow_id": params["source_workflow_id"],
        "source_version_ref": params["source_version_id"],
        "body_ref": prepared["body_ref"],
        "text": text,
    }
    with patch.object(search.settings, "imported_weaviate_url", base_url):
        page = await search.search(document, document["workflow_id"], "needle")
    assert {item["object_id"] for item in page["items"]} == {
        item["id"] for item in expected
    }, page
    for item in page["items"]:
        locator = item["locator"]
        assert item["text"] == text[locator["start"] : locator["end"]]
        assert (
            locator["workflow_id"] == document["workflow_id"]
            and locator["source_workflow_id"] == params["source_workflow_id"]
        )
    assert min(item["locator"]["start"] for item in page["items"]) == 0
    assert max(item["locator"]["end"] for item in page["items"]) == len(text)
    after = {item["id"]: store.get(item["id"]) for item in sentinel_objects}
    assert before == after
    receipt = {
        "passed": True,
        "collection": collection,
        "schema_added": schema,
        "stages": receipts,
        "search": page,
        "publication_count": len(expected),
        "excluded_sentinel_count": len(before),
        "sentinels_unchanged": before == after,
        "external_provider_calls": 0,
        "source_codepoints": len(text),
        "limits": [
            "Synthetic real Weaviate HTTP proof; fixed vectors, no semantic quality claim",
            "Actor authorization is separately tested through the actual BFF route",
            "No production deployment, PG, case corpus, delete or paid provider call",
        ],
    }
    output = root / "receipt.json"
    output.write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {
        key: receipt[key]
        for key in (
            "passed",
            "collection",
            "publication_count",
            "excluded_sentinel_count",
            "sentinels_unchanged",
            "external_provider_calls",
        )
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(verify(args.base_url, args.collection, args.root))))
