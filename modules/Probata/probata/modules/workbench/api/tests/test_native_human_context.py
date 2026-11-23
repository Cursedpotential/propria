"""Check native SMS BFF registration, read relays and search without touching genuine sources."""
import asyncio

from fastapi import FastAPI
from starlette.requests import Request

from app.runtime import context_sources


def actor():
    """Return an existing synthetic actor context; no identity service or new authentication step."""
    request = Request({"type": "http", "method": "GET", "path": "/"})
    request.state.subject_uid = "synthetic-owner"
    request.state.principal = "synthetic-owner"
    return request


def test_sms_routes_relay_exact_source_and_native_pages(monkeypatch):
    """Native SMS POST and page GET use actual IDs/pins and the current Go endpoints."""
    calls = []
    async def upstream(method, path, **kwargs):
        calls.append((method, path, kwargs))
        return object()
    monkeypatch.setattr(context_sources.proffer, "_request", upstream)
    async def native_upstream(path, headers):
        return await upstream("GET", path, headers=headers)
    monkeypatch.setattr(context_sources, "_native_bounded_get", native_upstream)
    monkeypatch.setattr(context_sources.proffer, "_json_payload", lambda *_: {"workflow_id": "synthetic-workflow", "run_id": "synthetic-run"})
    source = context_sources.HumanContextSource(source_ref="b2://synthetic/sms.xml", source_kind="sms", declared_format="smsbackuprestore_sms_xml", byte_length=987, etag='"synthetic-pin"', owner_person_ref="synthetic-owner")
    result = asyncio.run(context_sources.submit_ai_context_source(source, actor(), "synthetic-click"))
    assert result["workflow_id"] == "synthetic-workflow"
    assert calls[0][2]["json"]["byte_length"] == 987
    assert calls[0][2]["json"]["etag"] == '"synthetic-pin"'
    assert calls[0][2]["json"]["source_kind"] == "sms"
    handle = "human-11111111-1111-4111-8111-111111111111"
    asyncio.run(context_sources.human_context_content(handle, actor(), 25, 25))
    assert calls[-1][1] == f"/reference-import/context/previews/{handle}/content?offset=25&limit=25"
    app = FastAPI()
    app.include_router(context_sources.router)
    paths = app.openapi()["paths"]
    assert "post" in paths["/api/context/sources"]
    assert "get" in paths["/api/context/previews/{handle}/content"]
    assert "get" in paths["/api/context/sources/workflows/{workflow_id}/candidates"]




