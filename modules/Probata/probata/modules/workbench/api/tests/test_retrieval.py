"""Check the combined-search boundary with synthetic results and no external writes.

Byline: Codex · 2026-10-06.
"""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.repo.spine_client import SpineError
from app.runtime.retrieval import router
from app.service import retrieval as service


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_search_retains_partial_status_and_all_citations(client, monkeypatch):
    seen = []
    reply = {"status": "partial", "items": [{"citation": {
        "source_version_ids": ["synthetic-a", "synthetic-b"]}}],
        "legs": [{"name": "intake", "status": "failed", "error": "timeout"},
                 {"name": "casebible", "status": "success", "count": 1}]}
    monkeypatch.setattr(service, "spine_json", lambda *args, **kwargs: seen.append((args, kwargs)) or reply)
    result = client.post("/api/retrieval/search", json={"request_id": "test-1", "query": "synthetic"})
    assert result.status_code == 200 and result.json() == reply
    args, kwargs = seen[0]
    assert args == ("POST", "/v1/context/retrieve")
    assert kwargs["json"]["legs"] == ["intake"]
    assert kwargs["json"]["scope"] == {}


@pytest.mark.parametrize("extra", [
    {"scope": {"matter_id": "another-case"}}, {"url": "http://untrusted/"},
    {"legs": ["evidence"]}, {"legs": ["intake", "intake"]}, {"legs": ["proffer"]},
    {"query": "   "}, {"limit": 1000},
])
def test_search_rejects_client_authority_and_invalid_bounds(client, monkeypatch, extra):
    monkeypatch.setattr(service, "spine_json", lambda *args, **kwargs: pytest.fail("rejected request reached Platform"))
    assert client.post("/api/retrieval/search", json={
        "request_id": "test-2", "query": "synthetic", **extra}).status_code == 422


def test_upstream_failure_is_not_empty_search_success(client, monkeypatch):
    def fail(*args, **kwargs):
        raise SpineError("retrieval unavailable", 503)
    monkeypatch.setattr(service, "spine_json", fail)
    response = client.post("/api/retrieval/search", json={"request_id": "test-3", "query": "synthetic"})
    assert response.status_code == 503
    assert response.json() == {"detail": "retrieval unavailable"}


def test_combined_search_routes_native_ai_to_its_separate_reader(client, monkeypatch):
    """Reject legacy AI legs before any combined search or PostgreSQL lookup.

    Inputs: a synthetic legacy AI request. Outputs: HTTP 422. Effects: none;
    native topic search is covered by test_ai_topic_search with its own router.
    """
    monkeypatch.setattr(service, "spine_json", lambda *_args, **_kwargs: pytest.fail("legacy AI leg reached combined search"))
    response = client.post("/api/retrieval/search", json={"request_id": "ai-test", "query": "synthetic", "legs": ["ai"]})
    assert response.status_code == 422


def test_relationships_reports_removed_graph_bridge(client):
    """The pre-intake graph bridge retired with the Superindex service (Find-6): the route answers 410, not a scan."""
    response = client.post("/api/retrieval/relationships", json={"source_id": "synthetic-source", "document_id": "synthetic-document"})
    assert response.status_code == 410
    assert "Find-6" in response.json()["detail"]


def test_relationships_rejects_caller_query_and_endpoint(client, monkeypatch):
    """Only source coordinates cross the graph boundary; raw queries and endpoints cannot."""
    response = client.post("/api/retrieval/relationships", json={"source_id": "synthetic-source",
        "document_id": "synthetic-document", "query": "SELECT * FROM memory", "url": "http://untrusted/"})
    assert response.status_code == 422


def test_intake_location_link_stays_inside_one_configured_root(monkeypatch):
    """Recorded keys open the allowlisted file browser without claiming content verification."""
    monkeypatch.setenv("SOURCE_ROOTS_JSON", '[{"id":"fixture","label":"Synthetic","url":"b2://fixture/corpus/"}]')
    item = {"legs": ["intake"], "citation": {"locator": {"vault_key": "corpus/folder/file.txt"}}}
    output = service._attach_file_locations({"items": [item]})["items"][0]
    assert output["location"] == {"name": "file.txt", "href": "/sources?root=fixture&file=folder%2Ffile.txt"}


@pytest.mark.parametrize("key", ["other/file.txt", "corpus/../secret.txt", "b2://foreign/corpus/file.txt",
    "https://[", "b2://fixture/corpus/file.txt?versionId=retained", "corpus/file.txt#other"])
def test_intake_location_does_not_guess_or_drop_version_identity(monkeypatch, key):
    """Unknown roots, traversal and exact versions never become an unversioned browse link."""
    monkeypatch.setenv("SOURCE_ROOTS_JSON", '[{"id":"fixture","label":"Synthetic","url":"b2://fixture/corpus/"}]')
    output = service._attach_file_locations({"items": [{"legs": ["intake"], "citation": {"locator": {"vault_key": key}}}]})
    assert "location" not in output["items"][0]


def test_intake_location_rejects_ambiguous_bucket_mapping(monkeypatch):
    """A key alone cannot silently choose between buckets with the same prefix."""
    monkeypatch.setenv("SOURCE_ROOTS_JSON", '[{"id":"a","label":"A","url":"b2://a/corpus/"},{"id":"b","label":"B","url":"b2://b/corpus/"}]')
    output = service._attach_file_locations({"items": [{"legs": ["intake"], "citation": {"locator": {"vault_key": "corpus/file.txt"}}}]})
    assert "location" not in output["items"][0]
