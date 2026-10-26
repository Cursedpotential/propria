"""Pin actual Go dependency files and portable-result Python source in the isolated runner."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

root=Path('/home/kasm-user/wb-u01-collections-20261024')
module=root/'modules/Probata/probata'
engine=module/'modules/engine'
env={**os.environ,'GOFLAGS':'-mod=vendor','GOMAXPROCS':'2'}
raw=subprocess.check_output(['/home/kasm-user/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.26.9.linux-amd64/bin/go','list','-deps','-test','-json','./nativeextraction','./profferworker','./nativereview','./collectionreview','./postgres','./runtimeapi','./temporal/cmd/starter'],cwd=engine,env=env).decode()
decoder=json.JSONDecoder();offset=0;paths=set()
while offset<len(raw):
    while offset<len(raw) and raw[offset].isspace():offset+=1
    if offset==len(raw):break
    item,offset=decoder.raw_decode(raw,offset)
    directory=Path(item.get('Dir','/'))
    if not directory.is_relative_to(root):continue
    for key in ('GoFiles','CgoFiles','TestGoFiles','XTestGoFiles','EmbedFiles','CFiles','HFiles','SFiles'):
        for name in item.get(key,[]):
            path=directory/name
            if path.is_relative_to(root) and path.is_file():paths.add(path)
for name in ('go.mod','go.sum','vendor/modules.txt'):paths.add(engine/name)
paths.update((engine/'postgres').glob('context_collection*.sql'))
paths.add(engine/'postgres/native_review.sql')
paths.add(module/'server/analysis/portable_master/schema.json')
for name in ['modules/Probata/probata/pyproject.toml', 'modules/Probata/probata/tests/conftest.py', 'modules/Probata/probata/server/__init__.py', 'modules/Probata/probata/server/observability/__init__.py', 'modules/Probata/probata/server/observability/pytest_reporter.py']:paths.add(root/name)
for name in ('ai_context_package_catalog_api.sql','ai_workproduct_source_occurrence_api.sql'):paths.add(root/'modules/Consignatio/casebible/tools'/name)
for directory in ('server/analysis','server/tools/extractors/entity_events','server/vendored/semantica/semantica','server/temporal'):
    paths.update((module/directory).rglob('*.py'))
for name in ('native_review_fixture.py','test_native_review.py','test_portable_master_profiles.py','test_retained_producer_association.py','test_retained_result_io.py','test_retained_graph_profile.py','test_retained_extraction.py','test_portable_master_reopen.py','test_portable_master_consolidation.py'):
    paths.add(module/'tests'/name)
paths.update(root/name for name in json.loads((root/'native-activities-opened-inputs.json').read_text()))
rows=[{'path':p.relative_to(root).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in sorted(paths)]
(root/'native-activities-source-readback.json').write_text(json.dumps({'go':subprocess.check_output(['/home/kasm-user/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.26.9.linux-amd64/bin/go','version']).decode().strip(),'files':rows},indent=2))
print(json.dumps({'files':len(rows),'receipt':str(root/'native-activities-source-readback.json')}))
