"""Inspect all sixteen original Takeout ZIP directories with stable native-version brackets.

Inputs: existing B2 export prefix and configured read-only SuperIndex reader.
Outputs: exclusive per-part member receipts and a version-bracketed set receipt.
Effects: ranged metadata reads and local VPS receipt writes only; no source changes.
Pick this over full extraction for candidate archive-to-extracted matching.
Byline: Codex GPT-6 2026-10-07.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import os
import re
from datetime import datetime, timezone

ROOT = Path('/data/consignatio/archive-pairing-20261007-run01')
PREFIX = 'consignatio/vault/v1/Archive/Takeout Data/Google Takeout/Takeout (1)'
CONTAINER = 'superindex-f12skzwshwp85b1k4lbgm0pp-021334437547'


def snapshot():
    """Read native IDs and sizes for the selected export without mutating B2.

    Inputs: fixed prefix. Outputs: sixteen numbered ZIP object records.
    Effects: one native metadata listing; use before and after ranged reads.
    """
    env = os.environ.copy()
    for line in Path('/data/consignatio/secrets/rclone-b2.env').read_text().splitlines():
        match = re.match(r'(?:export\s+)?(RCLONE_CONFIG_B2_[A-Z_]+)\s*=\s*(.*)$', line)
        if match:
            env[match[1]] = match[2].strip().strip(chr(34)).strip(chr(39))
    run = subprocess.run(['rclone', 'lsjson', 'b2:salem-data/' + PREFIX,
                          '--files-only', '--hash'], env=env, capture_output=True, text=True, check=True)
    rows = json.loads(run.stdout)
    selected = [r for r in rows if r['Name'].startswith('takeout-20231119T033545Z-') and r['Name'].endswith('.zip')]
    expected = {f'takeout-20231119T033545Z-{i:03}.zip' for i in range(1, 17)}
    if {r['Name'] for r in selected} != expected or any(not r.get('ID') for r in selected):
        raise ValueError('Incomplete export set or missing native version IDs')
    return sorted(selected, key=lambda r: r['Name'])


def main():
    """Save bounded ZIP directories and prove native object identities stayed stable.

    Inputs: sixteen selected objects. Outputs: member sets, hashes and per-part errors.
    Effects: metadata reads and exclusive receipts; errors do not stop independent parts.
    """
    before = snapshot()
    (ROOT / 'takeout-set-before.json').write_text(json.dumps(before), encoding='utf-8') if not (ROOT / 'takeout-set-before.json').exists() else None
    results = []
    for row in before:
        key = PREFIX + '/' + row['Name']
        code = '''import dataclasses,json,httpx
from casebible_index.config import Settings
from casebible_index.archive_members import list_members
from casebible_index.object_store import ObjectStore,ReadCounters,configured_credentials
def require_partial(response):
    """Reject a full-object response before httpx reads its body; accept ranged metadata only."""
    if response.status_code != 206:
        raise ValueError('Expected partial content for ZIP metadata')
settings=Settings.from_env().resolved()
counters=ReadCounters()
with httpx.Client(timeout=120,event_hooks={'response':[require_partial]}) as client:
    store=ObjectStore(configured_credentials(settings.object_store_scheme),settings.vault_bucket,httpx.AsyncClient(),counters=counters)
    members=list_members(store,KEY,SIZE,client,limit=0)
print(json.dumps({'byline':'Codex GPT-6 2026-10-07','archive_key':KEY,'archive_bytes':SIZE,'members':[dataclasses.asdict(m) for m in members],**counters.snapshot()}))
'''.replace('KEY', repr(key)).replace('SIZE', str(row['Size']))
        target = ROOT / (row['Name'] + '.members.json')
        try:
            if target.exists():
                raise ValueError('Existing receipt requires explicit reuse review')
            run = subprocess.run(['docker','exec','-i',CONTAINER,'python','-B','-'], input=code, text=True, capture_output=True, timeout=180, check=True)
            raw = run.stdout.encode('utf-8')
            data = json.loads(raw)
            with target.open('xb') as handle:
                handle.write(raw)
            results.append({'name':row['Name'],'status':'listed','members':len(data['members']),'sha256':hashlib.sha256(raw).hexdigest(),'receipt':str(target),'read_requests':data.get('requests'),'read_bytes':data.get('bytes_read')})
        except Exception as exc:
            results.append({'name':row['Name'],'status':'error','error_type':type(exc).__name__,'error':str(exc)[:250]})
        print(json.dumps(results[-1]), flush=True)
    after = snapshot()
    pins = lambda rows: [(r['Name'],r['Size'],r['ID']) for r in rows]
    result = {'byline':'Codex GPT-6 2026-10-07','observed_at':datetime.now(timezone.utc).isoformat(),'prefix':PREFIX,'before':before,'after':after,'versions_stable':pins(before)==pins(after),'parts':results,'limits':'Central-directory metadata only; no full ZIP hash, member-byte verification, source identity admission or placement.'}
    with (ROOT / 'takeout-set-members-receipt.json').open('x',encoding='utf-8') as handle:
        json.dump(result,handle)
    print(json.dumps({'parts':len(results),'listed':sum(r['status']=='listed' for r in results),'versions_stable':result['versions_stable']}),flush=True)


if __name__ == '__main__':
    main()
