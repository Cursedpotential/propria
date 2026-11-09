"""ContextForge plugin that cleans agent-transcript noise out of memory tool traffic.

Byline: Claude Code · Opus 5.5 · 2026-11-09 (owner: "a plugin so it cleans data as it comes in across
any of the memory systems"; built into the bind-mounted plugin folder, owner 2026-11-09).

Hooks:
- ``tool_post_invoke``: for the tools named in ``config.read_tools``, every hit's ``text`` (and a
  plain-text result such as ``memsearch-recall``'s packed notes) goes through
  ``noise_rules.clean_text``; hits whose heading names a tool call or tool output record and hits
  left empty are dropped, and a hit whose cleaned text repeats an
  earlier hit's is dropped (results arrive best-first, so the best copy stays).
- ``tool_pre_invoke``: for the tools named in ``config.write_tools``, every string argument is
  cleaned the same way before the upstream stores it.

The line rules are ``noise_rules.py`` beside this file, a byte-identical copy of the memsearch fork's
``src/memsearch/noise_rules.py`` (``UPSTREAM.json`` records its SHA-256), which also runs before
memsearch embeds a chunk. Inputs: the hook payloads. Outputs: a modified payload when anything
changed, otherwise ``continue_processing``. Side effects: none. Pick this over ToonEncoder or
OutputLengthGuard when the goal is removing noise, not reshaping or truncating a result.
"""

from __future__ import annotations

import json
import re
from typing import Any

from cpex.framework import (
    Plugin,
    PluginConfig,
    PluginContext,
    ToolPostInvokePayload,
    ToolPostInvokeResult,
    ToolPreInvokePayload,
    ToolPreInvokeResult,
)

from plugins.propria.noise_rules import ENCODED_MARKER, clean_text, is_tool_heading

_SPACE_RE = re.compile(r"\s+")


def _clean_hits(items: list[Any]) -> list[Any]:
    """Clean each hit's ``text``, then drop empty and repeated hits; other list items pass through."""
    out, seen = [], set()
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("heading"), str) and is_tool_heading(item["heading"]):
            continue  # the whole chunk is a tool call or tool output record
        item = _clean_value(item)
        if isinstance(item, dict) and isinstance(item.get("text"), str):
            # A hit left holding only the removal marker (plus the server's "…" trim mark) is empty too.
            key = _SPACE_RE.sub(" ", item["text"].replace(ENCODED_MARKER, "")).strip(" …").lower()
            if not key or key in seen:
                continue
            seen.add(key)
        out.append(item)
    return out


def _clean_value(value: Any) -> Any:
    """Walk a decoded result: clean every ``text`` string field and every list of hits."""
    if isinstance(value, list):
        return _clean_hits(value)
    if isinstance(value, dict):
        return {k: clean_text(v) if k == "text" and isinstance(v, str) else _clean_value(v) for k, v in value.items()}
    return value


def _clean_string(text: str) -> str:
    """Clean a result string: a JSON document is cleaned field by field, anything else as text."""
    stripped = text.lstrip()
    if stripped[:1] in ("{", "["):
        try:
            decoded = json.loads(text)
        except ValueError:
            decoded = None
        if decoded is not None:
            cleaned = _clean_value(decoded)
            return text if cleaned == decoded else json.dumps(cleaned, ensure_ascii=False)
    return clean_text(text)


def _clean_result(result: Any) -> Any:
    """Clean an MCP tool result: ``content`` text parts, ``structuredContent``, or a bare value."""
    if isinstance(result, str):
        return _clean_string(result)
    if not isinstance(result, dict):
        return result
    cleaned = dict(result)
    if isinstance(result.get("content"), list):
        cleaned["content"] = [
            {**part, "text": _clean_string(part["text"])}
            if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str)
            else part
            for part in result["content"]
        ]
    if "structuredContent" in result:
        cleaned["structuredContent"] = _clean_value(result["structuredContent"])
    if "content" not in result and "structuredContent" not in result:
        cleaned = _clean_value(result)
    return cleaned


def _clean_args(value: Any) -> Any:
    """Clean every string in a write tool's arguments."""
    if isinstance(value, str):
        return clean_text(value)
    if isinstance(value, list):
        return [_clean_args(v) for v in value]
    if isinstance(value, dict):
        return {k: _clean_args(v) for k, v in value.items()}
    return value


class MemoryNoiseFilterPlugin(Plugin):
    """Remove agent-transcript noise from memory reads and writes passing through the gateway."""

    def __init__(self, config: PluginConfig) -> None:
        """Read the exact tool-name lists from the plugin config (``read_tools``, ``write_tools``)."""
        super().__init__(config)
        settings = config.config or {}
        self._read_tools = set(settings.get("read_tools", []))
        self._write_tools = set(settings.get("write_tools", []))

    async def tool_post_invoke(self, payload: ToolPostInvokePayload, context: PluginContext) -> ToolPostInvokeResult:
        """Clean a memory read's result; leave every other tool's result untouched."""
        if payload.name not in self._read_tools:
            return ToolPostInvokeResult(continue_processing=True)
        cleaned = _clean_result(payload.result)
        if cleaned == payload.result:
            return ToolPostInvokeResult(continue_processing=True)
        return ToolPostInvokeResult(
            modified_payload=ToolPostInvokePayload(name=payload.name, result=cleaned),
            metadata={"memory_noise_cleaned": True},
        )

    async def tool_pre_invoke(self, payload: ToolPreInvokePayload, context: PluginContext) -> ToolPreInvokeResult:
        """Clean a memory write's string arguments before the upstream stores them."""
        if payload.name not in self._write_tools:
            return ToolPreInvokeResult(continue_processing=True)
        args = _clean_args(payload.args or {})
        if args == payload.args:
            return ToolPreInvokeResult(continue_processing=True)
        return ToolPreInvokeResult(
            modified_payload=ToolPreInvokePayload(name=payload.name, args=args, headers=payload.headers),
            metadata={"memory_noise_cleaned": True},
        )
