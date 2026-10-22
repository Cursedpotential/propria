"""Verify controlled portable AI indexing against an isolated existing Weaviate service.

Inputs: explicit base URL, WbU09-only class and output receipt directory. Outputs:
retained JSON receipt with exact source opening, replay and delta readbacks.
Effects: synthetic schema creation/upserts/reads only; no deletes, originals, PG,
models or real corpus access. Select for U09 integration proof, never deployment.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
from pathlib import Path
from unittest.mock import patch

from server.context_chunks.portable_ai import delta, open_source, prepare
from server.context_chunks.portable_ai_store import PortableAIStore


class ControlledBoundaries:
    """Supply recorded topic boundaries; inputs: blocks; output: firsts; no inference."""

    def firsts(self, lines):
        return list(range(0, len(lines), 2))


def verify(base_url: str, collection: str, output: Path) -> dict:
    """Index/read/replay/change synthetic U03 content and retain explicit proof limits.

    Inputs: isolated class/base/output. Output: verified receipt or exception.
    Effects: named test class only, retained output files; no deletion or global
    search. Fixed vectors prove transport/idempotency, not embedding quality.
    """
    if not re.fullmatch(r"WbU09Portable20261021[A-Za-z0-9]*", collection):
        raise ValueError(
            "verification writes require the explicit U09 synthetic class prefix"
        )
    fixture = Path(__file__).resolve().parents[1] / "tests/fixtures/u09-portable-master"
    manifest = json.loads((fixture / "manifest.json").read_text(encoding="utf-8"))
    units = [
        json.loads(line)
        for line in (fixture / "records/units.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    store = PortableAIStore(base_url, collection, vector_name="text_fixture")
    schema_added = store.ensure_collection()
    plan = prepare(
        manifest,
        units,
        engine=ControlledBoundaries(),
        recipe="controlled-u03-boundaries/v1; no Neural inference",
    )
    vectors = []

    def publish(current):
        recipe = "synthetic-fixed-vector/2d; no model"
        needed = store.vector_requirements(current, embedding_recipe=recipe)
        vectors.extend(needed)
        return store.publish(
            current,
            embedding_recipe=recipe,
            vectors={key: [1.0, 0.0] for key in needed},
        )

    first = publish(plan)
    assert first["complete"], first
    first_calls = len(vectors)
    hits = store.search(plan, "Again")
    assert len(hits) == 1 and len(hits[0]["matches"]) == 2, hits
    opened = [open_source(manifest, units, locator) for locator in hits[0]["matches"]]
    assert [r["pin"]["unit_id"] for r in opened] == ["unit:0", "unit:1"]
    tool_hit = store.search(plan, "Tool result", branch_id="branch:alternative")
    assert len(tool_hit) == 1, tool_hit
    branch_opened = open_source(manifest, units, tool_hit[0]["matches"][0])
    replay = publish(plan)
    assert replay["complete"] and all(
        r["action"] == "reused" for r in replay["items"]
    ), replay
    assert len(vectors) == first_calls
    units[0]["source_refs"].append(
        {"source_id": "source:browser", "locator": "heading:User:0"}
    )
    contributed = prepare(
        manifest, units, engine=ControlledBoundaries(), recipe=plan["recipe"]
    )
    metadata = publish(contributed)
    assert metadata["complete"] and len(vectors) == first_calls, metadata
    assert len(store.search(contributed, "Again")) == 1
    old_manifest, old_units = copy.deepcopy(manifest), copy.deepcopy(units)
    manifest["generation"] = 2
    units[3]["content"][0]["text"] += " Changed controlled suffix."
    changed = prepare(
        manifest, units, engine=ControlledBoundaries(), recipe=plan["recipe"]
    )
    changes = delta(contributed, changed)
    assert (
        len(changes["new"]) == 1
        and len(changes["reused"]) == 2
        and len(changes["inactive"]) == 1
    ), changes
    final = publish(changed)
    assert final["complete"] and len(vectors) == first_calls + 1, final
    current = store.search(changed, "Changed controlled suffix")
    assert len(current) == 1
    final_opened = open_source(manifest, units, current[0]["matches"][0])
    assert final_opened["pin"]["generation"] == 2
    same_phrase = store.search(changed, "Complementary browser turn")
    assert len(same_phrase) == 1 and same_phrase[0]["object_id"] in changes["new"], (
        same_phrase
    )
    assert not set(changes["inactive"]) & {hit["object_id"] for hit in same_phrase}
    try:
        open_source(old_manifest, old_units, current[0]["matches"][0])
    except ValueError:
        pass
    else:
        raise AssertionError("stale master generation was accepted")
    assert store.count() == len(plan["chunks"]) + 1
    native_root = fixture.parent / "u09-native-master"
    native_manifest = json.loads(
        (native_root / "manifest.json").read_text(encoding="utf-8")
    )
    native_units = [
        json.loads(line)
        for shard in native_manifest["record_sets"]
        if shard["kind"] == "units"
        for line in (native_root / shard["path"])
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    native_plan = prepare(
        native_manifest,
        native_units,
        engine=ControlledBoundaries(),
        recipe=plan["recipe"],
    )
    native_publish = publish(native_plan)
    assert native_publish["complete"], native_publish
    native_hits = store.search(native_plan, "Repeated")
    assert len(native_hits) == 2, native_hits
    native_locator = next(
        m
        for hit in native_hits
        for m in hit["matches"]
        if len(m["native_components"]) == 2
    )
    native_opened = open_source(native_manifest, native_units, native_locator)
    assert {row["source_version_id"] for row in native_opened["native_components"]} == {
        "source:one",
        "source:two",
    }
    assert all(
        row["precision"] == "native_component"
        for row in native_opened["native_components"]
    )
    assert store.count() == len(plan["chunks"]) + 1 + len(native_plan["chunks"])
    from server.analysis import ai_context as context

    request = {
        "contract_version": "portable-ai-context/v1",
        "request_id": collection,
        "master_ref": {
            "uri": fixture.as_uri(),
            "master_id": "master:synthetic",
            "generation": 1,
        },
    }
    with patch.dict(
        os.environ,
        {
            "AI_CONTEXT_ROOT": str(output.resolve() / "worker-stages"),
            "AI_CONTEXT_MASTER_ROOT": str(fixture.parent),
        },
    ):
        tagged_stage = context.portable_scan_tag(request, segmenter=False)
        assert (
            tagged_stage["status"] == "partial"
            and not tagged_stage["coverage"]["full_body_scan"]
        )
        request["scan_tag_ref"] = tagged_stage["bundle_ref"]
        split_stage = context.portable_split(request)
        request["split_ref"] = split_stage["bundle_ref"]
        chunk_stage = context.portable_chunk(request)
        request["chunk_ref"] = chunk_stage["bundle_ref"]
        stage_plan = context._portable_read(request, "chunk")["plan"]
        stage_publish = publish(stage_plan)
        assert stage_publish["complete"]
        stage_hits = store.search(stage_plan, "Tool result")
        assert len(stage_hits) == 1
        stage_opened = open_source(
            json.loads((fixture / "manifest.json").read_text()),
            [
                json.loads(line)
                for line in (fixture / "records/units.jsonl").read_text().splitlines()
            ],
            stage_hits[0]["matches"][0],
        )
        assert stage_opened["pin"]["unit_id"] == "unit:2"
        assert context.portable_scan_tag(request, segmenter=False) == tagged_stage
        assert context.portable_chunk(request) == chunk_stage
    receipt = {
        "passed": True,
        "collection": collection,
        "schema_added": schema_added,
        "first": first,
        "replay": replay,
        "metadata": metadata,
        "delta": changes,
        "final": final,
        "actual_vector_port_calls": len(vectors),
        "retained_object_count": store.count(),
        "repeated_phrase_result": hits,
        "branch_opened": branch_opened,
        "final_opened": final_opened,
        "current_generation_same_phrase_hits": same_phrase,
        "native_publish": native_publish,
        "native_hits": native_hits,
        "native_opened": native_opened,
        "separate_stages": {
            "scan_tag": tagged_stage,
            "split": split_stage,
            "chunk": chunk_stage,
            "publication": stage_publish,
            "source_opened": stage_opened,
        },
        "native_source_fixture": "U03 5577b2eedc21e4c5a0e4c12c54870b706004017b complementary native JSON fixture, retained OVH test closure",
        "source_fixture": "U03 2e83c9346322a90589058872741d6a5fab0be58c retained synthetic closure",
        "limits": [
            "Fixed 2D vectors; no semantic quality claim",
            "Controlled boundaries for old delta fixture; real Chonkie1.7.0 on separate staged fixture; no Neural/model inference",
            "Isolated Weaviate integration; production loader/Activity/reader not wired",
            "No original hashes required or computed",
        ],
        "cleanup": "Retained synthetic collection and receipts; no DELETE/quarantine performed",
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "weaviate.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    # Exchange this actual Python-generated locator with the TypeScript callback test.
    (output / "source-open-fixture.json").write_text(
        json.dumps(
            {
                "loaded": {"manifest": native_manifest, "units": native_units},
                "locator": native_locator,
                "expected": native_opened,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return {
        "passed": True,
        "collection": collection,
        "objects": store.count(),
        "vector_calls": len(vectors),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.base_url, args.collection, args.output)))
