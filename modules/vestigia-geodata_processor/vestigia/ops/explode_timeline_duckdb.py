"""Explode Google Timeline exports (semanticSegments) into DuckDB tables and Parquet with DuckDB.

Inputs: one or more Timeline JSON files (new on-device export format: top-level
``semanticSegments``), each loaded as its own source with its sha256 on every row.
Outputs: ``<out>/timeline.duckdb`` holding ``sources``, ``raw_segments``, ``visits``,
``activities`` (``timelineMemory`` trips folded in, ``raw_type`` keeps the truth),
``timeline_paths``, ``points`` (one row per path point, order kept) and ``exceptions``
(segments that did not route, with the raw JSON and a reason); one Parquet per table.
Side effects: creates ``<out>``; overwrites the database and Parquet files there; reads the
inputs only. Prints a per-source reconciliation (segments routed vs raw, points vs raw).
When to use: a local, database-free look at an export (DuckDB only); ``ingest_export.py``
is the PostgreSQL ``raw`` ingest and ``t001_p1_explode_v1.sql`` the governed explode.

Usage:
    python ops/explode_timeline_duckdb.py --out <dir> <file.json> [<file.json> ...]

Byline: Claude Code · Fable 5.1 · 2026-11-05
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb

SQL_TEMPLATE = Path(__file__).with_suffix(".sql")

RECONCILE = """
SELECT r.source_file,
       count(*)                                         AS raw_segments,
       (SELECT count(*) FROM visits v WHERE v.source_file = r.source_file)
     + (SELECT count(*) FROM activities a WHERE a.source_file = r.source_file)
     + (SELECT count(*) FROM timeline_paths t WHERE t.source_file = r.source_file)
     + (SELECT count(*) FROM exceptions e WHERE e.source_file = r.source_file) AS routed_rows,
       (SELECT coalesce(sum(json_array_length(seg -> 'timelinePath')), 0)
          FROM raw_segments x WHERE x.source_file = r.source_file)             AS raw_points,
       (SELECT count(*) FROM points p WHERE p.source_file = r.source_file)      AS point_rows,
       (SELECT count(*) FROM visits v WHERE v.source_file = r.source_file)      AS visits,
       (SELECT count(*) FROM activities a WHERE a.source_file = r.source_file AND a.raw_type = 'activity') AS activities,
       (SELECT count(*) FROM activities a WHERE a.source_file = r.source_file AND a.raw_type = 'timelineMemory') AS memory_trips,
       (SELECT count(*) FROM timeline_paths t WHERE t.source_file = r.source_file) AS path_segments,
       (SELECT count(*) FROM exceptions e WHERE e.source_file = r.source_file)  AS exceptions,
       min(r.seg ->> 'startTime') AS first_start, max(r.seg ->> 'endTime') AS last_end
FROM raw_segments r GROUP BY 1 ORDER BY 1
"""


def sql_path(p: Path) -> str:
    """Return a forward-slash absolute path, quoted for a DuckDB string literal."""
    return "'" + str(p.resolve()).replace("\\", "/").replace("'", "''") + "'"


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, run the SQL template, print the reconciliation; non-zero if it fails."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--out", required=True, type=Path, help="output directory (created)")
    ap.add_argument("inputs", nargs="+", type=Path, help="Timeline JSON files")
    args = ap.parse_args(argv)

    missing = [p for p in args.inputs if not p.is_file()]
    if missing:
        sys.exit(f"missing input(s): {', '.join(map(str, missing))}")
    args.out.mkdir(parents=True, exist_ok=True)

    sql = SQL_TEMPLATE.read_text(encoding="utf-8")
    sql = sql.replace("{INPUT_FILES}", "[" + ", ".join(sql_path(p) for p in args.inputs) + "]")
    sql = sql.replace("{OUT_DIR}", sql_path(args.out).strip("'"))

    db = args.out / "timeline.duckdb"
    if db.exists():
        db.unlink()
    con = duckdb.connect(str(db))
    try:
        con.execute(sql)
        print(con.sql("SELECT source_file, source_bytes, source_sha256 FROM sources ORDER BY 1"))
        recon = con.sql(RECONCILE)
        print(recon)
        bad = [
            r for r in recon.fetchall()
            if r[1] != r[2] or r[3] != r[4]
        ]
        if bad:
            print("RECONCILIATION FAILED for:", [r[0] for r in bad], file=sys.stderr)
            return 1
        print(con.sql("SELECT source_file, segment_index, reason FROM exceptions ORDER BY 1, 2"))
    finally:
        con.close()
    print(f"database: {db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
