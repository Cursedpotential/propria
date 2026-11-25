"""Retirement guards for active context ingestion: no projection outbox rows, no projection drain.

Retired Agno provider-roster tests were quarantined with their original file. The projection outbox and its drain
were removed 2026-11-25 because both of their sink stores are dead (owner 2026-11-24; see docs/DEAD-PIVOTED.md).
"""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from typing import Any

import server.analysis.context_chat_ingest as ingest_mod
from server.analysis.context_chat_ingest import _store_classifications
from server.contracts.records import ChatLane, LaneClassification


class _CapturingConnection:
    def __init__(self) -> None:
        self.insert_params: list[dict[str, Any]] = []

    def execute(self, _stmt: Any, params: dict[str, Any] | None = None) -> SimpleNamespace:
        if params is not None:
            self.insert_params.append(params)
        return SimpleNamespace()


def test_store_classifications_writes_lanes_and_no_projection_row():
    conn = _CapturingConnection()
    chunk_ids = {"hash-1": "chunk-1"}
    classifications = {
        "hash-1": [LaneClassification(lane=ChatLane.platform, confidence=0.9, review_status="auto_accepted")]
    }

    _store_classifications(conn, chunk_ids, classifications, classifier_id="test-classifier")

    assert [p["lane"] for p in conn.insert_params] == ["platform"]
    assert not [p for p in conn.insert_params if "sink" in p]


def test_the_projection_drain_is_gone():
    for name in ("sync_pending_context", "sync_pending_chat", "load_pending_projections", "_project_graphiti"):
        assert not hasattr(ingest_mod, name), name


def test_ingest_chat_file_stores_without_projecting(monkeypatch, tmp_path):
    stored: list[int] = []
    monkeypatch.setattr(ingest_mod, "store_chat_batch", lambda *a, **k: stored.append(1) or 1)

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

    report = asyncio.run(ingest_mod.ingest_chat_file(path, dry_run=False, classify=False))

    assert stored == [1] and report.records_stored == 1
    assert not any(field.endswith(("_chunks", "_records_synced")) for field in vars(report))
