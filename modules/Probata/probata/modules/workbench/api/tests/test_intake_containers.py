"""BFF relay of select-and-mark to hosted Intake: paths, queries, bodies, headers, statuses, Dev refusal."""

import httpx
import pytest
from app.runtime import intake_connection, intake_containers
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


@pytest.fixture
def intake(monkeypatch):
    """Stand in for hosted Intake over real HTTP semantics (ASGI transport) and record calls."""
    calls = []
    upstream = FastAPI()

    async def record(request: Request):
        calls.append((request.method, request.url.path, dict(request.query_params), request.headers, await request.body()))

    @upstream.get("/context/containers/roots")
    async def roots(request: Request):
        await record(request)
        return JSONResponse([{"id": "b2-vault", "label": "B2 / Casevault", "kind": "b2"}])

    @upstream.get("/context/containers/tree")
    async def tree(request: Request):
        await record(request)
        return JSONResponse({"root": "b2-vault", "prefix": "", "entries": [], "next_cursor": None})

    @upstream.get("/context/containers/search")
    async def search(request: Request):
        await record(request)
        return JSONResponse({"root": "catalog", "entries": []})

    @upstream.post("/context/containers")
    async def create(request: Request):
        await record(request)
        return JSONResponse({"container_id": "c1", "workflow_id": "container-x"}, status_code=202)

    @upstream.post("/context/containers/guard")
    async def guard(request: Request):
        await record(request)
        return JSONResponse({"operation": "delete", "blocked": True, "reasons": []})

    @upstream.get("/context/containers")
    async def listing(request: Request):
        await record(request)
        return JSONResponse({"items": [], "next_cursor": None})

    @upstream.get("/context/containers/{container_id}")
    async def read(request: Request, container_id: str):
        await record(request)
        if container_id == "missing":
            return JSONResponse({"detail": "Container is unavailable in the selected scope"}, 404)
        return JSONResponse({"container": {"container_id": container_id}, "members": [], "members_next_cursor": None})

    @upstream.post("/context/containers/{container_id}/packages")
    async def package(request: Request, container_id: str):
        await record(request)
        if container_id == "outside":
            return JSONResponse({"detail": {"detail": "Members must lie inside the container", "outside": ["x"]}}, 422)
        return JSONResponse({"package_id": "p1", "workflow_id": "package-x"}, status_code=202)

    @upstream.post("/context/containers/{container_id}/packages/{package_id}/manifest")
    async def republish(request: Request, container_id: str, package_id: str):
        await record(request)
        if package_id == "current":
            return JSONResponse({"package_id": package_id, "workflow_id": None, "status": "current"}, 200)
        return JSONResponse({"package_id": package_id, "workflow_id": "package-m", "status": "started"}, 202)

    @upstream.get("/context/containers/{container_id}/workflow/{workflow_id}")
    async def progress(request: Request, container_id: str, workflow_id: str):
        await record(request)
        return JSONResponse({"state": "running", "steps": [], "pollers": None, "activity_pollers": 0})

    real = httpx.AsyncClient

    def client(*args, **kwargs):
        kwargs["transport"] = httpx.ASGITransport(app=upstream)
        return real(*args, **kwargs)

    bff = FastAPI()

    @bff.middleware("http")
    async def identity(request: Request, call_next):
        """Set the Workbench identity: Matt's session, or an agent's service account when the test asks for one."""
        if request.headers.get("x-test-agent"):
            request.state.subject_uid, request.state.principal = "keycloak-sa:5f0c", "keycloak-sa:propria-agents"
        else:
            request.state.subject_uid = "keycloak:b9da3042-31cb-4f82-84b9-5e3f29290620"
            request.state.principal = "msalem85"
        return await call_next(request)

    bff.include_router(intake_containers.router)
    browser = real(transport=httpx.ASGITransport(app=bff), base_url="http://bff.test")
    monkeypatch.setenv("INTAKE_DISCOVERY_INDEX_URL", "http://intake.test")
    monkeypatch.setattr(intake_connection, "_service_authorization_headers", lambda: {"Authorization": "Bearer service"})
    monkeypatch.setattr(intake_connection, "_actor_headers", lambda request: {"X-authentik-uid": "owner"})
    monkeypatch.setattr(intake_containers.httpx, "AsyncClient", client)
    return calls, browser


async def test_reads_forward_known_query_params_and_trusted_headers(intake):
    calls, client = intake
    assert (await client.get("/api/intake/roots", headers={"Authorization": "browser"})).json()[0]["kind"] == "b2"
    await client.get("/api/intake/tree", params={"root": "b2-vault", "prefix": "a/b", "cursor": "c"})
    await client.get("/api/intake/search", params={"q": "zip", "root": "b2-vault"})
    await client.get("/api/intake/containers", params={"cursor": "c1"})
    await client.get("/api/intake/containers/c1", params={"members_cursor": "a/b"})
    await client.get("/api/intake/containers/c1/workflow/container-x")
    assert [(m, p) for m, p, *_ in calls] == [
        ("GET", "/context/containers/roots"), ("GET", "/context/containers/tree"),
        ("GET", "/context/containers/search"), ("GET", "/context/containers"),
        ("GET", "/context/containers/c1"), ("GET", "/context/containers/c1/workflow/container-x")]
    assert calls[1][2] == {"root": "b2-vault", "prefix": "a/b", "cursor": "c"}
    assert calls[4][2] == {"members_cursor": "a/b"}
    headers = calls[0][3]
    assert headers["authorization"] == "Bearer service" and headers["x-propria-subject"] == "owner"
    assert "browser" not in headers["authorization"]


