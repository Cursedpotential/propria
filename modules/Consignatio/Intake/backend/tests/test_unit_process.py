"""Unit processing routes: source selection, deterministic IDs and the guards before any I/O."""

import pytest
import pytest_asyncio
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient

from casebible_index.investigation import unit_process
from casebible_index.investigation.unit_process import (
    generation_id,
    infer_format,
    select_sources,
    workflow_id,
)

TOKEN = "t" * 40
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "X-Propria-Subject": "owner",
    "X-Propria-Matter-Id": "m1",
}


def member(name, *, platform=None, kind="ai_conversation", occurrence="o1", version="v1"):
    """Shape a declaration member exactly as register_declaration stores it."""
    metadata = {"platform": platform} if platform else {}
    return {
        "member_id": name,
        "native_path": name,
        "required": True,
        "metadata": {},
        "source": {
            "matter_id": "m1",
            "unit_id": "u1",
            "occurrence_id": occurrence,
            "version_id": version,
            "source_ref": "b2://bucket/export/" + name,
            "provider_version_id": "p1",
            "source_kind": kind,
            "attribution": "owner_ai",
            "metadata": metadata,
        },
    }


def unit(*members):
    return {"unit_id": "u1", "declaration": {"members": list(members)}}


def test_format_is_inferred_from_platform_metadata_not_the_shared_file_name():
    assert infer_format(member("conversations.json", platform="ChatGPT")) == "chatgpt_json_array"
    assert infer_format(member("conversations.json", platform="Claude")) == "claude_ai_export_json"
    assert infer_format(member("claude-export.json")) == "claude_ai_export_json"


def test_format_is_undecided_without_platform_or_for_non_chat_sources():
    assert infer_format(member("conversations.json")) is None
    assert infer_format(member("conversations.json", platform="Gemini")) is None
    assert infer_format(member("conversations.zip", platform="ChatGPT")) is None
    assert infer_format(member("conversations.json", platform="ChatGPT", kind="document")) is None


def test_default_selection_covers_every_received_source_with_deterministic_generations():
    row = unit(
        member("a/conversations.json", platform="ChatGPT"),
        member("b/conversations.json", platform="Claude", occurrence="o2", version="v2"),
        {"member_id": "missing", "native_path": "x.json", "required": True, "source": None},
    )
    first = select_sources(row, None)
    assert [(s["occurrence_id"], s["format"]) for s in first] == [
        ("o1", "chatgpt_json_array"),
        ("o2", "claude_ai_export_json"),
    ]
    assert first == select_sources(row, None)
    assert first[0]["generation_id"] == generation_id("u1", first[0])
    assert first[0]["generation_id"] != first[1]["generation_id"]
    changed = {**first[0], "format": "chatgpt_json_array_legacy"}
    assert generation_id("u1", changed) != first[0]["generation_id"]


def test_unknown_format_lists_sources_and_allowed_formats():
    with pytest.raises(HTTPException) as caught:
        select_sources(unit(member("notes.json")), None)
    assert caught.value.status_code == 422
    assert caught.value.detail["unresolved_sources"][0] == {
        "occurrence_id": "o1",
        "version_id": "v1",
        "source_name": "notes.json",
    }
    assert "claude_ai_export_json" in caught.value.detail["allowed_formats"]


def test_overrides_merge_onto_inferred_formats_and_resolve_unknown_ones():
    row = unit(
        member("a/conversations.json", platform="ChatGPT"),
        member("b/notes.json", occurrence="o2", version="v2"),
    )
    with pytest.raises(HTTPException) as caught:
        select_sources(row, None)
    assert [s["occurrence_id"] for s in caught.value.detail["unresolved_sources"]] == ["o2"]
    pick = {"occurrence_id": "o2", "version_id": "v2", "format": "claude_ai_export_json"}
    merged = select_sources(row, [pick])
    assert [(s["occurrence_id"], s["format"]) for s in merged] == [
        ("o1", "chatgpt_json_array"),
        ("o2", "claude_ai_export_json"),
    ]


