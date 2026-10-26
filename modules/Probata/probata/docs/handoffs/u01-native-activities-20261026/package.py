from pathlib import Path
import subprocess,tarfile,io,json,hashlib
base=Path('.local/u01-native-activities-20261026')
engine='modules/Probata/probata/modules/engine'
names=set(subprocess.check_output(['git','ls-files',engine]).decode().splitlines())
names.update(Path('.local/u01-native-association-20261025/source-list.txt').read_text().splitlines())
changed=set(subprocess.check_output(['git','diff','--name-only']).decode().splitlines())
new=set(subprocess.check_output(['git','ls-files','--others','--exclude-standard',engine]).decode().splitlines())
names.update(new); changed.update(new)
rows=[]
with tarfile.open(base/'source.tar','w') as archive:
 for name in sorted(names):
  data=Path(name).read_bytes() if name in changed else subprocess.check_output(['git','show','HEAD:'+name])
  info=tarfile.TarInfo(name);info.size=len(data);archive.addfile(info,io.BytesIO(data))
  rows.append({'path':name,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'working_change':name in changed})
(base/'source-manifest.json').write_text(json.dumps({'base':subprocess.check_output(['git','rev-parse','HEAD']).decode().strip(),'files':rows},indent=2))
print(len(rows))
