from pathlib import Path
import subprocess,tarfile,io
base=Path('.local/u01-native-association-20261025')
changed=set(subprocess.check_output(['git','diff','--name-only']).decode().splitlines())
changed.update(subprocess.check_output(['git','ls-files','--others','--exclude-standard']).decode().splitlines())
with tarfile.open(base/'source.tar','w') as archive:
 for name in (base/'source-list.txt').read_text().splitlines():
  data=Path(name).read_bytes() if name in changed else subprocess.check_output(['git','show','HEAD:'+name])
  info=tarfile.TarInfo(name);info.size=len(data);archive.addfile(info,io.BytesIO(data))
