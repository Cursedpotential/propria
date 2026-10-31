"""Core runtime helpers: database URL, audit ledger, retrieval composition and the LiteLLM client.

Byline: Claude Code · Opus 5.5 · 2026-10-31 (Agno session exports removed)
"""

from __future__ import annotations

from typing import Any

__all__ = ["db_url"]


def __getattr__(name: str) -> Any:
    """Resolve ``db_url`` lazily so importing the package never touches the database settings."""

    if name == "db_url":
        from server.core.url import db_url

        return db_url
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
