"""Reverse-geocode the coordinates fn::geo_radar_missing lists, and store each raw answer in geo_radar.

Byline: Claude Code · Fable 5.2 · 2026-11-10. Owner 19:14-19:16: matching was too loose; "we will make more api calls for
missing and more accurate results"; "prepare the calls".

What it does: reads the call list from SurrealDB (analysis/geo), and WITHOUT --execute prints only the count and the cost
at the price you pass. With --execute it calls Radar's reverse geocode once per listed cell centre
(GET https://api.radar.io/v1/geocode/reverse?coordinates=lat,lng, default layers), stores the whole response in
geo_radar keyed [lat, lng] (the same shape the earlier answers have) together with the call itself (called_at,
request_url, http_status, api_key_kind), adds the geo_radar_cell lookup row, and stops on the
first error it cannot retry. Cells already stored are never requested again, so a stopped run resumes.

Inputs: --kind visits|activities|points, --max-m N (10 = fourth decimal, 45 = the 40-50 m rule), --limit N calls this run,
  --price-per-1000 USD, --rps N, --execute. Environment: GEO_SURREAL_URL (http://host:port), GEO_SURREAL_USER,
  GEO_SURREAL_PASS, and with --execute RADAR_KEY (never printed, never written anywhere).
Outputs: one JSON line: planned calls, cost estimate, and with --execute how many were stored, empty or failed.
Side effects: with --execute only: billable Radar calls, UPSERTs into geo_radar and geo_radar_cell. It does not relink
  visits or points: run fn::geo_link afterwards (see vestigia-geo-data skill, "After changing a setting").
Runs on ovh-files (never the desktop). Usage:
    python3 radar_reverse.py --kind visits --max-m 10                       # count and cost only
    RADAR_KEY=... python3 radar_reverse.py --kind visits --max-m 10 --execute
"""

import argparse
import base64
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SOURCE = "6df477c7f0eb951c6b9b6ddd3668d0dfca08aada8c6aed2adcdcbfbb6a5c7374"
RADAR = "https://api.radar.io/v1/geocode/reverse"


