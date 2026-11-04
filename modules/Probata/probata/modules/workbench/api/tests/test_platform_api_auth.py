"""Workbench-to-platform call contract: no service token (owner, 2026-10-31).

Byline: Codex · GPT-5 · 2026-08-29
Byline: Claude Code · 2026-11-04 (bearer removed; the Workbench runs inside the Platform API)
"""

from __future__ import annotations

from app.config import Settings
from app.repo import platform_api_auth


def test_platform_calls_carry_no_service_token(monkeypatch, tmp_path) -> None:
    """Workbench-to-platform calls send no bearer, even when an old secret file is still mounted."""
    secret = tmp_path / "platform-api-bearer"
    secret.write_bytes(b"leftover-key")
    monkeypatch.setattr(platform_api_auth.settings, "platform_api_bearer_secret_file", str(secret))

    assert platform_api_auth.platform_api_bearer_headers() == {}


def test_legacy_agentos_api_token_environment_is_not_consumed(monkeypatch) -> None:
    monkeypatch.setenv("AGENTOS_API_TOKEN", "must-not-be-consumed")

    configured = Settings(_env_file=None)

    assert not hasattr(configured, "agentos_api_token")
