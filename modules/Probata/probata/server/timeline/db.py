# Byline: Claude Code · Sonnet 5 · 2026-08-26
"""One lazily-constructed SQLAlchemy engine for the `timeline` schema.

This package only needs plain SQL against the `timeline.*` tables.
"""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

_ENGINE: Engine | None = None


def get_engine() -> Engine:
    """Return the shared engine, created on first use."""
    global _ENGINE
    if _ENGINE is None:
        from server.core.url import db_url

        _ENGINE = create_engine(db_url, pool_pre_ping=True)
    return _ENGINE
