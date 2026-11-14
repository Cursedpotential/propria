"""Exercise actual retained-row, packet and ASGI contract boundaries without doubles."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import zipfile

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from server.analysis.intermediate.extraction import fingerprint
from server.analysis.intermediate.loaded import native_turn
from server.analysis.intermediate.overview import GenerationSummary, publication_summary
from server.analysis.intermediate.service import prepare_resolved_context
from server.analysis.intermediate.source_reader import export_documents, native_conversations
from server.analysis.intermediate.agent import PlanRequest, RoutingDecision, plan_context
from server.analysis.intermediate.brain_adapter import build_candidate_batch, pack_manifest
from server.api.intermediate_routes import register_intermediate_routes
from server.contracts.intermediate import CapturedInputSnapshot, ExternalObject, IntermediateBundle
from server.contracts.intermediate_graph import RevisionRef
from server.contracts.intermediate_extraction import ExtractionRecipe


def loaded_fixture():
    """Build retained DuckDB row envelopes using the shipped template's actual fields."""
    source = {
        "matter_id": "fixture-matter",
        "unit_id": "fixture-package",
        "occurrence_id": "source-occurrence",
        "version_id": "b2-version",
        "source_ref": "b2://fixture/original.zip",
        "source_kind": "ai_conversation",
        "attribution": "owner_ai",
        "metadata": {"container_id": "fixture-container"},
    }
    generation = {
        "generation_id": "loaded-generation",
        "parser_id": "duckdb",
        "parser_version": "2.0",
        "metadata": {"template": "chatgpt_json_array", "template_sha256": "fixture-template-hash"},
    }
    rows = []
    for i, (role, body, clock) in enumerate(
        [
            ("user", "Keep both alternatives. The date is unknown. 😀 e\u0301", None),
            ("assistant", "DRAFT:\nDear recipient,\nFirst alternative.\n\nRegards,\nFictional sender", 0),
            ("assistant", "DRAFT:\nDear recipient,\nSecond alternative.\n\nRegards,\nFictional sender", 1710000000),
        ]
    ):
        rows.append(
            {
                "native_id": f"/@duckdb/records/{i}",
                "ordinal": i,
                "content": body,
                "role": None,
                "occurred_at": None,
                "raw_time": None,
                "kind": "duckdb.message",
                "locator": {
                    "kind": "derived_native_row",
                    "native_metadata": {"conversation_index": 7, "mapping_key": str(i)},
                },
                "native": {
                    "fields": {
                        "conversation_id": "native-conversation",
                        "message_id": "native-message-" + str(i),
                        "source_role": role,
                        "source_created_at": clock,
                        "body": body,
                    }
                },
            }
        )
    values = [native_turn(row, source, generation) for row in rows]
    return {
        "turns": [v[0] for v in values],
        "native_times": [v[1] for v in values if v[1]],
        "source_uri": source["source_ref"],
        "source_version_id": source["version_id"],
        "generation_ref": RevisionRef(
            item_id="context-generation:loaded-generation", revision_id=fingerprint(generation)
        ),
        "generation_payload": {"source": source, "generation": generation},
        "source_pin": {"source": source, "generation": generation},
        "loaded_generation_verified": True,
        "conversation_locator": "native-conversation",
        "conversation_count": 1,
        "coverage": {"selected_ordinals": [0, 1, 2], "next_after_ordinal": None},
    }


def test_retained_duckdb_fields_preserve_roles_native_identity_and_epoch_zero():
    read = loaded_fixture()
    assert [x.role for x in read["turns"]] == ["user", "assistant", "assistant"]
    assert read["turns"][1].turn_id == "native-message-1"
    assert read["turns"][1].source_kind == "ai_conversation"
    assert read["turns"][1].attribution == "owner_ai"
    assert read["turns"][0].statement_time_ref is None
    assert read["native_times"][0]["payload"]["native_value"] == 0
    assert "mapping_key" in read["turns"][1].native_locator
    assert "original_byte_offset" not in read["turns"][1].native_locator


def test_native_locator_stays_small_and_preserves_original_payload_separately():
    source = {"source_ref": "b2://fixture/source.zip", "version_id": "v1", "occurrence_id": "o1"}
    generation = {"generation_id": "g1", "metadata": {"template": "chatgpt_json_array"}}
    native = {"conversation_id": "conversation", "source_row": {"message": {"body": "retained" * 2000}}}
    row = {
        "content": "Text",
        "native_id": "row1",
        "ordinal": 7,
        "native": {"fields": {}},
        "locator": {"native_metadata": native},
        "raw_time": 0,
    }
    turn, clock = native_turn(row, source, generation)
    assert len(turn.native_locator) < 1000
    assert "source_row" not in turn.native_locator
    assert native["source_row"]["message"]["body"] == "retained" * 2000
    assert clock["payload"]["native_value"] == 0


