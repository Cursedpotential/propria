"""Prove raw previews stay bounded, pinned, cancellable and outside ELT."""
import asyncio
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.runtime import source_message_preview as runtime
from app.service import source_message_preview as service
from app.types.proffer import ProfferDecisionActor

SOURCE = "b2://salem-data/original export/sms+original.xml"
REQUEST = dict(root_id="b2-salem-data", key="original export/sms+original.xml", source_ref=SOURCE,
               expected_byte_length=941300000, expected_etag='"etag"')
ACTOR = ProfferDecisionActor(subject_uid="middleware-subject", username="middleware-owner")


def ready(**changes):
    """Return bounded synthetic transport data; no genuine source is modified."""
    payload = dict(page_id="page-1", status="ready", source=dict(source_ref=SOURCE, etag='"etag"', version_id="v1", byte_length=941300000),
                   messages=[], scanned_bytes=1048576, preview_only=True)
    payload.update(changes)
    return payload


def test_routes_have_no_case_or_owner_gate(monkeypatch):
    async def start(body, actor):
        assert actor == ACTOR
        return service.SourceMessagePreviewReady.model_validate(ready()), 200
    monkeypatch.setattr(service, "start_page", start)
    app = FastAPI()
    @app.middleware("http")
    async def identity(request, call_next):
        request.state.subject_uid = ACTOR.subject_uid
        request.state.principal = ACTOR.username
        return await call_next(request)
    app.include_router(runtime.router, prefix="/api/proffer")
    with TestClient(app) as client:
        response = client.post("/api/proffer/source-preview", json=REQUEST)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("method", ["POST", "GET"])
def test_browser_headers_cannot_replace_missing_middleware_identity(method):
    """Prevent raw client headers from inventing an upstream preview identity."""
    app = FastAPI()
    app.include_router(runtime.router, prefix="/api/proffer")
    path = "/api/proffer/source-preview" + ("/page-1" if method == "GET" else "")
    with TestClient(app) as client:
        response = client.request(method, path, json=REQUEST if method == "POST" else None,
                                  headers={"X-authentik-uid": "spoofed", "X-authentik-username": "spoofed"})
    assert response.status_code == 401


def test_disconnect_cancels_pending_upstream():
    cancelled = []
    class Request:
        checks = 0
        async def is_disconnected(self):
            self.checks += 1
            return self.checks > 1
    async def blocked():
        try:
            await asyncio.sleep(100)
        finally:
            cancelled.append(True)
    async def run():
        task = asyncio.create_task(blocked())
        await asyncio.sleep(0)
        with pytest.raises(Exception) as error:
            await runtime._connected(Request(), task_wait(task))
        assert error.value.status_code == 499
        await asyncio.sleep(0)
        assert task.cancelled()
    async def task_wait(task):
        return await task
    asyncio.run(run())
    assert cancelled == [True]
