"""Reverse-geocode every request key that has not been asked, one Radar call per key, and store each whole response.

Byline: Claude Code · Fable 5.2 · 2026-11-10. Ported from the owner's Python (plan approved 2026-11-10 21:57):
  create_api_orders.py:91-97   one order per 4-decimal key                 -> orders()
  api_caller.py:234-235        skip a key already cached (at 4 decimals, not his 3)
  enrich_caches.py:35,38-39    10 calls/s ceiling, 5 tries, 1*2**attempt s on 429/5xx, no retry on other 4xx -> call_radar()
  enrich_caches.py:67-75       an answer counts only with formattedAddress + latitude + longitude -> valid()
  enrich_caches.py:337-342     an empty answer is stored as attempted so the key is not asked twice -> store()
  TL pass4_5_generate_api_orders.py:12   layers ['place','fine']; owner 2026-11-10 21:58: "JUST DO PLACE AND FINE"

Inputs: --kind visits|activities|points; --limit N calls this run; --layers (default place,fine); --rps (default 5);
  --execute. Environment: GEO_SURREAL_URL, GEO_SURREAL_USER, GEO_SURREAL_PASS; with --execute RADAR_KEY (never printed).
Outputs: one JSON line: keys in use, keys already asked, calls needed, calls this run, cost at --price-per-1000, and with
  --execute how many were answered, unanswered or failed.
Side effects (only with --execute): billable Radar calls; one geo_radar row and one geo_radar_key row per call. It does
  not match or relink records: run fn::geo_build_radar_matches afterwards.
The key is computed by the database (fn::geo_key4, 0024): this script never rounds a coordinate. The coordinate sent
  is the key text itself ("42.5334,-83.1140"); the record keeps its full coordinate.
Runs on ovh-files (never the desktop). Usage:
    python3 radar_reverse.py --kind visits                      # count and cost only
    RADAR_KEY=... python3 radar_reverse.py --kind visits --execute
"""

import argparse
import base64
import collections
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
MAX_RETRIES, RETRY_BASE = 5, 1
KEYS_SQL = {
    "visits": "SELECT VALUE fn::geo_key4(location) FROM geo_visit WHERE source = $src AND location != NONE;",
    "points": "SELECT VALUE fn::geo_key4(location) FROM geo_point WHERE source = $src AND location != NONE;",
    "activities": "RETURN array::concat("
                  "(SELECT VALUE fn::geo_key4(start_location) FROM geo_activity WHERE source = $src AND start_location != NONE), "
                  "(SELECT VALUE fn::geo_key4(end_location) FROM geo_activity WHERE source = $src AND end_location != NONE));",
}


