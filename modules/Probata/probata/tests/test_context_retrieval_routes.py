"""Verify configured retrieval ports and Platform routes with synthetic HTTP, without databases or provider calls.

Inputs are fabricated API/GraphQL replies; outputs prove scope, auth, source preservation and vector contract behavior.
All remote requests use MockTransport. No real matter, service, corpus, workflow or index is touched.
Byline: Codex · GPT-6.1-Sol · 2026-10-06.
Byline: Claude Code · Opus 5.5 · 2026-11-25 (the Proffer and AI legs are removed; their store is dead).
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.api.context_retrieval_routes import register_context_retrieval_routes
from server.core.retrieval_composition import retrieve_context
from server.core.retrieval_contracts import RetrievalRequest, RetrievalScope
from server.core.retrieval_readers import ContextReaders, ReaderConfig

FOREIGN_MATTER = "22222222-2222-4222-8222-222222222222"
CONFIG = ReaderConfig(
    intake_url="https://intake.invalid",
    intake_collection="SyntheticIntake",
    intake_vector="text_vector",
    embed_url="https://embed.invalid/v1",
    embed_model="synthetic-model",
    embed_dimensions="2",
)


def intake_payload() -> dict:
    """Return a fabricated existing Intake response; preserve fixture IDs without genuine corpus data."""
    return {
        "collection": "SyntheticIntake",
        "target_vector": "text_vector",
        "hits": [
            {
                "object_id": "intake-object",
                "source_id": "intake-source",
                "document_id": "intake-doc",
                "chunk_id": "chunk",
                "source_path": "synthetic/source",
                "vault_key": "synthetic/vault",
                "resolution": "catalog",
                "text": "same",
                "score": 2,
            }
        ],
    }


def readers_fixture(monkeypatch, *, config: ReaderConfig = CONFIG):
    """Build mock-only reader ports and captured requests; no real credentials, upstream or store are used."""
    monkeypatch.setenv("NVIDIA_API_KEY", "synthetic-key")
    calls = []

    def handle(request: httpx.Request) -> httpx.Response:
        """Respond to one synthetic read request; capture query filters without contacting a service."""
        body = json.loads(request.content)
        calls.append((str(request.url), body))
        if request.url.host == "embed.invalid":
            assert body["input_type"] == "query" and body["model"] == "synthetic-model"
            return httpx.Response(200, json={"data": [{"embedding": [0.2, 0.3]}]})
        if request.url.host == "intake.invalid":
            payload = intake_payload()
            if body["mode"] == "vector":
                assert body["vector"] == [0.2, 0.3]
                payload["hits"][0].update(score=None, distance=0.2)
            else:
                assert "vector" not in body
            return httpx.Response(200, json=payload)
        raise AssertionError("unexpected upstream read")

    return ContextReaders(config, transport=httpx.MockTransport(handle)), calls


def compose(readers: ContextReaders, **kwargs):
    """Invoke the real libraries with synthetic HTTP ports; return composed results without external effects."""
    request = RetrievalRequest(request_id="synthetic", query="same", legs=("intake",), **kwargs)
    return asyncio.run(retrieve_context(request, readers.legs()))


@pytest.mark.parametrize("mode", ["keyword", "hybrid", "vector"])
def test_modes_preserve_the_intake_origin(monkeypatch, mode):
    """Read the Intake origin in every mode; vector mode sends the query embedding, keyword mode embeds nothing."""
    readers, calls = readers_fixture(monkeypatch)
    result = compose(readers, mode=mode)
    assert result.status == "success" and len(result.items) == 1
    assert {item.citation.collection for item in result.items} == {"SyntheticIntake"}
    assert result.items[0].citation.locator["vault_key"] == "synthetic/vault"
    if mode == "vector":
        assert any(url.endswith("/filesystem/search") and body["mode"] == "vector" for url, body in calls)
    if mode == "keyword":
        assert not any(url.endswith("/embeddings") for url, _ in calls)


def test_unsupported_scope_fails_the_leg_without_a_read(monkeypatch):
    """Request exact source versions; Intake fails the unsupported scope instead of broadening it, and reads nothing."""
    readers, calls = readers_fixture(monkeypatch)
    result = compose(readers, scope=RetrievalScope(source_version_ids=("some-version",)))
    assert result.status == "failed"
    assert result.legs[0].error == "unsupported_scope"
    assert not calls


def test_collection_mismatch_and_missing_embedding_do_not_fallback(monkeypatch):
    """Reject an unallowlisted Intake response and missing vector config; neighboring keyword data remains separately accounted."""
    readers, _ = readers_fixture(monkeypatch, config=replace(CONFIG, intake_collection="WrongCollection"))
    result = compose(readers)
    assert result.status == "failed" and result.legs[0].error == "invalid_result"
    readers, calls = readers_fixture(monkeypatch, config=replace(CONFIG, embed_model=""))
    result = compose(readers, mode="vector")
    assert result.status == "failed" and not calls


def client_fixture(monkeypatch):
    """Register routes on a test-only app with mocked HTTP; output client and captured reads without a local service."""
    readers, calls = readers_fixture(monkeypatch)
    app = FastAPI()
    register_context_retrieval_routes(app, readers=readers)
    return TestClient(app), calls


def test_capabilities_make_no_reads(monkeypatch):
    """Require the mounted-owner contract on every route; capabilities expose no endpoints/secrets and do not probe stores."""
    client, calls = client_fixture(monkeypatch)
    response = client.get("/v1/context/retrieval-capabilities")
    assert response.status_code == 200 and not calls
    body = response.json()
    assert body["legs"]["intake"]["scope_policy"] == "global_index" and "proffer" not in body["legs"]
    assert body["default_legs"] == ["intake"]
    assert body["graph"]["available"] is False and body["evidence"]["available"] is False
    assert "https://" not in response.text and "synthetic-key" not in response.text


def test_default_query_and_flow_reject_caller_authority(monkeypatch):
    """Exercise direct/default and compact/vector routes; reject caller matter, credentials, unknown legs and arbitrary upstreams."""
    client, calls = client_fixture(monkeypatch)
    headers: dict[str, str] = {}
    response = client.post("/v1/context/retrieve", json={"query": "same"}, headers=headers)
    assert response.status_code == 200 and response.json()["status"] == "success"
    assert [leg["name"] for leg in response.json()["legs"]] == ["intake"]
    calls.clear()
    for body in (
        {"query": "same", "matter_id": FOREIGN_MATTER},
        {"query": "same", "scope": {"matter_id": FOREIGN_MATTER}},
        {"query": "same", "legs": ["evidence"]},
        {"query": "same", "legs": ["proffer"]},
        {"query": "same", "legs": ["ai"]},
        {"query": "same", "url": "https://untrusted.invalid"},
        {"query": "same", "credentials": "forbidden"},
    ):
        assert client.post("/v1/context/retrieve", json=body, headers=headers).status_code == 422
    assert not calls
    flow = {
        "flow": "read_retrieval",
        "request_id": "synthetic-flow",
        "inputs": {"query": "same", "leg_names": "intake", "mode": "vector"},
    }
    response = client.post("/v1/context/retrieve-flow", json=flow, headers=headers)
    assert response.status_code == 200
    assert response.json()["outputs"]["mode"] == "vector"
    assert response.json()["outputs"]["request_id"] == "synthetic-flow"
    assert all("text" not in item for item in response.json()["outputs"]["items"])
    calls.clear()
    flow["inputs"]["scope_json"] = json.dumps({"matter_id": FOREIGN_MATTER})
    assert client.post("/v1/context/retrieve-flow", json=flow, headers=headers).status_code == 422
    assert not calls


def test_dependency_and_body_bounds_fail_before_upstreams(monkeypatch):
    """Simulate missing optional libraries and excessive input; return explicit errors without upstream or installation effects."""
    client, calls = client_fixture(monkeypatch)
    headers: dict[str, str] = {}
    monkeypatch.setattr("server.api.context_retrieval_routes.dependencies_available", lambda: False)
    assert client.post("/v1/context/retrieve", json={"query": "same"}, headers=headers).status_code == 503
    big = {"query": "x" * 40000}
    assert client.post("/v1/context/retrieve", json=big, headers=headers).status_code == 503
    assert not calls
