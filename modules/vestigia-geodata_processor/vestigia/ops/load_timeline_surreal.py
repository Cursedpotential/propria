"""Load the DuckDB timeline tables (from explode_timeline_duckdb.py) into SurrealDB, then build the derived tables.

Inputs: the ``timeline.duckdb`` an explode run produced (tables sources, visits, activities,
timeline_paths, points, exceptions). Target: the SurrealDB named in
``~/.secrets/vestigia-surreal.env`` (``VESTIGIA_SURREAL_URL``, ``_USER``, ``_PASS``, ``_NS``,
``_DB``, optional ``_AUTH`` = root | ns | db): surreal-analysis (SurrealDB 4.0.1,
ws://100.91.190.107:8479), NS ``analysis`` DB ``geo`` (owner, 2026-11-09, option C).
Outputs: one ``geo_source`` per distinct file sha256 and its RAW ``geo_visit`` / ``geo_activity`` /
``geo_path`` / ``geo_point`` / ``geo_exception`` rows (source values only; owner 2026-11-09: keep
enrichments separate from raw data tables), then ``fn::geo_build`` builds every derived table,
relation and review flag inside the database. Prints DuckDB counts beside what Surreal reads back
and the build summary; exits non-zero when a count differs.
Side effects: applies ``db/surreal/0001``-``0003`` (IF NOT EXISTS; functions OVERWRITE), inserts in
batches of ``--batch``. A sha256 already in ``geo_source`` is not re-inserted (``--rebuild`` re-runs
fn::geo_build on it). ``--bootstrap-user`` once defines the database-level user from the server's
root credential file (``~/.secrets/surreal-analysis.env``) and writes the vestigia env file; nothing
secret is printed.
When to use: after ``explode_timeline_duckdb.py``; ``ingest_export.py`` is the PostgreSQL ingest.

Usage:
    python ops/load_timeline_surreal.py --only "K- Timeline.json" --subject "Katrina Kinzel" <timeline.duckdb>
    python ops/load_timeline_surreal.py --bootstrap-user
    python ops/load_timeline_surreal.py --rebuild <timeline.duckdb>

Owner, 2026-11-05: when several files are the same export, load only the best one (the complete,
unedited file); ``--only`` names it.

Byline: Claude Code · Fable 5.1 · 2026-11-05; 4.0 server, raw/derived split and in-database build
Claude Code · Opus 5.5 · 2026-11-09
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import secrets
import sys
import time
import urllib.error
import urllib.request
from datetime import timezone
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
SCHEMAS = [HERE.parent / "db" / "surreal" / n for n in
           ("0001_geo_timeline.surql", "0002_geo_derived.surql", "0003_geo_review.surql")]
ENV_FILE = Path.home() / ".secrets" / "vestigia-surreal.env"
ROOT_ENV = Path.home() / ".secrets" / "surreal-analysis.env"
LOADER = "vestigia/ops/load_timeline_surreal.py"
KV = re.compile(r'^\s*([A-Z_]+)\s*=\s*"?(.+?)"?\s*$')


def read_env(path: Path) -> dict[str, str]:
    """Parse KEY=value lines with a regex; never source the file."""
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = KV.match(line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


class Surreal:
    """Minimal HTTP /sql client: stateless calls, headers carry namespace and database."""

    def __init__(self, url: str, user: str, password: str, ns: str, db: str, auth: str = "root",
                 timeout: int = 1800):
        self.url = re.sub(r"^wss?://", lambda m: "https://" if m.group(0) == "wss://" else "http://", url).rstrip("/")
        self.auth = "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()
        self.ns, self.db, self.level, self.timeout = ns, db, auth, timeout

    def sql(self, text: str) -> list[dict]:
        """POST SurrealQL; raise on HTTP or statement error; return the per-statement results."""
        req = urllib.request.Request(self.url + "/sql", data=text.encode("utf-8"), method="POST")
        req.add_header("Accept", "application/json")
        req.add_header("Authorization", self.auth)
        req.add_header("Surreal-NS", self.ns)
        req.add_header("Surreal-DB", self.db)
        if self.level in ("ns", "db"):
            req.add_header("Surreal-Auth-NS", self.ns)
        if self.level == "db":
            req.add_header("Surreal-Auth-DB", self.db)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                results = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            raise SystemExit(f"HTTP {e.code} from {self.url}/sql: {e.read()[:400]!r}") from e
        for r in results:
            if r.get("status") != "OK":
                raise SystemExit(f"SurrealQL error: {r.get('result')!s:.600}")
        return results


# ----------------------------------------------------------------------------- literal builders
def s(v) -> str:
    """SurrealQL string literal (JSON-escaped)."""
    return json.dumps(v, ensure_ascii=False)


def dt(v) -> str:
    """SurrealQL datetime literal in UTC from a tz-aware datetime (NONE when null)."""
    if v is None:
        return "NONE"
    return "d" + s(v.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))


def num(v) -> str:
    return "NONE" if v is None else repr(float(v)) if isinstance(v, float) else str(v)


def pt(lng, lat) -> str:
    """Point literal, GeoJSON order (longitude, latitude)."""
    return "NONE" if lng is None or lat is None else f"({lng!r}, {lat!r})"


def obj(raw) -> str:
    """Object literal from the DuckDB JSON column (string) — JSON is valid SurrealQL."""
    return json.dumps(json.loads(raw) if isinstance(raw, str) else raw, ensure_ascii=False)


def src_id(sha: str) -> str:
    return f"geo_source:⟨{sha}⟩"


def rid(table: str, sha: str, *parts) -> str:
    return f"{table}:[{s(sha)}, " + ", ".join(str(p) for p in parts) + "]"


# ----------------------------------------------------------------------------- row -> raw record
def visit_row(sha, r) -> str:
    (seg, start_utc, end_utc, so, eo, hl, vp, place_id, stype, pp, lat, lng, raw) = r
    return (f"{{ id: {rid('geo_visit', sha, seg)}, source: {src_id(sha)}, segment_index: {seg}, "
            f"start_utc: {dt(start_utc)}, end_utc: {dt(end_utc)}, start_offset_min: {num(so)}, "
            f"end_offset_min: {num(eo)}, hierarchy_level: {num(hl)}, visit_probability: {num(vp)}, "
            f"place_id: {s(place_id) if place_id else 'NONE'}, semantic_type: {s(stype) if stype else 'NONE'}, "
            f"place_probability: {num(pp)}, location: {pt(lng, lat)}, raw: {obj(raw)} }}")


def activity_row(sha, r) -> str:
    (seg, raw_type, start_utc, end_utc, so, eo, atype, ap, dist, slat, slng, elat, elng, tkm, tdest, raw) = r
    dests = "NONE"
    if tdest:
        ids = [d.get("identifier", {}).get("placeId") for d in json.loads(tdest)]
        dests = s([i for i in ids if i])
    return (f"{{ id: {rid('geo_activity', sha, seg)}, source: {src_id(sha)}, segment_index: {seg}, "
            f"raw_type: {s(raw_type)}, start_utc: {dt(start_utc)}, end_utc: {dt(end_utc)}, "
            f"start_offset_min: {num(so)}, end_offset_min: {num(eo)}, "
            f"activity_type: {s(atype) if atype else 'NONE'}, activity_probability: {num(ap)}, "
            f"distance_meters: {num(dist)}, start_location: {pt(slng, slat)}, end_location: {pt(elng, elat)}, "
            f"trip_distance_from_origin_km: {num(tkm)}, trip_destination_place_ids: {dests}, raw: {obj(raw)} }}")


def path_row(sha, r) -> str:
    """Raw path: Google's own startTime/endTime (the container window) and its points as a line."""
    (seg, start_utc, end_utc, n, coords) = r
    line = "NONE"
    if coords and len(coords) >= 2:
        line = "{ type: 'LineString', coordinates: " + json.dumps([[c[0], c[1]] for c in coords]) + " }"
    return (f"{{ id: {rid('geo_path', sha, seg)}, source: {src_id(sha)}, segment_index: {seg}, "
            f"start_utc: {dt(start_utc)}, end_utc: {dt(end_utc)}, point_count: {n}, line: {line} }}")


