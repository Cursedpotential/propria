"""LiteLLM-only transport for Propria's reproducible decision-model evaluations.

The evaluation's provider model ID is kept in its receipts. Only the outbound
model ID is translated to the corresponding LiteLLM alias. This module never
falls back directly to OpenRouter or replaces a missing model with another.
No classification policy, threshold or routing heuristic is introduced.
"""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_KEY_FILE = Path("/data/probata/secrets/jev-eval/litellm.env")
KEY_VARIABLES = ("LITELLM_API_KEY", "LITELLM_MASTER_KEY")


def gateway_url(endpoint: str = "systemone") -> str:
    """Return the requested endpoint on the configured LiteLLM gateway."""
    if endpoint not in {"systemone", "decisions"}:
        raise ValueError("unsupported decisions endpoint")
    base = os.environ.get("LITELLM_BASE_URL", "").strip().rstrip("/")
    if not base:
        raise ValueError("LITELLM_BASE_URL is not set")
    parts = urlsplit(base)
    if parts.scheme not in {"https", "http"} or not parts.hostname or parts.username or parts.password:
        raise ValueError("LITELLM_BASE_URL must be an HTTP(S) URL without credentials")
    return (base if parts.path.rstrip("/").endswith("/v1") else base + "/v1") + "/" + endpoint


def gateway_model(provider_model: str) -> str:
    """Preserve upstream model identity; map to exact registered LiteLLM alias.

    No paid/free substitution or silent fallback: missing routes fail at
    LiteLLM with their own HTTP status and are recorded as such.
    """
    if not provider_model or not isinstance(provider_model, str):
        raise ValueError("missing model ID")
    if provider_model.startswith(("decision/openrouter-paid/", "decision/openrouter-free/", "D-P/", "D-F/")):
        return provider_model
    if provider_model.startswith("/") or provider_model.count("/") != 1:
        raise ValueError("expected a provider/model decision ID")
    tier = "free" if provider_model.endswith(":free") or provider_model == "respan/span-01-lite" else "paid"
    return "decision/openrouter-" + tier + "/" + provider_model


def gateway_key() -> str:
    """Read a LiteLLM gateway credential; never source an OpenRouter credential."""
    for name in KEY_VARIABLES:
        value = os.environ.get(name, "").strip().strip("\"'")
        if value:
            return value
    candidates = [
        Path(os.environ.get("LITELLM_KEY_FILE", str(DEFAULT_KEY_FILE))),
        Path.home() / ".codex" / "litellm-gateway.key",
    ]
    for path in candidates:
        try:
            raw = path.read_text(encoding="utf-8").strip()
        except (FileNotFoundError, PermissionError, IsADirectoryError):
            continue
        for line in raw.splitlines():
            for name in KEY_VARIABLES:
                if line.lstrip().startswith(name + "="):
                    value = line.split("=", 1)[1].strip().strip("\"'")
                    if value:
                        return value
        if "\n" not in raw and "=" not in raw and raw.startswith("sk-"):
            return raw
    raise SystemExit("LiteLLM API credential missing (LITELLM_API_KEY or LITELLM_KEY_FILE); refusing direct-provider fallback")
