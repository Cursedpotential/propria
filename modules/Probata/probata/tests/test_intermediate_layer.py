"""Exercise actual intermediate contracts and source adapters without model/store doubles."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from server.analysis.intermediate.extraction import adapt_extractions, prepare_text, recover_tangible_works
from server.analysis.intermediate.langextract_adapter import extraction_schema
from server.analysis.intermediate.validation import validate_bundle
from server.analysis.intermediate.views import affected_revisions, render_living_views
from server.contracts.intermediate import (
    CapturedInputSnapshot,
    ExternalObject,
    IntermediateBundle,
    parse_intermediate_record,
    record_adapter,
)
from server.contracts.intermediate_extraction import ExtractionContext, ExtractionRecipe, GroundedExtraction, SourceTurn

FIXTURES = Path(__file__).parent / "fixtures" / "intermediate"


def ref(name):
    return {"item_id": name, "revision_id": name + "@1"}


def fixture():
    bundle = IntermediateBundle.model_validate(json.loads((FIXTURES / "behavior.json").read_text()))
    external = [ExternalObject.model_validate(row) for row in json.loads((FIXTURES / "external.json").read_text())]
    return bundle, external


def context(**updates):
    return ExtractionContext.model_validate(
        {
            "matter_ref": "fixture-matter",
            "container_ref": "fixture-container",
            "package_ref": "fixture-package",
            "generation_ref": ref("generation"),
            "snapshot_ref": ref("snapshot"),
            "run_ref": ref("run"),
            "author_ref": ref("extractor"),
            "conversation_ref": ref("conversation"),
            **updates,
        }
    )


def turn(text, **updates):
    return SourceTurn.model_validate(
        {
            "ref": ref("turn"),
            "source_occurrence_id": "occurrence",
            "source_version_id": "source-version",
            "conversation_id": "conversation",
            "turn_id": "native-turn",
            "native_locator": "/0/mapping/turn",
            "role": "human",
            "speaker": "Fictional source speaker",
            "text": text,
            **updates,
        }
    )


def recipe(**updates):
    return ExtractionRecipe.model_validate(
        {
            "ref": ref("recipe"),
            "prompt_ref": ref("prompt"),
            "model_route": "existing-route",
            "role": "source_extraction",
            "allowed_record_types": ["assertion"],
            "instructions": "Extract the stated account with exact source text.",
            **updates,
        }
    )


def assertion(**updates):
    return {
        "proposition": "The source reports an uncertain cancellation.",
        "asserted_by": "model cannot assign this",
        "stance": "uncertain",
        "knowledge_basis": "reported",
        "factual_status": "supported_with_limits",
        "event_time": {"start": None, "end": None, "precision": "unknown", "timezone": None, "basis": "No date stated"},
        "attribution_note": "Reported account, not event proof",
        **updates,
    }


def test_supplied_extension_fixture_through_repository_validation():
    bundle, external = fixture()
    report = validate_bundle(bundle, external)
    assert report.valid, report.model_dump()
    assert report.checked_source_spans == 2
    assert report.factual_status == "not_assessed"
    assert report.evidence_promoted is False


def test_every_foundation_payload_uses_one_temporal_envelope():
    kinds = set()
    for line in (FIXTURES / "foundation.jsonl").read_text().splitlines():
        old = json.loads(line)
        data = {
            "item_id": old["item_id"],
            "revision_id": old["revision_id"],
            "matter_ref": old["matter_ref"],
            "type": old["type"],
            "payload": old["payload"],
            "temporal": {"knowledge_snapshot_ref": ref("snapshot")},
            "provenance": {
                "origin": "document_extraction",
                "author_ref": ref("extractor"),
                "input_revision_refs": [ref("original-handoff")],
            },
        }
        record = parse_intermediate_record(data)
        assert "recorded_at" not in record.model_dump()
        assert "effective_interval" not in record.model_dump()
        assert record.temporal.occurrence_time_refs == []
        kinds.add(record.type)
    assert len(kinds) == 20
    assert len(record_adapter.json_schema()["oneOf"]) == 31


def test_missing_or_wrongly_typed_references_are_recorded():
    bundle, external = fixture()
    bad = bundle.model_dump()
    annotation = next(r for r in bad["records"] if r["type"] == "behavior_annotation")
    annotation["observation_refs"] = [ref("MISSING")]
    report = validate_bundle(IntermediateBundle.model_validate(bad), external)
    assert {row.code for row in report.findings} >= {"dangling_reference", "wrong_reference_type"}


def test_source_span_never_normalizes_unicode_or_accepts_changed_original():
    bundle, external = fixture()
    changed = [
        x.model_copy(update={"payload": {**x.payload, "text": "Changed source"}}) if x.ref.item_id == "SRC-1" else x
        for x in external
    ]
    report = validate_bundle(bundle, changed)
    assert not report.valid
    assert "invalid_source_span" in {x.code for x in report.findings}


def test_omitted_input_is_partial_coverage():
    bundle, external = fixture()
    data = bundle.model_dump()
    packet = next(r for r in data["records"] if r["type"] == "conversation_analysis_packet")
    packet["coverage"]["omitted_source_refs"] = [ref("SRC-1")]
    assert "incomplete_coverage" in {
        f.code for f in validate_bundle(IntermediateBundle.model_validate(data), external).findings
    }


def test_snapshot_cannot_admit_later_or_cross_container_inputs():
    bundle, external = fixture()
    scope = {"matter_ref": bundle.records[0].matter_ref, "container_ref": "container"}
    data = bundle.model_dump()
    for row in data["records"]:
        row["container_ref"] = scope["container_ref"]
    bundle = IntermediateBundle.model_validate(data)
    external = [x.model_copy(update=scope) for x in external]
    snap = CapturedInputSnapshot.model_validate(
        {
            "ref": ref("SNAP-1"),
            **scope,
            "package_refs": ["package"],
            "membership_revision": 1,
            "generation_ref": ref("generation"),
            "available_revision_refs": [
                x.ref.model_dump() for x in external if x.ref.item_id not in {"SNAP-1", "SRC-2"}
            ],
        }
    )
    report = validate_bundle(bundle, external, snap)
    assert "input_outside_snapshot" in {f.code for f in report.findings}
    external[0] = external[0].model_copy(update={"container_ref": "another-container"})
    assert "input_scope_mismatch" in {f.code for f in validate_bundle(bundle, external, snap).findings}


def test_langextract_keeps_literal_offsets_role_and_unknown_time():
    source = turn("😀 I think it happened in spring. e\u0301")
    text, _ = prepare_text([source])
    literal = "I think it happened in spring."
    start = text.index(literal)
    result = adapt_extractions(
        [
            GroundedExtraction(
                extraction_class="assertion",
                extraction_text=literal,
                start=start,
                end=start + len(literal),
                attributes=assertion(),
            )
        ],
        [source],
        context(),
        recipe(),
    )
    assert result["errors"] == []
    record = result["records"][0]
    assert record.payload.stance == "uncertain"
    assert record.payload.asserted_by == source.speaker
    assert record.payload.factual_status == "unassessed"
    assert record.temporal.occurrence_time_refs == record.temporal.statement_time_refs == []
    assert result["source_spans"][0].payload["start"] == source.text.index(literal)


def test_supplied_bad_alignment_does_not_fallback_to_another_occurrence():
    source = turn("Repeated. Repeated.")
    output = GroundedExtraction(
        extraction_class="assertion", extraction_text="Repeated.", start=0, end=9, attributes=assertion()
    )
    result = adapt_extractions([output], [source], context(), recipe())
    assert result["outcome"] == "partial" and not result["records"]
    missing = output.model_copy(update={"start": None, "end": None})
    assert adapt_extractions([missing], [source], context(), recipe())["errors"]


def test_generated_assertion_cannot_be_attributed_to_human():
    source = turn("A generated claim.", role="assistant", speaker="AI assistant")
    output = GroundedExtraction(extraction_class="assertion", extraction_text=source.text, attributes=assertion())
    record = adapt_extractions([output], [source], context(), recipe())["records"][0]
    assert record.payload.asserted_by == "AI assistant"
    assert record.source_role == "assistant"


def test_reextraction_keeps_occurrence_identity_and_new_revision_history():
    source = turn("A reported account.")
    output = GroundedExtraction(extraction_class="assertion", extraction_text=source.text, attributes=assertion())
    first = adapt_extractions([output], [source], context(), recipe())["records"][0]
    retry = adapt_extractions([output], [source], context(), recipe())["records"][0]
    later = adapt_extractions([output], [source], context(run_ref=ref("new-run")), recipe())["records"][0]
    assert first == retry
    assert first.item_id == later.item_id
    assert first.revision_id != later.revision_id


def test_exact_tangible_work_alternatives_and_content_hashes():
    turns = [
        turn("DRAFT A\nDear Alex,\nFirst alternative.\n", turn_id="a", ref=ref("a")),
        turn("DRAFT B\nDear Alex,\nSecond alternative.\n", turn_id="b", ref=ref("b")),
    ]
    result = recover_tangible_works(turns, context())
    drafts = [r for r in result["records"] if r.type == "draft_revision"]
    assert len(drafts) == 2
    assert {r.payload.content for r in drafts} == {t.text for t in turns}
    assert {r.payload.branch for r in drafts} == {"a", "b"}
    assert all(r.payload.content_sha256 == sha256(r.payload.content.encode()).hexdigest() for r in drafts)
    assert all(r.payload.status == "rough" and not r.payload.approval_refs for r in drafts)


def test_examples_are_not_held_out_and_schema_excludes_authoritative_envelope():
    with pytest.raises(ValidationError, match="Held-out"):
        recipe(example_refs=[ref("example")], held_out_refs=[ref("example")])
    schema = extraction_schema(recipe())
    assert len(schema["properties"]["extractions"]["items"]["oneOf"]) == 1
    assert "AnalyticalRecord" not in schema["$defs"]
    with pytest.raises(ValueError, match="Unknown"):
        extraction_schema(recipe(allowed_record_types=["made_up"]))


def test_change_impact_and_eight_views_preserve_originals():
    bundle, external = fixture()
    before = bundle.model_dump_json()
    impact = affected_revisions(bundle, external, [ref("SRC-2")])
    assert {x["target_ref"]["item_id"] for x in impact["affected"]} >= {"OBS-2", "ASSOC-1", "PATTERN-1"}
    assert impact["history_rewritten"] is False and impact["truncated"] is False
    views = render_living_views(bundle)
    assert len(views) == 8
    assert next(v for v in views if v["id"] == "parenting_orders")["records"] == []
    assert all(v["evidence_promoted"] is False for v in views)
    assert bundle.model_dump_json() == before
