"""Request type, limits and error of the Workbench Analysis timeline read (MVP Phase 6).

Byline: Claude Code · Opus 5.5 · 2026-11-22 (timeline-20261122).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime

CONTRACT = "workbench-analysis-timeline/v1"
VIEWS = ("events", "claims", "undated", "places")
UNDATED_KINDS = ("event", "claim", "place")
AXES = ("occurred", "said", "discovered")
MAX_LIMIT = 200
DEFAULT_LIMIT = 50
MAX_ACCOUNTS = 50  # accounts returned per event; the rest are counted, never dropped silently
DATE_ONLY_ZONE = "America/New_York"  # a bare date means that calendar day in Eastern time (owner's working zone)


class TimelineError(Exception):
    """A read the route must answer with an explicit status instead of rows."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class TimelineRequest:
    view: str
    kind: str = "event"  # undated view only
    axis: str = "occurred"  # claims view only
    start: datetime | None = None
    end: datetime | None = None
    start_input: str = ""
    end_input: str = ""
    review: tuple[str, ...] = ()
    container: str = ""
    package: str = ""
    conversation: str = ""
    subject: str = ""
    lane: str = ""
    limit: int = DEFAULT_LIMIT
    offset: int = 0

    def fingerprint(self) -> str:
        """Everything that selects rows, so a cursor cannot be replayed against a different query."""
        keys = (self.view, self.kind, self.axis, self.start_input, self.end_input, ",".join(self.review), self.container,
                self.package, self.conversation, self.subject, self.lane, str(self.limit))
        return hashlib.sha256("\x1f".join(keys).encode()).hexdigest()[:16]
