from pathlib import Path
import subprocess,tarfile,io,json,hashlib
base=Path('.local/u01-native-activities-20261026');engine='modules/Probata/probata/modules/engine'
extra=[n for n in Path('.local/u01-native-association-20261025/source-list.txt').read_text().splitlines() if not n.startswith(engine+'/')]
raw=subprocess.check_output(['git','archive','HEAD',engine,*extra])
changed=set(subprocess.check_output(['git','diff','--name-only',engine]).decode().splitlines())
new=set(subprocess.check_output(['git','ls-files','--others','--exclude-standard',engine]).decode().splitlines());changed.update(new)
rows=[]
with tarfile.open(fileobj=io.BytesIO(raw)) as source,tarfile.open(base/'source-v2.tar','w') as archive:
 names={m.name:m for m in source if m.isfile()}
 for name in sorted(set(names)|new):
  data=Path(name).read_bytes() if name in changed else source.extractfile(names[name]).read()
  info=tarfile.TarInfo(name);info.size=len(data);archive.addfile(info,io.BytesIO(data))
  rows.append({'path':name,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'working_change':name in changed})
(base/'source-manifest.json').write_text(json.dumps({'base':subprocess.check_output(['git','rev-parse','HEAD']).decode().strip(),'files':rows},indent=2))
print(len(rows))
