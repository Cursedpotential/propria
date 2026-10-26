"""Prepare owned synthetic C02 release proof without installing dependencies."""
import pathlib, secrets, subprocess, time
devbox='devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857'
base='/home/kasm-user/wb-u11-release-20261025'
pg='wb-u11-release-pg-20261025'
def run(*args,**kwargs): return subprocess.run(args,check=True,**kwargs)
run('docker','exec',devbox,'mkdir','-p',base)
for name in ['source.tar','manifest.json','check.py','capture.py','browser.mjs']:
    run('docker','cp','/tmp/wb-u11-release-20261025/'+name,devbox+':'+base+'/'+name)
run('docker','exec',devbox,'tar','-xf',base+'/source.tar','-C',base)
pw=secrets.token_urlsafe(32)
envfile=pathlib.Path('/tmp/wb-u11-release-20261025/postgres.env')
envfile.write_text('POSTGRES_PASSWORD='+pw+'\nPOSTGRES_DB=wb_u11_20261025\n');envfile.chmod(0o600)
run('docker','run','-d','--name',pg,'--network','probata','--env-file',str(envfile),'probata-postgres:18-duckdb',stdout=subprocess.DEVNULL)
for attempt in range(30):
    r=subprocess.run(['docker','exec',pg,'pg_isready','-U','postgres','-d','wb_u11_20261025'],capture_output=True)
    if r.returncode==0:break
    time.sleep(1)
else:raise RuntimeError('isolated PG not ready')
run('docker','exec','-i',devbox,'python','-c',"import pathlib,sys;p=pathlib.Path(sys.argv[1]);p.write_text(sys.stdin.read());p.chmod(0o600)",base+'/postgres.password',input=pw,text=True)
run('docker','exec',devbox,'python',base+'/check.py')
