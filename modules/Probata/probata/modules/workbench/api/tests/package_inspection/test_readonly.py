"""Verify read-only package retrieval and explicit consolidated review contracts."""
import asyncio
import json
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.repo import context_packages_pg as repo
from app.runtime import context_packages as runtime
from app.service import context_packages as service
from app.service.proffer_errors import ProfferError

VERSION = "00000000-0000-4000-8000-000000000004"
HANDLE = "human-" + VERSION
SOURCE = {"source_ref": "fixture://human.xml", "source_version_ref": VERSION,
          "revision": 1, "source_type": "smsbackuprestore_sms_xml"}


@pytest.fixture
def readers(monkeypatch):
    """Bind synthetic version and readers without database or engine writes."""
    async def unexpected_write(*args, **kwargs):
        """Fail any engine request outside the synthetic reader during inspection."""
        pytest.fail("Package inspection attempted an engine write")
    monkeypatch.setattr(service.proffer, "_request", unexpected_write)
    monkeypatch.setattr(service, "_matter", lambda: "approved-matter")
    monkeypatch.setattr(repo, "source", lambda matter, handle: dict(SOURCE))
    monkeypatch.setattr(repo, "counts", lambda version: {"metadata": 0, "documents": 1})
    monkeypatch.setattr(repo, "corrections", lambda *args: [])
    monkeypatch.setattr(repo, "correction_heads", lambda *args: {})
    monkeypatch.setattr(repo, "candidates", lambda *args: ([], 0))
    monkeypatch.setattr(repo, "metadata", lambda *args: [])
    monkeypatch.setattr(repo, "members", lambda *args: [{"id": "object-one", "fields": {"object": {"id": "object-one", "object_uri": "fixture://original", "byte_length": 4}}}])
    async def engine(path, request, **kwargs):
        """Return an exact native preview or one retained chunk page."""
        if "/content?" in path:
            return {"bundle_ref": "bundle:one", "items": [{"text": "retained text", "source_locator": "record:0"}], "next_offset": None}
        return {"preview_handle": HANDLE, **SOURCE, "manifest_ref": "manifest:one",
                "stages": [{"records": 1, "chunks": 1}]}
    monkeypatch.setattr(service, "_engine", engine)


def test_snapshot_reads_without_writes_and_advertises_guarded_actions(readers):
    """Keep source text immutable while advertising pinned, explicit review actions.

    Inputs: synthetic human source. Outputs: content and capability assertions.
    Effects: read-only service calls; use to separate inspection from review writes.
    """
    result = asyncio.run(service.snapshot(HANDLE, "chunks", None, None))
    item = result["items"][0]
    assert item["fields"]["text"] == "retained text"
    assert item["source_refs"][0]["source_version_ref"] == VERSION
    assert len(result["capabilities"]) == 1
    retry = result["capabilities"][0]
    assert retry["operation"] == "retry_extraction" and retry["available"] is False
    assert retry["body"] == {"source_version_ref": VERSION, "model_id": "configured"}
    actions = {cap["operation"]: cap for cap in item["capabilities"]}
    assert set(actions) == {"edit", "accept", "reject", "commit"}
    assert all(actions[op]["available"] is True for op in ("edit", "accept", "reject"))
    assert actions["commit"]["available"] is False
    assert "Accept" in actions["commit"]["reason"]
    for operation, capability in actions.items():
        assert capability["method"] == "POST"
        assert capability["path"] == f"/api/context/packages/{HANDLE}/review"
        assert capability["scope"] == "review_assertion"
        assert capability["body"] == {"operation": operation, "item_id": item["id"],
                                      "revision": item["revision"], "source_refs": item["source_refs"]}
        assert {"body", "text", "messages", "content", "payload"} <= set(capability["immutable_fields"])


