"""Collect exact synthetic PostgreSQL/result bytes and boundary manifests from the owned isolated runner."""
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
from urllib.parse import urlsplit

root=Path('/home/kasm-user/wb-u01-collections-20261024')
out=root/'native-activities-evidence-20261026';out.mkdir(exist_ok=True)
sql=root/'native-activities-sql-readback.json'
rows=json.loads(sql.read_bytes())
manifest=[]
for index,row in enumerate(sorted(rows,key=lambda r:r['binding']['request_id'])):
    binding=row['binding']
    path=Path(urlsplit(row['result_ref']).path)
    assert path.is_relative_to(root/'native-fixtures') and 'registered-semantica-results' in path.parts
    raw=path.read_bytes();bundle=json.loads(raw)
    digest=hashlib.sha256(raw).hexdigest()
    assert digest==binding['sha256']==binding['result_version']==row['result_version']
    assert len(raw)==binding['bytes'] and binding['profile']=='retained-native-semantica/v1'
    assert row['result_key']==hashlib.sha256((row['result_ref']+'\0'+row['result_version']).encode()).hexdigest()
    assert binding['collection_id']==row['collection_id'] and binding['collection_revision']==row['revision']
    assert bundle['request']['authority']['selection']['collection_id']==binding['collection_id']
    assert bundle['request']['authority']['selection']['collection_revision']==binding['collection_revision']
    assert len(binding['members'])==len(bundle['support'])==2
    for member in binding['members']:
        support=bundle['support'][member['unit_id']]
        assert support['unit_revision']==member['unit_revision']
        originals={o['source_label']:o for o in support['observation']['originals']}
        expected=[{'source_version_id':originals[c['source_label']]['source_version_id'],'registration_receipt_ref':originals[c['source_label']]['registration_receipt_ref'],'source_label':c['source_label'],'native_locator':c['native_locator'],'component_sha256':c['component_sha256']} for c in support['observation']['contributions']]
        assert member['native']['contributors']==expected
    for section in ('request','support','coverage'):
        assert binding['native'][section]=={'result_ref':row['result_ref'],'pointer':'/'+section}
    assert binding['tool_revision']==bundle['producer']['application_revision']
    assert binding['extractor_version']==bundle['extractor_version']
    assert binding['native']['config_sha256']==bundle['config_sha256']
    name='actual-registered-native-result-'+str(index+1)+'.json'
    (out/name).write_bytes(raw)
    manifest.append({'file':name,'request_id':binding['request_id'],'result_ref':row['result_ref'],'sha256':digest,'bytes':len(raw),'sql_result_key':row['result_key'],'units':len(binding['members']),'contributors_per_unit':[len(m['native']['contributors']) for m in binding['members']],'coverage':bundle['coverage'],'scope':'Actual isolated SQL-issued native authority and real producer; controlled synthetic workflows/catalog placement and original exports.'})
    if binding['request_id']=='native-registration-rollback':
        for suffix in ('binding','receipt'):
            source=path.parents[1]/('registered-native-'+suffix+'.json')
            shutil.copyfile(source,out/source.name)
        for name in ('native-workflow-sdk-transcript.json','native-workflow-synthetic-replay-history.json'):
            shutil.copyfile(path.parents[1]/name,out/name)
for forbidden in (b'PRIVATE-NATIVE-REVIEW-FIXTURE',b'"observation"',b'"evidence_quote"',b'"source_support"',b'"entities"',b'"content"'):
    assert forbidden not in sql.read_bytes()
shutil.copyfile(sql,out/'sql-readback.json')
for name in ('native-activities-opened-inputs.json','native-activities-source-readback.json','native-activities-pytest-dependencies.json','native-activities-native-dependencies-before.json','native-activities-native-dependencies-after.json','native-activities-source-before.json','native-activities-source-after.json'):
    shutil.copyfile(root/name,out/name)
(out/'result-byte-manifest.json').write_text(json.dumps(manifest,indent=2))
with tarfile.open('/tmp/u01-native-activities-evidence.tar','w') as archive:
    for path in sorted(out.iterdir()):archive.add(path,arcname=path.name)
print(json.dumps({'results':len(manifest),'sql_rows':len(rows),'verified_result_member_originals':True,'no_body_in_sql':True}))
