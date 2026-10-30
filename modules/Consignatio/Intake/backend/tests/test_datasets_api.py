"""Exercise native dataset HTTP contracts with an explicitly injected filesystem double.

No hosted acceptance, real processing or database creation is claimed by these
tests. They verify authorization, revision/scope errors and actual route wiring.
"""

from contextlib import asynccontextmanager

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from test_datasets_store import make_store, source

from casebible_index.context.api import require_context_service
from casebible_index.datasets import api


@pytest.fixture
def client():
    store = make_store()
    app = FastAPI()
    app.include_router(api.router)
    app.dependency_overrides[require_context_service] = lambda: None

    @asynccontextmanager
    async def session(actor, matter):
        assert actor == "authenticated-owner"
        assert matter == "matter-a"
        yield store

    app.state.dataset_session_factory = session
    with TestClient(
        app,
        headers={
            "X-authentik-uid": "authenticated-owner",
            "X-authentik-username": "owner",
            "X-Propria-Matter-Id": "matter-a",
        },
    ) as value:
        yield value


def test_http_fresh_create_config_documents_chunks_retrieval_and_revision_errors(client):
    assert client.get("/datasets").json() == {"items": [], "next_cursor": None}
    created = client.post("/datasets", json={"name": "Native dataset"})
    assert created.status_code == 201, created.text
    dataset = created.json()
    key = dataset["id"]
    assert dataset["counts"] == {"documents": 0, "chunks": 0, "artifacts": 0}
    stale = client.patch(f"/datasets/{key}", json={"expected_revision": 99, "name": "stale"})
    assert stale.status_code == 409
    document = client.post(
        f"/datasets/{key}/documents",
        json={
            "expected_revision": 1,
            "name": "original.txt",
            "source": source().model_dump(mode="json"),
        },
    )
    assert document.status_code == 201, document.text
    did = document.json()["document"]["id"]
    chunk = client.post(
        f"/datasets/{key}/chunks",
        json={
            "expected_revision": 2,
            "document_id": did,
            "generation_id": "explicit-generation",
            "content": "Native silver orchard",
            "locator": {"native_pointer": "/text", "char_start": 0, "char_end": 21},
        },
    )
    assert chunk.status_code == 201, chunk.text
    hits = client.post(f"/datasets/{key}/retrieval", json={"query": "orchard"})
    assert hits.status_code == 200
    assert hits.json()["hits"][0]["source"] == source().model_dump(mode="json")
    disabled = client.patch(
        f"/datasets/{key}/documents/{did}", json={"expected_revision": 3, "enabled": False}
    )
    assert disabled.status_code == 200, disabled.text
    assert client.post(f"/datasets/{key}/retrieval", json={"query": "orchard"}).json()["hits"] == []
    assert client.get(f"/datasets/{key}/logs").json()["items"][-1]["operation"] == "document.update"


def test_http_actor_case_and_dev_mutation_guards(client):
    client.headers.pop("X-authentik-uid")
    assert client.get("/datasets").status_code == 401
    client.headers["X-authentik-uid"] = "authenticated-owner"
    client.headers.pop("X-Propria-Matter-Id")
    assert client.get("/datasets").status_code == 403
    client.headers["X-Propria-Matter-Id"] = "matter-a"
    blocked = client.post(
        "/datasets", headers={"X-Propria-Operating-Mode": "DEV"}, json={"name": "blocked"}
    )
    assert blocked.status_code == 409
    assert client.get("/datasets").json()["items"] == []
    dataset = client.post("/datasets", json={"name": "approved"}).json()
    foreign = client.post(
        f"/datasets/{dataset['id']}/documents",
        json={
            "expected_revision": 1,
            "name": "foreign",
            "source": source(matter="foreign-matter").model_dump(mode="json"),
        },
    )
    assert foreign.status_code == 403


def test_http_processing_delegates_exact_source_and_compile_scope(client, monkeypatch):
    dataset = client.post("/datasets", json={"name": "processing"}).json()
    key = dataset["id"]
    document = client.post(
        f"/datasets/{key}/documents",
        json={"expected_revision": 1, "name": "source", "source": source().model_dump(mode="json")},
    ).json()["document"]
    calls = []

    async def engine(request, method, path, body=None):
        calls.append((method, path, body))
        return {"workflow_id": "real-engine-owned-id", "run_id": "real-engine-owned-run"}

    monkeypatch.setattr(api, "engine", engine)
    started = client.post(
        f"/datasets/{key}/documents/{document['id']}/process",
        headers={"Idempotency-Key": "explicit-action"},
        json={"expected_revision": 2, "operation": "parse"},
    )
    assert started.status_code == 202, started.text
    assert calls[0][2]["source_ref"] == source().source_ref
    assert calls[0][2]["provider_version_id"] == source().provider_version_id
    assert calls[0][2]["expected_revision"] == 2
    compiled = client.post(
        f"/datasets/{key}/compile",
        headers={"Idempotency-Key": "compile-action"},
        json={"expected_revision": 2},
    )
    assert compiled.status_code == 202, compiled.text
    assert calls[1][2]["operation"] == "compile"
    assert calls[1][2]["document_id"] == ""
    assert calls[1][2]["matter_id"] == "matter-a"
