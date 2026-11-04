"""The Workbench is served by the one Probata backend (owner, 2026-10-31): deployment contract.

Byline: Codex · GPT-5.6-Sol · 2026-08-29 (Workbench-to-Platform API private-network contract)
Byline: Claude Code · 2026-11-04 (rewritten: the Platform API serves the Workbench; no relay, no bearer)

These checks validate tracked deployment inputs only, not the live deployment.
"""

from pathlib import Path

import yaml

_EXEC = Path("deploy/exec.yaml")


def _service() -> dict:
    return yaml.safe_load(_EXEC.read_text(encoding="utf-8"))["services"]["platform-api"]


def test_no_separate_workbench_manifest_remains() -> None:
    assert not Path("deploy/workbench.yaml").exists()


def test_workbench_routes_call_the_platform_in_process_without_a_token() -> None:
    environment = _service()["environment"]
    assert environment["PLATFORM_API_URL"] == "http://127.0.0.1:8000"
    assert not any("BEARER" in key or "BASIC" in key for key in environment)


def test_workbench_door_and_identity_settings_are_kept() -> None:
    service = _service()
    assert "${BIND_IP:-127.0.0.1}:9071:8000" in service["ports"]
    assert service["networks"]["workbench-publish"] == {"gw_priority": 1}
    environment = service["environment"]
    assert environment["TRUSTED_AUTH_PROXY_CIDRS"] == "${TRAEFIK_PROXY_CIDR}"
    assert environment["TRUSTED_TAILSCALE_SERVE_PROXY_CIDRS"] == "${WORKBENCH_TAILSCALE_SERVE_PROXY_CIDRS:-}"
    assert environment["TAILSCALE_DEVICE_CAPABILITY"] == "${WORKBENCH_TAILSCALE_DEVICE_CAPABILITY:-}"


def test_manifest_has_no_retired_agentos_endpoint() -> None:
    source = _EXEC.read_text(encoding="utf-8").lower()
    assert "agentos-api" not in source
    assert "agentos-mcp" not in source
    assert "agentos.mitechconsult.com" not in source
