"""BFF relay of STEP 2 package processing: contract, Idempotency-Key, Dev blocker, no parser input."""

import httpx
import pytest
from app.runtime import intake_connection, intake_packages
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

PROGRESS = {
    "package_id": "pkg-1", "state": "running", "temporal_status": "RUNNING", "pollers": None,
    "members": [{"path": "a.xml", "b2_version": "b2", "detected_format": "smsbackuprestore_xml",
                 "route": "sbv", "step": "extracting", "native_count": 3}],
}


@pytest.fixture
def intake(monkeypatch):
    """Stand in for hosted Intake over real HTTP semantics (ASGI transport) and record calls."""
    calls = []
    upstream = FastAPI()

    @upstream.post("/context/packages/{package_id}/process")
    async def start(request: Request, package_id: str):
        calls.append((request.method, request.url.path, request.headers, await request.body()))
        if package_id == "missing":
            return JSONResponse({"detail": "Logical unit is unavailable in the selected scope"}, 404)
        return JSONResponse({"workflow_id": "package-process-x"}, status_code=202)

    @upstream.get("/context/packages/{package_id}/process/{workflow_id}")
    async def progress(request: Request, package_id: str, workflow_id: str):
        calls.append((request.method, request.url.path, request.headers, b""))
        if workflow_id == "package-process-gone":
            return JSONResponse({"detail": "Processing workflow is unavailable"}, status_code=404)
        return JSONResponse(PROGRESS)

    real = httpx.AsyncClient

    def client(*args, **kwargs):
        kwargs["transport"] = httpx.ASGITransport(app=upstream)
        return real(*args, **kwargs)

    bff = FastAPI()
    bff.include_router(intake_packages.router)
    browser = real(transport=httpx.ASGITransport(app=bff), base_url="http://bff.test")
    monkeypatch.setenv("INTAKE_DISCOVERY_INDEX_URL", "http://intake.test")
    monkeypatch.setattr(intake_connection, "_service_authorization_headers",
                        lambda: {"Authorization": "Bearer service"})
    monkeypatch.setattr(intake_connection, "_actor_headers",
                        lambda request: {"X-authentik-uid": "owner"})
    monkeypatch.setattr(intake_packages.httpx, "AsyncClient", client)
    return calls, browser


async def test_start_forwards_only_the_key_and_sets_idempotency_key_to_it(intake):
    calls, client = intake
    response = await client.post("/api/intake/packages/pkg-1/process", json={"request_key": "run-1"},
                                 headers={"Idempotency-Key": "ignored-click-id"})
    assert response.status_code == 202 and response.json() == {"workflow_id": "package-process-x"}
    method, path, headers, body = calls[0]
    assert (method, path) == ("POST", "/context/packages/pkg-1/process")
    assert body == b'{"request_key": "run-1"}'
    assert headers["idempotency-key"] == "run-1"
    assert headers["authorization"] == "Bearer service"
    assert headers["x-propria-subject"] == "owner" and "x-propria-operating-mode" not in headers


async def test_no_format_parser_or_extra_field_is_accepted_or_forwarded(intake):
    calls, client = intake
    url = "/api/intake/packages/pkg-1/process"
    for body in ({"request_key": "k", "format": "sms_xml"}, {"request_key": "k", "parser": "sbv"},
                 {"request_key": "k", "sources": []}, {}, {"request_key": ""}, {"request_key": 5}):
        assert (await client.post(url, json=body)).status_code == 422, body
    assert (await client.post(url, content=b"not json")).status_code == 422
    assert (await client.post(url, content=b"[1]")).status_code == 422
    assert (await client.post(url, content=b"x" * 5000)).status_code == 413
    assert calls == []


async def test_there_is_no_dev_mode_a_mode_query_neither_blocks_nor_reaches_intake(intake):
    """One operating mode (owner 2026-10-31): a stale mode query is not a guard and is not sent on."""
    calls, client = intake
    response = await client.post("/api/intake/packages/pkg-1/process?mode=DEV",
                                 json={"request_key": "k"})
    assert response.status_code == 202
    assert "mode" not in calls[0][1] and "x-propria-operating-mode" not in calls[0][2]


async def test_progress_poll_preserves_the_contract_fields_and_upstream_404(intake):
    calls, client = intake
    ok = await client.get("/api/intake/packages/pkg-1/process/package-process-x")
    assert ok.status_code == 200 and ok.json() == PROGRESS
    assert calls[0][1] == "/context/packages/pkg-1/process/package-process-x"
    gone = await client.get("/api/intake/packages/pkg-1/process/package-process-gone")
    assert gone.status_code == 404
    missing = await client.post("/api/intake/packages/missing/process", json={"request_key": "k"})
    assert missing.status_code == 404 and "unavailable" in missing.json()["detail"]


async def test_path_identities_are_encoded_and_bounded_and_intake_outage_is_503(intake, monkeypatch):
    calls, client = intake
    assert (await client.get("/api/intake/packages/" + "x" * 600 + "/process/w")).status_code == 422
    await client.get("/api/intake/packages/a%3Fb/process/w")
    assert "?" not in calls[0][1] and "a%3Fb" in calls[0][1]

    def broken(*args, **kwargs):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(intake_packages.httpx, "AsyncClient", broken)
    assert (await client.get("/api/intake/packages/p/process/w")).status_code == 503
