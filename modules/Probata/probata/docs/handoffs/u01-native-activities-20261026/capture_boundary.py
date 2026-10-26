from pathlib import Path
import hashlib,json,sys,subprocess
root=Path('/home/kasm-user/wb-u01-collections-20261024');phase=sys.argv[1]
manifest=json.loads(Path('/tmp/u01-native-activities-manifest.json').read_text())
rows=[];mismatch=[]
for item in manifest['files']:
 p=root/item['path'];h=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
 rows.append({'path':item['path'],'sha256':h,'bytes':p.stat().st_size if p.is_file() else None})
 if h!=item['sha256']:mismatch.append(item['path'])
go=Path('/home/kasm-user/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.26.9.linux-amd64/bin/go')
result={'phase':phase,'files':rows,'mismatches':mismatch,'go_version':subprocess.check_output([str(go),'version']).decode().strip(),'go_executable_sha256':hashlib.sha256(go.read_bytes()).hexdigest()}
(root/('native-activities-source-'+phase+'.json')).write_text(json.dumps(result,indent=2))
print(json.dumps({'phase':phase,'files':len(rows),'mismatches':mismatch,'go':result['go_version']}))
subprocess.run([str(root/'native-review-venv/bin/python'),'/tmp/u01-native-activities-deps.py',str(root/('native-activities-native-dependencies-'+phase+'.json'))],check=True)
if mismatch:sys.exit(1)
