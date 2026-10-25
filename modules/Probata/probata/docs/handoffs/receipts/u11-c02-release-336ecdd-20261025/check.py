"""Verify the surgical deployed-base variant and freeze inputs before and after."""
import gzip, hashlib, json, os, pathlib, shutil, subprocess, time
base=pathlib.Path('/home/kasm-user/wb-u11-release-20261025')
prior=pathlib.Path('/home/kasm-user/wb-u11-20261025')
receipt=base/'receipts';receipt.mkdir(exist_ok=True)
manifest=json.loads((base/'manifest.json').read_text())
wb=base/'modules/Probata/probata/modules/workbench';web=wb/'web'
python_root=pathlib.Path('/home/kasm-user/.cache/uv/archive-v0/gwduCoPUCHTLLdCw')
python=python_root/'bin/python';assert python.is_file()
assert not (web/'node_modules').exists()
shutil.copytree(prior/'modules/Probata/probata/modules/workbench/web/node_modules',web/'node_modules',symlinks=True)
def inventory(root):
    result=[]
    for p in sorted(root.rglob('*')):
        if p.is_file():
            b=p.read_bytes();result.append({'path':p.relative_to(root).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
    return result
def freeze(phase):
    assert hashlib.sha256((base/'source.tar').read_bytes()).hexdigest()==manifest['archive_sha256']
    for f in manifest['files']:
        b=(base/f['path']).read_bytes();assert len(b)==f['bytes'] and hashlib.sha256(b).hexdigest()==f['sha256'],f['path']
    result={'phase':phase,'source_commit':manifest['commit'],'source_files_matched':len(manifest['files']),
            'archive_sha256':manifest['archive_sha256'],'node_modules':inventory(web/'node_modules'),
            'python_site_packages':inventory(python_root/'lib/python3.12/site-packages'),
            'dist':inventory(web/'dist'),'storybook':inventory(web/'storybook-static'),
            'harness':[{'path':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(base.iterdir()) if p.suffix in {'.py','.mjs'}]}
    (receipt/(phase+'-freeze.json.gz')).write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode(),mtime=0))
    return result
before=freeze('before')
env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(wb/'api'),WB_U11_TEST_HOST='wb-u11-release-pg-20261025',WB_U11_TEST_PASSWORD_FILE=str(base/'postgres.password'),STORYBOOK_DISABLE_TELEMETRY='1')
checks={}
def check(name,args,cwd):
    start=time.time()
    with (receipt/(name+'.log')).open('w') as log:
        r=subprocess.run([str(a) for a in args],cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT)
    checks[name]={'exit_code':r.returncode,'seconds':round(time.time()-start,2),'command':[str(a) for a in args]}
    (receipt/'checks.json').write_text(json.dumps(checks,indent=2))
    print(name,r.returncode,flush=True)
check('api',[python,'-m','pytest','--noconftest','-q','tests/test_imported.py','tests/test_imported_facade_compatibility.py','tests/test_imported_unlinked_pg.py'],wb/'api')
check('capture',[python,base/'capture.py'],wb/'api')
check('lint',['npm','run','lint'],web)
check('build',['npm','run','build'],web)
check('targeted-smoke',['node','--test','--test-concurrency=1','smoke/mobile-shell.contract.test.mjs','smoke/decoded-reader.contract.test.mjs'],web)
check('storybook',['npm','run','build-storybook'],web)
check('browser',['node',base/'browser.mjs'],web)
after=freeze('after')
delta={}
for label in ['node_modules','python_site_packages']:
    a={f['path']:f for f in before[label]};b={f['path']:f for f in after[label]}
    delta[label]={'before':len(a),'after':len(b),'added':[p for p in b if p not in a],
                  'absent_after':[p for p in a if p not in b],'changed':[p for p in a if p in b and a[p]!=b[p]]}
(receipt/'input-delta.json').write_text(json.dumps(delta,indent=2))
print(json.dumps(delta),flush=True)
