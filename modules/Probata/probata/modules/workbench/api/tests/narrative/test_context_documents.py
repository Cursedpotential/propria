"""Exercise typed document BFF routes with synthetic actor-bound engine responses."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.runtime import context_sources as runtime


@pytest.fixture
def harness(monkeypatch):
    """Install the actual router with an explicit synthetic actor and no external calls."""
    calls = []
    async def request(method, path, **kwargs):
        calls.append((method, path, kwargs))
        if path.endswith("/document"):
            return {"workflow_id": "context-source:document", "source_version_ref": "version", "body_ref": "file:///synthetic/body.txt", "text": "Exact 😀 prose\r\n<script>literal</script>", "search_status": "verified"}
        return {"workflow_id": "context-source:document", "run_id": "actual-run"}
    monkeypatch.setattr(runtime.proffer, "_request", request)
    monkeypatch.setattr(runtime.proffer, "_json_payload", lambda value, label: value)
    monkeypatch.setattr(runtime, "_actor_headers", lambda request, key=None: {"X-authentik-uid": "synthetic-owner", **({"Idempotency-Key": key} if key else {})})
    app = FastAPI()
    app.include_router(runtime.router)
    return TestClient(app), calls


def test_document_start_preserves_reference_and_optional_unhashed_context(harness):
    """Require reference-only document submission without an original hash gate."""
    client, calls = harness
    body = {"source_ref": "upload://" + "a" * 64, "source_kind": "narrative", "declared_format": "plain_text", "title": "Synthetic account", "attribution": "owner_account"}
    result = client.post("/api/context/sources?mode=LIVE", headers={"Idempotency-Key": "same-click"}, json=body)
    assert result.status_code == 202
    assert calls[0][0:2] == ("POST", "/reference-import/context/sources")
    sent = calls[0][2]["json"]
    assert sent["source_ref"] == body["source_ref"] and sent["contract_version"] == "context-v1"
    assert "text" not in sent and "source_sha256" not in sent
    assert calls[0][2]["headers"]["Idempotency-Key"] == "same-click"


def test_dev_document_start_refuses_before_engine_dispatch(harness):
    """Keep the existing Dev mutation policy ahead of any source processing."""
    client, calls = harness
    result = client.post("/api/context/sources?mode=DEV", headers={"Idempotency-Key": "dev-click"}, json={"source_ref": "upload://" + "a" * 64, "source_kind": "document", "declared_format": "markdown"})
    assert result.status_code == 409 and calls == []


def test_document_historical_version_requires_its_actual_digest(harness):
    """Reject incomplete optional historical lineage without gating ordinary prose."""
    client, calls = harness
    body = {"source_ref": "b2://synthetic/original.md", "source_kind": "document", "declared_format": "markdown", "historical_source_version_id": "00000000-0000-4000-8000-000000000004"}
    assert client.post("/api/context/sources", headers={"Idempotency-Key": "historical"}, json=body).status_code == 422
    assert calls == []


def test_document_cold_read_preserves_complete_unicode_and_source_pins(harness):
    """Relay the exact actor-owned retained text independently of processing status."""
    client, calls = harness
    result = client.get("/api/context/sources/workflows/context-source:document/document")
    assert result.status_code == 200
    assert result.json()["text"] == "Exact 😀 prose\r\n<script>literal</script>"
    assert calls[0][0:2] == ("GET", "/reference-import/context/workflows/context-source:document/document")
    assert calls[0][2]["headers"]["X-authentik-uid"] == "synthetic-owner"


def test_document_resume_forwards_only_exact_run_version_and_stable_key(harness):
    """Delegate safe-prefix decisions to Go instead of creating replacement source pins."""
    client, calls = harness
    body = {"run_id": "actual-run", "source_version_ref": "version"}
    assert client.post("/api/context/sources/workflows/context-source:document/document/resume?mode=LIVE", headers={"Idempotency-Key": "resume:same"}, json=body).status_code == 202
    assert calls[0][2]["json"] == body
    assert calls[0][2]["headers"]["Idempotency-Key"] == "resume:same"
    assert client.post("/api/context/sources/workflows/context-source:document/document/resume", headers={"Idempotency-Key": "resume:forged"}, json={**body, "source_ref": "file:///replacement"}).status_code == 422
    assert len(calls) == 1


def test_existing_ai_and_human_request_shapes_remain_supported(harness):
    """Preserve the existing distinct source contracts beside narrative ingestion."""
    client, calls = harness
    bodies = [{"source_ref": "b2://synthetic/chat.json", "provider_version_id": "native-version", "declared_format": "chatgpt"}, {"source_ref": "b2://synthetic/sms.xml", "source_kind": "sms", "declared_format": "smsbackuprestore_xml"}]
    for body in bodies:
        assert client.post("/api/context/sources", headers={"Idempotency-Key": "existing"}, json=body).status_code == 202
    assert [item[2]["json"]["source_kind"] for item in calls] == ["ai_chat", "sms"]
