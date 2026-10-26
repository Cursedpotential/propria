from pathlib import Path
b=Path('.local/u01-native-activities-20261026');old=Path('.local/u01-native-association-20261025')
s=(old/'capture_sql.py').read_text().replace('native-association','native-activities');(b/'capture_sql.py').write_text(s)
s=(old/'collect_evidence.py').read_text().replace('native-association','native-activities').replace('20261025','20261026')
s=s.replace("('native-activities-opened-inputs.json','native-activities-source-readback.json','native-activities-pytest-dependencies.json','native-activities-native-venv-dependencies.json')","('native-activities-opened-inputs.json','native-activities-source-readback.json','native-activities-pytest-dependencies.json','native-activities-native-dependencies-before.json','native-activities-native-dependencies-after.json','native-activities-source-before.json','native-activities-source-after.json')")
s=s.replace("for forbidden in", "        for name in ('native-workflow-sdk-transcript.json','native-workflow-synthetic-replay-history.json'):\n            shutil.copyfile(path.parents[1]/name,out/name)\nfor forbidden in")
(b/'collect_evidence.py').write_text(s)
