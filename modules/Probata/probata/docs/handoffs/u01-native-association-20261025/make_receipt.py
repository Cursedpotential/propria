"""Build raw-Git, transfer, dependency and exact synthetic result evidence without changing source."""
from pathlib import Path
import gzip
import hashlib
import json
import subprocess
import tarfile

scratch = Path('.local/u01-native-association-20261025')
out = Path('modules/Probata/probata/docs/handoffs/u01-native-association-20261025')
out.mkdir(exist_ok=True)
verification = json.loads((scratch/'verification.json').read_text())
commit = verification['commit']
base = out.parent/'u01-native-semantica-20261025/verification.json'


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
assert len(old) == 4414 and len(current) == 4420 and not verification['mismatches']
clean = lambda row: {key:row[key] for key in ('path','sha256','bytes','git_blob')}
delta = [clean(row) for name,row in current.items() if name not in old or row['sha256'] != old[name]['sha256']]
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
    'mismatches':[], 'base_manifest':'../u01-native-semantica-20261025/verification.json',
    'base_manifest_raw_git_sha256':hashlib.sha256(base_raw).hexdigest(), 'source_delta':delta,
    'removed_paths':sorted(set(old)-set(current)),
    'archive_members_checked':len(archive_rows), 'archive_sha256':hashlib.sha256((scratch/'source.tar').read_bytes()).hexdigest(),
    'archive_members':archive_rows, 'observed_python_repository_inputs':len(opened),
    'observed_python_inputs_missing_from_inventory':[],
    'schema':clean(current['modules/Probata/probata/server/analysis/portable_master/schema.json']),
    'go':verification['go'],
    'proof_scope':'Go repository dependency/test/embed inventory, SQL, Python families, portable schema, pytest configuration and observed repository opens/imports. Installed Python/interpreter bytes are separately pinned by dependency-boundary.json and its complete compressed manifests; host OS and all dynamic file accesses are not claimed.',
    'production_ddl_applied':False, 'deployed':False, 'shared_routes_or_activity_registry_changed':False,
    'result_registration_available':True, 'graph_mapping_available':False
}
(out/'verification.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
dependencies = []
for suffix in ('pytest','native-venv'):
    source = scratch/'evidence'/('native-association-'+suffix+'-dependencies.json')
    raw = source.read_bytes()
    data = json.loads(raw)
    packed = gzip.compress(raw,mtime=0)
    name = suffix+'-dependencies.json.gz'
    (out/name).write_bytes(packed)
    dependencies.append({'boundary':suffix,'full_manifest':name,'manifest_sha256':hashlib.sha256(raw).hexdigest(),'compressed_sha256':hashlib.sha256(packed).hexdigest(),'python':data['python'],'executable':data['executable'],'executable_sha256':data['executable_sha256'],'installed_file_count':len(data['installed_files']),'loaded_module_count':len(data['loaded_module_files']),'distributions':[{k:d[k] for k in ('name','version')} for d in data['distributions']],'scope':data['scope'] if suffix=='pytest' else 'Actual native subprocess interpreter and installed dependency files captured immediately before final run; loaded modules in this manifest belong to the capture process, not the producer. Repository execution is exercised by the Go integration test.'})
(out/'dependency-boundary.json').write_text(json.dumps(dependencies,indent=2)+'\n')
for path in (scratch/'evidence').glob('actual-*.json'):
    (out/path.name).write_bytes(path.read_bytes())
(out/'result-byte-manifest.json').write_bytes((scratch/'evidence/result-byte-manifest.json').read_bytes())
for row in json.loads((out/'result-byte-manifest.json').read_text()):
    raw=(out/row['file']).read_bytes()
    assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
for row in json.loads((scratch/'u13-port.json').read_text()):
    raw=subprocess.check_output(['git','show',commit+':'+row['path']])
    assert hashlib.sha256(raw).hexdigest()==row['sha256'], row['path']
for extra in ('sql-readback.json','registered-native-binding.json','registered-native-receipt.json'):
    (out/extra).write_bytes((scratch/'evidence'/extra).read_bytes())
for source,target in [('go.log','go-tests.txt'),('python.log','python-tests.txt'),('opened-inputs.json','opened-inputs.json'),('capture_sources.py','capture_sources.py'),('capture_dependencies.py','capture_dependencies.py'),('collect_evidence.py','collect_evidence.py'),('capture_sql.py','capture_sql.py'),('audit_source_reads.py','audit_source_reads.py'),('run_fixture.py','run_fixture.py'),('run_python.py','run_python.py'),('verify_sources.py','verify_sources.py'),('source-list.txt','source-list.txt'),('make_receipt.py','make_receipt.py'),('package.py','package.py'),('u13-port.json','u13-port.json'),('legacy-writer.json','legacy-writer.json')]:
    (out/target).write_text((scratch/source).read_text().rstrip()+'\n',encoding='utf-8')
print(json.dumps({k:receipt[k] for k in ['source_commit','repository_input_files','archive_members_checked','observed_python_repository_inputs','mismatches']}))
print(json.dumps({'source_delta':len(delta),'dependencies':[(d['boundary'],d['installed_file_count']) for d in dependencies]}))
