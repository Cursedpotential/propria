"""BFF relay of unit registration and processing to hosted Intake: paths, bodies, statuses, errors."""

import httpx
import pytest
from app.runtime import intake_connection, unit_catalog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

UNRESOLVED = {
    "unresolved_sources": [{"occurrence_id": "o2", "version_id": "v2", "source_name": "n.json"}],
    "allowed_formats": ["chatgpt_json_array", "chatgpt_json_array_legacy", "claude_ai_export_json"],
}


@pytest.fixture
def intake(monkeypatch):
    """Stand in for hosted Intake over real HTTP semantics (ASGI transport) and record calls."""
    calls = []
    upstream = FastAPI()

    async def record(request: Request):
        body = await request.body()
        calls.append((request.method, request.url.path, request.headers, body))

    @upstream.post("/context/unit-catalog/commands/register")
    async def register(request: Request):
        await record(request)
        return JSONResponse({"status": "started_or_existing", "workflow_id": "intake-unit-x",
                             "request_fingerprint": "f", "unit_id": "u1"}, status_code=202)

    @upstream.get("/context/unit-catalog/{unit_id}")
    async def read(request: Request, unit_id: str):
        await record(request)
        if unit_id == "missing":
            return JSONResponse({"detail": "Logical unit is unavailable in the selected scope"}, 404)
        return JSONResponse({"unit_id": unit_id, "revision": 3})

    @upstream.post("/context/unit-catalog/{unit_id}/process")
    async def start(request: Request, unit_id: str):
        await record(request)
        if unit_id == "ambiguous":
            return JSONResponse({"detail": UNRESOLVED}, status_code=422)
        return JSONResponse({"workflow_id": "process-unit-x", "unit_id": unit_id, "sources": []},
                            status_code=202)

    @upstream.get("/context/unit-catalog/{unit_id}/process/{workflow_id}")
    async def progress(request: Request, unit_id: str, workflow_id: str):
        await record(request)
        if workflow_id == "process-unit-gone":
            return JSONResponse({"detail": "Processing workflow is unavailable"}, status_code=404)
        return JSONResponse({"unit_id": unit_id, "state": "running", "sources": [],
                             "temporal_status": "RUNNING"})

    real = httpx.AsyncClient

    def client(*args, **kwargs):
        kwargs["transport"] = httpx.ASGITransport(app=upstream)
        return real(*args, **kwargs)

    bff = FastAPI()
    bff.include_router(unit_catalog.router)
    browser = real(transport=httpx.ASGITransport(app=bff), base_url="http://bff.test")
    monkeypatch.setenv("INTAKE_DISCOVERY_INDEX_URL", "http://intake.test")
    monkeypatch.setattr(intake_connection, "_service_authorization_headers",
                        lambda: {"Authorization": "Bearer service"})
    monkeypatch.setattr(intake_connection, "_actor_headers",
                        lambda request: {"X-authentik-uid": "owner"})
    monkeypatch.setattr(unit_catalog.httpx, "AsyncClient", client)
    return calls, browser


async def test_register_forwards_body_trusted_headers_and_idempotency_key(intake):
    calls, client = intake
    body = b'{"request_key":"k","declaration":{"unit_slug":"s"}}'
    response = await client.post("/api/unit-catalog/commands/register", content=body,
                                 headers={"Idempotency-Key": "click-1", "Authorization": "browser"})
    assert response.status_code == 202
    assert response.json()["unit_id"] == "u1"
    method, path, headers, forwarded = calls[0]
    assert (method, path, forwarded) == ("POST", "/context/unit-catalog/commands/register", body)
    assert headers["idempotency-key"] == "click-1"
    assert headers["authorization"] == "Bearer service"
    assert headers["x-propria-subject"] == "owner"
    assert headers["x-propria-operating-mode"] == "LIVE"


async def test_read_unit_and_upstream_404_detail_are_preserved(intake):
    calls, client = intake
    assert (await client.get("/api/unit-catalog/u1")).json() == {"unit_id": "u1", "revision": 3}
    response = await client.get("/api/unit-catalog/missing")
    assert response.status_code == 404
    assert "unavailable" in response.json()["detail"]


async def test_process_forwards_overrides_and_preserves_unresolved_422(intake):
    calls, client = intake
    body = b'{"request_key":"k","mode":"LIVE","sources":[]}'
    started = await client.post("/api/unit-catalog/u1/process", content=body)
    assert started.status_code == 202
    assert calls[0][1:2] == ("/context/unit-catalog/u1/process",) and calls[0][3] == body
    refused = await client.post("/api/unit-catalog/ambiguous/process", content=body)
    assert refused.status_code == 422
    assert refused.json()["detail"] == UNRESOLVED


async def test_progress_poll_and_unknown_workflow(intake):
    calls, client = intake
    ok = await client.get("/api/unit-catalog/u1/process/process-unit-x")
    assert ok.status_code == 200 and ok.json()["temporal_status"] == "RUNNING"
    assert calls[0][1] == "/context/unit-catalog/u1/process/process-unit-x"
    gone = await client.get("/api/unit-catalog/u1/process/process-unit-gone")
    assert gone.status_code == 404


async def test_path_identities_are_encoded_and_bounded(intake):
    calls, client = intake
    assert (await client.get("/api/unit-catalog/" + "x" * 600)).status_code == 422
    await client.get("/api/unit-catalog/a%3Fb")
    assert "?" not in calls[0][1] and calls[0][1].endswith("a%3Fb")


async def test_oversized_command_is_refused_before_any_upstream_call(intake):
    calls, client = intake
    response = await client.post("/api/unit-catalog/commands/register", content=b"x" * (512 * 1024 + 1))
    assert response.status_code == 413
    assert calls == []


async def test_dev_mode_and_unreachable_intake(intake, monkeypatch):
    calls, client = intake
    dev = await client.post("/api/unit-catalog/u1/process?mode=DEV", content=b"{}")
    assert dev.status_code == 409
    assert calls == []

    def broken(*args, **kwargs):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(unit_catalog.httpx, "AsyncClient", broken)
    assert (await client.get("/api/unit-catalog/u1")).status_code == 503
