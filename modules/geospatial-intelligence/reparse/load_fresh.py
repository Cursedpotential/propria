"""Load a verified, immutable Timeline ledger into the dedicated fresh database.
Usage: python3 load_fresh.py <ledger directory> <original file> <configured profile/namespace/database>.
Set GEO_CONNECTIONS_FILE to the private hosted connection registry.
"""
import sys, json, pathlib, hashlib, collections, requests

root = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "hosted"), str(root / "release")]
from adapter import credential, selection

LEDGER, SOURCE = map(pathlib.Path, sys.argv[1:3])
binding, profile = selection(sys.argv[3])
if binding.engine != "surrealdb" or (binding.auth_namespace, binding.auth_database) != (profile.namespace, profile.database):
    raise ValueError("Select the dedicated database-scoped import binding.")
endpoint = binding.endpoint
client = requests.Session()
client.trust_env = False
client.auth = (binding.username, credential(binding))
client.headers.update({
    "Accept": "application/json",
    "Surreal-NS": profile.namespace,
    "Surreal-DB": profile.database,
    "Surreal-Auth-NS": binding.auth_namespace,
    "Surreal-Auth-DB": binding.auth_database,
})

def query(sql, **params):
    r = client.post(endpoint,json={'method':'query','params':[sql,params],'id':1},timeout=90,allow_redirects=False)
    assert r.status_code==200,r.status_code
    replies = r.json()['result']
    for i,row in enumerate(replies):
        if row.get('status')!='OK':
            raise RuntimeError('Statement failed, inspect private diagnostics before retry: '+str(i)+' '+str(row.get('result'))[:180])
    return [x['result'] for x in replies]

def digest(b):
    return hashlib.sha256(b).hexdigest()

def packed(v):
    return json.dumps(v,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False)

def rows(file):
    with (LEDGER/(file+'.ndjson')).open(encoding='utf8') as f:
        for line in f: yield json.loads(line)

if query("RETURN [session::ns(), session::db()];") != [[profile.namespace, profile.database]]:
    raise RuntimeError("Database scope does not match the configured import target.")
manifest=json.loads((LEDGER/'manifest.json').read_bytes())
source,=manifest['sources']
assert source['source_sha256']==digest(SOURCE.read_bytes())
assert source['source_bytes']==SOURCE.stat().st_size
assert source['source_locator']=='urn:sha256:'+source['source_sha256']
for file,a in manifest['artifacts'].items():
    assert digest((LEDGER/a['path']).read_bytes())==a['sha256']
    assert a.get('raw',0)==a['total'] and a.get('accepted',0)==a['total'],file
print('Manifest and original verified',flush=True)
families={'segments':'segment','children':'provider_event','points':'path_point','profiles':'provider_profile'}
assert not any(v for k,v in source['rows'].items() if k not in families)
def load(table, data):
    existing=query(f'SELECT VALUE occurrence_id FROM {table};')[0]
    existing=set(existing)
    expected={}
    pending=[]
    def flush():
        if not pending: return
        query(f'INSERT INTO {table} $batch RETURN NONE;', batch=pending)
        pending.clear()
    for item in data:
        key=item['occurrence_id']
        assert key not in expected
        expected[key]=item['fingerprint']=digest(packed(item).encode())
        if key not in existing:
            pending.append(dict(item,id='r'+key))
        if len(pending)==500:flush()
    flush()
    assert existing<=expected.keys()
    found={}
    for start in range(0,len(expected)+1,500):
        rows=query(f'SELECT * FROM {table} ORDER BY id LIMIT 500 START {start};')[0]
        for row in rows:
            rec=row.pop('id')
            key=row['occurrence_id']
            assert rec==table+':r'+key
            fp=row.pop('fingerprint')
            # Geometry values may be returned as a native GeoJSON object.
            assert fp==expected[key] and key not in found
            if 'location' in row:
                point=row.pop('location')
                assert point['type']=='Point'
                assert point['coordinates']==row['normalized']['position']['coordinates']
                row['location']=point
            # SurrealDB RPC returns datetimes in canonical UTC. Restore source
            # display precision only after verifying the returned instant.
            for field in ("start", "end", "time"):
                stamp = (row.get("normalized") or {}).get(field)
                if not stamp or "epoch_ns" not in stamp:
                    continue
                from datetime import datetime, timezone
                seconds, ns = divmod(int(stamp["epoch_ns"]), 10**9)
                base = datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
                precision = stamp["precision_digits"]
                digits = f"{ns:09d}"[:precision]
                returned = stamp["utc"]
                assert returned.endswith("Z") and returned[:-1].split(".")[0]==base
                assert int((returned[:-1].partition(".")[2] or "").ljust(9, "0"))==ns
                stamp["utc"]=base+("." + digits if precision else "")+"Z"
            if digest(packed(row).encode())!=fp:
                raise RuntimeError('Readback differs for '+table+' '+key[:10])
            found[key]=fp
    assert expected==found
    count=query(f'SELECT count() AS n FROM {table} GROUP ALL;')[0]
    assert (count[0]['n'] if count else 0)==len(found)
    print('verified',table,len(found),digest(packed(found).encode()),flush=True)

def records(file):
    for row in rows(file):
        row['raw_json']=packed(row.pop('raw'))
        norm=row['normalized'] or {}
        if norm.get('position'):
            row['location']={'type':'Point','coordinates':norm['position']['coordinates']}
        t=norm.get('time') or norm.get('start')
        if t:row['time_ns']=int(t['epoch_ns'])
        yield row

def summaries():
    groups=collections.defaultdict(list)
    for row in rows('points'):
        groups[row['parent_occurrence_id']].append(row)
    for parent,pts in groups.items():
        pts.sort(key=lambda x:(int(x['normalized']['time']['epoch_ns']),x['ordinal']))
        ns=[int(x['normalized']['time']['epoch_ns']) for x in pts]
        intervals=[b-a for a,b in zip(ns,ns[1:])]
        repeats=len(pts)-len(set(packed(x['raw']) for x in pts))
        yield dict(occurrence_id=parent,point_count=len(pts),first_ns=ns[0],last_ns=ns[-1],
                   span_ns=ns[-1]-ns[0],exact_repeats=repeats,ties=intervals.count(0),
                   support_ns_by_max_gap_s={str(g):sum(i for i in intervals if i<=g*10**9) for g in [30,60,300]},
                   support_method='Adjacent sorted points within a path. No continuity inference.',
                   chronological_ordinals=[x['ordinal'] for x in pts])

for table in ['source_asset',*families.values(),'path_quality']:
    query(f'DEFINE TABLE IF NOT EXISTS {table} SCHEMALESS;')
load('source_asset',[dict(occurrence_id=source['source_id'],source_sha256=source['source_sha256'],
                           size_bytes=source['source_bytes'],locator=source['source_locator'],
                           expected=source['rows'],contract=manifest['contract'])])
for file,table in families.items():load(table,records(file))
load('path_quality',summaries())
for table in ['segment','provider_event','path_point']:
    query(f'DEFINE INDEX IF NOT EXISTS chronological ON TABLE {table} FIELDS time_ns;')
for table in ['provider_event','path_point']:
    query(f'DEFINE INDEX IF NOT EXISTS by_parent ON TABLE {table} FIELDS parent_occurrence_id;')
print('Fresh load reconciled',flush=True)
