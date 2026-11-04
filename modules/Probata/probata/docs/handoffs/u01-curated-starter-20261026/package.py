"""Package only the curated engine source and pin unchanged vendor bytes.
Inputs: owned checkout and accepted static map. Outputs: tar and raw input manifest.
Effects: local proof writes only; never copies a new dependency tree to a runtime.
"""
from pathlib import Path
import subprocess,json,hashlib,tarfile,io
root=Path.cwd();base=root/'.local/u01-curated-20261026';base.mkdir(parents=True,exist_ok=True)
prefix='modules/Probata/probata/modules/engine/'
accepted='1c4256c33b3b9fb0ba07cfbabf475ee64b913fe6'
baseline='a3b5453f39bcef6a0485378ccbbf9ed64343cc8b'
mapping=json.loads(Path('E:/AI_Workspace/Projects/Propria/.local/wb-supervision-20261026/native-get-release-assembly/SOURCE-IDENTITIES.json').read_text())
selected=mapping['selectedExactFiles']
companions=['runtimeapi/context_native_reads_integration_test.go','runtimeapi/context_collections_test.go','temporal/cmd/starter/context_native_read_composition_test.go','collectionreview/native_members_test.go','collectionreview/native_results_test.go']
extras=['proffer/context_first.go','temporal/cmd/starter/main.go','postgres/context_metadata_db.go','temporal/cmd/starter/context_native_read_compatibility_test.go']
changed={prefix+p for p in selected+companions+extras}
paths=set(subprocess.check_output(['git','ls-tree','-r','--name-only',baseline,'--',prefix]).decode().splitlines())|changed
proc=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
def blob(ref):
 proc.stdin.write((ref+'\n').encode());proc.stdin.flush();h=proc.stdout.readline().decode().split()
 assert len(h)==3,ref
 data=proc.stdout.read(int(h[2]));assert proc.stdout.read(1)==b'\n'
 return h[0],data
rows=[];staged=0
with tarfile.open(base/'source-v2.tar.gz','w:gz') as archive:
 for p in sorted(paths):
  if p in changed:
   data=(root/p).read_bytes();origin='curated'
   if p[len(prefix):] in selected+companions:
    bid,expected=blob(accepted+':'+p);assert data==expected,p;origin=accepted
   else:bid=None
  else:bid,data=blob(baseline+':'+p);origin=baseline
  is_vendor=p.startswith(prefix+'vendor/')
  excluded=p==prefix+'tool-gateway.exe'
  rows.append(dict(path=p,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),git_blob=bid,origin=origin,vendor_reused=is_vendor,excluded_build_output=excluded))
  if not is_vendor and not excluded:
   item=tarfile.TarInfo(p);item.size=len(data);archive.addfile(item,io.BytesIO(data));staged+=len(data)
proc.stdin.close();proc.wait()
result=dict(baseline=baseline,accepted=accepted,changed=sorted(changed),files=rows,source_bytes_to_stage=staged,vendor_bytes=sum(r['bytes'] for r in rows if r['vendor_reused']),archive_bytes=(base/'source-v2.tar.gz').stat().st_size,archive_sha256=hashlib.sha256((base/'source-v2.tar.gz').read_bytes()).hexdigest())
(base/'SOURCE-MANIFEST-v2.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k not in ['files','changed']}|dict(files=len(rows),changed=len(changed))))

