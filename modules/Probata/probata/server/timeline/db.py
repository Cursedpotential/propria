# Byline: Claude Code · Sonnet 5 · 2026-08-26
"""One lazily-constructed SQLAlchemy engine for the `timeline` schema.

This package only needs plain SQL against the `timeline.*` tables.
"""

from __future__ import annotations

from server.core.url import lazy_platform_engine

get_engine = lazy_platform_engine()
