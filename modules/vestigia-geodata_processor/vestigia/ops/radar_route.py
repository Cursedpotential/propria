"""Ask Radar for the expected travel time of each distinct trip, one route/distance call per [from, to, mode, hour], and
store each whole answer in route_estimate (analysis/geo2).

Byline: Claude Code · Opus 5.5 · 2026-11-11. Owner 14:18: haversine for point to point, Radar for paths and activities;
14:20: "yes approve" (5,886 calls counted on the graph, test key). Same pattern as radar_reverse.py: count first, call only
with --execute, gentle rate, 5 tries with 1*2**attempt s backoff on 429/5xx, no retry on other 4xx, whole response kept.
Radar docs (docs.radar.com/api, Routing > Distance): GET /v1/route/distance?origin=&destination=&modes=&units=metric&
departureTime=ISO; duration.value is minutes, distance.value metres.

Inputs: --rps (default 5), --limit N, --execute. Environment: GEO_SURREAL_URL, GEO_SURREAL_USER, GEO_SURREAL_PASS; with
--execute RADAR_KEY (never printed). Outputs: one JSON line with orders, already asked, to call, and with --execute the
counts answered and failed. Side effects (--execute only): Radar calls; one route_estimate row per call.
Runs on ovh-files, never the desktop. Usage:
    python3 radar_route.py                     # count only
    RADAR_KEY=... python3 radar_route.py --execute
"""

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

RADAR = "https://api.radar.io/v1/route/distance"
MAX_RETRIES, RETRY_BASE = 5, 1


def surreal(sql: str, variables: dict | None = None) -> list:
    """Run SurrealQL over HTTP against analysis/geo2 and return the per-statement results; exits on any error."""
    token = base64.b64encode(f"{os.environ['GEO_SURREAL_USER']}:{os.environ['GEO_SURREAL_PASS']}".encode()).decode()
    body = sql if not variables else "".join(f"LET ${k} = {json.dumps(v)};\n" for k, v in variables.items()) + sql
    request = urllib.request.Request(os.environ["GEO_SURREAL_URL"].rstrip("/") + "/sql", data=body.encode("utf-8"), headers={
        "Authorization": f"Basic {token}", "surreal-ns": "analysis", "surreal-db": "geo2", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        results = json.load(response)
    bad = [r for r in results if r.get("status") != "OK"]
    if bad:
        sys.exit(f"SurrealDB error: {json.dumps(bad[0])[:400]}")
    return [r.get("result") for r in results]


def call_radar(order: dict, api_key: str) -> tuple[int, str, dict]:
    """One route/distance call with the retry rule; returns (status, body, what was sent)."""
    sent = {"origin": order["a"], "destination": order["b"], "modes": order["mode"], "units": "metric", "departureTime": order["departure"]}
    url = RADAR + "?" + urllib.parse.urlencode(sent)
    for attempt in range(MAX_RETRIES):
        try:
            request = urllib.request.Request(url, headers={"Authorization": api_key, "User-Agent": "vestigia-geo/2.0", "Accept": "application/json"})
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, response.read().decode("utf-8"), sent
        except urllib.error.HTTPError as exc:
            if exc.code == 429 or 500 <= exc.code < 600:
                time.sleep(RETRY_BASE * 2 ** attempt)
                continue
            return exc.code, exc.read().decode("utf-8", "replace"), sent
        except (urllib.error.URLError, TimeoutError):
            time.sleep(RETRY_BASE * 2 ** attempt)
    return 0, "", sent


def store(order: dict, status: int, body: str, sent: dict) -> bool:
    """Write one route_estimate row (whole response); returns True when Radar gave a duration for the mode."""
    raw = None
    try:
        raw = json.loads(body) if body else None
    except json.JSONDecodeError:
        raw = None
    route = ((raw or {}).get("routes") or {}).get(order["mode"]) or {}
    minutes = (route.get("duration") or {}).get("value")
    row = {"sent": sent, "status": status, "raw": raw,
           "duration_s": float(minutes) * 60 if minutes is not None else None,
           "distance_m": (route.get("distance") or {}).get("value"),
           "geodesic_m": (((raw or {}).get("routes") or {}).get("geodesic") or {}).get("distance", {}).get("value")}
    row = {k: v for k, v in row.items() if v is not None}  # option<> fields take NONE (absent), not NULL
    surreal("UPSERT type::record('route_estimate', [$a, $b, $m, $h]) CONTENT object::extend($row, { called_at: time::now() }) RETURN NONE;",
            {"a": order["a"], "b": order["b"], "m": order["mode"], "h": order["h"], "row": row})
    return row["duration_s"] is not None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rps", type=float, default=5.0)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    orders = surreal("RETURN fn::route_orders();")[0]
    asked = {tuple(x) for x in (surreal("SELECT VALUE record::id(id) FROM route_estimate WHERE status = 200;")[0] or [])}
    todo = [o for o in orders if (o["a"], o["b"], o["mode"], o["h"]) not in asked]
    if args.limit:
        todo = todo[: args.limit]
    out = {"orders": len(orders), "already_asked": len(asked), "to_call": len(todo)}
    if not args.execute:
        print(json.dumps(out))
        return
    api_key = os.environ.get("RADAR_KEY", "")
    if not api_key:
        sys.exit("RADAR_KEY is not set")
    answered = failed = 0
    gap = 1.0 / max(args.rps, 0.1)
    for n, order in enumerate(todo, 1):
        started = time.monotonic()
        status, body, sent = call_radar(order, api_key)
        if status == 200 and store(order, status, body, sent):
            answered += 1
        else:
            store(order, status, body, sent)
            failed += 1
        if n % 250 == 0:
            print(json.dumps({"done": n, "answered": answered, "failed": failed}), flush=True)
        time.sleep(max(0.0, gap - (time.monotonic() - started)))
    print(json.dumps({**out, "answered": answered, "failed": failed}))


if __name__ == "__main__":
    main()
