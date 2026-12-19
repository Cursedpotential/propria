SR=$(docker ps --format '{{.Names}}' | grep '^surreal-analysis' | head -1)
ENVS=$(docker inspect "$SR" --format '{{range .Config.Env}}{{println .}}{{end}}')
SU=$(printf '%s\n' "$ENVS" | sed -n 's/^SURREAL_USER=//p'); SP=$(printf '%s\n' "$ENVS" | sed -n 's/^SURREAL_PASS=//p')
: "${SURREAL_URL:?Set SURREAL_URL}"
: "${SURREAL_NS:?Set SURREAL_NS}"
: "${SURREAL_DB:?Set SURREAL_DB}"
sql() { curl -sS -m 120 -u "$SU:$SP" -H "surreal-ns: $SURREAL_NS" -H "surreal-db: $SURREAL_DB" -H 'Accept: application/json' --data-binary @- "$SURREAL_URL"; }
echo 'INFO FOR DB; SELECT record::id(id) AS id, value, description FROM geo_parameter ORDER BY id;' | sql > /tmp/geomig/info.json
python3 - <<'PY'
import json,re,subprocess
d=json.load(open('/tmp/geomig/info.json'))
info=d[0]['result']; params=d[1]['result']
print('TABLES', len(info['tables']))
for name,defn in sorted(info['tables'].items()):
    kind='view' if ' AS SELECT' in defn else 'table'
    m=re.search(r"COMMENT '([^']*)'", defn)
    print(f"T|{name}|{kind}|{(m.group(1) if m else '')[:150]}")
print('FUNCTIONS', len(info['functions']))
for name,defn in sorted(info['functions'].items()):
    sig=re.search(r"fn::\w+\(([^)]*)\)", defn)
    m=re.search(r"COMMENT '([^']*)'\s*(PERMISSIONS|$)", defn)
    print(f"F|fn::{name}({sig.group(1) if sig else ''})|{(m.group(1) if m else '')[:170]}")
print('PARAMS', len(params))
for p in params: print(f"P|{p['id']}|{json.dumps(p['value'])}|{(p.get('description') or '')[:120]}")
PY
for t in geo_event geo_visit_d geo_point_d geo_gap geo_location_stats geo_home_base; do echo "SELECT count() AS n FROM $t GROUP ALL;" | sql | python3 -c "import json,sys; print('COUNT|$t|', json.load(sys.stdin)[0]['result'])"; done