@pytest.mark.parametrize("field", ["preview_handle", "source_version_ref", "source_ref"])
@pytest.mark.parametrize("foreign", ["foreign", None])
def test_native_identity_mismatch_is_rejected_before_content(readers, monkeypatch, field, foreign):
    """Reject foreign or missing native pins before any retained-content page read."""
    calls = []
    async def mismatched(path, request, **kwargs):
        """Return one mismatched preview and capture all attempted reader calls."""
        calls.append(path)
        return {"preview_handle": HANDLE, **SOURCE, field: foreign}
    monkeypatch.setattr(service, "_engine", mismatched)
    with pytest.raises(ProfferError, match="differs") as error:
        asyncio.run(service.snapshot(HANDLE, "records", None, None))
    assert error.value.status_code == 409
    assert calls == [f"/reference-import/context/previews/{HANDLE}"]


@pytest.mark.parametrize("mismatch", [None, "version", "source"])
def test_ai_package_uses_registered_workflow_and_exact_source(readers, monkeypatch, mismatch):
    """Read supported AI packages through registered workflows and reject foreign pins.

    Inputs: exact registered AI source and synthetic native page. Outputs: pinned
    content/retry descriptors or 409. Effects: reader calls only, never processing.
    """
    handle = "context-source:ai"
    source = {**SOURCE, "source_type": "chatgpt_official_json", "workflow_id": handle}
    registrations, calls = [], []
    def registered(matter, requested):
        """Capture the requested matter and package binding before native reading."""
        registrations.append((matter, requested))
        return source
    monkeypatch.setattr(repo, "source", registered)
    async def engine(path, request, **kwargs):
        """Return a bounded native AI page with optional deliberately foreign pins."""
        calls.append((path, kwargs))
        return {"revision": "attempt-one", "source_version_ref": "foreign" if mismatch == "version" else VERSION,
                "source": {"source_ref": "foreign" if mismatch == "source" else SOURCE["source_ref"]},
                "counts": {"chunks": 1}, "available": {"chunks": True},
                "items": [{"id": "native-chunk-one", "fields": {"text": "retained AI text", "source_locator": "/turns/0"}}],
                "next_offset": None, "retry_extraction": {"available": True}}
    monkeypatch.setattr(service, "_engine", engine)
    if mismatch:
        with pytest.raises(ProfferError) as error:
            asyncio.run(service.snapshot(handle, "chunks", None, None))
        assert error.value.status_code == 409
    else:
        result = asyncio.run(service.snapshot(handle, "chunks", None, None))
        item = result["items"][0]
        assert item["id"] == "native-chunk-one" and item["fields"]["text"] == "retained AI text"
        assert item["source_refs"][0] == {"source_ref": SOURCE["source_ref"], "source_version_ref": VERSION, "locator": "/turns/0"}
        assert result["next_cursor"] is None
        retry = result["capabilities"][0]
        assert retry["operation"] == "retry_extraction" and retry["available"] is True
        assert retry["path"] == "/api/context/packages/context-source%3Aai/retry"
        assert retry["method"] == "POST"
        assert retry["body"] == {"source_version_ref": VERSION, "model_id": "configured"}
    assert registrations == [("approved-matter", handle)]
    assert calls == [("/reference-import/context/workflows/context-source%3Aai/package",
                      {"params": {"section": "chunks", "offset": 0}})]


def test_retained_members_select_only_object_metadata(monkeypatch):
    """Catch whole-object projection that would leak inline source bytes."""
    queries = []
    def query(sql, params):
        queries.append(sql)
        assert "to_jsonb(o)" not in sql and "inline_bytes" not in sql
        for column in ("id", "storage_class", "object_uri", "content_sha256", "byte_length", "immutable_at", "created_at"):
            assert "o." + column in sql
        return [{"fields": {"object": {"id": "retained", "byte_length": 4}}}]
    monkeypatch.setattr(repo.pg, "_query", query)
    assert "inline_bytes" not in json.dumps(repo.members(VERSION, "", 50))
    assert "source_version_id=%(version)s::uuid" in queries[0]


