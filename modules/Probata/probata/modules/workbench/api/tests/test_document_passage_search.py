"""Verify actor-first narrative passage scope, exact offsets and retry bindings."""

import asyncio
import copy
import json

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.runtime import context_sources
from app.runtime import imported as runtime
from app.service import document_passage_search as service

WORKFLOW = "context-source:synthetic-document"
VERSION = "22222222-2222-4222-8222-222222222222"
TEXT = (
    "😀 Beginning needle.\n" + "Complete retained middle.\n" * 400 + "\nEnd needle 雪."
)
DOCUMENT = {
    "workflow_id": WORKFLOW,
    "source_version_ref": VERSION,
    "body_ref": "file:///synthetic/retained/body.raw",
    "text": TEXT,
    "search_status": "available",
}


def row(start, end, index):
    """Build the current document-context-v1 producer shape from explicit Unicode spans."""
    return {
        "body": TEXT[start:end],
        "record_kind": "document",
        "extractor": "document-context-v1",
        "source_version_id": VERSION,
        "provenance": [
            json.dumps(
                {
                    "source_version_id": VERSION,
                    "body_ref": DOCUMENT["body_ref"],
                    "source_ref": "b2://synthetic/story.md",
                    "provider_version_id": "synthetic-v1",
                    "source_kind": "narrative",
                    "source_format": "markdown",
                    "attribution": "owner_account",
                    "offset_unit": "unicode_codepoint",
                    "start": start,
                    "end": end,
                    "request_id": "not-a-workflow-id",
                    "prepared_ref": "file:///synthetic/prepared.json",
                }
            )
        ],
        "_additional": {"id": f"synthetic-passage-{index}", "score": "1"},
    }


@pytest.fixture
def harness(monkeypatch):
    monkeypatch.setenv(
        "CONTEXT_SEARCH_DOCUMENT_COLLECTION", "WbU09DocumentSearchFixture"
    )
    state = {
        "document": copy.deepcopy(DOCUMENT),
        "rows": [row(0, 20, 0), row(len(TEXT) - 14, len(TEXT), 1)],
        "queries": [],
        "go_reads": [],
        "denied": False,
    }

    async def go_read(method, path, *, headers):
        state["go_reads"].append({"method": method, "path": path, "headers": headers})
        if state["denied"]:
            raise context_sources.HTTPException(404, "Unknown workflow")
        return httpx.Response(200, json=state["document"])

    def transport(request):
        state["queries"].append(json.loads(request.content)["query"])
        return httpx.Response(
            200, json={"data": {"Get": {"WbU09DocumentSearchFixture": state["rows"]}}}
        )

    original_client = httpx.AsyncClient
    monkeypatch.setattr(context_sources.proffer, "_request", go_read)
    monkeypatch.setattr(
        service.httpx,
        "AsyncClient",
        lambda **kwargs: original_client(
            transport=httpx.MockTransport(transport), **kwargs
        ),
    )
    app = FastAPI()

    @app.middleware("http")
    async def actor(request, call_next):
        request.state.subject_uid = "synthetic-owner"
        request.state.principal = "synthetic-owner"
        return await call_next(request)

    app.include_router(runtime.router)
    return TestClient(app), state


def test_beginning_and_end_keep_full_document_identity_and_actor(harness):
    client, state = harness
    response = client.get(
        f"/api/imported/documents/{WORKFLOW}/search", params={"q": "needle"}
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data["items"]) == 2
    assert data["items"][0]["locator"]["quote"].startswith("😀 Beginning")
    assert data["items"][1]["locator"]["quote"].endswith("End needle 雪.")
    assert all(item["locator"]["workflow_id"] == WORKFLOW for item in data["items"])
    assert all(item["locator"]["source_kind"] == "narrative" for item in data["items"])
    assert 'path:["source_version_id"],operator:Equal' in state["queries"][0]
    assert (
        VERSION in state["queries"][0]
        and 'properties:["search_text"]' in state["queries"][0]
    )
    assert (
        state["go_reads"][0]["path"]
        == f"/reference-import/context/workflows/{WORKFLOW}/document"
    )
    assert "synthetic-owner" in json.dumps(state["go_reads"][0]["headers"])


@pytest.mark.parametrize(
    "change",
    [
        {"source_version_id": "another-source"},
        {"body_ref": "file:///another/body.raw"},
        {"workflow_id": "context-source:another"},
        {"start": -1},
        {"end": 21},
        {"source_kind": "ai_chat"},
        {"offset_unit": "utf16"},
    ],
)
def test_foreign_stale_or_wrong_coordinates_never_return_a_passage(harness, change):
    client, state = harness
    source = json.loads(state["rows"][0]["provenance"][0])
    source.update(change)
    state["rows"][0]["provenance"] = [json.dumps(source)]
    response = client.get(
        f"/api/imported/documents/{WORKFLOW}/search", params={"q": "needle"}
    )
    assert response.status_code == 503 and "items" not in response.json()


def test_actor_denial_stops_before_index_read(harness):
    client, state = harness
    state["denied"] = True
    assert (
        client.get(
            f"/api/imported/documents/{WORKFLOW}/search", params={"q": "needle"}
        ).status_code
        == 404
    )
    assert state["queries"] == []


def test_missing_document_collection_does_not_query_another_index(harness, monkeypatch):
    client, state = harness
    monkeypatch.delenv("CONTEXT_SEARCH_DOCUMENT_COLLECTION")
    assert (
        client.get(
            f"/api/imported/documents/{WORKFLOW}/search", params={"q": "needle"}
        ).status_code
        == 503
    )
    assert state["queries"] == []


@pytest.mark.parametrize(
    "pin", [{"source_version_ref": "changed"}, {"body_ref": "file:///changed/body.raw"}]
)
def test_explicit_opening_pin_changes_fail_before_index_read(harness, pin):
    client, state = harness
    assert (
        client.get(
            f"/api/imported/documents/{WORKFLOW}/search", params={"q": "needle", **pin}
        ).status_code
        == 409
    )
    assert state["queries"] == []


def test_paging_cannot_mix_a_changed_body_or_query(harness):
    _, state = harness
    page = asyncio.run(service.search(state["document"], WORKFLOW, "needle", limit=1))
    cursor = page["next_cursor"]
    assert cursor
    changed = {**state["document"], "body_ref": "file:///changed/body.raw"}
    for document, query in [(changed, "needle"), (state["document"], "changed")]:
        with pytest.raises(service.ImportedError) as error:
            asyncio.run(
                service.search(document, WORKFLOW, query, cursor=cursor, limit=1)
            )
        assert error.value.status == 409
    assert len(state["queries"]) == 1


def test_resume_uses_verified_original_workflow_without_relabeling_publication(harness):
    client, state = harness
    original = "context-source:verified-original"
    state["document"]["source_workflow_id"] = original
    for value in state["rows"]:
        source = json.loads(value["provenance"][0])
        source.update(workflow_id=original, source_workflow_id=original)
        value["provenance"] = [json.dumps(source)]
    response = client.get(
        f"/api/imported/documents/{WORKFLOW}/search", params={"q": "needle"}
    )
    assert response.status_code == 200, response.text
    for item in response.json()["items"]:
        assert item["locator"]["workflow_id"] == WORKFLOW
        assert item["locator"]["source_workflow_id"] == original
        assert item["locator"]["body_ref"] == DOCUMENT["body_ref"]
