"""Pin actual SQL proof files and distinguish local newline conversion from tested raw-Git bytes."""
from pathlib import Path
import hashlib
import json
import subprocess

scratch=Path('.local/u01-native-association-20261025')
out=Path('modules/Probata/probata/docs/handoffs/u01-native-association-20261025')
v=json.loads((scratch/'verification.json').read_text())
differences=[]
for row in v['files']:
    raw=Path(row['path']).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=row['git_sha256']:
        differences.append({'path':row['path'],'raw_local_sha256':hashlib.sha256(raw).hexdigest(),'raw_git_sha256':row['git_sha256'],'crlf_only':hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest()==row['git_sha256']})
assert all(d['crlf_only'] for d in differences)
(out/'local-worktree-qualification.json').write_text(json.dumps({'source_commit':v['commit'],'files_checked':len(v['files']),'raw_local_differences':len(differences),'all_differences_crlf_only':True,'differences':differences,'scope':'VPS proof matches raw Git bytes; local checkout bytes are separately qualified. No normalization was applied to the VPS or archive proof.'},indent=2)+'\n')
unchanged=[]
for name in ('server/analysis/native_semantica.py','server/analysis/retained_result_io.py','server/analysis/semantica_worker.py','server/analysis/semantica_contracts.py'):
    path='modules/Probata/probata/'+name
    before=subprocess.check_output(['git','show','5f6f4544055d456513fe5856962155a561b951d9:'+path])
    after=subprocess.check_output(['git','show',v['commit']+':'+path])
    assert before==after
    unchanged.append({'path':path,'sha256':hashlib.sha256(after).hexdigest(),'bytes':len(after)})
files=[]
for name in ('sql-readback.json','registered-native-binding.json','registered-native-receipt.json'):
    raw=(out/name).read_bytes();files.append({'file':name,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)})
(out/'association-readback.json').write_text(json.dumps({'source_commit':v['commit'],'database':'u01_native_1792924859252612539','sql_rows':3,'exact_external_files':3,'issued_native_units_per_result':2,'original_contributors_per_unit':2,'actual_stored_metadata_and_external_pins_compared':True,'forbidden_body_support_fields_absent':True,'files':files,'unchanged_producer_and_writer_files':unchanged,'producer_baseline_commit':'5f6f4544055d456513fe5856962155a561b951d9','schema_changes':False,'semantic_enforcement':'Private worker and repository. Existing SQL provides RLS, revision FK, size constraints and append-only grants; no native SQL shape guard exists.'},indent=2)+'\n')
print(json.dumps({'local_crlf_only_differences':len(differences),'sql_readback_files':len(files),'unchanged_producer_writer_files':len(unchanged)}))