def test_explicit_sources_must_belong_to_the_unit_and_may_override_the_format():
    row = unit(member("conversations.json"))
    legacy = {"occurrence_id": "o1", "version_id": "v1", "format": "chatgpt_json_array_legacy"}
    assert select_sources(row, [legacy])[0]["format"] == "chatgpt_json_array_legacy"
    foreign = {"occurrence_id": "o9", "version_id": "v1", "format": "chatgpt_json_array"}
    for bad in ([foreign], [legacy, legacy]):
        with pytest.raises(HTTPException) as caught:
            select_sources(row, bad)
        assert caught.value.status_code == 422


def test_unit_without_declaration_or_sources_is_refused():
    with pytest.raises(HTTPException) as caught:
        select_sources({"unit_id": "u1"}, None)
    assert caught.value.status_code == 409
    with pytest.raises(HTTPException) as caught:
        select_sources(unit({"member_id": "m", "native_path": "x", "source": None}), None)
    assert caught.value.status_code == 422


def test_go_assigned_unit_id_matches_the_go_workflow_vectors():
    """Vectors are pinned identically in engine/superindex/intake_unit_id_test.go."""
    from casebible_index.investigation.unit_catalog import go_assigned_unit_id

    assert go_assigned_unit_id("owner", "m1", "k") == "ee3a6b67-18c5-5d65-92a1-1eade3fa0110"
    assert (
        go_assigned_unit_id("o<w>&ner", "mé ", 'k"\\ ü') == "0b9ed1d5-003b-54d1-883c-e4c5424390ab"
    )


def test_workflow_id_depends_only_on_unit_and_request_key():
    assert workflow_id("u1", "k") == workflow_id("u1", "k")
    assert workflow_id("u1", "k") != workflow_id("u1", "k2")
    assert workflow_id("u1", "k") != workflow_id("u2", "k")
    assert workflow_id("u1", "k").startswith("process-unit-")


@pytest_asyncio.fixture
async def client(tmp_path, monkeypatch):
    """Mount the router with a test-only service credential; no store or Temporal is reached."""
    credential = tmp_path / "token"
    credential.write_text(TOKEN)
    monkeypatch.setenv("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE", str(credential))
    app = FastAPI()
    app.include_router(unit_process.router)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as session:
        yield session


BODY = {"request_key": "run-1", "mode": "LIVE"}


@pytest.mark.asyncio
async def test_service_credential_is_required(client):
    start, poll = (
        "/context/unit-catalog/u1/process",
        "/context/unit-catalog/u1/process/process-unit-x",
    )
    for headers in ({}, {**HEADERS, "Authorization": "Bearer wrong"}):
        assert (await client.post(start, json=BODY, headers=headers)).status_code == 401
        assert (await client.get(poll, headers=headers)).status_code == 401


@pytest.mark.asyncio
async def test_actor_and_matter_headers_are_required(client):
    headers = {"Authorization": HEADERS["Authorization"]}
    response = await client.post("/context/unit-catalog/u1/process", json=BODY, headers=headers)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_dev_mode_and_malformed_bodies_are_refused_before_any_work(client):
    url = "/context/unit-catalog/u1/process"
    assert (
        await client.post(url, json={**BODY, "mode": "DEV"}, headers=HEADERS)
    ).status_code == 409
    assert (await client.post(url, json={"mode": "LIVE"}, headers=HEADERS)).status_code == 422
    bad = {**BODY, "sources": [{"occurrence_id": "o", "version_id": "v", "format": "sms_xml"}]}
    assert (await client.post(url, json=bad, headers=HEADERS)).status_code == 422
    assert (
        await client.post(url, json={**BODY, "sources": []}, headers=HEADERS)
    ).status_code == 422


@pytest.mark.asyncio
async def test_foreign_workflow_names_are_not_queryable(client):
    url = "/context/unit-catalog/u1/process/intake-unit-abc"
    assert (await client.get(url, headers=HEADERS)).status_code == 404
