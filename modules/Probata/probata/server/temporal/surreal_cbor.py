"""Bind datetimes the way SurrealDB 4 accepts them: CBOR tag 12 ``[seconds, nanos]``.

Byline: Claude Code · Opus 5.5 · 2026-11-30 (Stele TASK-21). The pinned Python SDK sends ``datetime`` and its own
``Datetime`` as tag 0 (text), which SurrealDB 4.0.1 refuses for every query that binds one. Every Analysis query
helper passes its variables through ``compact_datetimes`` once, here.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any


def compact_datetimes(value: Any) -> Any:
    """Return ``value`` with every datetime (SDK ``Datetime`` included) replaced by a tag-12 CBOR value."""
    from surrealdb.cbor import CBORTag  # type: ignore[import-not-found]

    moment = None
    if isinstance(value, datetime):
        moment = value
    elif type(value).__name__ == "Datetime" and isinstance(getattr(value, "dt", None), str):
        moment = datetime.fromisoformat(value.dt.replace("Z", "+00:00"))
    if moment is not None:
        moment = moment if moment.tzinfo else moment.replace(tzinfo=UTC)
        whole = moment.replace(microsecond=0)
        return CBORTag(12, [int(whole.timestamp()), moment.microsecond * 1000])
    if isinstance(value, dict):
        return {key: compact_datetimes(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [compact_datetimes(item) for item in value]
    return value
