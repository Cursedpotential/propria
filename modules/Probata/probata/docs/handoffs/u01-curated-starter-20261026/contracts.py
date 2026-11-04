"""Run only a measured small contract test within the parent's 1 GiB reserve.
Inputs: staged curated source, existing cache/toolchain. Outputs: exact plan/test logs.
Effects: bounded compiler/test cache writes only; no runtime/SQL/provider operations.
"""
from pathlib import Path
import json,subprocess,shlex,time
base=Path.cwd()/'.local/u01-curated-20261026';s=json.loads((base/'STAGING.json').read_text())
ssh=['ssh','-i','C:/Users/matts/.ssh/ovh','root@100.91.190.107']
dev='devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857';go='/home/kasm-user/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.26.9.linux-amd64/bin/go'
def call(a):return subprocess.run(ssh+[shlex.join(a)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
def free():
 p=call(['docker','exec',dev,'python3','-c',"import os;v=os.statvfs('/home/kasm-user');print(v.f_bavail*v.f_frsize)"]);assert p.returncode==0
 return int(p.stdout)
args=['docker','exec','-u','1000','-w',s['remote']+'/modules/Probata/probata/modules/engine','-e','GOCACHE='+s['cache'],'-e','GOFLAGS=-mod=vendor','-e','GOTOOLCHAIN=local','-e','GOMAXPROCS=2','-e','GOMEMLIMIT=2048MiB','-e','CGO_ENABLED=1',dev,go,'test','-p','1','-tags','fts5','-count=1','-v','./collectionreview']
plan=call(args[:args.index('test')+1]+['-n']+args[args.index('test')+1:])
(base/'contract-test-plan.log').write_bytes(plan.stdout)
before=free();compiles=plan.stdout.count(b'/compile ')
receipt=dict(before_available=before,reserve_bytes=1073741824,allowance_bytes=100663296,compile_actions=compiles,plan_exit=plan.returncode,command=shlex.join(args),test_executed=False)
assert plan.returncode==0,(base/'contract-test-plan.log')
if compiles>12 or before<1073741824+100663296:
 receipt['gate']='Small test plan exceeds bounded allowance; not executed'
else:
 run=call(args);(base/'contract-tests.log').write_bytes(run.stdout)
 receipt.update(test_executed=True,test_exit=run.returncode,after_available=free(),pass_names=[line.decode() for line in run.stdout.splitlines() if b'--- PASS:' in line],skip_names=[line.decode() for line in run.stdout.splitlines() if b'--- SKIP:' in line])
(base/'CONTRACT-TEST.json').write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt))

