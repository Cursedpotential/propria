"""Workbench-to-platform request headers: none (no service token since 2026-10-31).

Byline: Codex · GPT-5 · 2026-08-29
"""

from __future__ import annotations


class PlatformAPIAuthError(RuntimeError):
    """Fail-closed credential error with no secret-bearing detail."""


def platform_api_bearer_headers() -> dict[str, str]:
    """Return no headers: Workbench-to-platform calls carry no service token.

    Probata services trust the private tailnet and never add service-to-service tokens
    (owner, 2026-10-31); the Platform API stopped checking a bearer the same day, and since
    2026-11-04 the Workbench routes run inside the Platform API process itself.
    """

    return {}
