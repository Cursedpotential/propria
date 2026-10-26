"""Read allowlisted worker storage coordinates without reading credential files.

Inputs: named live containers. Output: sanitized configuration JSON. Effects:
Docker inspect and /proc environment reads only; choose for binding discovery,
never as storage authorization, credential validation or deployment acceptance.
"""
import datetime
import json
import subprocess

container = 'proffer-evidence-f6kiic6d1upammgioqqz2q3h'
allowed = ['DOCUMENT_CONTEXT_ROOT', 'CONTEXT_SEARCH_DOCUMENT_COLLECTION', 'CONTEXT_SEARCH_WEAVIATE_URL', 'CONTEXT_CHUNKS_WEAVIATE_URL', 'AI_MASTER_ROOT', 'AI_CONTENT_ROOT', 'AI_CONTEXT_MASTER_ROOT', 'AI_CONTEXT_ROOT',
           'DERIVE_SCRATCH_DIR', 'DERIVED_ROOTS_JSON', 'TEMPORAL_TASK_QUEUE', 'TEMPORAL_NAMESPACE',
           'AI_CONTEXT_CATALOG_DATABASE_URL_FILE', 'SOURCE_PLACEMENT_DATABASE_URL_FILE',
           'SOURCE_PLACEMENT_BUCKET', 'SOURCE_PLACEMENT_PREFIX',
           'TOOLKIT_VALIDATION_B2_BUCKET', 'TOOLKIT_VALIDATION_B2_PREFIX']
script = '''import pathlib,json
allowed=ALLOWED
rows=[]
for p in pathlib.Path('/proc').glob('[0-9]*/comm'):
 try:
  comm=p.read_text().strip()
  if comm not in {'python','proffer-worker'}:continue
  env=dict(s.split('=',1) for s in (p.parent/'environ').read_bytes().decode().split(chr(0)) if '=' in s)
  if 'TEMPORAL_TASK_QUEUE' not in env:continue
  stores=json.loads(env.get('OBJECT_STORES_JSON','{}'))
  stores={k:v if isinstance(v,str) and v.startswith('/run/secrets/') else 'configured-nonstandard-value-withheld' for k,v in stores.items()}
  rows.append({'pid':p.parent.name,'comm':comm,'env':{k:env[k] for k in allowed if k in env},'absent':[k for k in allowed if k not in env],'object_store_credential_paths_only':stores})
 except (PermissionError,FileNotFoundError,ProcessLookupError):pass
print(json.dumps(rows))
'''.replace('ALLOWED', repr(allowed))
processes = json.loads(subprocess.check_output(['docker', 'exec', container, 'python', '-c', script]))
containers = []
for name in [container, 'proffer-starter-r1084s1lsm80fsv4ol9ocij0-20261016T125816']:
    data = json.loads(subprocess.check_output(['docker', 'inspect', name]))[0]
    containers.append({'name': name, 'image': data['Config']['Image'], 'image_id': data['Image'],
        'started_at': data['State']['StartedAt'],
        'mounts': [{'source': m['Source'], 'destination': m['Destination'], 'rw': m['RW']}
                   for m in data['Mounts'] if m['Destination'].startswith('/data/proffer/')]})
print(json.dumps({'checked_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'host': 'ovh-files', 'processes': processes, 'containers': containers,
    'credential_files_read': False, 'provider_or_database_calls': False}, indent=2))

