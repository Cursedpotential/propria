"""Load the Timeline graph (NS analysis, DB geo2) from the old geo database: nodes, then edges, then read-back counts.

Byline: Claude Code · Fable 5.1 · 2026-11-10. Design: docs/design/2026-11-10-timeline-graph.md. Schema: db/graph/001, 002.
Claude Code · Opus · 2026-11-13 (geo merge plan): track ids are keyed on the first point's time (step C).

Inputs: SURREAL_URL (default http://100.91.190.107:8479/sql), SURREAL_USER, SURREAL_PASS; --only <phase,...> to run a subset;
  --reset to DELETE the geo2 tables first (nothing in the old geo database is ever written).
Outputs: one line per phase with rows written; a final read-back table (old count -> new count) on stdout.
Side effects: writes to geo2 only. Idempotent: every node is UPSERTed by id and every edge is INSERT RELATION with a fixed id or
  guarded by a unique (in, out) index, so a rerun changes nothing.
Why this reads the old database and not the export file: the old raw tables hold every segment verbatim (`raw`) as the loader
  took it from the file on 2026-11-10 03:01; the file itself is not on the server. Flagged to the owner.
Phases: person, rules, locations, visited, trips, homes, addresses, places, groups, tracks, points, resolved, verify.
"""
from __future__ import annotations

import argparse
import base64
import collections
import json
import os
import sys
import time
import urllib.request
import uuid

URL = os.environ.get("SURREAL_URL", "http://100.91.190.107:8479/sql")
AUTH = base64.b64encode(f"{os.environ['SURREAL_USER']}:{os.environ['SURREAL_PASS']}".encode()).decode()
OLD_SRC = "6df477c7f0eb951c6b9b6ddd3668d0dfca08aada8c6aed2adcdcbfbb6a5c7374"
PERSON = "person:katrina_kinzel"
EXPORT = f"export:`{OLD_SRC}`"
MODE_TABLE = {"IN_PASSENGER_VEHICLE": "driving_to", "WALKING": "walking_to", "CYCLING": "cycling_to",
              "UNKNOWN_ACTIVITY_TYPE": "travelled_to", None: "travelled_to"}
FAR_FUTURE = "9999-12-31T00:00:00Z"


