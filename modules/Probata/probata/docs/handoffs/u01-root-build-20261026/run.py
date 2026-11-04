"""Build exact curated source on the authorized root filesystem with resource guards.
Inputs: pinned existing source/toolchain and selected no-DB tests.
Outputs: byte inventories, command/log/ELF/resource receipts.
Effects: copies and compiles only inside the new owned root; no services or DB calls.
"""
import os,sys,json,subprocess,pathlib,hashlib,shutil,time,signal,datetime,stat
ROOT=pathlib.Path('/root/wb-u01-curated-20261026')
HOME_SOURCE=pathlib.Path('/data/probata/volumes/devbox/home')
STAGE=HOME_SOURCE/'wb-u01-curated-1793020949372857800'
VENDOR=HOME_SOURCE/'wb-u01-native-reads-1793008255828500355/modules/Probata/probata/modules/engine/vendor'
TOOL=HOME_SOURCE/'go/pkg/mod/golang.org/toolchain@v0.0.1-go1.26.9.linux-amd64'
PREFIX='modules/Probata/probata/modules/engine/'
TESTS=["TestCuratedNativeReadCompatibility","TestNativeReadComposition","TestMountCaseIdentityRoutesOwnsOnlyItsExactPaths","TestMountPreviewRoutesOwnsOpaqueStartAndPreservesLegacyFallback","TestMountPreviewRoutesForwardsEveryPreviewRoute","TestMountReviewOverlayRoutesOwnsOnlyItsExactPaths","TestConversationExtractionRoutesMountBesideExistingOnes","TestNativeHumanRoutesPreservePrefixOwnership","TestEntityExtractionRoutesMountBesideExistingOnes","TestLegalContextMountLeavesExistingRoutesAndNonReadMethodsIntact","TestProfferServiceNetworks","TestProfferSharedGateVariants","TestProfferInternalCaseWritesRetainSafetyGates","TestProfferServiceCredentialReload","TestInternalStartProbeRejectsBeforeEffects","TestCaseIdentityReadRequiresTailnetTokenAndMode","TestCaseScopeReadFreshModesReturnOnlyBoundedIdentity","TestCaseScopeReadPreservesExactTailnetAndServiceTokenBoundary","TestCaseScopeUnknownModeAndUnsupportedProviderNeverReadWholePage","TestCaseScopeMissingForeignAndUnavailableApprovalFailClosed","TestCaseScopeCanceledRequestCannotReturnApproval"]
PINS={'bin/go':'e90c4e12df236ea0c2e7536fd68da8a47fc0b585c19588bf6c1a70cfc296a0f9','pkg/tool/linux_amd64/compile':'b9ca04cdacb7c98120b5d84cf5a9cc9f2e8f6316bc12b147411464baa6a997c2','pkg/tool/linux_amd64/link':'4922bd0bd8fea29f7177cebe7591a8ce94470cd2f8378e4443b5781c571625bc','pkg/tool/linux_amd64/cgo':'d87ed202dd6a3d51bd04bd36b00cf8ed2e7fe1aa47f6acbd35d9f2a4575d1fbb'}
GIB=1024**3
def digest(p):
 """Hash one existing file without loading it whole; no mutations."""
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def snapshot():
 """Read only approved filesystem and memory budgets."""
 mem={x.split(':')[0]:int(x.split(':')[1].strip().split()[0])*1024 for x in pathlib.Path('/proc/meminfo').read_text().splitlines() if x.startswith(('MemAvailable:','SwapFree:'))}
 def free(p):
  v=os.statvfs(p);return v.f_bavail*v.f_frsize
 allocated=int(subprocess.check_output(['du','-s','-B1',str(ROOT)]).split()[0]) if ROOT.exists() else 0
 return dict(at=datetime.datetime.now(datetime.timezone.utc).isoformat(),root_free=free('/root'),data_free=free('/data'),task_allocated=allocated,**mem)
def violations(s):
 """Name resource floors exceeded; no cleanup or unrelated process action."""
 return [n for n,b in [('root_free',s['root_free']<20*GIB),('data_free',s['data_free']<GIB),('memory',s['MemAvailable']<4*GIB),('task_budget',s['task_allocated']>=12*GIB)] if b]
