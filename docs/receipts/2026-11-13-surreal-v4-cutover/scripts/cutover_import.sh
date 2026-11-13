#!/bin/sh
# Cutover step: import the patched parts into surreal-analysis, smallest database first, stopping on the first failure.
# Byline: Claude Code · Opus 5.5 · 2026-11-13. Runs on ovh-files as root. Creds from /root/.secrets/surreal-cutover-admin.json.
# Each database is removed first (rehearsal copies), then imported part by part. Log: final-20261113/import/import.log
X=/data/probata/exchange/surreal-docs/final-20261113/import
A=$(docker ps --format '{{.Names}}' | grep '^surreal-analysis' | head -1)
AU=$(python3 -c 'import json;print(json.load(open("/root/.secrets/surreal-cutover-admin.json"))["analysis"]["user"])')
AP=$(python3 -c 'import json;print(json.load(open("/root/.secrets/surreal-cutover-admin.json"))["analysis"]["pass"])')
L=$X/import.log
echo "start $(date -u +%FT%TZ) container=$A" >> $L
for p in court_filing_system/documents propria/platform brain/brain_system intake/context probata_memory/memory \
         brain/brain_tenant_context container_studio/workspace consignatio/intake probata/docs propria/index; do
  ns=${p%/*}; db=${p#*/}
  echo "REMOVE DATABASE IF EXISTS \`$db\`;" | docker exec -i -e SURREAL_USER="$AU" -e SURREAL_PASS="$AP" $A /surreal sql -e http://127.0.0.1:8000 --hide-welcome --json --ns $ns >> $L 2>&1
  for f in $(ls $X/${ns}__${db}.part*.surql | sort); do
    s=$(date +%s)
    docker exec -e SURREAL_USER="$AU" -e SURREAL_PASS="$AP" $A /surreal import -e http://127.0.0.1:8000 --ns $ns --db $db /exchange/final-20261113/import/$(basename $f) >> $L 2>&1
    rc=$?; echo "$p $(basename $f) rc=$rc secs=$(( $(date +%s)-s ))" >> $L
    [ $rc -ne 0 ] && { echo FAILED >> $L; exit 1; }
  done
done
echo "ALLDONE $(date -u +%FT%TZ)" >> $L