def point_row(sha, r) -> str:
    (seg, seq, time_utc, lat, lng) = r
    return (f"{{ id: {rid('geo_point', sha, seg, seq)}, source: {src_id(sha)}, path: {rid('geo_path', sha, seg)}, "
            f"segment_index: {seg}, seq: {seq}, time_utc: {dt(time_utc)}, location: {pt(lng, lat)} }}")


def exception_row(sha, r) -> str:
    (seg, reason, raw) = r
    return (f"{{ id: {rid('geo_exception', sha, seg)}, source: {src_id(sha)}, segment_index: {seg}, "
            f"reason: {s(reason)}, raw: {obj(raw)} }}")


# ----------------------------------------------------------------------------- load
def insert_batches(db: Surreal, table: str, rows: list[str], batch: int) -> int:
    for i in range(0, len(rows), batch):
        db.sql(f"INSERT INTO {table} [\n" + ",\n".join(rows[i:i + batch]) + "\n];")
    return len(rows)


BUILD_STEPS = ["geo_build_index", "geo_build_visits", "geo_build_activities", "geo_build_points", "geo_build_paths",
               "geo_build_within", "geo_build_chain", "geo_review_paths", "geo_review_activities", "geo_review_gaps"]


def build(db: Surreal, sha: str) -> dict:
    """Run the fn::geo_build steps for one source inside the database, one call (one transaction) per step."""
    out = {}
    for step in BUILD_STEPS:
        t = time.time()
        out[step] = db.sql(f"RETURN fn::{step}({src_id(sha)});")[0]["result"]
        print(f"      fn::{step:24} {time.time() - t:6.0f}s  {json.dumps(out[step], default=str)[:200]}", flush=True)
    return out


