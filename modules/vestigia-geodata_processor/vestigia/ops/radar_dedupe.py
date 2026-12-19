"""Dedupe the geocode cache: keep one geo_radar row per distinct answer, move the repeats to geo_radar_dup.

Byline: Claude Code · Fable 5.2 · 2026-11-10

Inputs: SURREAL_URL (default http://100.91.190.107:8479/sql), SURREAL_USER, SURREAL_PASS in the environment;
        --execute to apply (without it the plan is only printed).
Outputs: the plan and, with --execute, read-back counts on stdout.
Side effects (only with --execute): creates geo_radar_dup rows, re-points every link that named a moved row to the
        kept row with the same answer, removes the moved rows from geo_radar, sets geo_radar.request_real.
        Nothing is deleted outright: each moved row is stored whole in geo_radar_dup.row. Needs 0023 applied first.
Pick this over a hand-run DELETE whenever geo_radar gains repeated answers (after loading an old cache or new calls).

Same answer = equal returned point (6 decimals), formatted address, place label and layer (owner-approved 2026-11-10).
Then one row per 4-decimal request key. The row kept is the highest-fidelity one (owner 2026-11-10 21:49): a real
request coordinate, then place over address over postal code, then the most precise request, then the nearest answer.
"""
from __future__ import annotations

import argparse
import base64
import collections
import json
import math
import os
import sys
import urllib.request

URL = os.environ["SURREAL_URL"]
NS = os.environ["SURREAL_NS"]
DB = os.environ["SURREAL_DB"]
AUTH = base64.b64encode(f"{os.environ['SURREAL_USER']}:{os.environ['SURREAL_PASS']}".encode()).decode()


