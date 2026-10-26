import hashlib,importlib.util,json,sys
from pathlib import Path
from server.analysis.retained_graph_profile import adapt
root=Path('/home/kasm-user/wb-u01-collections-20261024/profile-check')
spec=importlib.util.spec_from_file_location('u16_pinned',root/'u16_retained_graph.py'); graph=importlib.util.module_from_spec(spec);sys.modules[spec.name]=graph;spec.loader.exec_module(graph)
raw=(root/'u12-retained-result.json').read_bytes();digest=hashlib.sha256(raw).hexdigest()
adapted=adapt(raw,profile='retained-window/v2',sha256=digest,byte_length=len(raw))
assert json.loads(adapted.payload)==json.loads(raw)
pin=graph.ResultPin(scope='synthetic-actor',collection_id='synthetic-collection',collection_revision='1',result_ref='fixture:u12',result_version='fixture-v1',result_sha256=adapted.payload_sha256,generation='fixture-generation')
plan=graph.prepare(pin,adapted.payload,None)
assert plan['pin']['collection_revision']=='1'
assert len(plan['rows'])==sum(len(json.loads(raw)[family]) for family in graph.FAMILIES)
assert all(row['status'] in ('unmapped','unsupported') for row in plan['rows'])
receipt={'peer_inputs':json.loads((root/'peer-profile-inputs.json').read_text()),'raw_sha256':digest,'canonical_payload_sha256':adapted.payload_sha256,'raw_bytes':len(raw),'candidate_rows':len(plan['rows']),'lossless_json':True,'collection_revision':plan['pin']['collection_revision'],'mapping':None,'graph_write':False,'scope':'Pure actual committed U12 fixture -> U01 profile -> pinned U16 v3 prepare; synthetic selection, no result registration or deployment authority.'}
(root/'profile-receipt.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))
