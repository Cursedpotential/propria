from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from casebible_index.config import Settings
from casebible_index.embed_stage import vector_schema, vectors_dir
from casebible_index.models import DocumentEnrichment, ExtractedText, SourceMetadata, TextChunk
from casebible_index.parquet_store import (
    stable_document_id,
    tables_for_document,
    write_document_bundle,
)
from casebible_index.search import SEARCH_SLOT, SemanticSearcher
from casebible_index.snapshots import _is_current_source, build_active_snapshot


class FakeNim:
    async def embed_query(self, query: str) -> list[float]:
        assert query
        return [1.0, 0.0, 0.0]


def test_snapshot_source_guard_rejects_absolute_and_escape_paths(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    inside = source / "inside.txt"
    inside.write_text("inside", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    assert _is_current_source(source, "inside.txt")
    assert not _is_current_source(source, str(outside))
    assert not _is_current_source(source, "../outside.txt")


def settings_for(source: Path, output: Path) -> Settings:
    return Settings(
        source_dir=source,
        source_id="test",
        output_dir=output,
        nim_base_url="https://example.test/v1",
        embed_model="embed",
        summary_model="summary",
        embed_dimensions=3,
        chunk_size=100,
        chunk_overlap=10,
        summary_max_chars=1000,
        embed_batch_size=4,
        max_concurrency=1,
        timeout_seconds=2,
        max_retries=0,
    )


@pytest.mark.asyncio
async def test_parquet_snapshot_and_semantic_search(tmp_path: Path) -> None:
    source = tmp_path / "source"
    output = tmp_path / "output"
    source.mkdir()
    path = source / "note.txt"
    path.write_text("parenting time exchange schedule", encoding="utf-8")
    config = settings_for(source, output)
    now = datetime.now(UTC)
    source_meta = SourceMetadata(
        relative_path="note.txt",
        filename="note.txt",
        extension=".txt",
        byte_size=path.stat().st_size,
        created_at=now,
        modified_at=now,
        modified_ns=path.stat().st_mtime_ns,
        content_sha256="a" * 64,
    )
    extracted = ExtractedText(
        text="parenting time exchange schedule",
        media_type="text/plain",
        page_count=None,
        extraction_method="decoded_text",
        status="indexed",
    )
    enrichment = DocumentEnrichment(
        title="Schedule",
        document_type="note",
        short_summary="A scheduling note.",
        confidence=0.9,
    )
    chunks = [TextChunk(ordinal=0, start=0, end=33, text=extracted.text)]
    version, artifact, docs, chunk_table = tables_for_document(
        source_id=config.source_id,
        source=source_meta,
        extracted=extracted,
        enrichment=enrichment,
        chunks=chunks,
        embeddings=[[1.0, 0.0, 0.0]],
        coverage="full_text",
        coverage_ratio=1.0,
        embed_model=config.embed_model,
        summary_model=config.summary_model,
        dimensions=config.embed_dimensions,
        indexed_at=now,
    )
    # The streaming chunk stage stamps content-addressed identity; this legacy builder does not.
    column = chunk_table.schema.get_field_index("content_hash")
    chunk_table = chunk_table.set_column(column, "content_hash", pa.array(["h-parenting"]))
    write_document_bundle(
        output,
        document_id=stable_document_id(config.source_id, "note.txt"),
        version_id=version,
        artifact=artifact,
        document_table=docs,
        chunk_table=chunk_table,
    )
    snapshot = build_active_snapshot(config)
    assert snapshot.is_file()
    # Search reads the embed stage's vector shards keyed by content_hash, not the chunk shard's
    # inline column (Claude Code · Opus 5.5 · 2026-11-04).
    hashes = chunk_table.column("content_hash").to_pylist()
    assert hashes[0], "the chunk carries a content_hash for the embed stage"
    vectors = vectors_dir(output, SEARCH_SLOT)
    vectors.mkdir(parents=True)
    pq.write_table(
        pa.Table.from_pylist(
            [
                {
                    "content_hash": hashes[0],
                    "slot": SEARCH_SLOT,
                    "model": config.embed_model,
                    "dimensions": 3,
                    "status": "ok",
                    "embedding": [1.0, 0.0, 0.0],
                    "embedded_at": now,
                },
                # A zero vector (cosine NaN) must never outrank a real one.
                {
                    "content_hash": "unused",
                    "slot": SEARCH_SLOT,
                    "model": config.embed_model,
                    "dimensions": 3,
                    "status": "ok",
                    "embedding": [0.0, 0.0, 0.0],
                    "embedded_at": now,
                },
            ],
            schema=vector_schema(),
        ),
        vectors / "part-0.parquet",
    )

    response = await SemanticSearcher(config, FakeNim()).search("parenting schedule", limit=5)
    assert len(response.hits) == 1
    assert response.hits[0].relative_path == "note.txt"
    assert response.hits[0].semantic_score == pytest.approx(1.0)
