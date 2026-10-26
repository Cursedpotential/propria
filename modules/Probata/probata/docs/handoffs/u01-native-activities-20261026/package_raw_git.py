from pathlib import Path
import subprocess,json,hashlib,tarfile,io
b=Path('.local/u01-native-activities-20261026');items=json.loads((b/'source-manifest.json').read_text())['files'];commit=subprocess.check_output(['git','rev-parse','HEAD']).decode().strip();p=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE);rows=[];changed=[]
with tarfile.open(b/'source-v3.tar','w') as archive:
 for item in items:
  n=item['path'];p.stdin.write((commit+':'+n+'\n').encode());p.stdin.flush();h=p.stdout.readline().decode().strip().split();assert len(h)==3,n
  data=p.stdout.read(int(h[2]));assert p.stdout.read(1)==b'\n';sha=hashlib.sha256(data).hexdigest()
  if sha!=item['sha256']:changed.append(n)
  info=tarfile.TarInfo(n);info.size=len(data);archive.addfile(info,io.BytesIO(data));rows.append({'path':n,'bytes':len(data),'sha256':sha,'git_blob':h[0]})
p.stdin.close();p.wait()
(b/'source-manifest-archive-conversion.json').write_bytes((b/'source-manifest.json').read_bytes())
(b/'source-manifest.json').write_text(json.dumps({'base':commit,'files':rows},indent=2));(b/'archive-conversion-paths.json').write_text(json.dumps(changed,indent=2));print(json.dumps({'files':len(rows),'archive_converted_paths':len(changed),'first':changed[:8]}))
p=b/'make_receipt.py';s=p.read_text().replace("source-v2.tar","source-v3.tar");p.write_text(s)
