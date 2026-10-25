from pathlib import Path
import subprocess,json,hashlib,tarfile,io
base=Path('.local/u01-native-digest-repair-20261025')
observed=json.loads((base/'source-readback.json').read_text())
commit=subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()
process=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
rows=[];mismatches=[]
with tarfile.open(base/'alignment.tar','w') as archive:
 for item in observed['files']:
  name=item['path'];process.stdin.write((commit+':'+name+'\n').encode());process.stdin.flush()
  header=process.stdout.readline().decode().strip().split()
  if len(header)!=3:raise RuntimeError('untracked runtime dependency '+name)
  data=process.stdout.read(int(header[2]));assert process.stdout.read(1)==b'\n'
  digest=hashlib.sha256(data).hexdigest()
  rows.append({**item,'git_blob':header[0],'git_sha256':digest})
  if digest!=item['sha256']:
   mismatches.append(name);info=tarfile.TarInfo(name);info.size=len(data);archive.addfile(info,io.BytesIO(data))
process.stdin.close();process.wait()
result={'commit':commit,'runtime_files':len(rows),'mismatches':mismatches,'go':observed['go'],'files':rows}
(base/'verification.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k:v for k,v in result.items() if k!='files'}))