def sql(q: str) -> list:
    """Run SurrealQL in configured SURREAL_NS/SURREAL_DB and return the per-statement results; raises on any error."""
    req = urllib.request.Request(URL, data=q.encode(), headers={
        "Authorization": f"Basic {AUTH}", "surreal-ns": NS, "surreal-db": DB, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        out = json.load(r)
    for x in out:
        if x.get("status") != "OK":
            raise RuntimeError(f"statement failed: {str(x.get('result'))[:500]}")
    return [x.get("result") for x in out]


def dist(a, b) -> float:
    """Metres between two [lng, lat] pairs (haversine)."""
    la1, lo1, la2, lo2 = map(math.radians, (a[1], a[0], b[1], b[0]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def src(r) -> str:
    """Which load a row came from: locations.db, tonight (API calls) or legacy-json."""
    s = r["source_file"]
    return "locations.db" if "locations.db" in s else "tonight" if s.startswith("radar-api") else "legacy-json"


def real(r) -> bool:
    """True when the stored request is a coordinate that was sent."""
    if src(r) == "tonight":
        return True
    if src(r) == "legacy-json":
        return False
    return dist(r["c"], r["r"]) >= 0.5


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--execute", action="store_true")
    args = ap.parse_args()

    rows = sql("SELECT id, request.coordinates AS c, result.coordinates AS r, source_file, layer, formatted_address, place_label FROM geo_radar;")[0]
    used = {x["radar"]: x["n"] for x in sql("SELECT out AS radar, count() AS n FROM geo_radar_match GROUP BY out;")[0]}
    layer_rank = {"place": 0, "address": 1, "postalCode": 2}

    def decimals(r) -> int:
        return max(len(repr(float(x)).split(".")[1]) for x in r["c"])

    def fidelity(r):
        """Sort key, best first: a real request, the finest layer, the most precise request, the nearest answer."""
        return (0 if real(r) else 1, layer_rank.get(r.get("layer"), 3), -decimals(r), dist(r["c"], r["r"]), -used.get(r["id"], 0), r["id"])

    # Pass 1: one row per distinct answer.
    groups = collections.defaultdict(list)
    for r in rows:
        groups[(round(r["r"][1], 6), round(r["r"][0], 6), r.get("formatted_address"), r.get("place_label"), r.get("layer"))].append(r)
    keep_of = {}
    for g in groups.values():
        g.sort(key=fidelity)
        for d in g[1:]:
            keep_of[d["id"]] = (g[0], "same_answer")
    # Pass 2: one row per 4-decimal request key, among the rows that are left and have a real request.
    keys = collections.defaultdict(list)
    for r in rows:
        if r["id"] not in keep_of and real(r):
            keys[(round(r["c"][1], 4), round(r["c"][0], 4))].append(r)
    for g in keys.values():
        g.sort(key=fidelity)
        for d in g[1:]:
            keep_of[d["id"]] = (g[0], "same_key")
    by_id = {r["id"]: r for r in rows}

    def final(k):
        while k["id"] in keep_of:
            k = keep_of[k["id"]][0]
        return k

    pairs = [(by_id[i], final(k), why) for i, (k, why) in keep_of.items()]
    print(f"rows {len(rows)}  distinct answers {len(groups)}  to move {len(pairs)}  to keep {len(rows) - len(pairs)}")
    print("  moved by reason:", dict(collections.Counter(w for _, _, w in pairs)), " by source:", dict(collections.Counter(src(d) for d, _, _ in pairs)))
    stay = [r for r in rows if r["id"] not in keep_of]
    print("  kept by source:", dict(collections.Counter(src(r) for r in stay)), " by layer:", dict(collections.Counter(r.get("layer") for r in stay)))
    print("  kept rows with no real request (answer only):", dict(collections.Counter(src(r) for r in stay if not real(r))))
    print("  4-decimal keys still holding more than one kept row:", sum(1 for v in collections.Counter((round(r["c"][1], 4), round(r["c"][0], 4)) for r in stay if real(r)).values() if v > 1))
    print("  moved rows a visit match points at:", sum(1 for d, _, _ in pairs if used.get(d["id"], 0)))
    if not args.execute:
        return 0

    for i in range(0, len(pairs), 250):
        lit = ", ".join(f"{{ d: {d['id']}, k: {k['id']}, w: '{w}' }}" for d, k, w in pairs[i:i + 250])
        sql("BEGIN; FOR $p IN [" + lit + "] { LET $r = (SELECT * FROM ONLY $p.d); IF $r != NONE { "
            "UPSERT type::record('geo_radar_dup', record::id($p.d)) SET row = $r, request = $r.request, call_id = $r.call_id, "
            "source_file = $r.source_file, dup_of = $p.k, reason = $p.w; }; }; COMMIT;")
    chk = sql("SELECT count() AS n FROM geo_radar_dup GROUP ALL; "
              "SELECT count() AS n FROM geo_radar_dup WHERE dup_of.id = NONE GROUP ALL; "
              "SELECT count() AS n FROM geo_radar_dup WHERE type::record('geo_radar_dup', record::id(dup_of)).reason != NONE GROUP ALL; "
              "SELECT count() AS n FROM geo_radar_dup WHERE row.raw != type::record('geo_radar', record::id(id)).raw GROUP ALL;")
    n = (chk[0] or [{}])[0].get("n", 0)
    bad = [(c or [{}])[0].get("n", 0) for c in chk[1:]]
    print(f"holding table rows {n} (planned {len(pairs)}); kept row missing {bad[0]}; kept row itself moved {bad[1]}; copy differs from original {bad[2]}")
    if n != len(pairs) or any(bad):
        print("VERIFY FAILED: nothing removed from geo_radar")
        return 1

    dup = "type::record('geo_radar_dup', record::id({f})).dup_of"
    for tb, f in (("geo_visit_d", "radar"), ("geo_visit_d", "radar_exact"), ("geo_point_d", "radar"), ("geo_point_d", "radar_exact"),
                  ("geo_activity_d", "start_radar"), ("geo_activity_d", "end_radar"), ("geo_radar_copy", "radar")):
        d = dup.format(f=f)
        sql(f"UPDATE {tb} SET {f} = {d} WHERE {f} != NONE AND {d} != NONE RETURN NONE;")
        left = sql(f"SELECT count() AS n FROM {tb} WHERE {f} != NONE AND {d} != NONE GROUP ALL;")[0]
        print(f"  {tb}.{f}: still pointing at a moved row: {(left or [{}])[0].get('n', 0)}")
    sql("DELETE geo_radar_cell WHERE type::record('geo_radar_dup', record::id(of)).dup_of != NONE RETURN NONE;")
    edges = sql("SELECT count() AS n FROM geo_radar_match WHERE type::record('geo_radar_dup', record::id(out)).dup_of != NONE GROUP ALL;")[0]
    print("  geo_radar_match rows that pointed at a moved row (removed with it; the match table is rebuilt next):", (edges or [{}])[0].get("n", 0))
    sql("FOR $d IN (SELECT VALUE row.id FROM geo_radar_dup) { DELETE $d; };")
    sql("UPDATE geo_radar SET request_real = !(source_file CONTAINS 'geocoding_cache' OR (!string::starts_with(source_file, 'radar-api') AND geo::distance(request, result) < 0.5)) RETURN NONE;")
    for label, q in (("geo_radar rows", "SELECT count() AS n FROM geo_radar GROUP ALL;"),
                     ("geo_radar by source", "SELECT source_file, count() AS n, count(request_real = false) AS answer_only FROM geo_radar GROUP BY source_file;"),
                     ("geo_radar_dup rows", "SELECT count() AS n FROM geo_radar_dup GROUP ALL;"),
                     ("moved rows still in geo_radar", "SELECT count() AS n FROM geo_radar_dup WHERE type::record('geo_radar', record::id(id)).request != NONE GROUP ALL;"),
                     ("dangling links", "SELECT count() AS n FROM geo_visit_d WHERE radar != NONE AND radar.id = NONE GROUP ALL; SELECT count() AS n FROM geo_point_d WHERE radar != NONE AND radar.id = NONE GROUP ALL; SELECT count() AS n FROM geo_activity_d WHERE (start_radar != NONE AND start_radar.id = NONE) OR (end_radar != NONE AND end_radar.id = NONE) GROUP ALL; SELECT count() AS n FROM geo_radar_copy WHERE radar.id = NONE GROUP ALL;"),
                     ("geo_radar_cell / geo_radar_match rows", "SELECT count() AS n FROM geo_radar_cell GROUP ALL; SELECT count() AS n FROM geo_radar_match GROUP ALL;")):
        print(f"{label}: {json.dumps(sql(q), default=str)[:700]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
