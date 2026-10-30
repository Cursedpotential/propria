"""Graphiti retirement guards for active context ingestion and projection.

Retired Agno provider-roster tests were quarantined with their original file;
framework-neutral outbox, no-op projection and ingest assertions remain.
"""

from __future__ import annotations

import asyncio
import sys
from types import SimpleNamespace
from typing import Any

import server.analysis.context_chat_ingest as ingest_mod
from server.analysis.context_chat_ingest import _project_graphiti, _store_classifications, sync_pending_context
from server.contracts.records import ChatLane, LaneClassification


# ---------------------------------------------------------------------------
# 2. Outbox producer: only "weaviate" projection rows are ever written.
# ---------------------------------------------------------------------------


class _CapturingConnection:
    def __init__(self) -> None:
        self.insert_params: list[dict[str, Any]] = []

    def execute(self, _stmt: Any, params: dict[str, Any] | None = None) -> SimpleNamespace:
        if params is not None:
            self.insert_params.append(params)
        return SimpleNamespace()


def test_store_classifications_never_writes_graphiti_sink_row():
    conn = _CapturingConnection()
    chunk_ids = {"hash-1": "chunk-1"}
    classifications = {
        "hash-1": [LaneClassification(lane=ChatLane.platform, confidence=0.9, review_status="auto_accepted")]
    }

    _store_classifications(conn, chunk_ids, classifications, classifier_id="test-classifier")

    projection_inserts = [p for p in conn.insert_params if "sink" in p]
    assert projection_inserts, "expected at least one projection-row insert for an eligible classification"
    sinks_written = {p["sink"] for p in projection_inserts}
    assert sinks_written == {"weaviate"}
    assert "graphiti" not in sinks_written


# ---------------------------------------------------------------------------
# 3 + 4. _project_graphiti / sync_pending_context("graphiti") are inert.
# ---------------------------------------------------------------------------


def test_project_graphiti_is_a_permanent_noop_and_never_imports_client(monkeypatch):
    # Guarantee no accidental import: fail loudly if anything tries to import
    # the (still-present, otherwise-unused) Graphiti client module.
    monkeypatch.setitem(sys.modules, "server.analysis.graphiti_case_client", None)

    result = _project_graphiti(items=["not-a-real-PendingProjection-but-unused"])  # type: ignore[list-item]

    assert result == (0, 0)


def test_sync_pending_context_graphiti_routes_to_noop_with_pending_legacy_rows(monkeypatch):
    """Even if legacy sink='graphiti' rows exist from before this change,
    draining them performs zero live calls and reports zero-synced."""

    fake_pending = [object(), object(), object()]
    monkeypatch.setattr(ingest_mod, "load_pending_projections", lambda sink: fake_pending)

    synced, chunks = asyncio.run(sync_pending_context("graphiti"))

    assert (synced, chunks) == (0, 0)


def test_sync_pending_context_graphiti_dry_run_still_counts_pending_without_syncing(monkeypatch):
    fake_pending = [SimpleNamespace(chunk_id="a"), SimpleNamespace(chunk_id="b")]
    monkeypatch.setattr(ingest_mod, "load_pending_projections", lambda sink: fake_pending)

    count, distinct_chunks = asyncio.run(sync_pending_context("graphiti", dry_run=True))

    assert (count, distinct_chunks) == (2, 2)


# ---------------------------------------------------------------------------
# 5. ingest_chat_file no longer calls sync_pending_context("graphiti").
# ---------------------------------------------------------------------------


def test_ingest_chat_file_never_requests_graphiti_sink(monkeypatch, tmp_path):
    calls: list[str] = []

    async def _fake_sync(sink: str, **_kwargs: Any) -> tuple[int, int]:
        calls.append(sink)
        return (0, 0)

    monkeypatch.setattr(ingest_mod, "sync_pending_context", _fake_sync)
    monkeypatch.setattr(ingest_mod, "store_chat_batch", lambda *a, **k: 1)

    import json

    path = tmp_path / "conversations.json"
    path.write_text(
        json.dumps(
            [
                {
                    "uuid": "conv-1",
                    "name": "t",
                    "chat_messages": [
                        {"sender": "human", "text": "hello there", "created_at": "2026-01-01T10:00:00Z"},
                    ],
                }
            ]
        )
    )

    asyncio.run(ingest_mod.ingest_chat_file(path, project=True, dry_run=False, classify=False))

    assert "graphiti" not in calls
    assert calls == ["weaviate"]
