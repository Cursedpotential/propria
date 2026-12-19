#!/usr/bin/env bash
# Merge the old Radar answers in PostgreSQL traceiq into SurrealDB analysis/geo. Runs ON ovh-files.
#
# Byline: Claude Code · Opus 5.5 · 2026-11-10
# Owner, 2026-11-10 05:37: existing Radar/Google data can be merged "as long as it checks out".
#
# Inputs: traceiq geo.legacy_radar_cache (read-only) in the probata-db container; schema
#   db/surreal/0006_geo_radar_merge.surql already applied to surreal-analysis.
# Steps: stream every legacy row into geo_radar_stage (100 rows per INSERT (500 hit the HTTP body limit), from psql straight into
#   SurrealDB's HTTP /sql endpoint: nothing written to disk), then fn::geo_radar_stage_to_copy,
#   the four fn::geo_radar_merge_* steps (each its own transaction), and fn::geo_link for every geo_source. Prints each step's result.
# Side effects: replaces geo_radar_stage and geo_radar_copy; adds new request coordinates to
#   geo_radar and provenance fields to the existing ones; rebuilds geo_radar_cell; relinks
#   geo_visit_d / geo_point_d. Never writes PostgreSQL. Logins come from each container's own env
#   and are never printed.
# Why HTTP: `surreal sql` reading a pipe runs one line at a time, and `surreal import` in 4.0
#   requires OPTION IMPORT, which skips field processing.
# When to use: once, or again after traceiq's legacy cache changes (every step is re-runnable).
# Usage (from the desktop, runs remotely and detached; the log is removed after reading):
#   ssh root@100.91.190.107 'cat > /tmp/mlr.sh && nohup bash /tmp/mlr.sh > /tmp/mlr.log 2>&1 &' < ops/merge_legacy_radar.sh
set -euo pipefail
PG=$(docker ps --format '{{.Names}}' | grep '^probata-db-' | head -1)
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
echo "start $(date -Is) pg=$PG surreal=$SR"

echo 'DELETE geo_radar_stage;' | sql > /dev/null
n=0
STAGE_SQL=$(cat <<'SQL'
SET default_transaction_read_only = on;
SELECT 'INSERT IGNORE INTO geo_radar_stage ' ||
       jsonb_agg(jsonb_build_object('id', legacy_id, 'legacy_id', legacy_id, 'source_file', source_file, 'row', row_json))::text ||
       ' RETURN NONE;'
FROM (SELECT legacy_id, source_file, row_json, (row_number() OVER (ORDER BY legacy_id) - 1) / 100 AS b
      FROM geo.legacy_radar_cache) t
GROUP BY b ORDER BY b;
SQL
)
# Process substitution, not a pipe, so the counter survives the loop; stage ids = legacy_id, so a
# repeated or overlapping run cannot duplicate rows.
while IFS= read -r line || [ -n "$line" ]; do
  [ "${line#INSERT}" = "$line" ] && continue
  out=$(printf '%s' "$line" | sql)
  case "$out" in *'"status":"OK"'*) n=$((n+1));; *) echo "batch failed: ${out:0:400}";; esac
done < <(printf '%s\n' "$STAGE_SQL" | docker exec -i "$PG" sh -c 'psql -X -A -t -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d traceiq')
echo "batches ok: $n"
echo "staged: $(echo 'RETURN (SELECT count() AS n FROM geo_radar_stage GROUP ALL)[0].n;' | sql | last)"
echo "copies: $(echo 'RETURN fn::geo_radar_stage_to_copy();' | sql | last)"
for step in geo_radar_merge_reset geo_radar_merge_new geo_radar_merge_check geo_radar_merge_finish; do
  echo "$step: $(echo "RETURN fn::$step();" | sql | last)"
done
for s in $(echo 'SELECT VALUE record::id(id) FROM geo_source;' | sql | grep -oE '[0-9a-f]{64}' | sort -u); do
  echo "link $s: $(echo "RETURN fn::geo_link(type::record('geo_source', '$s'));" | sql | last)"
done
echo "done $(date -Is)"
