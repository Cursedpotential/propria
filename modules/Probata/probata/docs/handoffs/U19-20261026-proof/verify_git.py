"""Verify returned U19 source hashes against raw committed blobs and retain a local receipt.

Inputs: final source commit and returned remote proof. Output: verification.json. Effects:
reads Git and writes this proof only. Choose for delivery identity, not runtime acceptance.
"""
import hashlib
import json
from pathlib import Path
import subprocess

root = Path(subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], text=True).strip())
proof = root / 'modules/Probata/probata/docs/handoffs/U19-20261026-proof'
source_commit = '28605226289e7a316441f14fa0e8db51871a8b5d'
remote = json.loads((proof / 'raw/raw-source-readback.json').read_text())
paths = list(remote['before_sources'])
raw = subprocess.check_output(['git', 'cat-file', '--batch'], input=''.join(f'{source_commit}:{path}\n' for path in paths).encode())
offset = 0
mismatches = []
for path in paths:
    end = raw.index(b'\n', offset)
    oid, kind, size = raw[offset:end].decode().split()
    assert kind == 'blob'
    offset = end + 1
    blob = raw[offset:offset + int(size)]
    offset += int(size) + 1
    actual = hashlib.sha256(blob).hexdigest()
    if actual != remote['before_sources'][path] or actual != remote['after_sources'][path]:
        mismatches.append(path)
assert not mismatches, mismatches
baseline = '7f6bb498905c26709134bcefeaffb0031e73c152'
creation_base = '953d3eea7064642ab428cefa1915a9f041095d0f'
ledger = 'modules/Probata/probata/modules/workbench/web/src/components/activity/activity-operations-ledger.tsx'
contract = 'modules/Probata/probata/modules/workbench/web/smoke/proffer-operations.contract.test.mjs'
blobs = {ref: {path: subprocess.check_output(['git', 'rev-parse', f'{ref}:{path}'], text=True).strip() for path in [ledger, contract]} for ref in [baseline, creation_base, source_commit]}
artifacts = {str(p.relative_to(proof)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(proof.rglob('*')) if p.is_file() and p.name != 'verification.json'}
result = {'source_commit': source_commit, 'implementation_commit': subprocess.check_output(['git', 'rev-parse', '9e13fe389'], text=True).strip(), 'creation_base': creation_base, 'managed_runtime_baseline': baseline, 'checked_files': len(paths), 'raw_git_mismatches': mismatches, 'source_blobs': blobs, 'artifacts_sha256': artifacts, 'gates': remote['gates'], 'dependencies_unchanged': remote['dependencies_unchanged'], 'production_components': True, 'controlled_http_fixtures': True, 'deployed': False, 'owner_accepted': False}
(proof / 'verification.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'checked_files': len(paths), 'mismatches': mismatches, 'source_commit': source_commit, 'proof_files': len(artifacts)}))