def test_generation_card_counts_native_roles_without_treating_envelopes_as_messages():
    summary = GenerationSummary({"unit_id": "package", "generation_id": "generation"})
    for ordinal, role in enumerate([None, "user", "system", "tool", "assistant"]):
        summary.add(
            {
                "ordinal": ordinal,
                "kind": "duckdb.message" if role else "duckdb.conversation",
                "role": role,
                "content": "Body" if role else None,
                "native": {"fields": {"conversation_id": "chat", "title": "Native title"}},
            }
        )
    value = summary.payload()
    assert value["record_count"] == 5 and value["structural_count"] == 1
    assert value["conversation_count"] == 1 and value["message_count"] == 4
    assert value["roles"] == {"user": 1, "system": 1, "tool": 1, "assistant": 1}
    assert value["conversations"][0]["first_message_ordinal"] == 1
    assert value["conversations"][0]["title"] == "Native title"
    assert value["native_message_times"]["basis"] == "message_posting_time"


def test_generation_card_resolves_native_envelope_title_by_export_position():
    summary = GenerationSummary({"unit_id": "package", "generation_id": "generation"})
    summary.add(
        {
            "ordinal": 0,
            "kind": "duckdb.object",
            "native": {"fields": {}},
            "locator": {
                "native_metadata": {
                    "conversation_index": 0,
                    "source_row": {"title": "Native envelope title", "id": "native-chat"},
                }
            },
        }
    )
    summary.add(
        {
            "ordinal": 1,
            "kind": "duckdb.message",
            "role": "user",
            "content": "Body",
            "native": {"fields": {"conversation_id": "native-chat"}},
            "locator": {"native_metadata": {"conversation_index": 0, "mapping_key": "node"}},
        }
    )
    conversation = summary.payload()["conversations"][0]
    assert conversation["title"] == "Native envelope title"
    assert conversation["first_ordinal"] == 0 and conversation["first_message_ordinal"] == 1


def test_publication_cards_link_each_exact_draft_and_do_not_count_source_accounts_as_assertions():
    read = loaded_fixture()
    prepared = prepare_resolved_context(
        read,
        {"container_id": "fixture-container", "membership_revision": 4},
        package_id="fixture-package",
        matter_ref="fixture-matter",
        actor="owner-fixture",
    )
    card = publication_summary(
        {**prepared, "publication_id": "saved-publication", "digest": prepared["preparation_digest"]}
    )
    assert card["counts"]["source_account"] == 3
    assert card["counts"].get("assertion", 0) == 0
    assert len(card["works"]) == 2
    assert all(work["source"]["selection"]["generation_id"] == "loaded-generation" for work in card["works"])
    assert [work["source"]["ordinal"] for work in card["works"]] == [1, 2]
    assert all(work["source"]["source_role"] == "assistant" for work in card["works"])


def test_loaded_to_source_account_and_both_exact_drafts_roundtrips():
    read = loaded_fixture()
    result = prepare_resolved_context(
        read,
        {"container_id": "fixture-container", "membership_revision": 4},
        package_id="fixture-package",
        matter_ref="fixture-matter",
        actor="owner-fixture",
    )
    assert result["validation"]["valid"], result["validation"]
    bundle = IntermediateBundle.model_validate(result["bundle"])
    snapshot = CapturedInputSnapshot.model_validate(result["snapshot"])
    external = [ExternalObject.model_validate(x) for x in result["external"]]
    assert snapshot.generation_ref == read["generation_ref"]
    assert any(x.ref == snapshot.generation_ref for x in external)
    accounts = [x for x in bundle.records if x.type == "source_account"]
    assert accounts[0].payload.captured_at is None
    assert accounts[1].payload.captured_at == "0"
    drafts = [x for x in bundle.records if x.type == "draft_revision"]
    assert len(drafts) == 2
    assert all(x.source_role == "assistant" for x in drafts)
    assert {x.payload.content_sha256 for x in drafts} == {
        sha256(x.payload.content.encode()).hexdigest() for x in drafts
    }
    assert "First alternative." in drafts[0].payload.content
    assert "Second alternative." in drafts[1].payload.content
    repeated = prepare_resolved_context(
        read,
        {"container_id": "fixture-container", "membership_revision": 4},
        package_id="fixture-package",
        matter_ref="fixture-matter",
        actor="owner-fixture",
    )
    assert result["preparation_digest"] == repeated["preparation_digest"]


def test_raw_preview_cannot_claim_a_loaded_processing_generation():
    read = deepcopy(loaded_fixture())
    read.pop("loaded_generation_verified")
    with pytest.raises(ValueError, match="verified retained generation"):
        prepare_resolved_context(
            read,
            {"container_id": "fixture-container", "membership_revision": 4},
            package_id="fixture-package",
            matter_ref="fixture-matter",
            actor="owner-fixture",
        )


def test_actual_asgi_schema_validation_and_unauthenticated_source_boundary():
    app = FastAPI()
    register_intermediate_routes(app)
    with TestClient(app) as client:
        response = client.get("/api/intermediate/schema")
        assert response.status_code == 200
        assert len(response.json()["oneOf"]) == 31
        openapi = client.get("/openapi.json").json()
        assert "/api/intermediate/containers/{container_id}/packages/{package_id}/publish" in openapi["paths"]
        assert client.post("/api/intermediate/validate", json={"bundle": {"records": []}, "external": []}).json()[
            "valid"
        ]
        body = {
            "membership_revision": 1,
            "loaded": {
                "occurrence_id": "source",
                "version_id": "v1",
                "generation_id": "g1",
                "conversation_id": "native-conversation",
            },
        }
        denied = client.post("/api/intermediate/containers/c/packages/p/preview", json=body)
        assert denied.status_code == 403
        assert "signed-in Workbench identity" in denied.json()["detail"]
        assert (
            client.post(
                "/api/intermediate/containers/c/packages/p/preview", json={**body, "actor": "spoof"}
            ).status_code
            == 422
        )