def surreal(sql: str) -> list:
    """Run SurrealQL over HTTP against analysis/geo and return the per-statement results; exits on any error."""
    token = base64.b64encode(f"{os.environ['GEO_SURREAL_USER']}:{os.environ['GEO_SURREAL_PASS']}".encode()).decode()
    request = urllib.request.Request(os.environ["GEO_SURREAL_URL"].rstrip("/") + "/sql", data=sql.encode("utf-8"), headers={
        "Authorization": f"Basic {token}", "surreal-ns": "analysis", "surreal-db": "geo", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        results = json.load(response)
    bad = [r for r in results if r.get("status") != "OK"]
    if bad:
        sys.exit(f"SurrealDB error: {json.dumps(bad[0])[:400]}")
    return [r.get("result") for r in results]


def text(value: object) -> str:
    """A SurrealQL literal for an optional string."""
    return "NONE" if value in (None, "") else json.dumps(str(value), ensure_ascii=False)


def orders(kind: str) -> tuple[list[dict], int, int]:
    """One order per request key in use by this kind of record, most-used first, leaving out keys already asked.
    Returns (orders, keys in use, keys already asked). The keys come from fn::geo_key4 in the database."""
    src = f"LET $src = type::record('geo_source', '{SOURCE}'); "
    keys = surreal(src + KEYS_SQL[kind])[-1]
    uses = collections.Counter(k for k in keys if k)
    asked = set(surreal("SELECT VALUE record::id(id) FROM geo_radar_key;")[0])
    todo = [{"key": k, "uses": n} for k, n in uses.most_common() if k not in asked]
    return todo, len(uses), len(uses) - len(todo)


def valid(payload: dict | None) -> bool:
    """The owner's validate_geocode_details: at least one address with formattedAddress, latitude and longitude."""
    return any(a.get("formattedAddress") and a.get("latitude") is not None and a.get("longitude") is not None
               for a in ((payload or {}).get("addresses") or []) if isinstance(a, dict))


def call_radar(key: str, api_key: str, layers: str) -> tuple[int, str, str]:
    """One reverse-geocode call for a key; returns (HTTP status, body, URL without the key). Retries 429 and 5xx with
    1*2**attempt seconds, up to MAX_RETRIES; any other HTTP error is returned at once."""
    url = f"{RADAR}?{urllib.parse.urlencode({'coordinates': key, 'layers': layers})}"
    last = "no answer"
    for attempt in range(MAX_RETRIES):
        try:
            request = urllib.request.Request(url, headers={"Authorization": api_key, "User-Agent": "vestigia-geo/2.0", "Accept": "application/json"})
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, response.read().decode("utf-8"), url
        except urllib.error.HTTPError as error:
            if error.code == 429 or 500 <= error.code < 600:
                time.sleep(RETRY_BASE * 2 ** attempt)
                continue
            return error.code, error.read().decode("utf-8", "replace")[:500], url
        except (urllib.error.URLError, TimeoutError) as error:
            time.sleep(RETRY_BASE * 2 ** attempt)
            last = str(error)
    return 0, last, url


def store(key: str, layers: str, status: int, body: str, url: str, key_kind: str) -> bool:
    """Store one call as a geo_radar row (whole response, the call itself, and the first address's parts) and its
    geo_radar_key row, so the key is never asked again. Returns True when the response holds a valid address."""
    data = json.loads(body)
    first = next((a for a in (data.get("addresses") or []) if isinstance(a, dict)), {})
    answered = valid(data)
    lat, lng = (float(v) for v in key.split(","))
    point = (first.get("geometry") or {}).get("coordinates") if answered else None
    request_point = f"<geometry<point>> {{ type: 'Point', coordinates: [{lng!r}, {lat!r}] }}"
    result_point = "NONE" if not point else f"<geometry<point>> {{ type: 'Point', coordinates: [{float(point[0])!r}, {float(point[1])!r}] }}"
    distance = "NONE" if not point else f"geo::distance({request_point}, {result_point})"
    record = f"geo_radar:[{lat!r}, {lng!r}]"
    tz = first.get("timeZone")
    surreal(
        f"BEGIN; UPSERT {record} CONTENT {{ key: {text(key)}, request: {request_point}, request_real: true, layers_sent: {text(layers)}, "
        f"answered: {'true' if answered else 'false'}, result: {result_point}, result_distance_m: {distance}, "
        f"provider_distance_m: {first.get('distance') if isinstance(first.get('distance'), (int, float)) else 'NONE'}, "
        f"formatted_address: {text(first.get('formattedAddress'))}, address_label: {text(first.get('addressLabel'))}, "
        f"place_label: {text(first.get('placeLabel'))}, layer: {text(first.get('layer'))}, number: {text(first.get('number'))}, "
        f"street: {text(first.get('street'))}, city: {text(first.get('city'))}, county: {text(first.get('county'))}, "
        f"state: {text(first.get('state'))}, state_code: {text(first.get('stateCode'))}, postal_code: {text(first.get('postalCode'))}, "
        f"time_zone: {json.dumps(tz, ensure_ascii=False) if isinstance(tz, dict) else 'NONE'}, raw: {json.dumps(data, ensure_ascii=False)}, "
        f"called_at: time::now(), request_url: {text(url)}, http_status: {status}, api_key_kind: {text(key_kind)}, "
        f"source_file: {text('radar-api:geocode/reverse:' + time.strftime('%Y-%m-%d'))}, "
        f"source_sha256: {text(hashlib.sha256(body.encode('utf-8')).hexdigest())} }} RETURN NONE; "
        f"UPSERT type::record('geo_radar_key', {text(key)}) SET call = {record} RETURN NONE; COMMIT;")
    return answered


def main() -> None:
    """Count the calls a kind of record needs and, with --execute, make and store them at a gentle rate."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--kind", choices=("visits", "activities", "points"), default="visits")
    parser.add_argument("--limit", type=int, default=20000, help="most calls to make in this run")
    parser.add_argument("--layers", default="place,fine", help="Radar layers parameter (owner: place and fine)")
    parser.add_argument("--price-per-1000", type=float, default=0.50, help="USD per 1,000 calls, for the estimate")
    parser.add_argument("--rps", type=float, default=5.0, help="calls per second ceiling (Radar allows 100)")
    parser.add_argument("--execute", action="store_true", help="make the calls; without it only the count and cost are printed")
    parser.add_argument("--log", default=None, help="append one line per call (key, status, answered) to this file")
    args = parser.parse_args()

    todo, in_use, asked = orders(args.kind)
    run = todo[:args.limit]
    report = {"kind": args.kind, "layers": args.layers, "keys_in_use": in_use, "keys_already_asked": asked, "calls_needed": len(todo),
              "records_covered": sum(o["uses"] for o in todo), "calls_this_run": len(run),
              "estimate_usd": round(len(run) * args.price_per_1000 / 1000, 2), "executed": args.execute}
    if not args.execute:
        print(json.dumps(report))
        return
    api_key = os.environ.get("RADAR_KEY", "")
    if not api_key:
        sys.exit("RADAR_KEY is not set")
    answered = unanswered = 0
    log = open(args.log, "a", encoding="utf-8") if args.log else None  # noqa: SIM115 - held open for the whole run
    for order in run:
        started = time.time()
        status, body, url = call_radar(order["key"], api_key, args.layers)
        if status != 200:
            report.update({"answered": answered, "unanswered": unanswered, "stopped_at": order["key"], "error": f"HTTP {status}: {body[:200]}"})
            print(json.dumps(report))
            sys.exit(1)
        ok = store(order["key"], args.layers, status, body, url, api_key[:11])
        answered += ok
        unanswered += not ok
        if log:
            log.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {order['key']} {status} {'answered' if ok else 'unanswered'} uses={order['uses']}\n")
            log.flush()
        time.sleep(max(0.0, 1.0 / args.rps - (time.time() - started)))
    report.update({"answered": answered, "unanswered": unanswered})
    print(json.dumps(report))


if __name__ == "__main__":
    main()
