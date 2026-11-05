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


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader that refuses a repeated mapping key, as Coolify's compose parser does."""


def _unique_mapping(loader: _StrictLoader, node: yaml.MappingNode, deep: bool = False) -> dict:
    loader.flatten_mapping(node)
    seen: set = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise yaml.constructor.ConstructorError(None, None, f"duplicate key {key!r}", key_node.start_mark)
        seen.add(key)
    return loader.construct_mapping(node, deep)


_StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


def test_compose_files_have_no_duplicate_keys() -> None:
    """2026-11-05: a repeated TEMPORAL_ADDRESS in exec.yaml made Coolify refuse the rz41 deploy; PyYAML keeps the last."""
    files = sorted(Path("deploy").glob("*.y*ml"))
    assert _EXEC in files
    for path in files:
        yaml.load(path.read_text(encoding="utf-8"), Loader=_StrictLoader)  # noqa: S506 - SafeLoader subclass
