"""Publish exact reconciliation Markdown through the guarded Docstore worker API.

Inputs are six fixed local documentation files and the existing SSH/container route.
Outputs are source/hash/readback and indexing receipts. Existing mirror sources are
retained by exact hash; no retractions, database fallback, or full reprocess occurs.
Use this bounded publisher when hosted MCP rejects its complete manifest with 413.
The service credential stays inside its existing container. No raw DB access occurs.
"""
import hashlib
import json
from pathlib import Path
import base64
import shlex
import subprocess

BASE = Path(__file__).resolve().parent
NAMES = [
    'RECONCILED-DONOR-ROUTES-20261030.md',
    'SURREAL-TOOLS-AND-SKILLS-20261030.md',
    'WORKTREE-RECONCILIATION.md',
    'FREE-AGENT-REVIEW.md',
    'STUDIO-STATUS-20261030.md',
    'README.md',
]
ROOTS = ['propria', 'probata', 'consignatio', 'consignatio-intake',
         'advocatio', 'vestigia', 'family-court-workbench']
CONTAINER = 'docstore-ywo2qvc5catoa79zgdur5o2j-20261030T081544'

REMOTE = r'''
import hashlib,json,os,sys,urllib.request
incoming=json.load(sys.stdin)
files=incoming['files']; roots=incoming['roots']
def call(action,payload):
    req=urllib.request.Request('http://127.0.0.1:8000/sources/'+action,
        data=json.dumps(payload).encode(), method='POST',
        headers={'Content-Type':'application/json',
                 'Authorization':'Bearer '+os.environ['DOCSTORE_API_TOKEN']})
    with urllib.request.urlopen(req,timeout=120) as response:
        return json.load(response)
expected={f['project']+'/'+f['path']:f['sha256'] for f in files}
first=call('plan',{'files':files,'roots':roots})
retained=[]
for key,sha in first.get('retracted_hashes',{}).items():
    project,path=key.split('/',1)
    retained.append({'project':project,'path':path,'sha256':sha,'retain_existing':True})
manifest=files+retained
plan=call('plan',{'files':manifest,'roots':roots})
if plan.get('retracted_sources') or set(plan.get('changed',[]))-set(expected):
    raise RuntimeError('Refusing unexpected source changes or retractions')
receipt=call('apply',{'files':manifest,'roots':roots,'plan_id':plan['plan_id'],'retract':[]})
if not receipt.get('verified') or any(receipt['actual_hashes'].get(k)!=v for k,v in expected.items()):
    raise RuntimeError('Source apply failed exact hash verification')
readback=call('read',{'paths':list(expected)})
if readback.get('missing') or readback.get('remaining'):
    raise RuntimeError('Source readback incomplete')
observed={f['key']:f for f in readback['files']}
for f in files:
    key=f['project']+'/'+f['path']; got=observed[key]
    if got['sha256']!=f['sha256'] or got['content']!=f['content']:
        raise RuntimeError('Source readback mismatch: '+key)
print(json.dumps({'status':'source-published-and-read-back',
    'transport':'existing guarded worker HTTP API over SSH; hosted MCP returned HTTP413',
    'container':incoming['container'],'plan_id':plan['plan_id'],
    'generation':receipt.get('generation'),'retained_count':len(retained),
    'changed':receipt.get('changed'),'retractions':[],'verified_hashes':expected,
    'indexing':'not-yet-requested','index_verification_paths':[f['path'] for f in files]}))
'''


def main():
    """Preserve the current mirror and publish selected bytes through existing HTTP guards."""
    files = []
    for name in NAMES:
        raw = (BASE / name).read_bytes()
        files.append({'project': 'propria',
                      'path': 'planning/donor-reconciliation-20261029/' + name,
                      'sha256': hashlib.sha256(raw).hexdigest(),
                      'content': raw.decode('utf-8')})
    encoded = base64.b64encode(REMOTE.encode()).decode()
    program = "import base64;exec(base64.b64decode('" + encoded + "'))"
    command = 'sudo -n docker exec -i ' + shlex.quote(CONTAINER) + ' python -c ' + shlex.quote(program)
    result = subprocess.run(['ssh', 'ovh-files-ts', command],
        input=json.dumps({'files':files,'roots':ROOTS,'container':CONTAINER}).encode(),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240)
    if result.returncode:
        print(json.dumps({'ok':False,'exit_code':result.returncode,
                          'detail':result.stderr.decode(errors='replace')[-1600:]}))
        raise SystemExit(1)
    receipt = json.loads(result.stdout)
    (BASE / 'DOCSTORE-PUBLICATION-20261030.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in receipt.items() if k!='verified_hashes'}),flush=True)


if __name__ == '__main__':
    main()
