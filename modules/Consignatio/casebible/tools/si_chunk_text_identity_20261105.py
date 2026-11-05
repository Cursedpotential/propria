"""Add the CaseBible source identity (source_id, sha1) to si.si_chunk_text_20261015.

Byline: Claude Code · Opus 5.5 · 2026-11-05. The Workbench retrieval composition only accepts a
hit whose citation names its source (source_id) and version; the first load of the Postgres
search tables did not carry source_id and sha1. Both come from the same chunk Parquet the table was
loaded from; nothing is derived or guessed.

Runs inside the Superindex container (DuckDB, pyarrow and the lake), with psycopg 3 on PYTHONPATH:
    PGHOST=casebible-pg PGUSER=... PGPASSWORD=... PGDATABASE=casebible \
        python si_chunk_text_identity_20261105.py
Effects: ALTER TABLE ... ADD COLUMN IF NOT EXISTS source_id, sha1 (additive); COPY of
(chunk_id, source_id, sha1) into a temp table; one UPDATE joined on chunk_id. Prints counts.
"""

from __future__ import annotations

import duckdb
import psycopg

CHUNKS = "/var/lib/superindex/output/si_datasets/chunks/*.parquet"
TABLE = "si.si_chunk_text_20261015"


def main() -> None:
    con = duckdb.connect()
    con.execute("SET threads=2")
    rows = con.execute(
        f"SELECT chunk_id, source_id, sha1 FROM read_parquet('{CHUNKS}', union_by_name = true)"
    ).fetchall()
    con.close()
    print("parquet rows", len(rows))
    with psycopg.connect() as conn:
        conn.execute(f"ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS source_id text")
        conn.execute(f"ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS sha1 text")
        conn.execute("CREATE TEMP TABLE ident (chunk_id text PRIMARY KEY, source_id text, sha1 text)")
        with conn.cursor() as cur, cur.copy("COPY ident (chunk_id, source_id, sha1) FROM STDIN") as copy:
            for row in rows:
                copy.write_row(row)
        updated = conn.execute(
            f"UPDATE {TABLE} t SET source_id = i.source_id, sha1 = i.sha1 "
            "FROM ident i WHERE i.chunk_id = t.chunk_id"
        ).rowcount
        conn.commit()
        print("updated", updated)
        print(conn.execute(
            f"SELECT count(*), count(source_id), count(sha1), count(DISTINCT source_id) FROM {TABLE}"
        ).fetchone())


if __name__ == "__main__":
    main()
