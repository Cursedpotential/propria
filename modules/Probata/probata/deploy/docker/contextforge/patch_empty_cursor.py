"""Treat an empty MCP pagination cursor as the last page (image build time).

Byline: Claude Code · Opus 5.5 · 2026-11-29 (TASK-265).

Inputs: none; finds the installed mcpgateway package. Output: mcpgateway/services/gateway_service.py rewritten.
Side effects: writes that one file. Raises, failing the build, if the expected loop is absent.

Why: Filestash's native MCP answers prompts/list with "nextCursor": "" (a malformed omitempty tag upstream).
ContextForge v1.1.0 keeps paging while the cursor `is not None`, re-reads the same page, stores every prompt twice
and the gateway registration fails on a unique constraint. MCP defines an absent cursor as the end; an empty one
carries no position either, so both end the loop.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

OLD = '    while getattr(response, "next_cursor", None) is not None:\n'
NEW = '    while getattr(response, "next_cursor", None):  # Propria: "" ends paging (patch_empty_cursor.py)\n'

path = Path(importlib.util.find_spec("mcpgateway").origin).parent / "services" / "gateway_service.py"
source = path.read_text(encoding="utf-8")
if source.count(OLD) != 1:
    raise SystemExit(f"expected one pagination loop in {path}")
path.write_text(source.replace(OLD, NEW), encoding="utf-8")
