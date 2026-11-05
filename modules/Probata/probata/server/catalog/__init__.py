"""The platform catalog (SurrealDB intake/context) owned by the Platform API (plan D7, phase CP).

Byline: Claude Code · Opus 5.5 · 2026-11-04.
"""

from server.catalog.purge import register_unit_purge

__all__ = ["register_unit_purge"]
