"""Actual Intake routes backed by real embedded SurrealDB; no shared service calls."""

from __future__ import annotations

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from surrealdb import AsyncSurreal

from casebible_index.context import ContextStore
from casebible_index.context.api import router

pytestmark = pytest.mark.asyncio
TOKEN = "context-test-service-token-0123456789"
SCOPE = {
    "matter_id": "test-matter",
    "occurrence_id": "source-a",
    "version_id": "source-v1",
    "generation_id": "parse-v1",
}
BODY = {
    "source": {
        "matter_id": SCOPE["matter_id"],
        "unit_id": "unit-a",
        "occurrence_id": SCOPE["occurrence_id"],
        "version_id": SCOPE["version_id"],
        "source_ref": "b2://fixture/source.json",
        "source_kind": "ai_conversation",
        "attribution": "owner_ai",
    },
    "generation": {"generation_id": "parse-v1", "parser_id": "native", "parser_version": "1"},
    "records": [
        {
            "native_id": "message-a",
            "ordinal": 0,
            "kind": "message",
            "locator": {"json_pointer": "/mapping/message-a"},
            "content": "Retained text",
        }
    ],
}


@pytest_asyncio.fixture
async def client(tmp_path, monkeypatch):
    """Bind the router to a disposable real database and a test-only service credential."""
    credential = tmp_path / "token"
    credential.write_text(TOKEN)
    monkeypatch.setenv("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE", str(credential))
    async with AsyncSurreal("mem://") as db:
        store = ContextStore(db)
        await store.initialize_schema()
        app = FastAPI()
        app.include_router(router)
        app.state.context_store = store
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers={"Authorization": f"Bearer {TOKEN}"},
        ) as session:
            yield session


async def test_ingest_and_read_actual_source_generation_records(client):
    response = await client.post("/context/batches", json=BODY)
    assert response.status_code == 200, response.text
    assert response.json()["submitted_count"] == 1
    source = await client.get("/context/source", params=SCOPE)
    assert source.status_code == 200
    assert source.json()["source_ref"] == BODY["source"]["source_ref"]
    generation = await client.get("/context/generation", params=SCOPE)
    assert generation.status_code == 200
    assert generation.json()["parser_id"] == "native"
    records = await client.get("/context/records", params=SCOPE)
    assert records.status_code == 200
    assert records.json()["items"][0]["content"] == "Retained text"


async def test_replay_conflict_and_original_readback(client):
    first = await client.post("/context/batches", json=BODY)
    repeat = await client.post("/context/batches", json=BODY)
    assert first.json() == repeat.json()
    changed = {**BODY, "records": [{**BODY["records"][0], "content": "Changed"}]}
    assert (await client.post("/context/batches", json=changed)).status_code == 409
    readback = (await client.get("/context/records", params=SCOPE)).json()
    assert len(readback["items"]) == 1
    assert readback["items"][0]["content"] == "Retained text"


async def test_missing_or_wrong_credential_never_writes(client):
    for credential in ("", "Bearer incorrect"):
        result = await client.post(
            "/context/batches", json=BODY, headers={"Authorization": credential}
        )
        assert result.status_code == 401
    assert (await client.get("/context/source", params=SCOPE)).status_code == 404


async def test_unconfigured_auth_is_an_explicit_failure(client, monkeypatch):
    monkeypatch.delenv("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE")
    assert (await client.get("/context/source", params=SCOPE)).status_code == 503


async def test_exact_scope_never_returns_another_matter(client):
    await client.post("/context/batches", json=BODY)
    for route in ("source", "generation", "records"):
        response = await client.get(f"/context/{route}", params={**SCOPE, "matter_id": "other"})
        assert response.status_code == 404


async def test_invalid_batches_and_development_writes_do_not_persist(client):
    duplicate = {**BODY, "records": BODY["records"] * 2}
    assert (await client.post("/context/batches", json=duplicate)).status_code == 422
    assert (await client.post("/context/batches?mode=DEV", json=BODY)).status_code == 409
    assert (await client.get("/context/source", params=SCOPE)).status_code == 404


async def test_missing_server_configuration_never_falls_back_to_memory(client, monkeypatch):
    client._transport.app.state.context_store = None
    monkeypatch.delenv("PROPRIA_CONTEXT_SURREAL_URL", raising=False)
    response = await client.get("/context/source", params=SCOPE)
    assert response.status_code == 503
