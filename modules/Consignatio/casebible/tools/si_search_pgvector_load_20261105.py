"""Load the Superindex search export into Postgres with pyarrow and psycopg COPY.

Byline: Claude Code · Opus 5.5 · 2026-11-05. Step 2b of si_search_pgvector_20261105.sql. Owner
2026-11-05 03:02 EST: load through a plain Python reader (pyarrow -> psycopg COPY), not pg_duckdb.

Usage (anywhere with pyarrow, numpy and psycopg 3, network access to casebible-pg):
    PGHOST=... PGPORT=5432 PGUSER=postgres PGPASSWORD=... PGDATABASE=casebible \
        python si_search_pgvector_load_20261105.py <export_dir> [load|verify]
Inputs: the three files written by si_search_pgvector_export_20261105.py in <export_dir>.
load: streams each file in record batches into its table (COPY; vectors in pgvector's binary
form, so no float is ever printed and re-parsed). Tables must exist and be empty.
verify: compares row counts with the Parquet and 20 random text vectors and 5 image vectors,
element by element, against the stored values. Exits non-zero on any mismatch.
Effects: writes the three si tables (load) or reads them (verify). Nothing else.
"""

from __future__ import annotations

import random
import struct
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import psycopg
import pyarrow.parquet as pq

CHUNK_TABLE = "si.si_chunk_text_20261015"
VECTOR_TABLE = "si.si_text_vector_nim_20261015"
IMAGE_TABLE = "si.si_image_vector_jina_v4_20261015"
CHUNK_COLUMNS = (
    "chunk_id", "document_id", "version_id", "artifact_id", "content_hash", "relative_path",
    "vault_key", "resolution", "filename", "document_type", "document_date", "title",
    "short_summary", "chunk_ordinal", "char_start", "char_end", "chunk_kind", "text",
    "indexed_at", "snapshot", "source_id", "sha1",
)
PG_EPOCH = datetime(2000, 1, 1, tzinfo=UTC)
COPY_HEADER = b"PGCOPY\n\xff\r\n\x00" + struct.pack("!ii", 0, 0)


def _text(value: str) -> bytes:
    data = value.encode("utf-8")
    return struct.pack("!i", len(data)) + data


def _timestamptz(value: datetime | None) -> bytes:
    if value is None:
        return struct.pack("!i", -1)
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    micros = (value - PG_EPOCH) // timedelta(microseconds=1)
    return struct.pack("!iq", 8, micros)


def _vector(values: np.ndarray) -> bytes:
    """pgvector binary: int16 dims, int16 unused, then big-endian float4 values."""
    body = struct.pack("!hh", values.shape[0], 0) + values.astype(">f4").tobytes()
    return struct.pack("!i", len(body)) + body


def load_chunks(conn: psycopg.Connection, path: Path) -> int:
    rows = 0
    with conn.cursor() as cur, cur.copy(
        f"COPY {CHUNK_TABLE} ({', '.join(CHUNK_COLUMNS)}) FROM STDIN"
    ) as copy:
        for batch in pq.ParquetFile(path).iter_batches(batch_size=5000, columns=list(CHUNK_COLUMNS)):
            for record in batch.to_pylist():
                copy.write_row([record[name] for name in CHUNK_COLUMNS])
                rows += 1
    return rows


def load_vectors(conn: psycopg.Connection, path: Path) -> int:
    rows = 0
    columns = ["content_hash", "model", "dimensions", "embedding", "embedded_at"]
    with conn.cursor() as cur, cur.copy(
        f"COPY {VECTOR_TABLE} ({', '.join(columns)}) FROM STDIN (FORMAT binary)"
    ) as copy:
        copy.write(COPY_HEADER)
        for batch in pq.ParquetFile(path).iter_batches(batch_size=2000, columns=columns):
            hashes = batch.column("content_hash").to_pylist()
            models = batch.column("model").to_pylist()
            dims = batch.column("dimensions").to_pylist()
            when = batch.column("embedded_at").to_pylist()
            flat = batch.column("embedding").values.to_numpy(zero_copy_only=False)
            matrix = flat.astype(np.float32).reshape(len(hashes), -1)
            if matrix.shape[1] != 2048:
                raise SystemExit(f"unexpected vector width {matrix.shape[1]}")
            out = bytearray()
            for i, digest in enumerate(hashes):
                out += struct.pack("!h", 5)
                out += _text(digest) + _text(models[i]) + struct.pack("!ii", 4, int(dims[i]))
                out += _vector(matrix[i]) + _timestamptz(when[i])
            copy.write(bytes(out))
            rows += len(hashes)
        copy.write(struct.pack("!h", -1))
    return rows


