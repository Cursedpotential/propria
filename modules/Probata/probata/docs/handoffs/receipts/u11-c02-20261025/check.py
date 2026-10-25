import hashlib, json, os, pathlib, subprocess
base=pathlib.Path('/home/kasm-user/wb-u11-20261025')
receipt=base/'receipts'; receipt.mkdir(exist_ok=True)
manifest=json.loads((base/'manifest.json').read_text())
assert hashlib.sha256((base/'source.tar').read_bytes()).hexdigest()==manifest['archive_sha256']
for f in manifest['files']:
    b=(base/f['path']).read_bytes()
    assert len(b)==f['bytes'] and hashlib.sha256(b).hexdigest()==f['sha256'],f['path']
(receipt/'source-readback.json').write_text(json.dumps({'commit':manifest['commit'],'matched_files':len(manifest['files']),'archive_sha256':manifest['archive_sha256']},indent=2))
wb=base/'modules/Probata/probata/modules/workbench'
env=os.environ.copy(); env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(wb/'api'),WB_U11_TEST_HOST='wb-u11-pg-20261025',WB_U11_TEST_PASSWORD_FILE=str(base/'postgres.password'))
checks={}
def check(name, args, cwd):
    with (receipt/(name+'.log')).open('w') as log:
        result=subprocess.run(args,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT)
    checks[name]=result.returncode
    (receipt/'checks.json').write_text(json.dumps(checks,indent=2))
    print(name,result.returncode,flush=True)
uv=['uv','run','--offline','--no-project']
for package in ['fastapi','pytest','httpx','psycopg','psycopg-binary','pydantic-settings','boto3','PyJWT','duckdb','python-multipart']:
    uv+=['--with',package]
check('api',uv+['python','-m','pytest','--noconftest','-q','tests/test_imported.py','tests/test_imported_facade_compatibility.py','tests/test_imported_unlinked_pg.py'],wb/'api')
web=wb/'web'
check('npm-install',['npm','ci','--ignore-scripts','--no-audit','--no-fund'],web)
if checks['npm-install']==0:
    check('lint',['npm','run','lint'],web)
    check('build',['npm','run','build'],web)
    check('smoke',['node','--test','--test-concurrency=1']+[str(p) for p in sorted((web/'smoke').glob('*.test.mjs'))],web)
    check('storybook',['npm','run','build-storybook'],web)
