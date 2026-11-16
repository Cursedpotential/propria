"""Matt's review decisions on a package run (E1 §2c pauses P1-P3): store first, then send as a Temporal Update.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 task S2, the review decision API)

``register_review_routes`` adds the routes to the Platform API (``server/api/main.py``); see ``routes.py`` for the
route list, ``models.py`` for the bodies, ``journal.py`` for the PostgreSQL store and ``temporal_client.py`` for the
one Temporal client.
"""

from __future__ import annotations

from .routes import register_review_routes

__all__ = ["register_review_routes"]
