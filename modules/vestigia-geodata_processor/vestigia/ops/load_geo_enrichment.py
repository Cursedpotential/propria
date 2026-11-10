"""Load the Google place cache, the Radar reverse-geocode answers and the home bases into SurrealDB, then link them.

Inputs (read-only, verbatim):
  --google  place_id_db_REPAIRED.json   Google Place Details cache keyed by place_id (canonical copy named
                                         in db/migrations/0009; its 643 keys cover every visit place_id)
  --radar   locations.db (import/)       table radar_enrichment: 6,136 Radar answers, raw response
                                         identical to the raw_api_responses files for every shared coordinate
  --homes   timeline_radar_enriched (8).sqlite  table home_base: the 6 home bases with dates (owner,
                                         2026-11-09: the actual home bases)
Target: surreal-analysis NS analysis DB geo, through ~/.secrets/vestigia-surreal.env.
Outputs: geo_place, geo_radar (+ geo_radar_cell built in the database), geo_home_base,
geo_enrichment_source; then fn::geo_link for every geo_source (visit -> place, Radar, home base;
point -> Radar, ~11 m cell). Prints counts read back from SurrealDB.
Side effects: applies db/surreal/0004_geo_enrichment.surql; replaces the enrichment rows it loads
(same ids); never writes the raw timeline tables.
When to use: after load_timeline_surreal.py; re-run when a provider file changes.

Usage:
    python ops/load_geo_enrichment.py --google <json> --radar <locations.db> --homes <sqlite>

Byline: Claude Code · Opus 5.5 · 2026-11-09
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from load_timeline_surreal import ENV_FILE, Surreal, read_env, s  # noqa: E402

SCHEMA = Path(__file__).resolve().parent.parent / "db" / "surreal" / "0004_geo_enrichment.surql"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def opt(v) -> str:
    return "NONE" if v in (None, "") else s(v)


def pt(lat, lng) -> str:
    return "NONE" if lat is None or lng is None else f"({float(lng)!r}, {float(lat)!r})"


def latlng(text):
    if not text:
        return None, None
    a, b = text.split(",")[:2]
    return float(a), float(b)


def insert(db: Surreal, table: str, rows: list[str], batch: int = 300) -> int:
    """UPSERT each "<record id> { ... }" row (split at the first " { "), in batches; the same id replaces its copy."""
    for i in range(0, len(rows), batch):
        db.sql("\n".join(f"UPSERT {r.split(' { ', 1)[0]} CONTENT {{ {r.split(' { ', 1)[1]};"
                         for r in rows[i:i + batch]))
    return len(rows)


def load_google(db: Surreal, path: Path) -> int:
    d = json.loads(path.read_text(encoding="utf-8"))
    digest = sha256(path)
    rows = []
    for pid, v in d.items():
        v = v or {}
        loc = ((v.get("geometry") or {}).get("location") or {})
        rows.append(f"geo_place:⟨{pid}⟩ " + "{ " + ", ".join([
            f"name: {opt(v.get('name'))}", f"address: {opt(v.get('address'))}",
            f"types: {s(v['types']) if v.get('types') else 'NONE'}", f"location: {pt(loc.get('lat'), loc.get('lng'))}",
            f"url: {opt(v.get('url'))}", f"empty: {'true' if not v else 'false'}",
            f"raw: {json.dumps(v, ensure_ascii=False) if v else 'NONE'}",
            f"source_file: {s(str(path))}", f"source_sha256: {s(digest)}"]) + " }")
    n = insert(db, "geo_place", rows)
    db.sql(f"UPSERT geo_enrichment_source:google CONTENT {{ kind: 'google_place_cache', path: {s(str(path))}, "
           f"sha256: {s(digest)}, rows: {n} }};")
    return n


def load_radar(db: Surreal, path: Path) -> int:
    c = sqlite3.connect(f"file:{path.as_posix()}?mode=ro&immutable=1", uri=True)
    digest = sha256(path)
    rows = []
    for (req, res, addr, place, street, city, county, postal, state_code, fmt, layer, raw) in c.execute(
            "select request_coords, api_response_coords, addressLabel, placeLabel, street, city, county, postalCode, "
            "stateCode, formattedAddress, layer, raw_response_json from radar_enrichment"):
        la, ln = latlng(req)
        ra, rn = latlng(res)
        rid = f"geo_radar:[{la!r}, {ln!r}]"
        dist = "NONE" if ra is None else f"geo::distance({pt(la, ln)}, {pt(ra, rn)})"
        rows.append(f"{rid} " + "{ " + ", ".join([
            f"request: {pt(la, ln)}", f"result: {pt(ra, rn)}", f"result_distance_m: {dist}",
            f"formatted_address: {opt(fmt)}", f"address_label: {opt(addr)}", f"place_label: {opt(place)}",
            f"layer: {opt(layer)}", f"street: {opt(street)}", f"city: {opt(city)}", f"county: {opt(county)}",
            f"state_code: {opt(state_code)}", f"postal_code: {opt(postal)}",
            f"raw: {json.dumps(json.loads(raw), ensure_ascii=False) if raw else 'NONE'}",
            f"source_file: {s(str(path))}", f"source_sha256: {s(digest)}"]) + " }")
    c.close()
    n = insert(db, "geo_radar", rows, 200)
    db.sql("DELETE geo_radar_cell; INSERT INTO geo_radar_cell (SELECT [math::round(request.coordinates[1] * 1000), "
           "math::round(request.coordinates[0] * 1000), request.coordinates[1], request.coordinates[0]] AS id, id AS of "
           "FROM geo_radar);")
    db.sql(f"UPSERT geo_enrichment_source:radar CONTENT {{ kind: 'radar_enrichment', path: {s(str(path))}, "
           f"sha256: {s(digest)}, rows: {n} }};")
    return n


def load_homes(db: Surreal, path: Path) -> int:
    c = sqlite3.connect(f"file:{path.as_posix()}?mode=ro&immutable=1", uri=True)
    rows = []
    for (hid, sd, ed, addr, city, state, lat, lng, conf, notes) in c.execute(
            "select home_base_id, start_date, end_date, address, city, state, latitude, longitude, confidence_score, "
            "notes from home_base order by home_base_id"):
        rows.append(f"geo_home_base:{hid} " + "{ " + ", ".join([
            f"start_date: <date> {s(sd)}", f"end_date: {('<date> ' + s(ed)) if ed else 'NONE'}",
            f"address: {s(addr)}", f"city: {opt(city)}", f"state: {opt(state)}", f"location: {pt(lat, lng)}",
            f"confidence: {conf if conf is not None else 'NONE'}", f"notes: {opt(notes)}",
            f"source_file: {s(str(path))}"]) + " }")
    c.close()
    n = insert(db, "geo_home_base", rows)
    db.sql(f"UPSERT geo_enrichment_source:homes CONTENT {{ kind: 'home_base', path: {s(str(path))}, "
           f"sha256: {s(sha256(path))}, rows: {n} }};")
    return n


def main(argv: list[str] | None = None) -> int:
    """CLI entry: load the three enrichment sources and link every loaded timeline source."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--google", type=Path, required=True)
    ap.add_argument("--radar", type=Path, required=True)
    ap.add_argument("--homes", type=Path, required=True)
    a = ap.parse_args(argv)
    e = read_env(ENV_FILE)
    db = Surreal(e["VESTIGIA_SURREAL_URL"], e["VESTIGIA_SURREAL_USER"], e["VESTIGIA_SURREAL_PASS"],
                 e["VESTIGIA_SURREAL_NS"], e["VESTIGIA_SURREAL_DB"], e.get("VESTIGIA_SURREAL_AUTH", "root"))
    db.sql(SCHEMA.read_text(encoding="utf-8"))
    for label, fn, p in (("google places", load_google, a.google), ("radar answers", load_radar, a.radar),
                         ("home bases", load_homes, a.homes)):
        t = time.time()
        print(f"loaded {label:14} {fn(db, p):>6}  {time.time() - t:5.1f}s", flush=True)
    r = db.sql("SELECT count() FROM geo_place GROUP ALL; SELECT count() FROM geo_radar GROUP ALL; "
               "SELECT count() FROM geo_radar_cell GROUP ALL; SELECT count() FROM geo_home_base GROUP ALL;")
    print("read back:", [x["result"][0]["count"] if x["result"] else 0 for x in r])
    for sha in db.sql("SELECT VALUE sha256 FROM geo_source;")[0]["result"]:
        for step in ("geo_link_visits", "geo_link_points"):
            t = time.time()
            out = db.sql(f"RETURN fn::{step}(geo_source:⟨{sha}⟩);")[0]["result"]
            print(f"  {sha[:12]}… fn::{step:16} {time.time() - t:5.0f}s  {json.dumps(out)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
