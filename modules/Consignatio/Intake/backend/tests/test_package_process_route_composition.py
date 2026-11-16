"""Exercise the actual package-progress route's host-request and failure boundary.

Byline (identity changes): Claude Code · Opus 5.5 · 2026-11-16 (task gates: start and progress
take only a verified identity, which the Platform API supplies; X-Propria-* headers are refused).
"""

import asyncio

import httpx
from fastapi import FastAPI

from casebible_index.identity import Identity, verified_caller
from casebible_index.investigation.package_process import router

PROGRESS = "/context/packages/pkg_fixture/process/package-process-fixture"
HEADER_IDENTITY = {
    "X-Propria-Subject": "fixture-component-check",
    "X-Propria-Matter-Id": "fixture-matter",
}


def _get(app: FastAPI, headers: dict) -> httpx.Response:
    async def read():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://devbox",
        ) as client:
            return await client.get(PROGRESS, headers=headers)

    return asyncio.run(read())


def test_progress_uses_host_request_and_names_missing_studio_reader():
    """Missing real host composition is a clear service error, not a worker-URL lookup or500."""
    app = FastAPI()
    app.include_router(router)
    verified = Identity("fixture-component-check", "fixture-matter")
    app.dependency_overrides[verified_caller] = lambda: verified
    operation = app.openapi()["paths"]["/context/packages/{package_id}/process/{workflow_id}"][
        "get"
    ]
    assert {item["name"] for item in operation["parameters"]} == {"package_id", "workflow_id"}
    response = _get(app, {})
    assert response.status_code == 503
    assert "Container Studio processing input" in response.json()["detail"]


def test_progress_refuses_header_identity_without_a_verified_host():
    """Without the Platform API's verified identity, X-Propria-* headers get 401."""
    app = FastAPI()
    app.include_router(router)
    response = _get(app, HEADER_IDENTITY)
    assert response.status_code == 401
    assert "/api/intake/packages" in response.json()["detail"]