assert not ROOT.exists(),'owned target must be absent'
assert os.stat('/root').st_dev!=os.stat('/data').st_dev
initial=snapshot();assert not violations(initial),initial
manifest=json.loads((STAGE/'SOURCE-MANIFEST.json').read_text())
source_rows=[x for x in manifest['files'] if not x['excluded_build_output']]
assert len(source_rows)==5496
def origin(x):
 """Resolve the one approved vendor symlink to its existing host source."""
 rel=x['path'];assert rel.startswith(PREFIX) and '..' not in pathlib.PurePosixPath(rel).parts
 p=VENDOR/rel.split('/vendor/',1)[1] if x['vendor_reused'] else STAGE/rel
 assert p.resolve().is_relative_to(HOME_SOURCE.resolve())
 return p
for x in source_rows:
 p=origin(x);assert p.stat().st_size==x['bytes'] and digest(p)==x['sha256'],x['path']
for rel,want in PINS.items():assert digest(TOOL/rel)==want,rel
def tool_inventory(base):
 """Inventory exact toolchain bytes/modes and bounded internal symlink targets."""
 rows=[]
 for p in sorted(base.rglob('*')):
  if p.is_symlink():
   assert p.resolve().is_relative_to(base.resolve())
   rows.append(dict(path=str(p.relative_to(base)),symlink=os.readlink(p)))
  elif p.is_file():rows.append(dict(path=str(p.relative_to(base)),bytes=p.stat().st_size,mode=stat.S_IMODE(p.stat().st_mode),sha256=digest(p)))
 return rows
tool_before=tool_inventory(TOOL)
ROOT.mkdir(mode=0o700)
for name in ['source','cache','module-cache','tmp','out','logs']:(ROOT/name).mkdir(mode=0o700)
def save(name,value):
 """Persist a bounded receipt in this job's approved logs directory."""
 (ROOT/'logs'/name).write_text(json.dumps(value,indent=2),encoding='utf-8')
save('initial-resources.json',initial)
save('selected-tests.json',TESTS)
save('toolchain-before.json',tool_before)
save('source-manifest.json',manifest)
shutil.copytree(TOOL,ROOT/'toolchain',symlinks=True,copy_function=shutil.copy2)
for x in source_rows:
 dst=ROOT/'source'/x['path'];dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(origin(x),dst)
tool_after=tool_inventory(ROOT/'toolchain');assert tool_after==tool_before,'toolchain copy mismatch'
save('toolchain-after.json',tool_after)
def verify_source():
 """Verify every copied/reused candidate input; never open application sources externally."""
 bad=[]
 for x in source_rows:
  p=ROOT/'source'/x['path']
  if p.stat().st_size!=x['bytes'] or digest(p)!=x['sha256']:bad.append(x['path'])
 assert not bad,bad
 return dict(files=len(source_rows),bytes=sum(x['bytes'] for x in source_rows),mismatches=bad)
