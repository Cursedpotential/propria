"""Static production contract for the framework-neutral Platform API cutover.

Byline: Codex · GPT-5.6-Sol · 2026-08-29.

These checks validate tracked deployment/package inputs only. They do not prove
that Coolify has deployed the revision or that the live service is healthy.
"""

from __future__ import annotations

from pathlib import Path

import tomllib

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = ROOT / "Dockerfile"
MANIFEST = ROOT / "deploy" / "exec.yaml"
PYPROJECT = ROOT / "pyproject.toml"
REQUIREMENTS = ROOT / "requirements.txt"


def _manifest() -> dict:
    return yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))


def _project() -> dict:
    with PYPROJECT.open("rb") as stream:
        return tomllib.load(stream)["project"]


def test_platform_api_is_the_only_exec_service_and_keeps_the_plain_fastapi_entrypoint() -> None:
    services = _manifest()["services"]

    assert set(services) == {"platform-api"}
    service = services["platform-api"]
    assert service["container_name"] == "platform-api"
    assert service["image"] == "${IMAGE_NAME:-platform-api}:${IMAGE_TAG:-latest}"
    assert service["command"] == "uvicorn server.api.main:app --host 0.0.0.0 --port 8000"


def test_platform_api_has_no_public_traefik_or_agentos_mcp_surface() -> None:
    text = MANIFEST.read_text(encoding="utf-8")
    service = _manifest()["services"]["platform-api"]

    assert "labels" not in service
    # 8000: private platform API. 9071: the Workbench door (Tailscale Serve and Traefik's Authentik hop dial it).
    assert service["ports"] == ["${BIND_IP:-127.0.0.1}:8000:8000", "${BIND_IP:-127.0.0.1}:9071:8000"]
    for retired_surface in ("agentos-api", "agentos-mcp", "AgentOS", "enable_mcp_server", "agentos.mitechconsult.com"):
        assert retired_surface not in text


def test_agentos_runtime_settings_are_absent_without_inventing_replacement_secrets() -> None:
    environment = _manifest()["services"]["platform-api"]["environment"]

    assert not any(key.startswith("AGENTOS_") for key in environment)
    assert "PLATFORM_API_PASSWORD" not in environment
    assert "BASIC_AUTH_PASSWORD" not in environment
    assert "OS_SECURITY_KEY" not in environment
    assert "PLATFORM_API_BEARER" not in environment


def test_no_internal_service_token_or_bearer_is_mounted() -> None:
    """Only read-only store credentials are mounted; no service-to-service token (owner, 2026-10-31)."""
    service = _manifest()["services"]["platform-api"]
    targets = {volume.get("target") for volume in service["volumes"] if isinstance(volume, dict)} | {
        volume.split(":")[1] for volume in service["volumes"] if isinstance(volume, str)
    }
    secrets = {t for t in targets if t and t.startswith("/run/secrets/")}
    assert secrets == {
        "/run/secrets/intake-catalog-readonly",
        "/run/secrets/casebible-b2.json",
        "/run/secrets/workbench-pg-reader",
        # Container Studio (D9) and the intake/context login the Intake routes use (CP step 3).
        "/run/secrets/container-studio-password",
        "/run/secrets/propria-workspace-password",
        # Purge receipts (intake.unit_purge_receipt) and the CS read-only Superindex reader.
        "/run/secrets/platform-database-url",
        "/run/secrets/si-reader-dsn",
        # Outbound credential for the DuckDB ELT service, carried over from the Superindex with Intake's
        # duckdb_api routes (2026-11-05). It is presented to that service; nothing calls this app with it.
        "/run/secrets/duckdb-elt-token",
    }
    environment = service["environment"]
    assert "PLATFORM_API_BEARER_SECRET_FILE" not in environment
    assert "EVIDENCE_OPERATOR_BEARER_SECRET_FILE" not in environment


def test_fastmcp_and_agno_are_not_platform_api_dependencies_and_duckdb_is_pinned_to_2() -> None:
    project = _project()
    direct_dependencies = project["dependencies"]
    dockerfile = DOCKERFILE.read_text(encoding="utf-8").lower()
    requirements = REQUIREMENTS.read_text(encoding="utf-8").lower().splitlines()

    assert project["name"] == "platform-api"
    assert not any(dependency.lower().startswith("fastmcp") for dependency in direct_dependencies)
    assert "uv pip install --system fastmcp" not in dockerfile
    assert not any(line.startswith("fastmcp") for line in requirements)
    assert not any(dependency.lower().startswith("agno") for dependency in direct_dependencies)
    assert not any(line.startswith("agno") for line in requirements)
    assert "duckdb==2.0.0" in {dependency.lower() for dependency in direct_dependencies}
    assert "from python:3.12-slim" in dockerfile