async def test_unknown_query_params_and_oversized_values_are_refused(intake):
    calls, client = intake
    assert (await client.get("/api/intake/tree", params={"root": "r", "sql": "x"})).status_code == 422
    assert (await client.get("/api/intake/search", params={"q": "x" * 3000})).status_code == 422
    assert calls == []


async def test_create_container_forwards_body_and_idempotency_key(intake):
    calls, client = intake
    body = b'{"root":"b2-vault","path":"Exports/FB.zip","request_key":"k1"}'
    response = await client.post("/api/intake/containers", content=body, headers={"Idempotency-Key": "k1"})
    assert response.status_code == 202 and response.json() == {"container_id": "c1", "workflow_id": "container-x"}
    method, path, _, headers, forwarded = calls[0]
    assert (method, path, forwarded) == ("POST", "/context/containers", body)
    assert headers["idempotency-key"] == "k1" and headers["content-type"] == "application/json"


async def test_package_statuses_and_error_bodies_pass_through_unchanged(intake):
    _, client = intake
    ok = await client.post("/api/intake/containers/c1/packages", content=b'{"name":"n"}')
    assert ok.status_code == 202 and ok.json()["package_id"] == "p1"
    refused = await client.post("/api/intake/containers/outside/packages", content=b"{}")
    assert refused.status_code == 422 and refused.json()["detail"]["outside"] == ["x"]
    assert (await client.get("/api/intake/containers/missing")).status_code == 404


async def test_package_manifest_republish_relays_path_and_both_statuses(intake):
    calls, client = intake
    started = await client.post("/api/intake/containers/c1/packages/p1/manifest")
    assert started.status_code == 202 and started.json()["workflow_id"] == "package-m"
    current = await client.post("/api/intake/containers/c1/packages/current/manifest")
    assert current.status_code == 200 and current.json()["status"] == "current"
    assert [(m, p, b) for m, p, _, _, b in calls] == [
        ("POST", "/context/containers/c1/packages/p1/manifest", b""),
        ("POST", "/context/containers/c1/packages/current/manifest", b"")]


async def test_progress_keeps_null_pollers_null_and_zero_zero(intake):
    _, client = intake
    body = (await client.get("/api/intake/containers/c1/workflow/container-x")).json()
    assert body["pollers"] is None and body["activity_pollers"] == 0


async def test_there_is_no_dev_mode_marking_is_relayed_and_a_mode_read_param_is_unknown(intake):
    """One operating mode (owner 2026-10-31): no Dev guard, no mode header, no mode parameter."""
    calls, client = intake
    for path in ("/api/intake/containers", "/api/intake/containers/c1/packages"):
        response = await client.post(path, params={"mode": "DEV"}, content=b"{}")
        assert response.status_code == 202
    assert len(calls) == 2 and all("x-propria-operating-mode" not in c[3] for c in calls)
    assert (await client.get("/api/intake/tree", params={"root": "r", "mode": "LIVE"})).status_code == 422


async def test_package_command_over_the_bound_is_refused_without_a_call(intake):
    calls, client = intake
    huge = b'{"name":"n","request_key":"k","members":[' + b'{"path":"a/b"},' * 200_000 + b'{"path":"z"}]}'
    assert (await client.post("/api/intake/containers/c1/packages", content=huge)).status_code == 413
    assert calls == []


async def test_identities_are_validated_before_they_join_an_upstream_path(intake):
    calls, client = intake
    assert (await client.get("/api/intake/containers/c%201")).status_code == 200
    assert calls[0][1] == "/context/containers/c 1"  # decoded by the upstream app: it was encoded on the wire
    assert (await client.get("/api/intake/containers/%20")).status_code == 422
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_only_matt_creates_containers_and_packages(intake, monkeypatch):
    """Task gates (owner 2026-11-16 11:13): an agent's service account is refused before any upstream call.

    Byline: Claude Code · Opus 5.5 · 2026-11-16.
    """
    monkeypatch.delenv("CS_OWNER_SUBJECTS", raising=False)
    calls, client = intake
    agent = {"x-test-agent": "1"}
    for path in ("/api/intake/containers", "/api/intake/containers/c1/packages",
                 "/api/intake/containers/c1/packages/p1/manifest"):
        assert (await client.post(path, content=b"{}", headers=agent)).status_code == 403
    assert calls == []
    guard = await client.post("/api/intake/containers/guard", content=b'{"root":"r","paths":[],"operation":"move"}',
                              headers=agent)
    assert guard.status_code != 403, "the read-only guard stays open"
