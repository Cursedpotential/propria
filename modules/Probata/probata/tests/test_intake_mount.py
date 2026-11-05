"""The Platform API serves the Intake routes (CP step 3): native paths, no collisions, tailnet-open.

Byline: Claude Code · Opus 5.5 · 2026-11-04.
"""

from __future__ import annotations

from collections import Counter

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

pytest.importorskip("casebible_index")

from server.api.main import create_app  # noqa: E402
from server.intake import INTAKE_OPEN_PREFIXES  # noqa: E402

MATTER = "01a0f751-e07b-75cc-9ad5-63ad9449a8ba"


@pytest.fixture(scope="module")
def app():
    return create_app()


def _api_routes(routes):
    """Read effective paths, retaining parent prefixes on FastAPI's lazy routers."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        elif hasattr(route, "effective_route_contexts"):
            for context in route.effective_route_contexts():
                if isinstance(context.original_route, APIRoute):
                    yield context


def _routes(app):
    return [(r.path, m) for r in _api_routes(app.routes) for m in r.methods]


def test_route_inventory_preserves_nested_prefixes_and_real_duplicates():
    """Prefix loss must not invent duplicates or conceal the actual mounted URL."""
    from fastapi import APIRouter, FastAPI

    child = APIRouter(prefix="/workspaces")

    @child.get("/probe")
    def probe():
        return {"ok": True}

    parent = APIRouter(prefix="/api/proffer")
    parent.include_router(child)
    built = FastAPI()
    built.include_router(parent)
    built.include_router(child)
    assert Counter(_routes(built)) == {
        ("/api/proffer/workspaces/probe", "GET"): 1,
        ("/workspaces/probe", "GET"): 1,
    }
    built.include_router(parent)
    assert Counter(_routes(built))[("/api/proffer/workspaces/probe", "GET")] == 2


def test_create_app_boots_and_serves_health():
    """The real Platform API app starts (the 2026-11-05 outage: it raised at startup on FastAPI 0.141)."""
    import fastapi

    built = create_app()
    with TestClient(built) as client:
        assert client.get("/health").status_code == 200
    assert fastapi.__version__ == "0.141.1", "run the suite on the FastAPI version requirements.txt pins"


def test_intake_routes_are_mounted_at_their_native_paths(app):
    paths = {p for p, _ in _routes(app)}
    for expected in (
        "/context/unit-catalog",
        "/context/unit-catalog/commands/register",
        "/context/reader/{operation}" if "/context/reader/{operation}" in paths else "/context/reader/records",
        "/context/sbv/batches",
        "/context/packages/{package_id}/process",
        "/context/duckdb/read",
        "/context/synapse/read",
        "/context/records",
    ):
        assert expected in paths, expected
    assert any(p.startswith("/surrealfs-dav") for p in paths)


def test_container_api_stays_on_the_superindex(app):
    paths = {p for p, _ in _routes(app)}
    assert not any(p.startswith("/context/containers") for p in paths)


def test_create_app_serves_workspaces_in_process(monkeypatch):
    """The Proffer workspace route calls Intake in-process under existing Workbench auth.

    2026-11-05: the Workbench relay to the Superindex's /workspaces (PROPRIA_WORKSPACE_URL) became an in-process
    call to casebible_index.surrealfs_api.open_or_prepare_workspace (one Probata backend, plan D7).
    """
    import asyncio

    import casebible_index.surrealfs_api as intake
    from app.service import unit_workspace

    calls = []

    async def authorized(*args, **kwargs):
        return {}, {}

    async def opened(subject, unit_id, revision, receipt_id, *, prepare):
        calls.append((unit_id, revision, receipt_id, prepare))
        manifest = {"unit_id": unit_id, "revision": revision, "pg_manifest_ref": receipt_id}
        return {"status": "verified", "manifest": manifest, "members": []}

    monkeypatch.setattr(unit_workspace, "authorize_workspace_source", authorized)
    monkeypatch.setattr(intake, "open_or_prepare_workspace", opened)
    monkeypatch.delenv("PROPRIA_WORKSPACE_URL", raising=False)
    built = create_app()
    # proffer.router includes unit_workspace.router; its parent prefix is part of the public URL.
    workspace_path = "/api/proffer/workspaces/units/{unit_id}/revisions/{revision}"
    workspace = [
        r for r in _api_routes(built.router.routes) if r.path == workspace_path
    ]
    assert len(workspace) == 1 and workspace[0].endpoint.__module__ == "app.runtime.unit_workspace"
    assert workspace[0].methods == {"GET", "POST"}
    with TestClient(built) as client:
        unsigned = client.get("/api/proffer/workspaces/units/u1/revisions/7", params={"receipt_id": "r1"})
        assert unsigned.status_code in (401, 403), unsigned.text
    # The signed-in path: the route's service reaches Intake's function in this process.
    data = asyncio.run(unit_workspace.workspace_request("owner", "u1", "7", "r1", publish=True))
    assert data["status"] == "verified"
    assert calls == [("u1", "7", "r1", True)]


def test_no_path_and_method_is_registered_twice(app):
    counts = Counter(_routes(app))
    # /health: the Platform API's own route wins over the Workbench's (documented in app.assembly).
    assert [k for k, n in counts.items() if n > 1 and k[0] != "/health"] == []


def test_purge_route_still_answers_beside_the_intake_catalog(app):
    paths = {p for p, _ in _routes(app)}
    assert "/api/unit-catalog/commands/purge" in paths


def test_workbench_paths_are_the_intake_handlers_themselves(app):
    from server.intake.mount import BROWSER_ALIASES

    routes = {(m, r.path): r for r in _api_routes(app.routes) for m in r.methods}
    for method, source, target in BROWSER_ALIASES:
        assert routes[(method, target)].endpoint is routes[(method, source)].endpoint, target
        assert routes[(method, target)].status_code == routes[(method, source)].status_code


def test_workbench_sign_in_becomes_the_intake_caller_and_headers_still_work(app, monkeypatch):
    from types import SimpleNamespace

    from app.service import matter_mode
    from casebible_index import identity as intake_identity
    from starlette.requests import Request

    monkeypatch.setattr(matter_mode, "configured_matter_id", lambda *_: MATTER)
    override = app.dependency_overrides[intake_identity.caller_with_matter]

    def request(state: dict, headers: dict[str, str]) -> Request:
        scope = {
            "type": "http",
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
            "state": state,
        }
        req = Request(scope)
        return req

    # Workbench path: the middleware put the signed-in subject on the request; matter comes from the server.
    signed_in = override(request({"subject_uid": "tailscale:matt.salemnet@gmail.com"}, {}))
    assert tuple(signed_in) == ("tailscale:matt.salemnet@gmail.com", MATTER)
    # Tailnet-open /context path: no Workbench state, Intake's header identity as before.
    by_headers = override(request({}, {"X-Propria-Subject": "go-worker", "X-Propria-Matter-Id": "m-1"}))
    assert tuple(by_headers) == ("go-worker", "m-1")
    with pytest.raises(Exception):
        override(request({}, {}))
    assert SimpleNamespace  # keep the import used for readers of the state shape


def test_intake_paths_skip_workbench_identity_and_keep_intake_identity(app):
    with TestClient(app) as client:
        # No Workbench identity and no Intake headers: Intake's own check answers, not the Workbench middleware.
        response = client.get("/context/unit-catalog")
        assert response.status_code == 403
        assert "X-Propria-Subject" in response.json()["detail"]
        # A Workbench path still demands Workbench identity, including the Intake aliases (403, not 404).
        assert client.get("/api/case-identity").status_code == 403
        assert client.get("/api/unit-catalog").status_code == 403
        # The WebDAV view is mounted (its own Basic check answers 401, not a 404/405 from the SPA).
        assert client.request("PROPFIND", "/surrealfs-dav/").status_code == 401
    assert "/context/" in INTAKE_OPEN_PREFIXES
