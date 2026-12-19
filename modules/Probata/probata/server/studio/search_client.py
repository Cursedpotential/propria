"""Container Studio's search client inside the Platform API: the search module is called in this process.

Matt 2026-11-25 00:02: "125 kb shouldn't take 90 seconds to open". Every Studio preview asked Unity's copy quality
through ``WorkbenchSearchClient``, whose base URL was the public front door, so the Platform API called itself over
Tailscale Serve (2.7-3.6 s per call). Mounted in the API, the kit now gets this client from
``propria_containerkit.catalog.search_client``: copy quality and copies are answered by the search module's own
functions (``app.service.search_copies``), never over HTTP. Search capabilities use the same local function as
``GET /v1/search/status``. Stage search uses the Workbench search operation in process.
> _Byline: Claude Code · Opus 5.5 · 2026-11-25_
"""
from __future__ import annotations

from typing import Any

from anyio import from_thread

from propria_containerkit.catalog import QUALITY_BATCH, WorkbenchSearchClient
from propria_containerkit.locations import primary_storage_bucket
from propria_containerkit.quality import QUALITY_FIELDS


def search_from_studio(request, query: str, kind: str, limit: int, scope: str) -> dict:
    """Use the Platform search on its event loop from Studio's synchronous route."""
    from app.runtime.intake_discovery import search_for_request

    return from_thread.run(search_for_request, request, query, kind, limit, scope)


class InProcessSearchClient(WorkbenchSearchClient):
    """Search client for Studio mounted inside the Platform API."""

    def __init__(self, **kwargs: Any):
        super().__init__(**kwargs)
        self._copies = self._quality = None

    def _search_module(self):
        """The search module's functions, imported on first use: the Workbench API's ``app`` package is put on
        ``sys.path`` after Container Studio mounts (``server/api/main.py``). A missing one raises ImportError."""
        if self._quality is None:
            from app.service.search_copies import copies_sync, quality_by_key_sync
            self._copies, self._quality = copies_sync, quality_by_key_sync
        return self._copies, self._quality

    def capabilities(self) -> dict:
        """Return the same search configuration and scopes served by Platform."""
        from server.api.search_routes import search_status

        return search_status()

    def search(
        self, query: str, kind: str = "both", limit: int = 100, scope: str = "file_system"
    ) -> list[dict]:
        """Run stage search on the application loop from Studio's synchronous route."""
        from app.runtime.intake_discovery import search_stage

        return from_thread.run(search_stage, query, kind, limit, scope)["items"]

    def quality(self, keys: list[str], bucket: str | None = None) -> dict[str, dict]:
        """Copy quality of these B2 keys, keyed by key (absent: not in Unity's index). Raises RuntimeError."""
        bucket = bucket or primary_storage_bucket()
        keys = sorted(set(keys))
        out: dict[str, dict] = {}
        _copies, quality = self._search_module()
        for start in range(0, len(keys), QUALITY_BATCH):
            for row in quality(bucket, keys[start:start + QUALITY_BATCH]):
                out[row["key"]] = {k: row.get(k) for k in QUALITY_FIELDS}
        return out

    def copies_answer(self, sha1: str | None = None, md5: str | None = None, limit: int = 200,
                      include_bad: bool = False) -> dict:
        """The ``/v1/search/copies`` answer for one content, computed in this process."""
        if not sha1 and not md5:
            raise ValueError("Pass sha1 or md5")
        copies, _quality = self._search_module()
        answer = copies(sha1, md5, limit, include_bad)
        return {**answer, "count": len(answer["items"])}
