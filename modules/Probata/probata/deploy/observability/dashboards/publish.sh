#!/usr/bin/env bash
# Publish (create or replace) the stack dashboards in OpenObserve. Run on ovh-files next to build_dashboards.py.
# Inputs: /data/probata/secrets/openobserve/root-password. Effects: POST or PUT /api/default/dashboards per dashboard.
set -euo pipefail
cd "$(dirname "$0")"
python3 build_dashboards.py >/dev/null
pw=$(cat /data/probata/secrets/openobserve/root-password); O=http://100.91.190.107:5080/api/default
existing=$(curl -s -u "admin@propria.local:$pw" "$O/dashboards")
for f in stacks.json stack-detail.json; do
  title=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["title"])' "$f")
  id=$(printf '%s' "$existing" | python3 -c 'import json,sys
t=sys.argv[1]; d=json.load(sys.stdin)
for x in d.get("dashboards",[]):
    v=x.get("v5") or x.get("v8") or x
    if v.get("title")==t: print(v.get("dashboardId") or x.get("dashboard_id","")); break' "$title")
  if [ -n "$id" ]; then
    hash=$(printf '%s' "$existing" | python3 -c 'import json,sys
d=json.load(sys.stdin)
for x in d.get("dashboards",[]):
    if (x.get("v5") or {}).get("dashboardId")==sys.argv[1] or x.get("dashboard_id")==sys.argv[1]: print(x.get("hash","")); break' "$id")
    code=$(curl -s -o /tmp/o2d.out -w '%{http_code}' -u "admin@propria.local:$pw" -H 'Content-Type: application/json' -X PUT "$O/dashboards/$id?folder=default&hash=$hash" --data-binary @"$f")
  else
    code=$(curl -s -o /tmp/o2d.out -w '%{http_code}' -u "admin@propria.local:$pw" -H 'Content-Type: application/json' -X POST "$O/dashboards?folder=default" --data-binary @"$f")
  fi
  echo "$title: HTTP $code $(head -c 300 /tmp/o2d.out)"; rm -f /tmp/o2d.out
done
