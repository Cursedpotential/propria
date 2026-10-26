"""Build an exact committed-source receipt from the isolated runner readback and transfer archive."""
from pathlib import Path
import hashlib, json, subprocess, tarfile

scratch = Path('.local/u01-mixed-membership-20261025')
out = Path('modules/Probata/probata/docs/handoffs/u01-mixed-membership-20261025')
out.mkdir(exist_ok=True)
verification = json.loads((scratch/'verification.json').read_text())
commit = verification['commit']
base = out.parent/'u01-native-digest-repair-20261025/verification.json'

def inventory(path):
    data = json.loads(path.read_text())
    rows = inventory(path.parent/data['base_manifest']) if 'base_manifest' in data else {}
    for row in data.get('files', []) + data.get('source_delta', []):
        rows[row['path']] = row
    for path in data.get('removed_paths', []):
        rows.pop(path, None)
    return rows

old = inventory(base)
current = {row['path']: row for row in verification['files']}
assert len(old) == 4396, len(old)
assert len(current) == 4402 and not verification['mismatches']
clean = lambda row: {key:row[key] for key in ('path','sha256','bytes','git_blob')}
delta = [clean(row) for name,row in current.items() if name not in old or row['sha256'] != old[name]['sha256']]
assert len(delta) == 10, len(delta)
archive_rows = []
with tarfile.open(scratch/'source.tar') as archive:
    for member in archive.getmembers():
        data = archive.extractfile(member).read()
        raw = subprocess.check_output(['git','show',commit+':'+member.name])
        assert data == raw, member.name
        archive_rows.append({'path':member.name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
opened = json.loads((scratch/'opened-inputs.json').read_text())
assert all(name in current for name in opened)
base_raw = subprocess.check_output(['git','show',commit+':'+base.as_posix()])
receipt = {
    'source_commit':commit, 'repository_input_files':len(current), 'raw_git_blobs_checked':len(current),
    'mismatches':[], 'base_manifest':'../u01-native-digest-repair-20261025/verification.json',
    'base_manifest_raw_git_sha256':hashlib.sha256(base_raw).hexdigest(), 'source_delta':delta,
    'removed_paths':sorted(set(old)-set(current)),
    'archive_members_checked':len(archive_rows), 'archive_sha256':hashlib.sha256((scratch/'source.tar').read_bytes()).hexdigest(),
    'archive_members':archive_rows, 'observed_python_repository_inputs':len(opened),
    'observed_python_inputs_missing_from_inventory':[],
    'schema':clean(current['modules/Probata/probata/server/analysis/portable_master/schema.json']),
    'go':verification['go'],
    'proof_scope':'Go dependency/test/embed inventory, enumerated SQL and Python source families, schema/config/support files and all repository file opens/imports observed during the focused Python run. Installed interpreters, third-party Python packages, operating-system files and generated synthetic fixtures are outside this raw-Git repository-input proof.',
    'production_ddl_applied':False, 'deployed':False, 'shared_routes_or_activity_registry_changed':False
}
(out/'verification.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
for source,target in [('go.log','go-tests.txt'),('python.log','python-tests.txt'),('opened-inputs.json','opened-inputs.json'),('capture_sources.py','capture_sources.py'),('audit_source_reads.py','audit_source_reads.py'),('run_fixture.py','run_fixture.py'),('run_python.py','run_python.py'),('verify_sources.py','verify_sources.py'),('source-list.txt','source-list.txt'),('make_receipt.py','make_receipt.py')]:
    (out/target).write_text((scratch/source).read_text().rstrip()+'\n',encoding='utf-8')
print(json.dumps({k:receipt[k] for k in ['source_commit','repository_input_files','archive_members_checked','observed_python_repository_inputs','mismatches']}))