def prepared_fixture():
    """Prepare the same actual contracts used by API publication and native handoff."""
    return prepare_resolved_context(
        loaded_fixture(),
        {"container_id": "fixture-container", "membership_revision": 4},
        package_id="fixture-package",
        matter_ref="fixture-matter",
        actor="owner-fixture",
    )


def test_bounded_langgraph_selection_preserves_unselected_sources_and_work_recovery():
    prepared = prepared_fixture()
    snapshot = CapturedInputSnapshot.model_validate(prepared["snapshot"])
    recipe = ExtractionRecipe(
        ref={"item_id": "claims", "revision_id": "v1"},
        prompt_ref={"item_id": "prompt", "revision_id": "v1"},
        model_route="existing-route",
        role="source_extraction",
        allowed_record_types=["assertion"],
        instructions="Extract stated accounts",
    )
    decision = RoutingDecision(
        ref={"item_id": "decision", "revision_id": "v1"},
        input_snapshot_ref=snapshot.ref,
        selected_recipe_refs=[],
        basis="No task selected in this fixture",
    )
    result = plan_context(PlanRequest(snapshot=snapshot, recipes=[recipe], decision=decision))
    assert result["selected_recipe_refs"] == []
    assert result["deferred_recipe_refs"] == [recipe.ref.model_dump()]
    assert result["preserve_loaded_context"] and result["recover_tangible_works"]
    assert result["model_calls"] == 0
    with pytest.raises(ValueError, match="different captured input"):
        plan_context(
            PlanRequest(
                snapshot=snapshot,
                recipes=[recipe],
                decision=decision.model_copy(
                    update={"input_snapshot_ref": RevisionRef(item_id="wrong", revision_id="v1")}
                ),
            )
        )


def test_native_brain_handoff_quotes_source_and_retains_platform_records():
    prepared = prepared_fixture()
    bundle = IntermediateBundle.model_validate(prepared["bundle"])
    external = [ExternalObject.model_validate(x) for x in prepared["external"]]
    text = "\n".join(turn.text for turn in loaded_fixture()["turns"])
    handoff = build_candidate_batch(bundle, external, document_text=text)
    assert handoff["native_body"]["indexerId"] == pack_manifest()["id"]
    assert handoff["native_body"]["facts"]
    for fact in handoff["native_body"]["facts"]:
        assert fact["object"] in text
        assert not fact["object"].startswith('{"payload"')
        assert len(fact["object"].encode("utf-16-le")) // 2 <= 2000
    assert all(x["source_role"] in {"user", "assistant"} for x in handoff["record_bridge"])
    packet_ids = {r.item_id for r in bundle.records if r.type == "conversation_analysis_packet"}
    assert any(x["record_ref"]["item_id"] in packet_ids for x in handoff["deferred"])
    absent = build_candidate_batch(bundle, external, document_text="An unrelated document")
    assert absent["native_body"]["facts"] == []
    assert len(absent["deferred"]) == len(bundle.records)


def test_whole_zip_preview_preserves_member_and_conversation_pointers_without_expanding_files():
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "export/conversations.json", '[{"mapping": {}, "title": "First"}, {"mapping": {}, "title": "Second"}]'
        )
        archive.writestr("unrelated.txt", "Not a conversation export")
    buffer.seek(0)
    documents = export_documents(buffer, zipped=True)
    assert [name for name, _ in documents] == ["export/conversations.json"]
    import json

    assert [pointer for pointer, _ in native_conversations(json.loads(documents[0][1]))] == ["/0", "/1"]
    buffer.seek(0)
    with pytest.raises(ValueError, match="bounded read budget"):
        export_documents(buffer, zipped=True, max_bytes=10)


def test_brain_native_utf16_limit_defers_full_work_without_truncating_platform_text():
    read = loaded_fixture()
    source = read["turns"][0].model_copy(update={"text": "😀" * 1100})
    read["turns"] = [source]
    read["native_times"] = []
    prepared = prepare_resolved_context(
        read,
        {"container_id": "fixture-container", "membership_revision": 4},
        package_id="fixture-package",
        matter_ref="fixture-matter",
        actor="owner-fixture",
    )
    bundle = IntermediateBundle.model_validate(prepared["bundle"])
    handoff = build_candidate_batch(
        bundle, [ExternalObject.model_validate(x) for x in prepared["external"]], document_text=source.text
    )
    assert handoff["native_body"]["facts"] == []
    assert any("UTF-16" in row["reason"] for row in handoff["deferred"])
    account = next(record for record in bundle.records if record.type == "source_account")
    assert account.payload.content == source.text