def load(db: Surreal, duck: Path, batch: int, only: set[str] | None = None, subject: str | None = None,
         rebuild: bool = False) -> int:
    """Load the distinct sources in the DuckDB file (all, or those named in ``only``) and build their derived data."""
    for p in SCHEMAS:
        db.sql(p.read_text(encoding="utf-8"))
    con = duckdb.connect(str(duck), read_only=True)
    sources = con.execute(
        "SELECT source_sha256, list(source_file ORDER BY source_file), max(source_bytes) "
        "FROM sources GROUP BY 1 ORDER BY 1").fetchall()
    failed = 0
    for sha, names, nbytes in sources:
        if only and not any(n in only for n in names):
            print(f"skip  {names}: not in --only")
            continue
        f = names[0]  # one representative file; identical bytes, identical rows
        present = db.sql(f"SELECT count() FROM geo_source WHERE sha256 = {s(sha)} GROUP ALL;")[0]["result"]
        if present and present[0].get("count", 0) > 0:
            if rebuild:
                print(f"rebuild {names}: sha256 {sha[:12]}…")
                build(db, sha)
            else:
                print(f"skip  {names}: sha256 {sha[:12]}… already loaded (--rebuild re-runs fn::geo_build)")
            continue
        seg_n, pts, first, last = con.execute(
            "SELECT count(*), coalesce(sum(json_array_length(seg->'timelinePath')),0), "
            "min(try_cast(seg->>'startTime' AS TIMESTAMPTZ)), max(try_cast(seg->>'endTime' AS TIMESTAMPTZ)) "
            "FROM raw_segments WHERE source_file = ?", [f]).fetchone()
        db.sql(f"CREATE {src_id(sha)} SET sha256 = {s(sha)}, file_names = {s(list(names))}, bytes = {nbytes}, "
               f"segment_count = {seg_n}, point_count = {int(pts)}, first_start = {dt(first)}, "
               f"last_end = {dt(last)}, loader = {s(LOADER)}, subject = {s(subject) if subject else 'NONE'};")
        expected = {}
        expected["geo_visit"] = insert_batches(db, "geo_visit", [visit_row(sha, r) for r in con.execute(
            "SELECT segment_index, start_utc, end_utc, start_offset_min, end_offset_min, hierarchy_level, "
            "visit_probability, place_id, semantic_type, place_probability, lat, lng, raw "
            "FROM visits WHERE source_file = ? ORDER BY segment_index", [f]).fetchall()], batch)
        expected["geo_activity"] = insert_batches(db, "geo_activity", [activity_row(sha, r) for r in con.execute(
            "SELECT segment_index, raw_type, start_utc, end_utc, start_offset_min, end_offset_min, activity_type, "
            "activity_probability, distance_meters, start_lat, start_lng, end_lat, end_lng, "
            "trip_distance_from_origin_km, trip_destinations_json, raw "
            "FROM activities WHERE source_file = ? ORDER BY segment_index", [f]).fetchall()], batch)
        expected["geo_path"] = insert_batches(db, "geo_path", [path_row(sha, r) for r in con.execute(
            "SELECT t.segment_index, t.start_utc, t.end_utc, t.point_count, "
            "(SELECT list([p.lng, p.lat] ORDER BY p.seq) FROM points p "
            " WHERE p.source_file = t.source_file AND p.segment_index = t.segment_index) "
            "FROM timeline_paths t WHERE t.source_file = ? ORDER BY t.segment_index", [f]).fetchall()], batch)
        expected["geo_point"] = insert_batches(db, "geo_point", [point_row(sha, r) for r in con.execute(
            "SELECT segment_index, seq, time_utc, lat, lng FROM points WHERE source_file = ? "
            "ORDER BY segment_index, seq", [f]).fetchall()], batch * 3)
        expected["geo_exception"] = insert_batches(db, "geo_exception", [exception_row(sha, r) for r in con.execute(
            "SELECT segment_index, reason, raw FROM exceptions WHERE source_file = ? ORDER BY segment_index",
            [f]).fetchall()], batch)
        q = " ".join(f"SELECT count() FROM {t} WHERE source = {src_id(sha)} GROUP ALL;" for t in expected)
        got = {t: (r["result"][0]["count"] if r["result"] else 0) for t, r in zip(expected, db.sql(q))}
        ok = got == expected
        failed += 0 if ok else 1
        print(f"{'ok   ' if ok else 'FAIL '} {names} sha256 {sha[:12]}…")
        for t in expected:
            print(f"      {t:14} duckdb {expected[t]:>7}  surreal {got[t]:>7}")
        if ok:
            build(db, sha)
    con.close()
    return 1 if failed else 0


