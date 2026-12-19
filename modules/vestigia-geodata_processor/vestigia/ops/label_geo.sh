#!/usr/bin/env bash
# Write the address, place-name and Maps-link labels on every geo record in SurrealDB analysis/geo. Runs ON ovh-files.
#
# Byline: Claude Code · Opus 5.5 · 2026-11-10
# Owner, 2026-11-10: every enriched view carries an address and place name, the Google place as its own label,
# and a clickable Google Maps link.
#
# Inputs: db/surreal/0007_geo_labels.surql already applied. Steps, each its own request and transaction:
#   fn::geo_label_visits and fn::geo_label_points per geo_source, then fn::geo_label_activities one calendar
#   year at a time (a single all-years call ran 25 minutes without committing). Prints each step's result.
# Side effects: updates the label fields on geo_visit_d, geo_point_d, geo_activity_d. Never writes raw tables.
#   The login comes from the surreal-analysis container's own env and is never printed.
# When to use: after fn::geo_link, after a Radar or Google enrichment change, or after a label rule change.
# Usage (from the desktop, runs remotely and detached):
#   ssh root@100.91.190.107 'cat > /tmp/lbl.sh; nohup bash /tmp/lbl.sh > /tmp/lbl.log 2>&1 < /dev/null & echo $! > /tmp/lbl.pid' < ops/label_geo.sh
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
last() { python3 -c 'import json,sys; r=json.load(sys.stdin); bad=[x for x in r if x.get("status")!="OK"]; print(json.dumps(bad[:2] if bad else r[-1]["result"]))'; }
echo "start $(date -Is)"
for s in $(echo 'SELECT VALUE record::id(id) FROM geo_source;' | sql | grep -oE '[0-9a-f]{64}' | sort -u); do
  src="type::record('geo_source', '$s')"
  echo "visits: $(echo "RETURN fn::geo_label_visits($src);" | sql | last)"
  echo "points: $(echo "RETURN fn::geo_label_points($src);" | sql | last)"
  span=$(echo "RETURN [time::year(math::min((SELECT VALUE start_utc FROM geo_activity WHERE source = $src))), time::year(math::max((SELECT VALUE start_utc FROM geo_activity WHERE source = $src)))];" | sql | python3 -c 'import json,sys; r=json.load(sys.stdin)[-1]["result"]; print(r[0], r[1])')
  read -r y0 y1 <<<"$span"
  for y in $(seq "$y0" "$y1"); do
    echo "activities $y: $(echo "RETURN fn::geo_label_activities($src, d'$y-01-01T00:00:00Z', d'$((y+1))-01-01T00:00:00Z');" | sql | last)"
  done
done
echo "done $(date -Is)"
