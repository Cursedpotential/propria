"""Controlled U09 readback tests; fake Weaviate transport, no case writes or PG AI bodies."""

from __future__ import annotations

import copy
import json

import pytest
from app.runtime import imported as runtime
from app.service import ai_topic_search as search
from app.service import imported
from fastapi import FastAPI
from fastapi.testclient import TestClient

MATTER = "11111111-1111-4111-8111-111111111111"
VERSION = "22222222-2222-4222-8222-222222222222"
OBJECT = "33333333-3333-4333-8333-333333333333"
ROW = {
    "matter_id": MATTER,
    "source_version_id": VERSION,
    "record_kind": "ai_chat_chunk",
    "text": "Owner: phrase from a retained conversation\nAssistant: preserved reply",
    "service": "chatgpt",
    "conversation_id": "native-conversation-a",
    "conversation_title": "Synthetic conversation",
    "first_turn": 0,
    "last_turn": 2,
    "conversation_digest": "index-generation-a",
    "source_key": "b2://synthetic/export.json",
    "source_sha256": "a" * 64,
    "topics": ["history"],
    "_additional": {"id": "chunk-a", "score": "1.2"},
}


@pytest.fixture
def harness(monkeypatch):
    monkeypatch.setattr(imported, "live_matter", lambda: MATTER)

    def no_pg(*args, **kwargs):
        raise AssertionError(
            "AI topic search must not read PG bodies or identity mapping"
        )

    monkeypatch.setattr(imported.pg, "versions_to_threads", no_pg)
    monkeypatch.setattr(imported, "_people", no_pg)
    state = {
        "rows": [copy.deepcopy(ROW)],
        "sent": [],
        "gets": [],
        "status": 200,
        "errors": None,
        "object": {
            "id": OBJECT,
            "class": search.settings.ai_topic_weaviate_class,
            "properties": {
                key: copy.deepcopy(value)
                for key, value in ROW.items()
                if key != "_additional"
            },
            "vectors": {"text_nim": [0.123456789, -0.25]},
        },
    }

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, json):
            state["sent"].append((url, json))

            class Response:
                status_code = state["status"]
                content = b"synthetic bounded response"

                def json(self):
                    return {
                        "data": {
                            "Get": {
                                search.settings.ai_topic_weaviate_class: state["rows"]
                            }
                        },
                        "errors": state["errors"],
                    }

            return Response()

        async def get(self, url):
            state["gets"].append(url)

            class Response:
                status_code = state["status"]
                content = json.dumps(state["object"]).encode()

                def json(self):
                    return state["object"]

            return Response()

    monkeypatch.setattr(search.httpx, "AsyncClient", Client)
    app = FastAPI()
    app.include_router(runtime.router)
    return TestClient(app), state


def test_direct_ai_read_preserves_index_range_without_fabricated_master(harness):
    client, state = harness
    response = client.get(
        "/api/imported/ai-topics/search",
        params={"q": "phrase", "service": "chatgpt", "source_version_id": VERSION},
    )
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["locator"]["first_turn"] == 0
    assert item["locator"]["source_version_id"] == VERSION
    assert item["locator"]["master_generation"] is None
    assert item["locator"]["branch_id"] is None
    assert item["locator"]["exact_match_turn"] is None
    assert item["locator"]["promotion_policy"] == "forbidden"
    query = state["sent"][0][1]["query"]
    assert "AiChatChunks20261002" in query and "bm25:" in query
    for field in ("matter_id", "record_kind", "service", "source_version_id"):
        assert f'path:["{field}"]' in query
    assert "normalized_generation_id" not in query


