from pathlib import Path
import json,subprocess,hashlib,tarfile,gzip,re,shutil
b=Path('.local/u01-native-activities-20261026');e=b/'evidence';out=Path('modules/Probata/probata/docs/handoffs/u01-native-activities-20261026');out.mkdir(exist_ok=True)
commit=subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()
before=json.loads((e/'native-activities-source-before.json').read_text());after=json.loads((e/'native-activities-source-after.json').read_text())
assert before['files']==after['files'] and not before['mismatches'] and not after['mismatches']
manifest=json.loads((b/'source-manifest.json').read_text());assert len(manifest['files'])==len(after['files'])
p=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
rows=[];crlf=[];mismatches=[]
for row in after['files']:
 name=row['path'];p.stdin.write((commit+':'+name+'\n').encode());p.stdin.flush();header=p.stdout.readline().decode().strip().split();assert len(header)==3,name
 raw=p.stdout.read(int(header[2]));assert p.stdout.read(1)==b'\n'
 digest=hashlib.sha256(raw).hexdigest()
 assert digest==row['sha256'],name
 local=Path(name).read_bytes()
 if local!=raw:
  assert local.replace(b'\r\n',b'\n')==raw,name
  crlf.append(name)
 rows.append({**row,'git_blob':header[0]})
p.stdin.close();p.wait()
with tarfile.open(b/'source-v3.tar') as archive:
 members=[m for m in archive if m.isfile()];assert len(members)==len(rows)
 pins={r['path']:r['sha256'] for r in rows}
 for member in members:assert hashlib.sha256(archive.extractfile(member).read()).hexdigest()==pins[member.name]
inputs=json.loads((e/'native-activities-source-readback.json').read_text())
missing=[]
for row in inputs['files']:
 if row['path'] not in pins:missing.append(row['path'])
 else:assert row['sha256']==pins[row['path']],row['path']
extra_process=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
for row in inputs['files']:
 if row['path'] not in missing:continue
 name=row['path'];extra_process.stdin.write((commit+':'+name+'\n').encode());extra_process.stdin.flush();header=extra_process.stdout.readline().decode().strip().split();assert len(header)==3,name
 raw=extra_process.stdout.read(int(header[2]));assert extra_process.stdout.read(1)==b'\n'
 assert hashlib.sha256(raw).hexdigest()==row['sha256'],name
 rows.append({**row,'git_blob':header[0]});pins[name]=row['sha256']
extra_process.stdin.close();extra_process.wait()
opened=json.loads((e/'native-activities-opened-inputs.json').read_text());assert all(n in pins for n in opened)
files=[]
for source in sorted(e.iterdir()):
 raw=source.read_bytes()
 if 'dependencies' in source.name or 'source-' in source.name:
  name=source.name+'.gz';(out/name).write_bytes(gzip.compress(raw,mtime=0))
 else:name=source.name;shutil.copyfile(source,out/name)
 files.append({'file':name,'sha256':hashlib.sha256((out/name).read_bytes()).hexdigest(),'uncompressed_sha256':hashlib.sha256(raw).hexdigest()})
(out/'raw-git-source-inventory.json.gz').write_bytes(gzip.compress(json.dumps(rows,indent=2).encode(),mtime=0))
deps=[]
for phase in ('before','after'):
 d=json.loads((e/('native-activities-native-dependencies-'+phase+'.json')).read_text());deps.append(d)
assert deps[0]['installed_files']==deps[1]['installed_files']
assert deps[0]['executable_sha256']==deps[1]['executable_sha256']
log=(b/'go.log').read_text();assert '\nFAIL' not in log and '--- FAIL:' not in log
python=(b/'python.log').read_text();assert '110 passed' in python
summary={'source_commit':commit,'prior_source_commit':subprocess.check_output(['git','rev-parse',commit+'^']).decode().strip(),'raw_git_files_checked':len(rows),'archive_files_checked':len(members),'archive_sha256':hashlib.sha256((b/'source-v3.tar').read_bytes()).hexdigest(),'source_before_after_equal':True,'before_after_file_count':len(after['files']),'additional_unchanged_runner_inputs_checked_against_git':len(missing),'mismatches':[],'go_dependency_input_files':len(inputs['files']),'observed_python_repository_inputs':len(opened),'local_crlf_only_paths':crlf,'go':after['go_version'],'go_executable_sha256':after['go_executable_sha256'],'python_tests_passed':110,'go_top_level_passed':len(re.findall(r'^--- PASS:',log,re.M)),'go_named_passed_including_subtests':len(re.findall(r'^\s*--- PASS:',log,re.M)),'race':True,'native_installed_distributions':len(deps[0]['distributions']),'native_installed_files':len(deps[0]['installed_files']),'native_dependency_before_after_equal':True,'files':files,'limitations':['SDK workflow and synthetic replay history; no Temporal namespace execution.','Actual isolated PostgreSQL and native producer/inspector; fixture originals, workflow status and catalog placement metadata are synthetic.','Dependency capture pins installed Python and Go/vendor inputs; loaded-module manifests describe their capture process, not all producer imports or host OS.','No deployment, HTTP/UI integration, graph authority or owner acceptance.']}
(out/'verification.json').write_text(json.dumps(summary,indent=2)+'\n')
for n in ['go.log','python.log','baseline.log','initial.log','before-baseline-fix.log','before-raw-git.log']:
 shutil.copyfile(b/n,out/n.replace(".log","-tests.txt"))
for source in b.glob('*.py'):shutil.copyfile(source,out/source.name)
print(json.dumps({k:v for k,v in summary.items() if k not in ['files','local_crlf_only_paths','limitations']}))
