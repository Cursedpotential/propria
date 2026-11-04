"""Stage a bounded curated source set and inspect production build actions safely.
Inputs: exact source manifest/archive and established owned devbox/cache.
Outputs: staged readback, capacity and build-plan receipts; no build/test yet.
Effects: <=12 MiB new staging, existing vendor reuse, read-only Go dry-run.
"""
from pathlib import Path
import subprocess,json,time,shlex
root=Path.cwd();base=root/'.local/u01-curated-20261026'
dev='devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857'
remote='/home/kasm-user/wb-u01-curated-'+str(time.time_ns())
ssh=['ssh','-i','C:/Users/matts/.ssh/ovh','root@100.91.190.107']
def run(args,**kw):return subprocess.run(ssh+[shlex.join(args)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**kw)
def docker(*args,input=None):return run(['docker','exec','-i','-u','1000',dev,*args],input=input).stdout
go='/home/kasm-user/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.26.9.linux-amd64/bin/go'
cache='/home/kasm-user/wb-u01-native-reads-1793008255828500355/go-cache'
vendor='/home/kasm-user/wb-u01-native-reads-1793008255828500355/modules/Probata/probata/modules/engine/vendor'
before=json.loads(docker('python3','-c',"import os,json;v=os.statvfs('/home/kasm-user');print(json.dumps({'available':v.f_bavail*v.f_frsize}))"))
assert before['available']>1073741824+134217728,before
docker('mkdir',remote)
with (base/'source-v2.tar.gz').open('rb') as f:docker('tar','-xz','-C',remote,input=f.read())
prefix='/modules/Probata/probata/modules/engine'
docker('ln','-s',vendor,remote+prefix+'/vendor')
manifest=(base/'SOURCE-MANIFEST-v2.json').read_bytes()
docker('tee',remote+'/SOURCE-MANIFEST.json',input=manifest)
verify="""import pathlib,json,hashlib,os,sys
r=pathlib.Path(sys.argv[1]);m=json.loads((r/'SOURCE-MANIFEST.json').read_text());bad=[];count=0
for x in m['files']:
 if x['excluded_build_output']:continue
 p=r/x['path'];d=p.read_bytes();count+=1
 if len(d)!=x['bytes'] or hashlib.sha256(d).hexdigest()!=x['sha256']:bad.append(x['path'])
v=os.statvfs(r)
print(json.dumps(dict(files=count,mismatches=bad,available=v.f_bavail*v.f_frsize)))
assert not bad
"""
verified=json.loads(docker('python3','-c',verify,remote))
identity=json.loads(run(['docker','inspect','--format','{{json .Image}}',dev]).stdout)
version=docker(go,'version').decode().strip()
go_sha=docker('sha256sum',go).decode().split()[0]
assert go_sha=='e90c4e12df236ea0c2e7536fd68da8a47fc0b585c19588bf6c1a70cfc296a0f9',go_sha
assert verified['available']>1073741824+67108864,verified
args=['docker','exec','-u','1000','-w',remote+prefix,'-e','GOCACHE='+cache,'-e','GOTOOLCHAIN=local','-e','GOFLAGS=-mod=vendor','-e','GOMAXPROCS=2','-e','GOMEMLIMIT=2048MiB','-e','CGO_ENABLED=1',dev,go,'build','-n','-p','1','-tags','fts5','-trimpath','-ldflags=-s -w','-o',remote+'/curated-starter','./temporal/cmd/starter']
plan=subprocess.run(ssh+[shlex.join(args)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
(base/'production-build-plan.log').write_bytes(plan.stdout)
receipt=dict(remote=remote,devbox_image_id=identity,go_version=version,go_executable_sha256=go_sha,cache=cache,vendor=vendor,before=before,staged=verified,dry_run_exit=plan.returncode,compile_commands=plan.stdout.count(b'/compile '),link_commands=plan.stdout.count(b'/link '),production_build_executed=False,test_executed=False,source_archive_sha256=json.loads(manifest)['archive_sha256'])
(base/'STAGING.json').write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt))

