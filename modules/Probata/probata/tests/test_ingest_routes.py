# Byline amendment: Codex · GPT-5 · 2026-08-18 (combined-change hygiene)
"""Folder-walk tests for the framework-neutral ingest boundary.

Byline: Codex · GPT-5 · 2026-08-16
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path

from server.contracts.ingest import IngestLane, IngestReceipt, IngestRequest, ProjectionResult


def _receipt(request: IngestRequest) -> IngestReceipt:
    now = datetime.now(timezone.utc)
    return IngestReceipt(
        receipt_id="receipt-1",
        status="completed",
        lane=request.lane,
        matter_id=request.matter_id,
        source_name=Path(request.staged_path).name,
        source_path=request.staged_path,
        source_sha256="a" * 64,
        artifact_id="artifact-1",
        parser_id="documents.text-v1",
        parser_engine="python",
        chunker_id="chonkie.recursive@1.7.0:1500-chars",
        record_count=1,
        chunk_count=0,
        projections=[ProjectionResult(sink="none", status="skipped")],
        started_at=now,
        completed_at=now,
    )


def test_folder_walk_calls_neutral_port_without_framework_object(tmp_path, monkeypatch) -> None:
    from scripts import ingest_knowledge
    from server.proffer import service

    platform = tmp_path / "platform"
    platform.mkdir()
    (platform / "canon.md").write_text("horizon", encoding="utf-8")
    monkeypatch.setattr(ingest_knowledge, "KNOWLEDGE_ROOTS", {"platform": platform})
    seen: list[IngestRequest] = []

    def fake_ingest(request: IngestRequest):
        seen.append(request)
        return _receipt(request)

    monkeypatch.setattr(service, "ingest_file", fake_ingest)
    assert asyncio.run(ingest_knowledge.ingest_all()) == 1
    assert len(seen) == 1
    assert seen[0].lane is IngestLane.context
    assert seen[0].source_identity["doc_type"] == "platform"
    assert seen[0].source_identity["requested_projection"] == "platform"


def test_folder_walk_source_has_no_agno_insert() -> None:
    source = (Path(__file__).resolve().parents[1] / "scripts/ingest_knowledge.py").read_text(encoding="utf-8")
    assert ".ainsert(" not in source
    assert "create_knowledge(" not in source