# ----------------------------------------------------------------------------- bootstrap
def bootstrap_user(ns: str, db_name: str) -> None:
    """Define the vestigia_geo database-level OWNER user on surreal-analysis and write its env file (values never printed)."""
    r = read_env(ROOT_ENV)
    url = r["SURREAL_ANALYSIS_URL_DIRECT"]
    root = Surreal(url, r["SURREAL_ANALYSIS_USER"], r["SURREAL_ANALYSIS_PASS"], ns, db_name)
    root.sql(f"DEFINE NAMESPACE IF NOT EXISTS {ns}; USE NS {ns}; DEFINE DATABASE IF NOT EXISTS {db_name};")
    user, password = "vestigia_geo", secrets.token_urlsafe(32)
    root.sql(f"DEFINE USER OVERWRITE {user} ON DATABASE PASSWORD {s(password)} ROLES OWNER;")
    ENV_FILE.parent.mkdir(parents=True, exist_ok=True)
    ENV_FILE.write_text(
        f"# Vestigia loader credential for surreal-analysis NS {ns} DB {db_name}; written by {LOADER}\n"
        f"VESTIGIA_SURREAL_URL={url}\nVESTIGIA_SURREAL_USER={user}\n"
        f"VESTIGIA_SURREAL_PASS={password}\nVESTIGIA_SURREAL_NS={ns}\nVESTIGIA_SURREAL_DB={db_name}\n"
        f"VESTIGIA_SURREAL_AUTH=db\n", encoding="utf-8")
    print(f"defined user {user} ON DATABASE {ns}/{db_name}; env written to {ENV_FILE}")


def main(argv: list[str] | None = None) -> int:
    """CLI entry: --bootstrap-user once, then load (or --rebuild) a DuckDB file."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("duckdb_file", nargs="?", type=Path, help="timeline.duckdb from explode_timeline_duckdb.py")
    ap.add_argument("--batch", type=int, default=300)
    ap.add_argument("--bootstrap-user", action="store_true",
                    help="define the vestigia_geo database user with the surreal-analysis root credential")
    ap.add_argument("--ns", default="analysis")
    ap.add_argument("--db", default="geo")
    ap.add_argument("--only", action="append", metavar="FILE_NAME",
                    help="load only sources whose file name is listed (repeatable); default: all")
    ap.add_argument("--subject", help="whose device/account the export is; written to geo_source.subject")
    ap.add_argument("--rebuild", action="store_true", help="re-run fn::geo_build on sources already loaded")
    args = ap.parse_args(argv)
    if args.bootstrap_user:
        bootstrap_user(args.ns, args.db)
        if not args.duckdb_file:
            return 0
    if not args.duckdb_file or not args.duckdb_file.is_file():
        sys.exit("duckdb file missing")
    e = read_env(ENV_FILE)
    db = Surreal(e["VESTIGIA_SURREAL_URL"], e["VESTIGIA_SURREAL_USER"], e["VESTIGIA_SURREAL_PASS"],
                 e.get("VESTIGIA_SURREAL_NS", args.ns), e.get("VESTIGIA_SURREAL_DB", args.db),
                 e.get("VESTIGIA_SURREAL_AUTH", "root"))
    return load(db, args.duckdb_file, args.batch, set(args.only) if args.only else None, args.subject,
                rebuild=args.rebuild)


if __name__ == "__main__":
    raise SystemExit(main())
