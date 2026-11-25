"""Container Studio's search client inside the Platform API: the search module is called in this process.

Matt 2026-11-25 00:02: "125 kb shouldn't take 90 seconds to open". Every Studio preview asked Unity's copy quality
through ``WorkbenchSearchClient``, whose base URL was the public front door, so the Platform API called itself over
Tailscale Serve (2.7-3.6 s per call). Mounted in the API, the kit now gets this client from
``propria_containerkit.catalog.search_client``: copy quality and copies are answered by the search module's own
functions (``app.service.search_copies``), never over HTTP. Name search and status still use the parent's HTTP calls,
to ``PLATFORM_API_URL`` (loopback inside the API container; ``deploy/exec.yaml``).
> _Byline: Claude Code · Opus 5.5 · 2026-11-25_
"""
from __future__ import annotations

import os
from typing import Any

from propria_containerkit.catalog import QUALITY_BATCH, WorkbenchSearchClient
from propria_containerkit.locations import DEFAULT_BUCKET
from propria_containerkit.quality import QUALITY_FIELDS


class InProcessSearchClient(WorkbenchSearchClient):
    """``WorkbenchSearchClient`` whose ``quality`` and ``copies_answer`` call the search module in this process."""

    def __init__(self, **kwargs: Any):
        # The search module is imported here so a missing Workbench API package fails at mount, loudly.
        from app.service.search_copies import copies_sync, quality_by_key_sync

        super().__init__(**kwargs)
        self._copies, self._quality = copies_sync, quality_by_key_sync

    def quality(self, keys: list[str], bucket: str | None = None) -> dict[str, dict]:
        """Copy quality of these B2 keys, keyed by key (absent: not in Unity's index). Raises RuntimeError."""
        bucket = bucket or os.environ.get("CS_SOURCE_BUCKET") or DEFAULT_BUCKET
        keys = sorted(set(keys))
        out: dict[str, dict] = {}
        for start in range(0, len(keys), QUALITY_BATCH):
            for row in self._quality(bucket, keys[start:start + QUALITY_BATCH]):
                out[row["key"]] = {k: row.get(k) for k in QUALITY_FIELDS}
        return out

    def copies_answer(self, sha1: str | None = None, md5: str | None = None, limit: int = 200,
                      include_bad: bool = False) -> dict:
        """The ``/v1/search/copies`` answer for one content, computed in this process."""
        if not sha1 and not md5:
            raise ValueError("Pass sha1 or md5")
        answer = self._copies(sha1, md5, limit, include_bad)
        return {**answer, "count": len(answer["items"])}
