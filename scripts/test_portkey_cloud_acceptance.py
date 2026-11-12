"""Offline acceptance probe contract tests; no real credentials or network traffic."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("portkey_cloud_acceptance", ROOT / "scripts" / "portkey_cloud_acceptance.py")
assert SPEC is not None and SPEC.loader is not None
imported = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(imported)


def test_absent_key_or_wrong_gateway_cannot_send_requests() -> None:
    with mock.patch.object(imported, "_probe", side_effect=AssertionError("must not connect")):
        assert imported.verify(key="") == 2
        assert imported.verify(key="synthetic-service-key", base_url="http://api.portkey.ai/v1") == 2
        assert imported.verify(key="synthetic-service-key", base_url="https://untrusted.example/v1") == 2


def test_unauthenticated_key_does_not_claim_success() -> None:
    with mock.patch.object(imported, "_probe", return_value=(401, {})) as call:
        assert imported.verify(key="synthetic-service-key") == 1
        call.assert_called_once_with("GET", "/models?limit=1", "synthetic-service-key")


def test_provider_not_ready_when_model_catalog_empty() -> None:
    with mock.patch.object(imported, "_probe", return_value=(200, {"data": []})) as call:
        assert imported.verify(key="synthetic-service-key") == 1
        assert call.call_count == 1


def test_cloud_readonly_catalog_can_be_verified_without_completion() -> None:
    with mock.patch.object(imported, "_probe", return_value=(200, {"data": [{"id": "example-chat"}]})) as call:
        assert imported.verify(key="synthetic-service-key") == 0
        assert call.call_count == 1


def test_synthetic_completion_proves_model_access() -> None:
    with mock.patch.object(imported, "_probe", side_effect=[
        (200, {"data": [{"id": "example-chat"}]}),
        (200, {"choices": [{"message": {"content": "OK"}}]}),
    ]) as call:
        assert imported.verify(key="synthetic-service-key", provider_slug="example-provider", model="example-chat") == 0
        assert call.call_count == 2
        req = call.call_args_list[1]
        assert req.args[:3] == ("POST", "/chat/completions", "synthetic-service-key")
        assert req.args[3]["model"] == "@example-provider/example-chat"
        assert req.args[3]["messages"][0]["content"] == "Reply with the single word OK."


def test_synthetic_completion_failure_is_not_acceptance() -> None:
    with mock.patch.object(imported, "_probe", side_effect=[
        (200, {"data": [{"id": "example-chat"}]}),
        (401, {}),
    ]):
        assert imported.verify(key="synthetic-service-key", provider_slug="example-provider", model="example-chat") == 1