def surreal(sql: str) -> list:
    """Run SurrealQL over HTTP against analysis/geo and return the per-statement results; exits on any error."""
    token = base64.b64encode(f"{os.environ['GEO_SURREAL_USER']}:{os.environ['GEO_SURREAL_PASS']}".encode()).decode()
    request = urllib.request.Request(os.environ["GEO_SURREAL_URL"].rstrip("/") + "/sql", data=sql.encode("utf-8"), headers={
        "Authorization": f"Basic {token}", "surreal-ns": "analysis", "surreal-db": "geo", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        results = json.load(response)
    bad = [r for r in results if r.get("status") != "OK"]
    if bad:
        sys.exit(f"SurrealDB error: {json.dumps(bad[0])[:400]}")
    return [r.get("result") for r in results]


def text(value: object) -> str:
    """A SurrealQL literal for an optional string."""
    return "NONE" if value in (None, "") else json.dumps(str(value), ensure_ascii=False)


def request_url(lat: float, lng: float) -> str:
    """The reverse-geocode request for one coordinate (the key travels in a header, never in the URL)."""
    return f"{RADAR}?{urllib.parse.urlencode({'coordinates': f'{lat},{lng}'})}"


def reverse(lat: float, lng: float, key: str) -> tuple[int, str]:
    """One Radar reverse-geocode call; returns (HTTP status, body text). Retries 429 and 5xx three times."""
    url = request_url(lat, lng)
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers={"Authorization": key, "User-Agent": "geo-reverse/1.0", "Accept": "application/json"})
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            if error.code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(2 ** attempt)
                continue
            return error.code, error.read().decode("utf-8", "replace")[:500]
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt < 3:
                time.sleep(2 ** attempt)
                continue
            return 0, str(error)
    return 0, "no answer"


def store(lat: float, lng: float, body: str, status: int, key_kind: str) -> bool:
    """Store one answer in geo_radar with the call that produced it (time, request, status, key kind) and its cell
    lookup row; returns True when Radar returned an address."""
    data = json.loads(body)
    first = (data.get("addresses") or [None])[0] or {}
    point = (first.get("geometry") or {}).get("coordinates")
    request_point = f"<geometry<point>> {{ type: 'Point', coordinates: [{lng!r}, {lat!r}] }}"
    result_point = "NONE" if not point else f"<geometry<point>> {{ type: 'Point', coordinates: [{float(point[0])!r}, {float(point[1])!r}] }}"
    distance = "NONE" if not point else f"geo::distance({request_point}, {result_point})"
    record = f"geo_radar:[{lat!r}, {lng!r}]"
    surreal(
        f"UPSERT {record} CONTENT {{ request: {request_point}, result: {result_point}, result_distance_m: {distance}, "
        f"formatted_address: {text(first.get('formattedAddress'))}, address_label: {text(first.get('addressLabel'))}, "
        f"place_label: {text(first.get('placeLabel'))}, layer: {text(first.get('layer'))}, street: {text(first.get('street'))}, "
        f"city: {text(first.get('city'))}, county: {text(first.get('county'))}, state_code: {text(first.get('stateCode'))}, "
        f"postal_code: {text(first.get('postalCode'))}, raw: {json.dumps(data, ensure_ascii=False)}, "
        f"called_at: time::now(), request_url: {text(request_url(lat, lng))}, http_status: {status}, api_key_kind: {text(key_kind)}, "
        f"source_file: {text('radar-api:geocode/reverse:' + time.strftime('%Y-%m-%d'))}, source_sha256: {text(hashlib.sha256(body.encode('utf-8')).hexdigest())} }} RETURN NONE; "
        f"UPSERT geo_radar_cell:[math::round({lat!r} * 1000), math::round({lng!r} * 1000), {lat!r}, {lng!r}] CONTENT {{ of: {record} }} RETURN NONE;")
    return bool(point)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--kind", choices=("visits", "activities", "points"), default="visits")
    parser.add_argument("--max-m", type=float, default=None, help="an existing answer counts only within this many metres (default: saved setting)")
    parser.add_argument("--limit", type=int, default=20000, help="most calls to make in this run")
    parser.add_argument("--price-per-1000", type=float, default=0.50, help="USD per 1,000 calls, for the estimate (Radar's public Core Maps price)")
    parser.add_argument("--rps", type=float, default=10.0)
    parser.add_argument("--execute", action="store_true", help="make the calls; without it only the count and cost are printed")
    args = parser.parse_args()

    options = f"{{ kind: '{args.kind}', limit: {args.limit}" + (f", max_m: {args.max_m}" if args.max_m is not None else "") + " }"
    plan = surreal(f"RETURN fn::geo_radar_missing(type::record('geo_source', '{SOURCE}'), {options});")[0]
    rows = plan["rows"]
    report = {"kind": plan["kind"], "max_m": plan["max_m"], "cells": plan["cells"], "already_requested": plan["already_requested"],
              "calls_needed": plan["calls"], "calls_this_run": len(rows), "estimate_usd": round(len(rows) * args.price_per_1000 / 1000, 2),
              "price_per_1000": args.price_per_1000, "executed": args.execute}
    if not args.execute:
        print(json.dumps(report))
        return
    key = os.environ.get("RADAR_KEY", "")
    if not key:
        sys.exit("RADAR_KEY is not set")
    stored = empty = 0
    for row in rows:
        started = time.time()
        status, body = reverse(row["lat"], row["lng"], key)
        if status != 200:
            report.update({"stored": stored, "empty": empty, "stopped_at": row["cell4"], "error": f"HTTP {status}: {body[:200]}"})
            print(json.dumps(report))
            sys.exit(1)
        if store(row["lat"], row["lng"], body, status, key[:11]):
            stored += 1
        else:
            empty += 1
        time.sleep(max(0.0, 1.0 / args.rps - (time.time() - started)))
    report.update({"stored": stored, "empty": empty})
    print(json.dumps(report))


if __name__ == "__main__":
    main()