def test_inspection_reads_exact_object_vectors_and_expected_source_binding(harness):
    client, state = harness
    response = client.get(
        f"/api/imported/ai-topics/{OBJECT}/inspect",
        params={
            "source_version_id": VERSION,
            "index_conversation_digest": "index-generation-a",
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["vectors"] == {"text_nim": [0.123456789, -0.25]}
    assert data["item"]["locator"]["master_generation"] is None
    assert data["item"]["locator"]["precision"] == "indexed_turn_range"
    assert data["properties"]["text"] == ROW["text"]
    assert state["gets"][0].endswith(
        f"/v1/objects/AiChatChunks20261002/{OBJECT}?include=vector"
    )
    assert not state["sent"]


@pytest.mark.parametrize(
    "change",
    [
        {"id": VERSION},
        {"class": "ForeignCollection"},
        {
            "properties": {
                **{k: v for k, v in ROW.items() if k != "_additional"},
                "matter_id": "foreign",
            }
        },
        {
            "properties": {
                **{k: v for k, v in ROW.items() if k != "_additional"},
                "record_kind": "human_message",
            }
        },
        {
            "properties": {
                **{k: v for k, v in ROW.items() if k != "_additional"},
                "source_version_id": "changed",
            }
        },
        {
            "properties": {
                **{k: v for k, v in ROW.items() if k != "_additional"},
                "conversation_digest": "changed",
            }
        },
        {"vectors": {"text_nim": [True]}},
        {"vectors": {"text_nim": [float("nan")]}},
        {"vectors": {"text_nim": [[1.0], [1.0, 2.0]]}},
    ],
)
def test_inspection_rejects_changed_or_foreign_scope_and_invalid_vectors(
    harness, change
):
    client, state = harness
    state["object"].update(change)
    response = client.get(
        f"/api/imported/ai-topics/{OBJECT}/inspect",
        params={
            "source_version_id": VERSION,
            "index_conversation_digest": "index-generation-a",
        },
    )
    assert response.status_code == 503
    assert "retained conversation" not in response.text


def test_vectors_are_actual_metadata_not_inferred_from_numeric_properties(harness):
    client, state = harness
    state["object"]["vectors"] = {}
    state["object"]["properties"]["embedding_like_array"] = [1.0] * 128
    data = client.get(f"/api/imported/ai-topics/{OBJECT}/inspect").json()
    assert data["vectors"] == {}
    assert len(data["properties"]["embedding_like_array"]) == 128
    state["object"]["vectors"] = {"colbert": [[1.0, 2.0], [3.0, 4.0]]}
    assert client.get(f"/api/imported/ai-topics/{OBJECT}/inspect").json()["vectors"][
        "colbert"
    ][1] == [3.0, 4.0]


def test_invalid_inspector_identity_fails_before_upstream_read(harness):
    client, state = harness
    assert (
        client.get(
            "/api/imported/ai-topics/xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx/inspect"
        ).status_code
        == 422
    )
    assert state["gets"] == []


def test_neighbors_use_actual_vector_space_and_independently_scoped_results(harness):
    client, state = harness
    state["rows"] = [
        {**copy.deepcopy(ROW), "_additional": {"id": OBJECT, "distance": 0}},
        {**copy.deepcopy(ROW), "_additional": {"id": VERSION, "distance": 0.125}},
    ]
    response = client.get(
        f"/api/imported/ai-topics/{OBJECT}/neighbors",
        params={"vector_name": "text_nim"},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert [row["object_id"] for row in data["items"]] == [VERSION]
    assert data["items"][0]["distance"] == 0.125
    graph = state["sent"][0][1]["query"]
    assert 'targetVectors:["text_nim"]' in graph and "nearObject:" in graph
    assert 'path:["matter_id"]' in graph and 'path:["record_kind"]' in graph
    assert "nearText" not in graph and "generate" not in graph
    state["rows"][1]["matter_id"] = "foreign"
    assert (
        client.get(
            f"/api/imported/ai-topics/{OBJECT}/neighbors",
            params={"vector_name": "text_nim"},
        ).status_code
        == 503
    )


def test_unknown_vector_space_does_not_start_neighbor_query(harness):
    client, state = harness
    assert (
        client.get(
            f"/api/imported/ai-topics/{OBJECT}/neighbors",
            params={"vector_name": "invented"},
        ).status_code
        == 422
    )
    assert not state["sent"]


def test_map_uses_stored_vectors_and_preserves_each_source(harness):
    client, state = harness
    other = copy.deepcopy(ROW)
    other.update(source_version_id="separate-source", conversation_digest="separate-index",
                 _additional={"id": VERSION, "distance": 0.125, "vectors": {"text_nim": [-0.2, 0.8]}})
    state["rows"] = [other]
    response = client.get(f"/api/imported/ai-topics/{OBJECT}/map", params={"vector_name": "text_nim"})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["projection"]["input_dimensions"] == 2
    assert len(data["points"]) == 2
    assert data["points"][1]["item"]["locator"]["source_version_id"] == "separate-source"
    assert "vector" not in data["points"][1]["item"]
    assert "vectors { text_nim }" in state["sent"][0][1]["query"]
    state["rows"][0]["_additional"]["vectors"]["text_nim"] = [1, 2, 3]
    assert client.get(f"/api/imported/ai-topics/{OBJECT}/map", params={"vector_name": "text_nim"}).status_code == 503


def test_map_rejects_multivectors_and_changed_anchor_before_neighborhood_read(harness):
    client, state = harness
    state["object"]["vectors"]["text_nim"] = [[1, 2], [3, 4]]
    assert client.get(f"/api/imported/ai-topics/{OBJECT}/map", params={"vector_name": "text_nim"}).status_code == 422
    assert not state["sent"]
    state["object"]["vectors"]["text_nim"] = [1, 2]
    assert client.get(f"/api/imported/ai-topics/{OBJECT}/map", params={"vector_name": "text_nim", "source_version_id": "changed"}).status_code == 503
    assert not state["sent"]


@pytest.mark.parametrize(
    "change",
    [
        {"matter_id": "another-case"},
        {"record_kind": "conversation_chunk"},
        {"service": "claude"},
        {"source_version_id": "other-version"},
    ],
)
def test_scope_is_checked_after_provider_response(harness, change):
    client, state = harness
    state["rows"][0].update(change)
    response = client.get(
        "/api/imported/ai-topics/search",
        params={"q": "phrase", "service": "chatgpt", "source_version_id": VERSION},
    )
    assert response.status_code == 503 and "items" not in response.json()


def test_repeated_turns_keep_identity_but_same_object_is_only_shown_once(harness):
    client, state = harness
    other = copy.deepcopy(ROW)
    other.update(first_turn=4, last_turn=6, _additional={"id": "chunk-b", "score": "1"})
    state["rows"] = [ROW, ROW, other]
    items = client.get(
        "/api/imported/ai-topics/search", params={"q": "phrase", "limit": 3}
    ).json()["items"]
    assert [item["object_id"] for item in items] == ["chunk-a", "chunk-b"]
    assert items[0]["body"] == items[1]["body"]


def test_missing_range_remains_searchable_without_claiming_openable(harness):
    client, state = harness
    state["rows"][0]["first_turn"] = None
    item = client.get("/api/imported/ai-topics/search", params={"q": "phrase"}).json()[
        "items"
    ][0]
    assert "retained conversation" in item["body"] and item["locator"] is None
    assert item["open_unavailable_reason"]


def test_cursor_binds_query_filters_case_collection_and_page_size(harness):
    client, state = harness
    state["rows"] = [ROW, ROW]
    page = client.get(
        "/api/imported/ai-topics/search", params={"q": "phrase", "limit": 1}
    ).json()
    cursor = page["next_cursor"]
    assert cursor
    state["rows"] = []
    assert (
        client.get(
            "/api/imported/ai-topics/search",
            params={"q": "phrase", "limit": 1, "cursor": cursor},
        ).status_code
        == 200
    )
    assert "offset:1" in state["sent"][-1][1]["query"]
    count = len(state["sent"])
    for values in (
        {"q": "changed"},
        {"q": "phrase", "service": "claude"},
        {"q": "phrase", "limit": 2},
    ):
        assert (
            client.get(
                "/api/imported/ai-topics/search",
                params={"limit": 1, "cursor": cursor, **values},
            ).status_code
            == 422
        )
    assert len(state["sent"]) == count


@pytest.mark.parametrize(
    "params",
    [
        {"q": " "},
        {"q": "a", "limit": 51},
        {"q": "a", "service": "invented"},
        {"q": "a", "cursor": "broken"},
        {"q": "a" * 201},
    ],
)
def test_bad_requests_do_not_reach_provider(harness, params):
    client, state = harness
    assert (
        client.get("/api/imported/ai-topics/search", params=params).status_code == 422
    )
    assert not state["sent"]


def test_provider_failure_is_safe_and_retryable(harness):
    client, state = harness
    state["errors"] = [{"message": "private upstream diagnostic"}]
    response = client.get("/api/imported/ai-topics/search", params={"q": "phrase"})
    assert response.status_code == 503 and "private" not in response.text
    state["errors"] = None
    assert (
        client.get("/api/imported/ai-topics/search", params={"q": "phrase"}).status_code
        == 200
    )


def test_keyword_is_encoded_as_data(harness):
    client, state = harness
    query = 'phrase"}) { dangerous'
    assert (
        client.get("/api/imported/ai-topics/search", params={"q": query}).status_code
        == 200
    )
    assert f"query:{json.dumps(query)}" in state["sent"][0][1]["query"]


def test_human_handoff_rejects_ai_corpus_and_prefilters_before_ranking(harness):
    client, state = harness
    # Shared httpx recording transport returns the configured human collection here.
    monkey_collection = search.settings.ai_topic_weaviate_class
    search.settings.ai_topic_weaviate_class = search.settings.imported_weaviate_class
    try:
        state["rows"] = [
            {
                **ROW,
                "origin_system": "probata-native-context",
                "corpus": "native_ai_context",
                "record_kind": "ai_chat",
            }
        ]
        response = client.get(
            "/api/imported/search", params={"q": "phrase", "corpus": "human"}
        )
        assert response.status_code == 503
        assert "native_human_context" in state["sent"][0][1]["query"]
    finally:
        search.settings.ai_topic_weaviate_class = monkey_collection
