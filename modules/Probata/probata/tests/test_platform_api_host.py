"""Plain FastAPI host contract: no auth layer, nothing built at startup, removed routes stay removed.

Byline: Codex · GPT-5.6-Sol · 2026-08-29
Byline: Claude Code · Opus 5.5 · 2026-10-31 (bearer, Tailnet, lifespan recovery and native evidence tests removed with the code)
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.api.main import create_app

_ROOT = Path(__file__).resolve().parents[1]
_MAIN = _ROOT / "server" / "api" / "main.py"


def test_composition_root_has_no_agno_import() -> None:
    tree = ast.parse(_MAIN.read_text(encoding="utf-8"))
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names} | {
        node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
    }
    assert not any(name == "agno" or name.startswith("agno.") for name in imported)


def test_fresh_import_loads_no_agno_or_database_settings() -> None:
    environment = os.environ.copy()
    for name in ("PLATFORM_DB_URL", "INFISICAL_HOST", "DB_PASS"):
        environment.pop(name, None)
    code = (
        "import sys; import server.api.main; "
        "loaded = sorted(n for n in sys.modules if n.split('.')[0] in {'agno'}); "
        "assert not loaded, loaded"
    )
    result = subprocess.run([sys.executable, "-c", code], cwd=_ROOT, env=environment, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr or result.stdout


def test_create_app_returns_plain_fastapi_with_native_routes() -> None:
    app = create_app()
    assert type(app) is FastAPI
    paths = {getattr(route, "path", "") for route in app.routes}
    assert {
        "/health",
        "/v1/runs",
        "/v1/records",
        "/v1/knowledge/items",
        "/v1/knowledge/items/{artifact_id}",
        "/v1/entities",
        "/v1/matters",
    } <= paths
    assert not ({"/v1/context/retrieve", "/v1/context/retrieval-capabilities", "/v1/evidence/import", "/v1/ingest", "/v1/ingest/path", "/v1/knowledge/reindex", "/agents", "/mcp"} & paths)


def test_no_route_requires_a_credential() -> None:
    client = TestClient(create_app())
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/v1/runs").status_code != 401


def test_evidence_search_answers_with_a_clear_not_enabled_error() -> None:
    client = TestClient(create_app())
    for path in ("/v1/evidence/search", "/v1/operator/evidence/search"):
        response = client.post(path, json={"query": "x"})
        assert response.status_code == 501
        assert "evidence search is not enabled" in response.json()["detail"]


def test_removed_start_and_retry_routes_are_absent() -> None:
    client = TestClient(create_app())
    assert client.post("/v1/runs", files={"file": ("a.txt", b"x")}).status_code == 405
    assert client.post("/v1/runs/abc/retry").status_code == 404