def sql(db: str, q: str, timeout: int = 900) -> list:
    """Run SurrealQL against analysis/<db>; return per-statement results; raise on any statement error."""
    req = urllib.request.Request(URL, data=q.encode(), headers={
        "Authorization": f"Basic {AUTH}", "surreal-ns": "analysis", "surreal-db": db, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.load(r)
    for x in out:
        if x.get("status") != "OK":
            raise RuntimeError(f"[{db}] {str(x.get('result'))[:600]}")
    return [x.get("result") for x in out]


def old(q: str) -> list:
    """Read from the old database (geo)."""
    return sql("geo", q)[-1]


def new(q: str) -> list:
    """Write to or read from the new database (geo2)."""
    return sql("geo2", q)


# ---------------------------------------------------------------- SurrealQL literal rendering
def lit(v, kind: str | None = None) -> str:
    """Render a Python value as a SurrealQL literal. kind: dt (datetime text -> d literal), uuid, rec (record id text), geo (GeoJSON object), expr (raw SurrealQL)."""
    if v is None:
        return "NONE"
    if kind == "dt":
        return f"d'{v}'"
    if kind == "uuid":
        return f"<uuid> {json.dumps(str(v))}"
    if kind == "rec":
        return str(v)
    if kind == "geo":
        return f"<geometry> {json.dumps(v)}"
    if kind == "expr":
        return str(v)
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(lit(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{json.dumps(k)}: {lit(x)}" for k, x in v.items()) + " }"
    return json.dumps(v)


def obj(fields: dict) -> str:
    """Render {name: (value, kind)} as an object literal, dropping NONE values."""
    parts = []
    for k, spec in fields.items():
        v, kind = spec if isinstance(spec, tuple) else (spec, None)
        if v is None:
            continue
        parts.append(f"{json.dumps(k)}: {lit(v, kind)}")
    return "{ " + ", ".join(parts) + " }"


def key4(lat: float, lng: float) -> str:
    """4-decimal key text, fixed width (the same rule as fn::geo_key4 in the old database)."""
    return f"{round(lat, 4):.4f},{round(lng, 4):.4f}"


def batches(rows, n):
    for i in range(0, len(rows), n):
        yield rows[i:i + n]


def upsert_many(table: str, rows: list[tuple[str, str]], n: int = 300) -> int:
    """UPSERT (id, object-literal) pairs in batches inside one transaction each."""
    done = 0
    for b in batches(rows, n):
        new("BEGIN; " + " ".join(f"UPSERT {table}:{rid} CONTENT {body} RETURN NONE;" for rid, body in b) + " COMMIT;")
        done += len(b)
    return done


def relate_many(table: str, rows: list[str], n: int = 300) -> int:
    """INSERT RELATION rows (object literals with id, in, out, fields), ignoring ones already there."""
    done = 0
    for b in batches(rows, n):
        new(f"INSERT RELATION IGNORE INTO {table} [" + ", ".join(b) + "] RETURN NONE;")
        done += len(b)
    return done


# ---------------------------------------------------------------- phases
def phase_reset():
    """Empty every table of geo2 so a reload starts clean (edges first; nothing in the old geo database is touched)."""
    for t in ("flagged", "followed_by", "trips_to", "resolved_to", "grouped_as", "listed_as", "lived_at", "recorded", "visited", "driving_to", "walking_to", "cycling_to",
              "travelled_to", "track_point", "track", "parse_error", "review_flag", "address", "place", "semantic_group", "location", "rule", "export", "person"):
        new(f"DELETE {t} RETURN NONE;")
    print("reset: every geo2 table emptied")


def phase_person():
    src = old("SELECT * FROM ONLY geo_source LIMIT 1;")
    new(f"UPSERT {PERSON} SET name = 'Katrina Kinzel' RETURN NONE; "
        f"UPSERT {EXPORT} CONTENT " + obj({"subject": src["subject"], "file_names": src["file_names"], "format": src["format"],
                                         "bytes": src["bytes"], "segment_count": src["segment_count"], "point_count": src["point_count"],
                                         "first_start": (src["first_start"], "dt"), "last_end": (src["last_end"], "dt"),
                                         "loaded_at": (src["loaded_at"], "dt"), "loader": src["loader"]}) + " RETURN NONE; "
        f"INSERT RELATION IGNORE INTO recorded [{{ id: recorded:katrina_kinzel_{OLD_SRC[:12]}, in: {PERSON}, out: {EXPORT} }}] RETURN NONE;")
    print("person, export, recorded: 1 each")


def phase_rules():
    rows = old("SELECT * FROM geo_parameter;")
    n = upsert_many("rule", [(f"`{r['id'].split(':', 1)[1]}`", obj({"value": r.get("value"), "description": r.get("description", ""),
                                                                   "plausible_range": r.get("plausible_range")})) for r in rows])
    print("rules:", n)


def _visit_rows():
    return old("SELECT *, fn::geo_key4(location) AS key FROM geo_visit WHERE source = type::record('geo_source', $s);"
               .replace("$s", json.dumps(OLD_SRC)))


def _activity_rows():
    return old("SELECT *, IF start_location != NONE THEN fn::geo_key4(start_location) ELSE NONE END AS from_key, "
               "IF end_location != NONE THEN fn::geo_key4(end_location) ELSE NONE END AS to_key "
               "FROM geo_activity WHERE source = type::record('geo_source', $s);".replace("$s", json.dumps(OLD_SRC)))


def phase_locations():
    keys = {}
    for v in _visit_rows():
        keys.setdefault(v["key"], v["key"])
    for a in _activity_rows():
        for k in (a.get("from_key"), a.get("to_key")):
            if k:
                keys.setdefault(k, k)
    for h in old("SELECT * FROM geo_home_base;"):
        p = h.get("address_location") or h.get("location")
        keys.setdefault(key4(p["coordinates"][1], p["coordinates"][0]), None)
    rows = []
    for k in keys:
        lat, lng = (float(x) for x in k.split(","))
        rows.append((f"`{k}`", obj({"point": ({"type": "Point", "coordinates": [lng, lat]}, "geo")})))
    print("locations:", upsert_many("location", rows, 500))


def phase_visited():
    rows = []
    for v in _visit_rows():
        seg = v["segment_index"]
        rows.append(obj({"id": (f"visited:[{json.dumps(OLD_SRC)}, d'{v['start_utc']}', {seg}]", "rec"), "in": (PERSON, "rec"), "out": (f"location:`{v['key']}`", "rec"),
                         "export": (EXPORT, "rec"), "segment": seg, "start": (v["start_utc"], "dt"), "end": (v["end_utc"], "dt"),
                         "start_offset_min": v.get("start_offset_min"), "end_offset_min": v.get("end_offset_min"),
                         "level": v.get("hierarchy_level") or 0, "probability": v.get("visit_probability"), "place_id": v.get("place_id"),
                         "place_probability": v.get("place_probability"), "semantic": v.get("semantic_type") or "UNKNOWN", "point": (v.get("location"), "geo"), "raw": v["raw"]}))
    print("visited:", relate_many("visited", rows))


def phase_trips():
    by_table = collections.defaultdict(list)
    for a in _activity_rows():
        if not a.get("to_key"):
            continue
        table = MODE_TABLE.get(a.get("activity_type"), "travelled_to")
        mode = a.get("activity_type") or "TIMELINE_MEMORY"
        seg = a["segment_index"]
        by_table[table].append(obj({"id": (f"{table}:[{json.dumps(OLD_SRC)}, d'{a['start_utc']}', {seg}]", "rec"), "in": (PERSON, "rec"), "out": (f"location:`{a['to_key']}`", "rec"),
                                    "from": (f"location:`{a['from_key']}`" if a.get("from_key") else None, "rec"), "export": (EXPORT, "rec"),
                                    "segment": seg, "mode": mode, "start": (a["start_utc"], "dt"), "end": (a["end_utc"], "dt"),
                                    "distance_m": a.get("distance_meters"), "probability": a.get("activity_probability"),
                                    "from_point": (a.get("start_location"), "geo"), "to_point": (a.get("end_location"), "geo"), "raw": a["raw"]}))
    for table, rows in by_table.items():
        print(f"{table}:", relate_many(table, rows))


def phase_homes():
    rows = []
    for h in old("SELECT * FROM geo_home_base ORDER BY id;"):
        p = h.get("address_location") or h.get("location")
        k = key4(p["coordinates"][1], p["coordinates"][0])
        hid = h["id"].split(":", 1)[1]
        rows.append(obj({"id": (f"lived_at:{hid}", "rec"), "in": (PERSON, "rec"), "out": (f"location:`{k}`", "rec"),
                         "from": (f"{h['start_date']}T00:00:00Z", "dt"), "to": (f"{h['end_date']}T00:00:00Z" if h.get("end_date") else FAR_FUTURE, "dt"),
                         "address": h["address"], "confidence": h.get("confidence"), "note": h.get("notes"),
                         "source": {"file": h.get("source_file", ""), "sha256": None}}))
    print("lived_at:", relate_many("lived_at", rows))


def _hits(raw):
    addrs = raw if isinstance(raw, list) else (raw or {}).get("addresses") or []
    out = []
    for a in addrs:
        if not isinstance(a, dict):
            continue
        h = dict(a)
        h["id"] = str(uuid.uuid4())
        g = a.get("geometry")
        if isinstance(g, dict) and g.get("coordinates"):
            h["point"] = {"type": "Point", "coordinates": [float(g["coordinates"][0]), float(g["coordinates"][1])]}
        elif a.get("latitude") is not None and a.get("longitude") is not None:
            h["point"] = {"type": "Point", "coordinates": [float(a["longitude"]), float(a["latitude"])]}
        out.append(h)
    return out


def phase_addresses():
    rows = []
    for r in old("SELECT * FROM geo_radar;"):
        req = r["request"]["coordinates"]
        if r.get("key"):
            rid = f"`{r['key']}`"
        elif r.get("request_real") is False:
            rid = f"`legacy-{r.get('call_id')}`"   # answer-only rows: no request was ever sent; the whole call id, so ids never collide
        else:
            rid = f"`{req[1]!r},{req[0]!r}`"          # the full-precision coordinate the old tool sent, as text
        hits = _hits(r.get("raw"))
        hit_lits = []
        for h in hits:
            point = h.pop("point", None)
            hid = h.pop("id")
            body = {k: v for k, v in h.items() if v is not None}
            parts = [f"{json.dumps(k)}: {lit(v)}" for k, v in body.items()]
            parts.append(f"id: <uuid> {json.dumps(hid)}")
            if point:
                parts.append(f"point: <geometry> {json.dumps(point)}")
                parts.append(f"distance_m: geo::distance(<geometry> {json.dumps(r['request'])}, <geometry> {json.dumps(point)})")
            hit_lits.append("{ " + ", ".join(parts) + " }")
        raw = r.get("raw") if isinstance(r.get("raw"), dict) else {"addresses": r.get("raw") or []}
        call = obj({"id": (r.get("call_id") or str(uuid.uuid4()), "uuid"), "at": (r.get("called_at"), "dt"), "url": r.get("request_url"),
                    "layers_sent": r.get("layers_sent"), "status": r.get("http_status"), "key_kind": r.get("api_key_kind"),
                    "answered": bool(r.get("answered")), "raw": raw, "source": {"file": r.get("source_file", ""), "sha256": r.get("source_sha256")}})
        body = f"{{ request: <geometry> {json.dumps(r['request'])}, radar: {{ call: {call}, hits: [{', '.join(hit_lits)}] }} }}"
        rows.append((rid, body))
    print("addresses:", upsert_many("address", rows, 150))


def phase_places():
    rows = []
    for p in old("SELECT * FROM geo_place;"):
        pid = p["id"].split(":", 1)[1].strip("`")
        rows.append((f"`{pid}`", obj({"name": p.get("name"), "address": p.get("address"), "types": p.get("types"), "point": (p.get("location"), "geo"),
                                      "url": p.get("url"), "empty": bool(p.get("empty")), "raw": p.get("raw"),
                                      "source": {"file": p.get("source_file", ""), "sha256": p.get("source_sha256")}})))
    print("places:", upsert_many("place", rows, 200))


def phase_groups():
    visits = _visit_rows()
    tags = sorted({v.get("semantic_type") or "UNKNOWN" for v in visits})
    new(" ".join(f"UPSERT semantic_group:{t} RETURN NONE;" for t in tags))
    grouped, listed = {}, {}
    for v in visits:
        t = v.get("semantic_type") or "UNKNOWN"
        g = grouped.setdefault((v["key"], t), {"n": 0, "first": v["start_utc"], "last": v["start_utc"]})
        g["n"] += 1
        g["first"] = min(g["first"], v["start_utc"])
        g["last"] = max(g["last"], v["start_utc"])
        if v.get("place_id"):
            p = listed.setdefault((v["key"], v["place_id"]), {"n": 0, "prob": []})
            p["n"] += 1
            if v.get("place_probability") is not None:
                p["prob"].append(v["place_probability"])
    places = {p["id"].split(":", 1)[1].strip("`") for p in old("SELECT id FROM geo_place;")}
    g_rows = [obj({"id": (f"grouped_as:[{json.dumps(k)}, {json.dumps(t)}]", "rec"), "in": (f"location:`{k}`", "rec"), "out": (f"semantic_group:{t}", "rec"),
                   "visits": g["n"], "first": (g["first"], "dt"), "last": (g["last"], "dt")}) for (k, t), g in grouped.items()]
    l_rows = [obj({"id": (f"listed_as:[{json.dumps(k)}, {json.dumps(pid)}]", "rec"), "in": (f"location:`{k}`", "rec"), "out": (f"place:`{pid}`", "rec"),
                   "visits": p["n"], "probability": (sum(p["prob"]) / len(p["prob"])) if p["prob"] else None})
              for (k, pid), p in listed.items() if pid in places]
    print("semantic groups:", len(tags), " grouped_as:", relate_many("grouped_as", g_rows), " listed_as:", relate_many("listed_as", l_rows),
          " listed_as skipped (place id not in the Google cache):", sum(1 for (k, pid) in listed if pid not in places))


def phase_resolved():
    """location -> address by the same key text; track_point -> address for fixes whose key was asked."""
    addrs = {a["key"]: a for a in new("SELECT key, request, radar.call.id AS call_id, radar.call.answered AS answered, radar.hits[0].id AS hit_id, radar.hits[0].point AS hit_point FROM address;")[0]}
    locs = new("SELECT key, point FROM location;")[0]
    rows = []
    for l in locs:
        a = addrs.get(l["key"])
        if not a:
            continue
        rows.append(obj({"id": (f"resolved_to:[{json.dumps(l['key'])}, 'location', 'radar']", "rec"), "in": (f"location:`{l['key']}`", "rec"), "out": (f"address:`{l['key']}`", "rec"),
                         "provider": "radar", "call_id": (a["call_id"], "uuid"), "hit_id": (a.get("hit_id"), "uuid") if a.get("answered") else (None, None),
                         "request_m": 0.0, "answer_m": None}))
    n_loc = relate_many("resolved_to", rows)
    new("UPDATE resolved_to SET answer_m = math::fixed(geo::distance(in.point, out.radar.hits[0].point), 1) WHERE hit_id != NONE AND answer_m = NONE RETURN NONE;")
    pts = old("SELECT id, segment_index, seq, time_utc, location, fn::geo_key4(location) AS key FROM geo_point WHERE source = type::record('geo_source', $s);".replace("$s", json.dumps(OLD_SRC)))
    rows = []
    for p in pts:
        a = addrs.get(p["key"])
        if not a:
            continue
        ids = f"[{json.dumps(OLD_SRC)}, d'{p['time_utc']}', {p['segment_index']}, {p['seq']}]"
        rows.append(obj({"id": (f"resolved_to:[{json.dumps(p['key'])}, 'track_point', {ids}]", "rec"), "in": (f"track_point:{ids}", "rec"), "out": (f"address:`{p['key']}`", "rec"),
                         "provider": "radar", "call_id": (a["call_id"], "uuid"), "hit_id": (a.get("hit_id"), "uuid") if a.get("answered") else (None, None),
                         "request_m": (f"geo::distance(<geometry> {json.dumps(p['location'])}, <geometry> {json.dumps(a['request'])})", "expr"),
                         "answer_m": (f"geo::distance(<geometry> {json.dumps(p['location'])}, <geometry> {json.dumps(a['hit_point'])})" if a.get("hit_point") else None, "expr")}))
    print("resolved_to: locations", n_loc, " track points", relate_many("resolved_to", rows, 200))


def _first_fix() -> dict:
    """segment -> time of its first point (lowest seq): the time a track id is keyed on (merge plan step C, 2026-11-13)."""
    first: dict = {}
    for p in old("SELECT segment_index, seq, time_utc FROM geo_point WHERE source = type::record('geo_source', $s);".replace("$s", json.dumps(OLD_SRC))):
        seg = p["segment_index"]
        if seg not in first or p["seq"] < first[seg][0]:
            first[seg] = (p["seq"], p["time_utc"])
    return {seg: t for seg, (_, t) in first.items()}


def phase_tracks():
    """Tracks keyed [export sha, first point time, segment]; start and end keep Google's two-hour block for provenance only."""
    rows = []
    first = _first_fix()
    for t in old("SELECT * FROM geo_path WHERE source = type::record('geo_source', $s);".replace("$s", json.dumps(OLD_SRC))):
        seg = t["segment_index"]
        rows.append((f"[{json.dumps(OLD_SRC)}, d'{first.get(seg, t['start_utc'])}', {seg}]", obj({"export": (EXPORT, "rec"), "segment": seg, "start": (t["start_utc"], "dt"), "end": (t["end_utc"], "dt"),
                                                    "line": (t.get("line"), "geo"), "point_count": t["point_count"], "raw": t.get("raw")})))
    print("tracks:", upsert_many("track", rows, 200))


def phase_points():
    rows = []
    tracks = _first_fix()   # the time in each track id: its first point (step C)
    for p in old("SELECT id, segment_index, seq, time_utc, location FROM geo_point WHERE source = type::record('geo_source', $s);".replace("$s", json.dumps(OLD_SRC))):
        seg, seq = p["segment_index"], p["seq"]
        rows.append((f"[{json.dumps(OLD_SRC)}, d'{p['time_utc']}', {seg}, {seq}]", obj({"track": (f"track:[{json.dumps(OLD_SRC)}, d'{tracks[seg]}', {seg}]", "rec"), "seq": seq, "time": (p["time_utc"], "dt"),
                                                           "point": (p["location"], "geo")})))
    print("track points:", upsert_many("track_point", rows, 500))


def phase_exact():
    """Back-fill the full-resolution coordinates (visited.point, *_to.from_point/to_point) on edges loaded before the fields existed."""
    rows = [f"UPDATE visited:[{json.dumps(OLD_SRC)}, d'{v['start_utc']}', {v['segment_index']}] SET point = <geometry> {json.dumps(v['location'])} RETURN NONE;" for v in _visit_rows()]
    for b in batches(rows, 400):
        new("BEGIN; " + " ".join(b) + " COMMIT;")
    n = len(rows)
    for a in _activity_rows():
        if not a.get("to_key"):
            continue
        table = MODE_TABLE.get(a.get("activity_type"), "travelled_to")
        rows.append(f"UPDATE {table}:[{json.dumps(OLD_SRC)}, d'{a['start_utc']}', {a['segment_index']}] SET "
                    + (f"from_point = <geometry> {json.dumps(a['start_location'])}, " if a.get("start_location") else "")
                    + f"to_point = <geometry> {json.dumps(a['end_location'])} RETURN NONE;")
    for b in batches(rows[n:], 400):
        new("BEGIN; " + " ".join(b) + " COMMIT;")
    print("exact points: visits", n, " trips", len(rows) - n)


def phase_verify():
    pairs = [("geo_visit", "visited"), ("geo_activity", "driving_to + walking_to + cycling_to + travelled_to"), ("geo_path", "track"), ("geo_point", "track_point"),
             ("geo_radar", "address"), ("geo_place", "place"), ("geo_home_base", "lived_at"), ("geo_parameter", "rule")]
    for o, n in pairs:
        oc = old(f"SELECT count() AS n FROM {o} GROUP ALL;")[0]["n"]
        nc = sum(new(f"SELECT count() AS n FROM {t.strip()} GROUP ALL;")[0][0]["n"] for t in n.split("+"))
        print(f"  {o:16} {oc:6}  ->  {n:52} {nc:6}  {'OK' if oc == nc else 'DIFF'}")
    for t in ("location", "semantic_group", "grouped_as", "listed_as", "resolved_to", "recorded", "person", "export"):
        print(f"  {t:16} {new(f'SELECT count() AS n FROM {t} GROUP ALL;')[0][0]['n']:6}")
    print("  traversal:", json.dumps(new(f"SELECT ->visited->location->resolved_to->address.radar.hits[0].formattedAddress AS addr FROM {PERSON} LIMIT 1;")[0], default=str)[:300])
    print("  enforced edges with a missing endpoint (must be 0):", new("SELECT count() AS n FROM visited WHERE out.id = NONE GROUP ALL;")[0])


PHASES = {"reset": phase_reset, "person": phase_person, "rules": phase_rules, "locations": phase_locations, "visited": phase_visited, "trips": phase_trips, "homes": phase_homes,
          "addresses": phase_addresses, "places": phase_places, "groups": phase_groups, "tracks": phase_tracks, "points": phase_points, "resolved": phase_resolved,
          "exact": phase_exact, "verify": phase_verify}   # tracks and points before resolved: resolved_to is ENFORCED, so its track_point endpoints must exist


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="comma-separated phases")
    args = ap.parse_args()
    for name in (args.only.split(",") if args.only else PHASES):
        t = time.time()
        PHASES[name]()
        print(f"  [{name} {time.time() - t:.1f}s]", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
