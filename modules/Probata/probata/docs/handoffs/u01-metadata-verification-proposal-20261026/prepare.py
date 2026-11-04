"""Prepare inert raw-Git inputs and a conservative import inventory; never invoke Go or runtime code.
Inputs: pinned local Git commit and prior source receipt. Outputs: new local archive/manifests only.
Effects: local reads, hashing and exclusive proof writes. Not a compiler, test or network action.
"""
import gzip, hashlib, io, json, pathlib, re, subprocess, tarfile

ROOT = pathlib.Path.cwd()
OUT = ROOT / '.local/u01-metadata-verification-plan-20261026'
COMMIT = '53077c077a71142c43dcca775c14fd632b60c48d'
PREFIX = 'modules/Probata/probata/modules/engine/'
MODULE = 'github.com/Cursedpotential/probata/engine'
OLD = ROOT / '.local/u01-root-build-20261026/attempt1/logs/source-manifest.json'

def save(name, obj):
    """Write one new local JSON artifact exclusively; never replace an earlier receipt."""
    with (OUT/name).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(obj, stream, indent=2)

assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip() == COMMIT
tree = subprocess.check_output(['git','ls-tree','-r','-z',COMMIT,'--',PREFIX]).split(b'\0')
batch = subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
files = {}; rows = []; excluded = []
old = {r['path']:r for r in json.loads(OLD.read_text())['files'] if not r['excluded_build_output']}
archive = OUT/'current-source.tar.gz'
with archive.open('xb') as target, gzip.GzipFile(fileobj=target,mode='wb',mtime=0,filename='') as zipped, tarfile.open(fileobj=zipped,mode='w') as tar:
    for entry in tree:
        if not entry: continue
        metadata,path = entry.split(b'\t',1); mode,kind,oid = metadata.decode().split(); path=path.decode()
        assert kind=='blob' and mode in ('100644','100755'), (path,mode,kind)
        batch.stdin.write((oid+'\n').encode());batch.stdin.flush()
        header=batch.stdout.readline().split(); data=batch.stdout.read(int(header[2]));assert batch.stdout.read(1)==b'\n'
        row=dict(path=path,git_blob=oid,git_mode=mode,bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
        if path==PREFIX+'tool-gateway.exe':
            excluded.append(row|{'reason':'historical tracked executable output; never a compiler input'})
            continue
        vendor=path.startswith(PREFIX+'vendor/')
        row['vendor_reused']=vendor
        if vendor: assert path in old and row['sha256']==old[path]['sha256'] and row['bytes']==old[path]['bytes'],path
        row['unchanged_from_prior_stage']=path in old and row['sha256']==old[path]['sha256'] and row['bytes']==old[path]['bytes']
        rows.append(row)
        if path.endswith('.go'): files[path[len(PREFIX):]]=data.decode('utf-8')
        if not vendor:
            info=tarfile.TarInfo(path);info.size=len(data);info.mode=int(mode[-3:],8);info.mtime=0
            tar.addfile(info,io.BytesIO(data))
batch.stdin.close();assert batch.wait()==0
assert {r['path'] for r in rows if r['vendor_reused']}=={p for p in old if p.startswith(PREFIX+'vendor/')}
manifest=dict(source_commit=COMMIT,production_commit='b46e92ed3a220d411f802811655eb919c155fafd',test_commit='94ba4d9671b55e7a22200d37bf835d1579721941',files=rows,excluded=excluded,archive=dict(path=archive.name,bytes=archive.stat().st_size,sha256=hashlib.sha256(archive.read_bytes()).hexdigest()),prior_manifest_sha256=hashlib.sha256(OLD.read_bytes()).hexdigest(),removed_prior_paths=sorted(set(old)-{r['path'] for r in rows}))
save('CURRENT-SOURCE-MANIFEST.json',manifest)
oldtests=json.loads((ROOT/'.local/u01-root-build-20261026/attempt1/logs/selected-tests.json').read_text())
newtests=[]
for path,body in files.items():
    if path in ('postgres/context_native_metadata_reader_test.go','postgres/context_native_metadata_result_authority_test.go'):
        newtests += re.findall(r'^func (Test\w+)\(t \*testing.T\)',body,re.M)
assert len(newtests)==6
selected=[]
for name in newtests+oldtests:
    found=[(p,s[:m.start()].count('\n')+1) for p,s in files.items() if not p.startswith('vendor/') for m in re.finditer(r'^func '+re.escape(name)+r'\(t \*testing.T\)',s,re.M)]
    assert len(found)==1,(name,found)
    path,line=found[0]; selected.append(dict(name=name,path=path,line=line,package='./'+str(pathlib.PurePosixPath(path).parent)))
save('SELECTED-TESTS.json',selected)
own_hooks=[dict(path=p,line=s[:m.start()].count('\n')+1,signature=m.group(0)) for p,s in files.items() if not p.startswith('vendor/') for m in re.finditer(r'^func (?:TestMain|init)\(',s,re.M)]
assert not own_hooks,own_hooks

def imports(source):
    """Collect declared import paths without executing source; all OS/tag variants remain conservative."""
    blocks=re.findall(r'^import\s*\((.*?)^\)',source,re.M|re.S)
    singles=re.findall(r'^import\s+([^\n]+)',source,re.M)
    return sorted(set(re.findall(r'"([^"\n]+)"','\n'.join(blocks+singles))))

seeds={row['package'][2:] for row in selected}
queue=list(seeds); seen=set(); unresolved=[]; initialized=[]; visited=[]
while queue:
    directory=queue.pop()
    if directory in seen:continue
    seen.add(directory)
    packagefiles=[p for p in files if str(pathlib.PurePosixPath(p).parent)==directory and (not p.endswith('_test.go') or directory in seeds)]
    for p in packagefiles:
        s=files[p];visited.append(p)
        initlines=[s[:m.start()].count('\n')+1 for m in re.finditer(r'^func init\(',s,re.M)]
        varlines=[s[:m.start()].count('\n')+1 for m in re.finditer(r'^var\s',s,re.M)]
        if initlines or varlines: initialized.append(dict(path=p,init_lines=initlines,var_lines=varlines))
        for imp in imports(s):
            if '.' not in imp.split('/')[0]:continue
            candidate=imp[len(MODULE)+1:] if imp.startswith(MODULE+'/') else 'vendor/'+imp
            if any(str(pathlib.PurePosixPath(f).parent)==candidate for f in files):queue.append(candidate)
            else:unresolved.append(dict(from_file=p,import_path=imp))
save('IMPORT-AUDIT.json',dict(method='conservative all OS/tag Go source import closure; not go list or compiler resolution',seed_packages=sorted(seeds),packages=sorted(seen),files=sorted(visited),own_TestMain_or_init=own_hooks,initialization_sites=initialized,unresolved_imports=unresolved))
summary=dict(source_files=len(rows),vendor_files=sum(r['vendor_reused'] for r in rows),source_bytes=sum(r['bytes'] for r in rows),archive=manifest['archive'],changed_from_old=[r['path'] for r in rows if not r['unchanged_from_prior_stage']],selected_parents=len(selected),import_packages=len(seen),initialization_files=len(initialized),unresolved=unresolved)
save('PREPARATION-SUMMARY.json',summary)
print(json.dumps(summary,indent=2))
