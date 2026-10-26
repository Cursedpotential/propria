"""Test U09 against U03's retained portable fixture; no original data or deletion.

Run directly with module PYTHONPATH and uv-managed jsonschema/httpx. The recording
engine tests mapping, not Neural inference. The live verifier separately exercises
the same adapter against an isolated Weaviate collection with fixed test vectors.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx

from server.context_chunks.portable_ai import (
    delta,
    from_segment_chunks,
    matches,
    open_source,
    prepare,
)
from server.context_chunks.portable_ai_store import PortableAIStore

FIXTURE = Path(__file__).parent / "fixtures" / "u09-portable-master"
RECIPE = "controlled-boundary-fixture/v1; no neural inference"


def loaded():
    """Load actual U03 fixture files; output: manifest/units; effects: fixture reads only."""
    manifest = json.loads((FIXTURE / "manifest.json").read_text(encoding="utf-8"))
    units = [
        json.loads(line)
        for line in (FIXTURE / "records/units.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    return manifest, units


class RecordingEngine:
    """Use deterministic fixture boundaries; input: text blocks; output: firsts; no model calls."""

    def firsts(self, lines):
        return list(range(0, len(lines), 2))


def prepared(manifest, units):
    return prepare(manifest, units, engine=RecordingEngine(), recipe=RECIPE)


def publish_fixture(store, plan, recipe, calls):
    """Prepare synthetic vectors separately from publishing; no embedding provider."""
    needed = store.vector_requirements(plan, embedding_recipe=recipe)
    calls.extend(needed)
    return store.publish(
        plan, embedding_recipe=recipe, vectors={key: [1.0, 0.0] for key in needed}
    )


class RecordingStore:
    """Record exact existing ChunkStore REST calls without contacting a service."""

    def __init__(self):
        self.objects = {}
        self.writes = 0
        self.unknown_after_write = False
        self.client = httpx.Client(transport=httpx.MockTransport(self.request))
        self.store = PortableAIStore(
            "http://synthetic",
            "WbU09Fixture",
            vector_name="text_fixture",
            http=self.client,
        )

    def request(self, request):
        if request.method == "GET":
            key = request.url.path.rsplit("/", 1)[1]
            obj = self.objects.get(key)
            return httpx.Response(200 if obj else 404, json=obj or {})
        if request.url.path == "/v1/batch/objects":
            body = json.loads(request.content)
            for obj in body["objects"]:
                self.objects[obj["id"]] = copy.deepcopy(obj)
                self.writes += 1
            if self.unknown_after_write:
                self.unknown_after_write = False
                raise httpx.ReadTimeout("synthetic timeout after accepted write")
            return httpx.Response(
                200,
                json=[
                    {"id": obj["id"], "result": {"status": "SUCCESS"}}
                    for obj in body["objects"]
                ],
            )
        raise AssertionError("unexpected transport path")


class PortableAITests(unittest.TestCase):
    def setUp(self):
        self.manifest, self.units = loaded()

    def test_v2_source_open_uses_shared_strict_resolver_and_never_primary_fallback(self):
        path = Path(__file__).resolve().parents[1] / "modules/workbench/web/src/lib/fixtures/u04-crossformat-master.json"
        fixture = json.loads(path.read_text(encoding="utf-8"))
        manifest, units = fixture["loaded"]["manifest"], fixture["loaded"]["units"]
        by_id = {unit["id"]: unit for unit in units}
        row = next(row for row in manifest["extensions"]["propria.locators"]
                   if row["contract"] == "ai-master-locator/v2" and row["source_version_id"] == "source:html"
                   and by_id[row["unit_id"]]["content"][0].get("text"))
        unit = by_id[row["unit_id"]]
        phrase = unit["content"][0]["text"][:20]
        locator = next(m for hit in matches(prepared(manifest, units), phrase) for m in hit["matches"]
                       if m["unit_id"] == unit["id"] and m["block_index"] == 0)
        opened = open_source(manifest, units, locator)
        ref = {"source_id": row["source_version_id"], "locator": row["native_locator"]}
        expected = next(e["value"] for e in fixture["expected"] if e["ref"] == ref)
        self.assertEqual(next(v["value"] for v in opened["resolved_native_sources"] if v["source_ref"] == ref), expected)
        self.assertEqual(next(r for r in opened["native_components"] if r["source_version_id"] == ref["source_id"])["conversation_id"], row["conversation_id"])
        for mode in ("missing", "ambiguous", "missing_shared", "negative"):
            changed = copy.deepcopy(units)
            target = next(u for u in changed if u["id"] == unit["id"])
            target["extensions"]["propria.native"] = "WRONG PRIMARY FALLBACK"
            contributions = target["extensions"]["propria.contributions"]
            selected = next(c for c in contributions if c["source_ref"] == ref)
            if mode == "missing":
                target["extensions"]["propria.contributions"] = [c for c in contributions if c["source_ref"] != ref]
            elif mode == "ambiguous":
                contributions.append(copy.deepcopy(selected))
            else:
                selected["text_slots"] = [{"path": [], "parts": [{"unit_id": "missing" if mode == "missing_shared" else unit["id"],
                    "content_index": -1 if mode == "negative" else 0, "start": 0, "end": 1}]}]
            self.assertTrue(matches(prepared(manifest, changed), phrase))  # context/search remains available
            with self.assertRaises(ValueError):
                open_source(manifest, changed, locator)

    def test_retained_scan_tag_split_chunk_stages_are_separate_and_retry_without_model(
        self,
    ):
        from server.analysis import ai_context as context
        from server.analysis import ai_context_segments as segments

        root = (
            Path(__file__).resolve().parents[1] / ".local/u09-stage-tests" / uuid4().hex
        )
        package = root / "masters" / "synthetic"
        shutil.copytree(FIXTURE, package)
        # Corrupt only the new synthetic asset copy. Original fixture remains intact.
        (package / "assets/shared.txt").write_bytes(
            b"unavailable synthetic attachment content"
        )
        params = {
            "contract_version": "portable-ai-context/v1",
            "request_id": "synthetic-separated-stages",
            "master_ref": {
                "uri": package.as_uri(),
                "master_id": self.manifest["master_id"],
                "generation": 1,
            },
        }
        calls = []

        def tag(prompt):
            calls.append(prompt)
            return '{"segments":[{"start_id":"E0","domain":"development","secondary_domain":null,"topic":"Fixture context"}]}'

        with patch.dict(
            os.environ,
            {
                "AI_CONTEXT_ROOT": str(root / "outputs"),
                "AI_CONTEXT_MASTER_ROOT": str(root / "masters"),
            },
        ):
            with patch.object(
                segments,
                "_sentence_spans",
                side_effect=AssertionError("tag must not chunk"),
            ):
                tagged = context.portable_scan_tag(params, segmenter=tag)
            self.assertEqual(
                tagged["status"], "partial"
            )  # unavailable attachment does not block tagging/text
            self.assertFalse(tagged["coverage"]["full_body_scan"])
            count = len(calls)
            self.assertEqual(context.portable_scan_tag(params, segmenter=tag), tagged)
            self.assertEqual(len(calls), count)
            params["scan_tag_ref"] = tagged["bundle_ref"]
            with patch.object(
                segments,
                "_sentence_spans",
                side_effect=AssertionError("split must not chunk"),
            ):
                split = context.portable_split(params)
            params["split_ref"] = split["bundle_ref"]
            with patch.object(
                segments,
                "default_segmenter",
                side_effect=AssertionError("chunk must not tag"),
            ):
                chunk = context.portable_chunk(params)
                self.assertEqual(context.portable_chunk(params), chunk)
            self.assertEqual(len(calls), count)
            params["chunk_ref"] = chunk["bundle_ref"]
            retained = context._portable_read(params, "chunk")
            self.assertTrue(retained["read_issues"])
            plan = retained["plan"]
            hit = matches(plan, "Tool result")[0]["matches"][0]
            self.assertEqual(
                open_source(self.manifest, self.units, hit)["pin"]["unit_id"], "unit:2"
            )
            # The ancestor unit keeps its own native branch pin while its text supplies branch context.
            ancestor = next(
                m
                for h in matches(plan, "Again")
                for m in h["matches"]
                if m["unit_id"] == "unit:0"
            )
            self.assertIsNone(ancestor["branch_id"])
            self.assertEqual(
                open_source(self.manifest, self.units, ancestor)["pin"]["unit_id"],
                "unit:0",
            )
            for receipt in (tagged, split, chunk):
                self.assertNotIn("Tool result", json.dumps(receipt))
                self.assertNotIn("records", receipt)
            with self.assertRaisesRegex(context.ContextInvalid, "reference"):
                context.portable_split(
                    {**params, "scan_tag_ref": "file:///foreign.json"}
                )
            with self.assertRaisesRegex(context.ContextInvalid, "generation"):
                context.portable_scan_tag(
                    {
                        **params,
                        "request_id": "other-operation",
                        "master_ref": {**params["master_ref"], "generation": 2},
                    },
                    segmenter=False,
                )

    def test_chunk_stage_requires_explicit_selection_and_retains_upstream_refs(self):
        with self.assertRaisesRegex(ValueError, "explicitly"):
            prepare(self.manifest, self.units)
        with self.assertRaisesRegex(ValueError, "task-specific"):
            prepare(self.manifest, self.units, chunker_name="neural_distilbert")
        plan = prepare(
            self.manifest,
            self.units,
            engine=RecordingEngine(),
            recipe=RECIPE,
            upstream_stage_refs={
                "scan_tag": "receipt:scan-1",
                "split": "receipt:split-1",
            },
        )
        self.assertEqual(plan["stage"], "chunk")
        self.assertEqual(plan["upstream_stage_refs"]["split"], "receipt:split-1")

    def test_existing_sentence_pipeline_maps_partial_blocks_and_prefix_context_exactly(
        self,
    ):
        from server.analysis.ai_context_segments import segment_chunks

        body = "😀 Sentence with exact source support. " * 400 + "COMPLETE TAIL"
        self.units[0]["content"][0]["text"] = body
        records = [
            {
                "record_id": "unit:0/block:0",
                "unit_id": "unit:0",
                "block_index": 0,
                "conversation_index": 0,
                "conversation_id": self.manifest["master_id"],
                "role": "user",
                "body": body,
            }
        ]
        prompts = []

        def tag(prompt):
            prompts.append(prompt)
            return '{"segments":[{"start_id":"E0","domain":"development","secondary_domain":null,"topic":"Source mapping"}]}'

        chunks, _, stats = segment_chunks(
            records, {"master_id": self.manifest["master_id"]}, segmenter=tag
        )
        plan = from_segment_chunks(
            self.manifest,
            self.units,
            records,
            chunks,
            stats["recipe"],
            upstream_stage_refs={
                "scan_tag": "receipt:tag-1",
                "split": "receipt:split-1",
            },
        )
        self.assertGreater(len(plan["chunks"]), 2)
        self.assertEqual(stats["segment_model_calls"], 1)
        self.assertNotIn(
            "COMPLETE TAIL", prompts[0]
        )  # real bounded-excerpt coverage, never full scan
        self.assertTrue(all(len(c["embedding_input"]) <= 7500 for c in plan["chunks"]))
        self.assertTrue(any(c["properties"]["prefix_context"] for c in plan["chunks"]))
        self.assertTrue(
            all(c["segment"]["domain"] == "development" for c in plan["chunks"])
        )
        locator = matches(plan, "COMPLETE TAIL")[0]["matches"][0]
        self.assertEqual(locator["char_start"], body.index("COMPLETE TAIL"))
        self.assertEqual(
            open_source(self.manifest, self.units, locator)["content_block"]["text"],
            body,
        )
        broken = copy.deepcopy(chunks)
        broken[0]["segments"] = []
        with self.assertRaisesRegex(ValueError, "membership"):
            from_segment_chunks(
                self.manifest, self.units, records, broken, stats["recipe"]
            )
        broken = copy.deepcopy(chunks)
        broken[0]["context"] = "invented overlap"
        with self.assertRaisesRegex(ValueError, "coordinates"):
            from_segment_chunks(
                self.manifest, self.units, records, broken, stats["recipe"]
            )

    def test_current_u03_native_rows_preserve_component_precision_and_source_versions(
        self,
    ):
        root = FIXTURE.parent / "u09-native-master"
        manifest = json.loads((root / "manifest.json").read_text())
        units = [
            json.loads(line)
            for shard in manifest["record_sets"]
            if shard["kind"] == "units"
            for line in (root / shard["path"]).read_text().splitlines()
            if line.strip()
        ]
        plan = prepared(manifest, units)
        hits = matches(plan, "Repeated")
        self.assertEqual(len(hits), 2)  # distinct derived path-head branches
        shared = next(
            m
            for hit in hits
            for m in hit["matches"]
            if len(m["native_components"]) == 2
        )
        self.assertEqual(
            {r["source_version_id"] for r in shared["native_components"]},
            {"source:one", "source:two"},
        )
        self.assertTrue(
            all(
                r["precision"] == "native_component"
                for r in shared["native_components"]
            )
        )
        opened = open_source(manifest, units, shared)
        self.assertEqual(opened["native_components"], shared["native_components"])
        self.assertIn("propria.native", opened["unit"]["extensions"])
        changed = copy.deepcopy(shared)
        changed["native_components"][0]["precision"] = "phrase"
        with self.assertRaisesRegex(ValueError, "native component"):
            open_source(manifest, units, changed)
        # A broken analysis extension never hides retained context from the index.
        manifest["extensions"]["propria.locators"][0]["generation"] = 99
        partial = prepared(manifest, units)
        self.assertTrue(partial["issues"])
        self.assertTrue(matches(partial, "Repeated"))

    def test_actual_u03_fixture_needs_no_original_digest_or_extraction(self):
        self.assertTrue(
            all("original_digest" not in s for s in self.manifest["sources"])
        )
        self.assertEqual(
            self.manifest["verification"]["content_coverage"]["status"], "pending"
        )
        plan = prepared(self.manifest, self.units)
        self.assertEqual(plan["generation"], 1)
        self.assertEqual(len(plan["chunks"]), 3)
        self.assertEqual(plan["promotion_policy"], "forbidden")

    def test_complementary_source_refs_do_not_duplicate_search_hits(self):
        before = prepared(self.manifest, self.units)
        self.units[0]["source_refs"].append(
            {"source_id": "source:browser", "locator": "heading:User:0"}
        )
        after = prepared(self.manifest, self.units)
        self.assertEqual(len(matches(before, "Again")), len(matches(after, "Again")))
        self.assertEqual(
            len(matches(after, "Again")[0]["matches"][0]["source_refs"]), 2
        )
        change = delta(before, after)
        self.assertEqual(len(change["metadata"]), 1)
        self.assertFalse(change["new"])

    def test_distinct_repeated_turn_occurrences_survive_one_topic_result(self):
        result = matches(prepared(self.manifest, self.units), "Again")
        self.assertEqual(len(result), 1)
        self.assertEqual(
            [m["unit_id"] for m in result[0]["matches"]], ["unit:0", "unit:1"]
        )

    def test_phrase_opens_exact_master_generation_turn_branch_and_block(self):
        result = matches(prepared(self.manifest, self.units), "Tool result")[0]
        locator = result["matches"][0]
        opened = open_source(self.manifest, self.units, locator)
        self.assertEqual(
            opened["pin"],
            {
                "master_id": "master:synthetic",
                "generation": 1,
                "unit_id": "unit:2",
                "branch_id": "branch:alternative",
            },
        )
        self.assertEqual(opened["content_block"]["text"], "Tool result")
        self.assertEqual(
            opened["unit"]["extensions"]["synthetic.native"]["tool_result"]["code"], 0
        )

    def test_unicode_offsets_are_codepoints_not_guessed_utf16(self):
        self.units[0]["content"][0]["text"] = "😀 before café after"
        locator = matches(prepared(self.manifest, self.units), "café")[0]["matches"][0]
        self.assertEqual(locator["char_start"], 9)
        self.assertEqual(
            open_source(self.manifest, self.units, locator)["quote"], "café"
        )

    def test_complete_created_work_return_has_no_snippet_truncation(self):
        text = "Full generated work\n" + "retained line\n" * 1400 + "COMPLETE END"
        self.units[3]["kind"] = "work.product"
        self.units[3]["content"][0]["text"] = text
        locator = matches(prepared(self.manifest, self.units), "COMPLETE END")[0][
            "matches"
        ][0]
        opened = open_source(self.manifest, self.units, locator)
        self.assertEqual(opened["content_block"]["text"], text)
        self.assertGreater(len(text), 16000)

    def test_structured_tool_payload_opens_complete_value_without_fake_characters(self):
        self.units[2]["content"] = [
            {
                "type": "structured",
                "media_type": "application/json",
                "value": {"result": "Complete tool reply", "unknown": [False, None, 4]},
            }
        ]
        locator = matches(prepared(self.manifest, self.units), "tool reply")[0][
            "matches"
        ][0]
        self.assertEqual(locator["coordinate_system"], "json_pointer")
        self.assertIsNone(locator["char_start"])
        self.assertEqual(
            open_source(self.manifest, self.units, locator)["content_block"]["value"][
                "unknown"
            ],
            [False, None, 4],
        )

    def test_stale_generation_branch_quote_and_contribution_rejected(self):
        locator = matches(prepared(self.manifest, self.units), "Tool result")[0][
            "matches"
        ][0]
        for change in (
            {"generation": 2},
            {"branch_id": None},
            {"quote": "Invented"},
            {"char_start": True},
            {"source_refs": []},
            {"master_id": "another"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                open_source(self.manifest, self.units, {**locator, **change})

    def test_branch_filter_and_changed_master_invalidate_only_affected_chunk(self):
        before = prepared(self.manifest, self.units)
        self.manifest["generation"] = 2
        self.units[3]["content"][0]["text"] += " Added content."
        after = prepared(self.manifest, self.units)
        change = delta(before, after)
        self.assertEqual(len(change["new"]), 1)
        self.assertEqual(len(change["inactive"]), 1)
        self.assertEqual(len(change["reused"]), 2)
        self.assertFalse(matches(after, "Again", branch_id="branch:alternative"))
        self.assertEqual(
            matches(after, "Tool result", branch_id="branch:alternative")[0]["matches"][
                0
            ]["generation"],
            2,
        )

    def test_duplicate_ids_are_not_guessed_as_export_matches(self):
        self.units.append(copy.deepcopy(self.units[0]))
        with self.assertRaises(ValueError):
            prepared(self.manifest, self.units)

    def test_bad_chunker_boundaries_reject_without_silent_per_turn_fallback(self):
        class Broken:
            def firsts(self, lines):
                return [0, len(lines)]

        with self.assertRaises(ValueError):
            prepare(self.manifest, self.units, engine=Broken(), recipe="broken fixture")

    def test_replay_metadata_delta_and_changed_chunk_have_bounded_vector_work(self):
        transport = RecordingStore()
        calls = []

        before = prepared(self.manifest, self.units)
        self.assertTrue(
            publish_fixture(transport.store, before, "fixed-test-vector/2d", calls)[
                "complete"
            ]
        )
        count = len(calls)
        self.assertEqual(count, 3)
        receipt = publish_fixture(
            transport.store, before, "fixed-test-vector/2d", calls
        )
        self.assertTrue(all(r["action"] == "reused" for r in receipt["items"]))
        self.units[0]["source_refs"].append(
            {"source_id": "source:browser", "locator": "heading:User:0"}
        )
        publish_fixture(
            transport.store,
            prepared(self.manifest, self.units),
            "fixed-test-vector/2d",
            calls,
        )
        self.assertEqual(len(calls), count)
        self.manifest["generation"] = 2
        self.units[3]["content"][0]["text"] += " changed"
        publish_fixture(
            transport.store,
            prepared(self.manifest, self.units),
            "fixed-test-vector/2d",
            calls,
        )
        self.assertEqual(len(calls), count + 1)
        self.assertEqual(
            len(transport.objects), 4
        )  # old generation retained, no DELETE

    def test_unknown_write_reconciles_before_retry_without_duplicate_embedding(self):
        transport = RecordingStore()
        transport.unknown_after_write = True
        plan = prepared(self.manifest, self.units)
        calls = []

        first = publish_fixture(transport.store, plan, "fixed/2d", calls)
        self.assertFalse(first["complete"])
        self.assertEqual(first["items"][0]["status"], "failed_or_unknown")
        count = len(calls)
        self.assertTrue(
            publish_fixture(transport.store, plan, "fixed/2d", calls)["complete"]
        )
        self.assertEqual(len(calls), count)
        self.assertEqual(transport.writes, len(plan["chunks"]))

    def test_publisher_never_dispatches_embeddings_and_missing_vectors_are_explicit(
        self,
    ):
        transport = RecordingStore()
        plan = prepared(self.manifest, self.units)
        receipt = transport.store.publish(
            plan, embedding_recipe="missing/2d", vectors={}
        )
        self.assertFalse(receipt["complete"])
        self.assertEqual(transport.writes, 0)
        self.assertTrue(
            all(r["status"] == "failed_or_unknown" for r in receipt["items"])
        )
        publish_fixture(transport.store, plan, "old/2d", [])
        self.assertEqual(
            len(transport.store.vector_requirements(plan, embedding_recipe="new/2d")), 3
        )

    def test_search_rejects_foreign_or_changed_provider_objects(self):
        from server.context_chunks.store import StoreError

        transport = RecordingStore()
        plan = prepared(self.manifest, self.units)
        chunk = plan["chunks"][0]
        for row in (
            {**chunk["properties"], "_additional": {"id": "foreign-id"}},
            {
                **chunk["properties"],
                "text": "changed serving bytes",
                "_additional": {"id": chunk["id"]},
            },
        ):
            transport.store._graphql = lambda query, row=row: {
                "Get": {"WbU09Fixture": [row]}
            }
            with self.assertRaises(StoreError):
                transport.store.search(plan, "Again")

    def test_asset_only_source_remains_accounted_for_without_vacuous_index_success(
        self,
    ):
        for unit in self.units:
            unit["content"] = [
                {"type": "asset", "asset_id": "asset:shared", "role": "attachment"}
            ]
        plan = prepared(self.manifest, self.units)
        self.assertEqual(len(plan["unindexed_blocks"]), 4)
        transport = RecordingStore()
        receipt = transport.store.publish(plan, embedding_recipe="fixed/2d", vectors={})
        self.assertFalse(receipt["complete"])
        self.assertTrue(receipt["empty_projection"])
        self.assertEqual(transport.writes, 0)


if __name__ == "__main__":
    unittest.main()