save('source-before.json',verify_source())
copied=snapshot();save('copied-resources.json',copied);assert not violations(copied),copied
cpus=sorted(os.sched_getaffinity(0))[:2];assert len(cpus)==2
env={'PATH':str(ROOT/'toolchain/bin')+':/usr/bin:/bin','LANG':'C.UTF-8','GOROOT':str(ROOT/'toolchain'),'GOCACHE':str(ROOT/'cache'),'GOMODCACHE':str(ROOT/'module-cache'),'GOTMPDIR':str(ROOT/'tmp'),'TMPDIR':str(ROOT/'tmp'),'GOENV':'off','GOWORK':'off','GOTOOLCHAIN':'local','GOPROXY':'off','GOSUMDB':'off','CGO_ENABLED':'1','CC':'/usr/bin/x86_64-linux-gnu-gcc-15','GOMAXPROCS':'2','GOMEMLIMIT':'1024MiB','GOFLAGS':'-mod=vendor'}
save('environment.json',env)
versions=subprocess.run(['dpkg-query','-W','gcc-15','binutils','libc6','libc6-dev'],capture_output=True,text=True)
save('host-toolchain.json',dict(architecture=os.uname().machine,os=pathlib.Path('/etc/os-release').read_text(),packages=versions.stdout,hashes={str(p):digest(pathlib.Path(p)) for p in ['/usr/bin/x86_64-linux-gnu-gcc-15','/usr/bin/ld.bfd','/lib/x86_64-linux-gnu/libc.so.6']},cpus=cpus,devbox_image='sha256:0c2aa34d674197af334af48d7eb4bdb6d051b3a986cbef711d8eee8037ddc21b'))
print(json.dumps(dict(phase='copies_verified',source_files=5496,toolchain_entries=len(tool_before),resources=copied)),flush=True)
samples=[]
def guarded(name,args):
 """Run one owned process group, stopping only it on resource thresholds."""
 before=snapshot();assert not violations(before),before
 command=['nice','-n','10','taskset','-c',','.join(map(str,cpus)),str(ROOT/'toolchain/bin/go'),*args]
 save(name+'-command.json',dict(command=command,cwd=str(ROOT/'source'/PREFIX),environment=env))
 start=time.monotonic();stopped=[];last_report=0
 with (ROOT/'logs'/(name+'.log')).open('wb') as log:
  proc=subprocess.Popen(command,cwd=ROOT/'source'/PREFIX,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  while True:
   state=snapshot();state.update(phase=name,elapsed_seconds=round(time.monotonic()-start,2));samples.append(state)
   stopped=violations(state)
   if stopped:
    os.killpg(proc.pid,signal.SIGTERM)
    try:proc.wait(timeout=10)
    except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
    break
   if proc.poll() is not None:break
   if time.monotonic()-last_report>=30:
    print(json.dumps(dict(phase=name,pid=proc.pid,resources=state)),flush=True);last_report=time.monotonic()
   time.sleep(5)
  code=proc.wait()
 result=dict(exit=code,elapsed_seconds=round(time.monotonic()-start,2),stopped_for=stopped,before=before,after=snapshot(),log_sha256=digest(ROOT/'logs'/(name+'.log')))
 save(name+'-receipt.json',result);save('resource-samples.json',samples)
 print(json.dumps(dict(phase=name+'_complete',result=result)),flush=True)
 return result
build=guarded('build',['build','-v','-p','2','-mod=vendor','-tags','fts5','-trimpath','-ldflags=-s -w','-o',str(ROOT/'out/proffer-starter'),'./temporal/cmd/starter'])
result=dict(candidate='752308d2ac211cd72a129b6b6d2423dff97573cb',build=build,tests_executed=False)
if build['exit']==0 and not build['stopped_for']:
 binary=ROOT/'out/proffer-starter';result['binary']=dict(bytes=binary.stat().st_size,sha256=digest(binary))
 for label,args in [('elf',['readelf','-l','-d','--version-info',str(binary)]),('build-info',[str(ROOT/'toolchain/bin/go'),'version','-m',str(binary)])]:
  p=subprocess.run(args,env=env,capture_output=True);(ROOT/'logs'/(label+'.txt')).write_bytes(p.stdout+p.stderr)
 test=guarded('compatibility',['test','-json','-p','2','-mod=vendor','-tags','fts5','-trimpath','-count=1','-timeout=180s','-run','^('+'|'.join(TESTS)+')$','./runtimeapi','./temporal/cmd/starter'])
 result.update(tests_executed=True,compatibility=test)
 events=[]
 for line in (ROOT/'logs/compatibility.log').read_text().splitlines():
  try:
   e=json.loads(line)
   if e.get('Action') in ['pass','fail','skip'] and e.get('Test'):events.append({k:e.get(k) for k in ['Action','Package','Test','Elapsed']})
  except json.JSONDecodeError:pass
 save('test-events.json',events)
 result['test_counts']={a:sum(e['Action']==a for e in events) for a in ['pass','fail','skip']}
 result['missing_selected_tests']=sorted(set(TESTS)-{e['Test'] for e in events if '/' not in e['Test']})
result['source_after']=verify_source()
result['toolchain_after_unchanged']=tool_inventory(ROOT/'toolchain')==tool_before
result['final_resources']=snapshot()
save('RESULT.json',result)
print(json.dumps(result),flush=True)