def test_package_routes_require_explicit_valid_review_and_retry(readers, monkeypatch):
    """Expose supported routes while blocking malformed or unsupported write requests.

    Inputs: isolated router and synthetic action callbacks. Outputs: exact method,
    request and receipt assertions. Effects: recorded callbacks only; no live writes.
    """
    calls = []
    async def review(handle, body, request, key):
        """Capture validated review input and return a synthetic durable receipt."""
        calls.append(("review", handle, body.model_dump(), key))
        return {"correction_ref": "correction-one", "receipt_ref": "metadata-correction://one"}
    async def retry(handle, body, request, key):
        """Capture validated configured-model retry input without dispatching it."""
        calls.append(("retry", handle, body.model_dump(), key))
        return {"workflow_id": "context-source:retry:one", "run_id": "run-one", "source_version_ref": VERSION}
    monkeypatch.setattr(service, "review", review)
    monkeypatch.setattr(service, "retry_extraction", retry)
    app = FastAPI()
    app.include_router(runtime.router)
    client = TestClient(app)
    base = "/api/context/packages/" + HANDLE
    response = client.get(base + "?section=documents")
    assert response.status_code == 200
    assert "inline_bytes" not in response.text
    assert response.json()["items"][0]["fields"]["object"]["object_uri"] == "fixture://original"
    assert calls == []
    routes = {(route.path, method) for route in runtime.router.routes for method in route.methods}
    assert routes == {
        ("/api/context/categories", "GET"), ("/api/context/packages", "GET"),
        ("/api/context/packages/{handle}", "GET"),
        ("/api/context/packages/{handle}/attempts/{workflow_id}", "GET"),
        ("/api/context/packages/{handle}/retry", "POST"),
        ("/api/context/packages/{handle}/review", "POST"),
        ("/api/context/packages/{handle}/review", "PATCH"),
    }
    headers = {"Idempotency-Key": "explicit-click"}
    review_body = {"operation": "edit", "item_id": "object-one", "revision": "revision-one",
                   "fields": {"label": "Owner correction"}, "reason": "Correct label",
                   "source_refs": [{"source_ref": SOURCE["source_ref"], "source_version_ref": VERSION}]}
    retry_body = {"source_version_ref": VERSION, "model_id": "configured"}
    for suffix, body in (("/review", review_body), ("/retry", retry_body)):
        assert client.post(base + suffix, json=body).status_code == 422
        assert client.post(base + suffix, json={}, headers=headers).status_code == 422
        assert client.post(base + suffix, json={**body, "unexpected": True}, headers=headers).status_code == 422
        assert client.delete(base + suffix).status_code == 405
    assert client.post(base + "/review", json={**review_body, "operation": "promote_evidence"}, headers=headers).status_code == 422
    assert client.post(base + "/retry", json={**retry_body, "model_id": "arbitrary-provider"}, headers=headers).status_code == 422
    assert client.patch(base + "/retry", json=retry_body, headers=headers).status_code == 405
    assert calls == []
    for method in (client.post, client.patch):
        response = method(base + "/review", json=review_body, headers=headers)
        assert response.status_code == 201
        assert response.json() == {"correction_ref": "correction-one", "receipt_ref": "metadata-correction://one"}
    response = client.post("/api/context/packages/context-source:ai/retry", json=retry_body, headers=headers)
    assert response.status_code == 202
    assert response.json() == {"workflow_id": "context-source:retry:one", "run_id": "run-one", "source_version_ref": VERSION}
    expected_review = ("review", HANDLE, {**review_body, "candidate_content_sha256": ""}, "explicit-click")
    assert calls == [expected_review, expected_review, ("retry", "context-source:ai", retry_body, "explicit-click")]


def test_cursor_is_bound_to_exact_version(readers):
    """Reject a cursor issued for another source version rather than mixing pages."""
    cursor = service._cursor({"version": "foreign"}, 50)
    with pytest.raises(ProfferError, match="Cursor"):
        asyncio.run(service.snapshot(HANDLE, "chunks", cursor, None))
