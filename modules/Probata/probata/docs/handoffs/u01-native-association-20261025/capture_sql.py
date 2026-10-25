"""Independently read compact result metadata from the last retained isolated native test database."""
import json
from pathlib import Path
import re
import subprocess

logs=sorted(Path('/tmp').glob('u01-native-association-go-u01_native_*.log'),key=lambda p:p.stat().st_mtime,reverse=True)
log=logs[0]
database=log.stem.removeprefix('u01-native-association-go-')
assert re.fullmatch(r'u01_native_[0-9]+',database)
assert '--- PASS: TestNativeReviewIsolated' in log.read_text()
query="SELECT coalesce(json_agg(json_build_object('collection_id',collection_id::text,'revision',revision::text,'result_ref',result_ref,'result_version',result_version,'result_key',result_key,'binding',binding)),'[]'::json) FROM context_review.collection_result"
raw=subprocess.check_output(['docker','exec','u01-pg-collections-20261024','psql','-U','postgres','-d',database,'-At','-c',query])
assert len(json.loads(raw))==3
destination=Path('/tmp/u01-native-association-sql-readback.json')
destination.write_bytes(raw)
subprocess.run(['docker','cp',str(destination),'devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857:/home/kasm-user/wb-u01-collections-20261024/native-association-sql-readback.json'],check=True)
print(json.dumps({'database':database,'rows':3,'log':str(log),'independent_readback':str(destination)}))
