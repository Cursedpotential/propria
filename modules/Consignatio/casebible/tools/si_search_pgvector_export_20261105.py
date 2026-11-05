"""Export the Superindex search data into three consolidated Parquet files for the pgvector load.

Byline: Claude Code · Opus 5.5 · 2026-11-05. Owner decision 2026-11-05 00:57 EST: "Use full text
search, but move vector stores to PG vector." Companion of si_search_pgvector_20261105.sql (DDL)
and si_search_pgvector_load_20261105.sql (load).

Runs inside the Superindex container (it has the package, DuckDB and the volume):
    docker exec <superindex> python /tmp/si_search_pgvector_export_20261105.py <out_dir>
Inputs: /var/lib/superindex/output (the Superindex lake). Outputs in <out_dir>:
    chunk_text.parquet    one row per chunk of the active snapshot, with the document fields
                          search returns (the same relations POST /search reads)
    text_vector.parquet   the text_nim vectors, one row per content_hash, status ok, 2048-d
    image_vector.parquet  the image_maxsim multi-vectors, one row per (identity, patch), 128-d
Effects: reads the lake and writes the three files; nothing else. Prints row counts.
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
from casebible_index.snapshots import newest_snapshot
from casebible_index.summaries import documents_relation

LAKE = Path("/var/lib/superindex/output")


def _posix(path: Path) -> str:
    return path.resolve().as_posix().replace("'", "''")


def _connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET temp_directory='/var/lib/superindex/spool'")
    con.execute("SET preserve_insertion_order=false")
    con.execute("SET threads=2")
    return con


def _export_chunks(out: Path, docs: Path, snapshot: Path, chunks: Path) -> None:
    """Write chunk_text.parquet via a staged copy of the document relation (two connections)."""
    con = _connect()
    con.execute(
        f"""COPY (
            SELECT d.document_id, d.version_id, d.artifact_id, d.document_type,
                   d.document_date, d.title, d.short_summary
            FROM {documents_relation(LAKE)} d
            SEMI JOIN read_parquet('{_posix(snapshot)}') s
              USING (document_id, version_id, artifact_id)
        ) TO '{_posix(docs)}' (FORMAT parquet)"""
    )
    con.close()
    con = _connect()
    con.execute(
        f"""COPY (
            SELECT c.chunk_id, c.document_id, c.version_id, c.artifact_id, c.content_hash,
                   c.relative_path, c.vault_key, c.resolution, c.filename,
                   COALESCE(d.document_type, c.document_type) AS document_type,
                   COALESCE(d.document_date, c.document_date) AS document_date,
                   COALESCE(d.title, c.title) AS title,
                   COALESCE(d.short_summary, c.short_summary) AS short_summary,
                   c.chunk_ordinal, c.char_start, c.char_end, c.chunk_kind, c.text,
                   c.indexed_at, '{snapshot.parent.name}' AS snapshot, c.source_id, c.sha1
            FROM read_parquet('{_posix(chunks)}', union_by_name = true) c
            JOIN read_parquet('{_posix(docs)}') d USING (document_id, version_id, artifact_id)
        ) TO '{_posix(out / "chunk_text.parquet")}' (FORMAT parquet, COMPRESSION zstd)"""
    )
    con.close()
    docs.unlink()


def main(out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    snapshot = newest_snapshot(LAKE)
    if snapshot is None:
        raise SystemExit("no active snapshot")
    chunks = LAKE / "si_datasets" / "chunks" / "*.parquet"
    vectors = LAKE / "si_datasets" / "vectors" / "text_nim" / "*.parquet"
    images = LAKE / "si_datasets" / "images" / "vectors" / "image_maxsim" / "*.parquet"
    # Stage the document relation and the active chunks on separate connections, each into one
    # Parquet: one plan over the ~13,000 chunk and document shards runs past the container's 1,024
    # file handles (DuckDB keeps a scan's handles open on its connection).
    docs = out / "_documents.parquet"
    if (out / "chunk_text.parquet").exists():
        print("chunk_text.parquet exists; skipping that stage")
    else:
        _export_chunks(out, docs, snapshot, chunks)
    con = _connect()
    con.execute(
        f"""COPY (
            SELECT content_hash, model, dimensions, embedding, embedded_at
            FROM read_parquet('{_posix(vectors)}', union_by_name = true)
            WHERE status = 'ok' AND len(embedding) = 2048
        ) TO '{_posix(out / "text_vector.parquet")}' (FORMAT parquet, COMPRESSION zstd)"""
    )
    con.execute(
        f"""COPY (
            SELECT identity, CAST(unnest(range(len(embedding))) AS INTEGER) AS patch, model,
                   unnest(embedding) AS embedding, embedded_at
            FROM read_parquet('{_posix(images)}', union_by_name = true)
            WHERE status = 'ok'
        ) TO '{_posix(out / "image_vector.parquet")}' (FORMAT parquet, COMPRESSION zstd)"""
    )
    for name in ("chunk_text", "text_vector", "image_vector"):
        path = out / f"{name}.parquet"
        rows = con.execute(f"SELECT count(*) FROM read_parquet('{_posix(path)}')").fetchone()[0]
        print(name, rows, path.stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1])
