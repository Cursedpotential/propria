"""Live proxy aliases and saved Agent Chat selection; no provider clients or static catalogs."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

from server.core.llm import LLMError, list_models


class ChatModelError(ValueError):
    """A requested alias is absent from the proxy's current chat-model listing."""


def configured_model() -> str:
    """Return AGENT_CHAT_MODEL or the proxy's default alias; no I/O or availability claim."""
    return os.environ.get("AGENT_CHAT_MODEL", "").strip() or "default"


def session_model(row: Mapping[str, Any]) -> str:
    """Resolve a saved alias, retaining a legacy pending tool turn's executed alias.

    Inputs: saved session row. Output: alias for display and the next claim, with
    configured default for older rows. No writes. A legacy awaiting-tools row's
    actual assistant metadata protects its continuation from a default change.
    """
    if row.get("status") == "awaiting_tools":
        for message in reversed(row.get("messages") or []):
            if message.get("role") == "assistant":
                metadata = (message.get("metadata") or {}).get("tanstack") or {}
                executed = metadata.get("model")
                if isinstance(executed, str) and executed.strip():
                    return executed
                break
    saved = row.get("model")
    return saved if isinstance(saved, str) and saved.strip() else configured_model()


def _model_fields(item: dict[str, Any]) -> dict[str, Any]:
    """Allowlist proxy-supplied alias metadata; return safe fields without guessing or effects."""
    metadata = item.get("metadata")
    metadata = metadata if isinstance(metadata, dict) else {}
    info = item.get("model_info") or metadata.get("model_info")
    info = info if isinstance(info, dict) else {}
    sources = (item, info, metadata)
    result: dict[str, Any] = {"name": item["id"], "supports_tools": None}
    for output, keys in (
        ("name", ("display_name",)),
        ("provider", ("provider", "litellm_provider")),
        ("mode", ("mode",)),
    ):
        value = next(
            (
                source[key].strip()
                for source in sources
                for key in keys
                if isinstance(source.get(key), str) and source[key].strip()
            ),
            None,
        )
        if value is not None:
            result[output] = value
    capabilities = [
        source[key]
        for source in sources
        for key in ("supports_tools", "supports_function_calling")
        if isinstance(source.get(key), bool)
    ]
    if capabilities and all(value == capabilities[0] for value in capabilities):
        result["supports_tools"] = capabilities[0]
    # OpenAI-compatible owned_by is commonly "openai" for every routed provider;
    # it does not establish the real provider or a model's chat/tool capability.
    return result


def model_catalog(payload: Any, default_model: str) -> dict[str, Any]:
    """Normalize an actual /models response into safe picker entries; no I/O.

    Inputs: proxy JSON and configured default alias. Output: distinct sorted chat
    aliases, including unknown modes/capabilities. Explicit non-chat modes are
    excluded. Conflicting duplicate metadata becomes unknown, never optimistic.
    Malformed responses raise LLMError rather than inventing an empty catalog.
    """
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise LLMError("LiteLLM /models returned no model data array; reload the model list after fixing the proxy")
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in payload["data"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"].strip():
            raise LLMError("LiteLLM /models returned an invalid model alias entry")
        grouped.setdefault(item["id"], []).append(_model_fields(item))
    models = []
    for alias, entries in sorted(grouped.items()):
        model: dict[str, Any] = {"id": alias, "name": alias, "supports_tools": None}
        for key in ("name", "provider", "mode", "supports_tools"):
            values = [entry.get(key) for entry in entries]
            if values[0] is not None and all(value == values[0] for value in values):
                model[key] = values[0]
        if model.get("mode") and model["mode"].lower() != "chat":
            continue
        models.append(model)
    return {"default_model": default_model, "models": models}


async def available_models() -> dict[str, Any]:
    """Read aliases from the existing proxy and return the picker catalog; one HTTP GET, no inference.

    Uses the existing model boundary and mounted virtual key. Missing capability
    metadata stays null; proxy/configuration failures remain explicit to this call.
    """
    return model_catalog(await list_models(), configured_model())


def validate_model(model: str, catalog: Mapping[str, Any]) -> str:
    """Return an exact available chat alias or raise ChatModelError; no model/store I/O."""
    if not any(entry["id"] == model for entry in catalog["models"]):
        raise ChatModelError(
            f"Model {model!r} is unavailable for Agent Chat; reload the proxy model list and choose again"
        )
    return model


async def selected_model(model: str | None) -> str:
    """Validate an explicit alias live, or resolve the compatible default for creation.

    Inputs: optional requested alias. Output: saved alias. Explicit selection makes
    one proxy-list call; default-only legacy creation has no model dependency.
    """
    return validate_model(model, await available_models()) if model is not None else configured_model()
