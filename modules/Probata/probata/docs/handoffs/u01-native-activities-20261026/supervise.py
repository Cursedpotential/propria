import subprocess
from pathlib import Path
D='devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857'
for name in ['audit.py','deps.py','sources.py','boundary.py','manifest.json']:
 subprocess.run(['docker','cp','/tmp/u01-native-activities-'+name,D+':/tmp/u01-native-activities-'+name],check=True)
subprocess.run(['docker','exec',D,'cp','/tmp/u01-native-association-legacy-result-io.py','/tmp/u01-native-activities-legacy-result-io.py'],check=True)
p=Path('/tmp/u01-native-activities-run.py');s=p.read_text();s=s.replace("run('python3','/tmp/u01-native-activities-python-tests.py')","run('docker','exec',DEV,'python3','/tmp/u01-native-activities-boundary.py','before')\nrun('python3','/tmp/u01-native-activities-python-tests.py')")
p.write_text(s)
subprocess.run(['python3',str(p)],check=True)
subprocess.run(['docker','exec',D,'python3','/tmp/u01-native-activities-boundary.py','after'],check=True)
subprocess.run(['docker','exec',D,'python3','/tmp/u01-native-activities-sources.py'],check=True)
