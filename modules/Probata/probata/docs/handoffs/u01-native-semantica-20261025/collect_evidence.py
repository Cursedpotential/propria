"""Copy exact synthetic result bytes and dependency readbacks into a retained evidence package."""
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

root = Path('/home/kasm-user/wb-u01-collections-20261024')
out = root / 'native-semantica-evidence-20261025'
out.mkdir(exist_ok=True)
rows = []


def copy_result(path, label, authority):
    raw = path.read_bytes()
    payload = json.loads(raw)
    assert payload['profile'] == 'retained-native-semantica/v1'
    (out / label).write_bytes(raw)
    rows.append({'file': label, 'original_ref': path.as_uri(), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw), 'authority_scope': authority, 'coverage': payload['coverage'], 'families': {name: len(payload[name]) for name in ('entities', 'facts', 'events', 'rejections', 'failures')}, 'result_version': hashlib.sha256(raw).hexdigest()})


native = sorted((root/'native-fixtures').glob('**/semantica-results/retained_extraction/*.json'), key=lambda p:p.stat().st_mtime, reverse=True)
for index, path in enumerate(native[:2]):
    copy_result(path, 'actual-sql-native-result-'+str(index+1)+'.json', 'Actual PostgreSQL-issued units and original registration; synthetic workflow progress/catalog placement and exports.')
selected = set()
for path in sorted((root/'result-fixtures').glob('native-semantica-*/results/retained_extraction/*.json'), key=lambda p:p.stat().st_mtime, reverse=True):
    payload = json.loads(path.read_bytes())
    if payload.get('profile') != 'retained-native-semantica/v1':
        continue
    count = payload['coverage']['counts']
    label = 'actual-python-partial-result.json' if count['failed'] else 'actual-python-full-result.json'
    if label not in selected and count['selected'] == 4:
        copy_result(path, label, 'Explicit fixture authority UUIDs; actual native decode/compose/publish/reopen and Semantica worker. SQL issuance is separately exercised above.')
        selected.add(label)
    if len(selected) == 2:
        break
assert len(rows) == 4
(out/'result-byte-manifest.json').write_text(json.dumps(rows, indent=2))
for name in ('native-semantica-opened-inputs.json','native-semantica-source-readback.json','native-semantica-pytest-dependencies.json','native-semantica-native-venv-dependencies.json'):
    shutil.copyfile(root/name, out/name)
with tarfile.open('/tmp/u01-native-semantica-evidence.tar','w') as archive:
    for path in sorted(out.iterdir()):
        archive.add(path, arcname=path.name)
print(json.dumps({'output':str(out),'results':len(rows),'files':len(list(out.iterdir()))}))
