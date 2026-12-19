#!/usr/bin/env bash
# Flag GPS noise, twins and flips on every point of every geo source in SurrealDB analysis/geo. Runs ON ovh-files.
#
# Byline: Claude Code · Fable 5.2 · 2026-11-10
# Owner, 2026-11-10: noise is a soft flag behind an on/off switch; thresholds are geo_parameter rows (150 m stay radius).
#
# Inputs: db/surreal/0014_geo_noise.surql and 0015_geo_events.surql applied. Steps: fn::geo_detect_noise one calendar
#   month per request (about 5 s each; one long transaction stalls SurrealDB 4), then fn::geo_event_point_flags per
#   month, then fn::geo_noise_summary. Prints each month's counts.
# Side effects: updates noise, noise_reason, stay_center, twin_of, twin_m, flip, flip_m on geo_point_d and the point
#   counts on geo_event. Never deletes and never writes raw tables. Safe to re-run (after a parameter change).
# Usage (from the desktop, runs remotely and detached):
#   ssh root@100.91.190.107 'cat > /tmp/noise.sh; nohup bash /tmp/noise.sh > /tmp/noise.log 2>&1 < /dev/null & echo $! > /tmp/noise.pid' < ops/detect_noise.sh
set -euo pipefail
SR=$(docker ps --format '{{.Names}}' | grep '^surreal-analysis' | head -1)
ENVS=$(docker inspect "$SR" --format '{{range .Config.Env}}{{println .}}{{end}}')
SU=$(printf '%s\n' "$ENVS" | sed -n 's/^SURREAL_USER=//p')
SP=$(printf '%s\n' "$ENVS" | sed -n 's/^SURREAL_PASS=//p')
: "${SURREAL_URL:?Set SURREAL_URL}"
: "${SURREAL_NS:?Set SURREAL_NS}"
: "${SURREAL_DB:?Set SURREAL_DB}"
sql() {
  curl -sS -u "$SU:$SP" -H "surreal-ns: $SURREAL_NS" -H "surreal-db: $SURREAL_DB" -H 'Accept: application/json' \
       --data-binary @- "$SURREAL_URL"
}
last() { python3 -c 'import json,sys; r=json.load(sys.stdin); r=r if isinstance(r,list) else [r]; bad=[x for x in r if not isinstance(x,dict) or x.get("status")!="OK"]; print("ERR " + json.dumps(bad[:2])[:800] if bad else json.dumps(r[-1]["result"])[:800])'; }
echo "start $(date -Is)"
for s in $(echo 'SELECT VALUE record::id(id) FROM geo_source;' | sql | grep -oE '[0-9a-f]{64}' | sort -u); do
  src="type::record('geo_source', '$s')"
  span=$(echo "RETURN [time::format((SELECT VALUE time_utc FROM geo_point WHERE source = $src ORDER BY time_utc ASC LIMIT 1)[0], '%Y-%m'), time::format((SELECT VALUE time_utc FROM geo_point WHERE source = $src ORDER BY time_utc DESC LIMIT 1)[0], '%Y-%m')];" | sql | python3 -c 'import json,sys,re; r=json.load(sys.stdin)[-1]["result"]; assert all(re.fullmatch(r"[0-9]{4}-[0-9]{2}", x) for x in r), r; print(r[0], r[1])')
  read -r m0 m1 <<<"$span"
  m="$m0"
  while [[ "$m" < "$m1" || "$m" == "$m1" ]]; do
    n=$(date -u -d "$m-01 +1 month" +%Y-%m)
    echo "noise $m: $(echo "RETURN fn::geo_detect_noise($src, d'$m-01T00:00:00Z', d'$n-01T00:00:00Z');" | sql | last)"
    echo "event flags $m: $(echo "RETURN fn::geo_event_point_flags($src, d'$m-01T00:00:00Z', d'$n-01T00:00:00Z');" | sql | last)"
    m="$n"
  done
  echo "summary: $(echo "RETURN fn::geo_noise_summary($src);" | sql | last)"
done
echo "done $(date -Is)"