def load_images(conn: psycopg.Connection, path: Path) -> int:
    rows = 0
    columns = ["identity", "patch", "model", "embedding", "embedded_at"]
    with conn.cursor() as cur, cur.copy(
        f"COPY {IMAGE_TABLE} ({', '.join(columns)}) FROM STDIN (FORMAT binary)"
    ) as copy:
        copy.write(COPY_HEADER)
        table = pq.read_table(path, columns=columns)
        for record in table.to_pylist():
            values = np.asarray(record["embedding"], dtype=np.float32)
            copy.write(
                struct.pack("!h", 5)
                + _text(record["identity"])
                + struct.pack("!ii", 4, int(record["patch"]))
                + _text(record["model"])
                + _vector(values)
                + _timestamptz(record["embedded_at"])
            )
            rows += 1
        copy.write(struct.pack("!h", -1))
    return rows


def verify(conn: psycopg.Connection, out: Path) -> bool:
    ok = True
    for table, name in ((CHUNK_TABLE, "chunk_text"), (VECTOR_TABLE, "text_vector"),
                        (IMAGE_TABLE, "image_vector")):
        expected = pq.ParquetFile(out / f"{name}.parquet").metadata.num_rows
        actual = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        print(f"count {name}: parquet {expected} postgres {actual}", "OK" if expected == actual else "MISMATCH")
        ok &= expected == actual
    vectors = pq.read_table(out / "text_vector.parquet", columns=["content_hash", "embedding"])
    picks = random.Random(20261105).sample(range(vectors.num_rows), 20)
    for i in picks:
        digest = vectors.column("content_hash")[i].as_py()
        want = np.asarray(vectors.column("embedding")[i].as_py(), dtype=np.float32)
        got = conn.execute(
            f"SELECT embedding::float4[] FROM {VECTOR_TABLE} WHERE content_hash = %s", (digest,)
        ).fetchone()
        same = got is not None and np.array_equal(np.asarray(got[0], dtype=np.float32), want)
        ok &= same
        print(f"vector {digest[:16]}… {'OK' if same else 'MISMATCH'}")
    images = pq.read_table(out / "image_vector.parquet", columns=["identity", "patch", "embedding"])
    for i in random.Random(5).sample(range(images.num_rows), 5):
        ident, patch = images.column("identity")[i].as_py(), images.column("patch")[i].as_py()
        want = np.asarray(images.column("embedding")[i].as_py(), dtype=np.float32)
        got = conn.execute(
            f"SELECT embedding::float4[] FROM {IMAGE_TABLE} WHERE identity = %s AND patch = %s",
            (ident, patch),
        ).fetchone()
        same = got is not None and np.array_equal(np.asarray(got[0], dtype=np.float32), want)
        ok &= same
        print(f"image {ident[:16]}…/{patch} {'OK' if same else 'MISMATCH'}")
    return ok


def main() -> None:
    out = Path(sys.argv[1])
    action = sys.argv[2] if len(sys.argv) > 2 else "load"
    with psycopg.connect(autocommit=False) as conn:
        if action == "verify":
            if not verify(conn, out):
                raise SystemExit("verify FAILED")
            print("verify OK")
            return
        for table in (CHUNK_TABLE, VECTOR_TABLE, IMAGE_TABLE):
            if conn.execute(f"SELECT EXISTS (SELECT 1 FROM {table})").fetchone()[0]:
                raise SystemExit(f"{table} is not empty; refusing to load twice")
        for name, loader, table in (("chunk_text", load_chunks, CHUNK_TABLE),
                                    ("text_vector", load_vectors, VECTOR_TABLE),
                                    ("image_vector", load_images, IMAGE_TABLE)):
            started = time.monotonic()
            rows = loader(conn, out / f"{name}.parquet")
            conn.commit()
            print(f"{table}: {rows} rows in {time.monotonic() - started:.0f}s", flush=True)


if __name__ == "__main__":
    main()
