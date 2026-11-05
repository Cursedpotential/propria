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


def _routes(app):
    return [(r.path, m) for r in app.routes if isinstance(r, APIRoute) for m in r.methods]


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


def test_container_api_and_workspaces_stay_on_the_superindex(app):
    paths = {p for p, _ in _routes(app)}
    assert not any(p.startswith("/context/containers") for p in paths)
    # /workspaces/... is the Workbench's own relay until the relay removal.


def test_no_path_and_method_is_registered_twice(app):
    counts = Counter(_routes(app))
    # /health: the Platform API's own route wins over the Workbench's (documented in app.assembly).
    assert [k for k, n in counts.items() if n > 1 and k[0] != "/health"] == []


def test_purge_route_still_answers_beside_the_intake_catalog(app):
    paths = {p for p, _ in _routes(app)}
    assert "/api/unit-catalog/commands/purge" in paths


def test_intake_paths_skip_workbench_identity_and_keep_intake_identity(app):
    with TestClient(app) as client:
        # No Workbench identity and no Intake headers: Intake's own check answers, not the Workbench middleware.
        response = client.get("/context/unit-catalog")
        assert response.status_code == 403
        assert "X-Propria-Subject" in response.json()["detail"]
        # A Workbench path still demands Workbench identity.
        assert client.get("/api/case-identity").status_code == 403
    assert "/context/" in INTAKE_OPEN_PREFIXES
