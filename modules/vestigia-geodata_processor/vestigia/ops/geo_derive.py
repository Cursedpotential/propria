"""Derive the stored geo fields and chain relations for one loaded Timeline source in SurrealDB.

Inputs: the ``timeline.duckdb`` from explode_timeline_duckdb.py and the sha256 of a source that
load_timeline_surreal.py has already inserted. Computes in DuckDB (America/Detroit):
Eastern display strings, date/weekday/hour, the overnight flag (geo_parameter:overnight_window
evaluated in Eastern, a change from t001 which used Google's attested offset), point gaps and
haversine steps, path first/last point times (``path_time_source``, as t004), path distances,
each path's activity (window overlap, else nearest within geo_parameter:path_anchor_tolerance_min),
and the chain: ``geo_next`` edges over the level-0 visits, activities and paths in time order,
``geo_within`` edges from nested visits to their level-0 parent. Speed is not computed (owner,
2026-11-05: wait for snap-to-road validation).
Outputs: ``UPDATE <record id> SET …`` and ``RELATE … -> geo_next:[sha, seq] -> …`` statements in
batches; VALUE fields (duration_s, duration_hm, distance_mi, step_mi, gap_hm) recompute on the
update. Prints read-back checks and exits non-zero when one fails.
Side effects: writes only the geo_* rows of that source; re-running overwrites the same values
and the same relation ids. Deletes nothing.
When to use: after load_timeline_surreal.py (which calls this for each source it loads), or on
its own to backfill: ``python ops/geo_derive.py <timeline.duckdb> --sha <sha256>``.

Byline: Claude Code · Fable 5.1 · 2026-11-05
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
from load_timeline_surreal import ENV_FILE, Surreal, dt, read_env, rid, s, src_id  # noqa: E402

TZ = "America/Detroit"
HAV = ("2*6371008.8*asin(sqrt(sin(radians({lat}-{plat})/2)^2 + cos(radians({plat}))*cos(radians({lat}))"
       "*sin(radians({lng}-{plng})/2)^2))")


def hav(lat, lng, plat, plng) -> str:
    return HAV.format(lat=lat, lng=lng, plat=plat, plng=plng)


def eastern_cols(start: str, end: str) -> str:
    """SQL select list of the Eastern display columns for a start/end pair (session tz = Eastern)."""
    return (f"strftime({start}, '%Y-%m-%d %H:%M') AS start_e, strftime({end}, '%Y-%m-%d %H:%M') AS end_e, "
            f"strftime({start}, '%Y-%m-%d') AS date_e, strftime({start}, '%A') AS weekday_e, "
            f"strftime({start}, '%H')::INT AS hour_e, "
            f"(strftime({start}, '%H:%M') >= $ow_start OR strftime({end}, '%H:%M') < $ow_end "
            f" OR strftime({end}, '%Y-%m-%d') > strftime({start}, '%Y-%m-%d')) AS overnight")


def run_batches(db: Surreal, stmts: list[str], batch: int, label: str) -> None:
    t0 = time.time()
    for i in range(0, len(stmts), batch):
        db.sql("\n".join(stmts[i:i + batch]))
    print(f"      {label:30} {len(stmts):>7} statements  {time.time() - t0:5.0f}s", flush=True)


def derive(db: Surreal, con: duckdb.DuckDBPyConnection, sha: str, source_file: str, batch: int = 300) -> int:
    """Compute and write every derived value for one source; return non-zero on a failed read-back."""
    con.execute(f"SET TimeZone = '{TZ}'")
    params = {r["id"].split(":")[1]: r["value"] for r in db.sql("SELECT id, value FROM geo_parameter;")[0]["result"]}
    ow = params["overnight_window"]
    tol = int(params["path_anchor_tolerance_min"]) * 60
    src = src_id(sha)
    f = source_file

    # ---- points: gaps, steps, eastern ------------------------------------------------------
    pts = con.execute(f"""
        SELECT segment_index, seq, time_utc, lat, lng,
               epoch(time_utc) - epoch(lag(time_utc) OVER w) AS gap_s,
               {hav('lat', 'lng', 'lag(lat) OVER w', 'lag(lng) OVER w')} AS step_m,
               strftime(time_utc, '%Y-%m-%d %H:%M') AS time_e
        FROM points WHERE source_file = ? WINDOW w AS (PARTITION BY segment_index ORDER BY seq)
        ORDER BY segment_index, seq""", [f]).fetchall()
    stmts = []
    for seg, seq, _t, _lat, _lng, gap, step, te in pts:
        stmts.append(f"UPDATE {rid('geo_point', sha, seg, seq)} SET gap_prev_s = {('NONE' if gap is None else int(gap))}, "
                     f"step_m = {('NONE' if step is None else round(step, 1))}, time_eastern = {s(te)};")
    run_batches(db, stmts, batch * 2, "geo_point")

    # ---- paths: times from points, distance, activity, eastern ------------------------------
    con.execute("SET VARIABLE ow_start = ?", [ow["start"]])
    con.execute("SET VARIABLE ow_end = ?", [ow["end"]])
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE d_path AS
        WITH st AS (
            SELECT segment_index, time_utc,
                   {hav('lat', 'lng', 'lag(lat) OVER w', 'lag(lng) OVER w')} AS step_m
            FROM points WHERE source_file = $f WINDOW w AS (PARTITION BY segment_index ORDER BY seq)),
        pp AS (
            SELECT segment_index, min(time_utc) AS fs, max(time_utc) AS ls, count(*) AS n,
                   count(DISTINCT time_utc) AS nt, sum(step_m) AS dist_m
            FROM st GROUP BY segment_index),
        cand AS (
            SELECT p.segment_index, a.segment_index AS a_seg, a.start_utc AS a_start, a.end_utc AS a_end,
                   greatest(0, epoch(least(p.ls, a.end_utc)) - epoch(greatest(p.fs, a.start_utc))) AS overlap,
                   (p.fs BETWEEN a.start_utc AND a.end_utc) OR (p.ls BETWEEN a.start_utc AND a.end_utc) AS inside,
                   least(abs(epoch(p.fs) - epoch(a.end_utc)), abs(epoch(a.start_utc) - epoch(p.ls))) AS dist_s
            FROM pp p JOIN activities a ON a.source_file = $f AND a.raw_type = 'activity'
               AND a.start_utc <= p.ls + INTERVAL ({tol}) SECOND AND a.end_utc >= p.fs - INTERVAL ({tol}) SECOND),
        best AS (
            SELECT *, CASE WHEN overlap > 0 OR inside THEN 'overlap' WHEN dist_s <= {tol} THEN 'nearest' END AS anchor,
                   row_number() OVER (PARTITION BY segment_index
                                      ORDER BY (overlap > 0 OR inside) DESC, overlap DESC, dist_s ASC) AS rn
            FROM cand)
        SELECT p.segment_index, tp.start_utc AS cs, tp.end_utc AS ce, p.fs, p.ls, p.n, p.nt, p.dist_m,
               CASE WHEN p.nt >= 2 THEN 'points_first_last' ELSE 'points_single' END AS pts_src,
               b.a_seg, b.a_start, coalesce(b.anchor, 'none') AS anchor,
               {eastern_cols('p.fs', 'p.ls').replace('$ow_start', 'getvariable(\'ow_start\')').replace('$ow_end', 'getvariable(\'ow_end\')')}
        FROM pp p LEFT JOIN best b ON b.segment_index = p.segment_index AND b.rn = 1 AND b.anchor IS NOT NULL
        JOIN timeline_paths tp ON tp.source_file = $f AND tp.segment_index = p.segment_index""",
        {"f": f})
    stmts = []
    for (seg, cs, ce, fs, ls, _n, _nt, dist_m, pts_src, a_seg, _a_start, anchor,
         se, ee, de, we, he, ov) in con.execute("SELECT * FROM d_path ORDER BY segment_index").fetchall():
        act = rid("geo_activity", sha, a_seg) if a_seg is not None else "NONE"
        stmts.append(f"UPDATE {rid('geo_path', sha, seg)} SET start_utc = {dt(fs)}, end_utc = {dt(ls)}, "
                     f"container_start_utc = {dt(cs)}, container_end_utc = {dt(ce)}, "
                     f"path_time_source = {s(pts_src)}, distance_m = {round(dist_m or 0.0, 1)}, activity = {act}, "
                     f"anchor = {s(anchor)}, start_eastern = {s(se)}, end_eastern = {s(ee)}, date_eastern = {s(de)}, "
                     f"weekday_eastern = {s(we)}, hour_eastern = {he}, overnight = {str(bool(ov)).lower()};")
    run_batches(db, stmts, batch, "geo_path")

    # ---- visits and activities: eastern + overnight -----------------------------------------
    for table, rec in (("visits", "geo_visit"), ("activities", "geo_activity")):
        rows = con.execute(f"""SELECT segment_index, {eastern_cols('start_utc', 'end_utc')
                                .replace('$ow_start', 'getvariable(\'ow_start\')').replace('$ow_end', 'getvariable(\'ow_end\')')}
                               FROM {table} WHERE source_file = ? ORDER BY segment_index""", [f]).fetchall()
        stmts = [f"UPDATE {rid(rec, sha, seg)} SET start_eastern = {s(se)}, end_eastern = {s(ee)}, date_eastern = {s(de)}, "
                 f"weekday_eastern = {s(we)}, hour_eastern = {he}, overnight = {str(bool(ov)).lower()};"
                 for seg, se, ee, de, we, he, ov in rows]
        run_batches(db, stmts, batch, rec)

    # ---- chain: level-0 visits, activities, paths in time order ------------------------------
    chain = con.execute("""
        WITH ev AS (
            SELECT 'geo_visit' AS t, segment_index AS seg, start_utc AS st, end_utc AS en, start_utc AS sort_ts, 0 AS rk
            FROM visits WHERE source_file = $f AND coalesce(hierarchy_level, 0) = 0
            UNION ALL
            SELECT 'geo_activity', segment_index, start_utc, end_utc, start_utc, 1
            FROM activities WHERE source_file = $f AND raw_type = 'activity'
            UNION ALL
            SELECT 'geo_path', segment_index, fs, ls, greatest(fs, coalesce(a_start, fs)), 2 FROM d_path),
        o AS (SELECT *, row_number() OVER (ORDER BY sort_ts, rk, seg) - 1 AS seq,
                     lead(t) OVER (ORDER BY sort_ts, rk, seg) AS nt, lead(seg) OVER (ORDER BY sort_ts, rk, seg) AS nseg,
                     lead(st) OVER (ORDER BY sort_ts, rk, seg) AS nst FROM ev)
        SELECT t, seg, seq, nt, nseg, epoch(nst) - epoch(en) FROM o WHERE nt IS NOT NULL ORDER BY seq""",
        {"f": f}).fetchall()
    stmts = [f"RELATE {rid(t, sha, seg)} -> geo_next:[{s(sha)}, {seq}] -> {rid(nt, sha, nseg)} "
             f"SET source = {src}, seq = {seq}, gap_s = {int(gap)};" for t, seg, seq, nt, nseg, gap in chain]
    run_batches(db, stmts, batch, "geo_next")

    within = con.execute("""
        SELECT c.segment_index, p.segment_index FROM visits c JOIN visits p
          ON p.source_file = c.source_file AND coalesce(p.hierarchy_level, 0) = 0
         AND p.start_utc <= c.start_utc AND p.end_utc >= c.end_utc
        WHERE c.source_file = ? AND c.hierarchy_level > 0
        QUALIFY row_number() OVER (PARTITION BY c.segment_index ORDER BY p.start_utc DESC) = 1""", [f]).fetchall()
    stmts = [f"RELATE {rid('geo_visit', sha, c)} -> geo_within:[{s(sha)}, {c}] -> {rid('geo_visit', sha, p)} "
             f"SET source = {src};" for c, p in within]
    run_batches(db, stmts, batch, "geo_within")

    # ---- read back ----------------------------------------------------------------------------
    n_level0 = con.execute("SELECT count(*) FROM visits WHERE source_file = ? AND coalesce(hierarchy_level,0) = 0", [f]).fetchone()[0]
    n_act = con.execute("SELECT count(*) FROM activities WHERE source_file = ? AND raw_type = 'activity'", [f]).fetchone()[0]
    n_path = con.execute("SELECT count(*) FROM d_path").fetchone()[0]
    expect_edges = n_level0 + n_act + n_path - 1
    r = db.sql(f"""
        SELECT count() FROM geo_next WHERE source = {src} GROUP ALL;
        SELECT count() FROM geo_within WHERE source = {src} GROUP ALL;
        SELECT count() FROM geo_path WHERE source = {src} AND path_time_source = NONE GROUP ALL;
        SELECT count() FROM geo_path WHERE source = {src} AND anchor = 'none' GROUP ALL;
        SELECT count() FROM geo_visit WHERE source = {src} AND start_eastern = NONE GROUP ALL;
        SELECT count() FROM geo_point WHERE source = {src} AND time_eastern = NONE GROUP ALL;
        SELECT count() FROM geo_path WHERE source = {src} AND duration_hm = NONE GROUP ALL;""")
    got = [(x["result"][0]["count"] if x["result"] else 0) for x in r]
    checks = [("geo_next edges", got[0], expect_edges), ("geo_within edges", got[1], len(within)),
              ("paths without path_time_source", got[2], 0), ("visits without eastern", got[4], 0),
              ("points without eastern", got[5], 0), ("paths without duration_hm", got[6], 0)]
    ok = True
    for name, g, e in checks:
        flag = "ok  " if g == e else "FAIL"
        ok &= g == e
        print(f"      {flag} {name:32} surreal {g:>7}  expected {e:>7}")
    print(f"      info paths with no activity (anchor none): {got[3]} of {n_path}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    """CLI: derive for one source sha in an existing DuckDB explode."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("duckdb_file", type=Path)
    ap.add_argument("--sha", required=True)
    ap.add_argument("--batch", type=int, default=300)
    a = ap.parse_args(argv)
    e = read_env(ENV_FILE)
    db = Surreal(e["VESTIGIA_SURREAL_URL"], e["VESTIGIA_SURREAL_USER"], e["VESTIGIA_SURREAL_PASS"],
                 e["VESTIGIA_SURREAL_NS"], e["VESTIGIA_SURREAL_DB"], e.get("VESTIGIA_SURREAL_AUTH", "root"))
    con = duckdb.connect(str(a.duckdb_file), read_only=True)
    f = con.execute("SELECT min(source_file) FROM sources WHERE source_sha256 = ?", [a.sha]).fetchone()[0]
    if not f:
        sys.exit(f"sha {a.sha} not in {a.duckdb_file}")
    print(f"derive {f} sha256 {a.sha[:12]}…")
    return derive(db, con, a.sha, f, a.batch)


if __name__ == "__main__":
    raise SystemExit(main())
