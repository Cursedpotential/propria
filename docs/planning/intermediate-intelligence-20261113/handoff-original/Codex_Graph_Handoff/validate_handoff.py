"""Run with Python 3.11+ and pydantic>=2,<3. No external services needed."""
from pathlib import Path
import json,sys,copy
from pydantic import ValidationError
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'contracts'))
from analysis_contracts import CandidateBundle,parse_graph_record

bundle=json.loads((ROOT/'examples'/'behavior_fixture.json').read_text())
external=json.loads((ROOT/'examples'/'external_reference_fixture.json').read_text())
checks=[]
def ok(name,fn):fn();checks.append(name)
def reject(name,fn):
 try:fn()
 except (ValidationError,ValueError):checks.append(name);return
 raise AssertionError('Expected rejection: '+name)
def changed(kind,**values):
 r=copy.deepcopy(next(x for x in bundle['records'] if x['type']==kind));r.update(values);return r
ok('All graph fixture records pass strict Pydantic validation',lambda:CandidateBundle.model_validate(bundle))
index={(r['item_id'],r['revision_id']):r for r in bundle['records']}
extindex={(r['ref']['item_id'],r['ref']['revision_id']):r for r in external}
def resolve_all(v):
 if isinstance(v,dict):
  if set(v)=={'item_id','revision_id'}:
   if (v['item_id'],v['revision_id']) not in index|extindex:raise ValueError('Dangling reference: '+str(v))
  for w in v.values():resolve_all(w)
 elif isinstance(v,list):
  for w in v:resolve_all(w)
ok('Every fixture reference resolves to its exact revision',lambda:resolve_all(bundle))
def span_check():
 for e in external:
  if e['kind']=='source_span':
   p=e['payload'];s=p['source'];t=extindex[(s['item_id'],s['revision_id'])]['payload']['text']
   assert t[p['start']:p['end']]==p['exact_text']
ok('Source span codepoint offsets reproduce exact text',span_check)
reject('Self-support evidence relation rejected',lambda:parse_graph_record(changed('evidence_relation',target_ref=next(x for x in bundle['records'] if x['type']=='evidence_relation')['evidence_ref'])))
reject('No-extraction packet with extracted objects rejected',lambda:parse_graph_record(changed('conversation_analysis_packet',outcome='no_supported_extractions')))
bad=changed('conversation_analysis_packet');bad['coverage']['failed_source_refs']=[external[0]['ref']]
reject('Failed input cannot be labeled a complete candidate packet',lambda:parse_graph_record(bad))
reject('Resolved gap without closure evidence rejected',lambda:parse_graph_record(changed('investigation_gap',status='resolved')))
reject('Applied impact without disposition receipt rejected',lambda:parse_graph_record(changed('change_impact',state='applied')))
reject('Same-event resolution without selected identity rejected',lambda:parse_graph_record(changed('event_reconciliation',proposed_resolution='same_event')))
reject('Split resolution without two outputs rejected',lambda:parse_graph_record(changed('event_reconciliation',proposed_resolution='split')))
reject('Association without alternatives rejected',lambda:parse_graph_record(changed('association_candidate',alternatives=[])))
reject('Pattern without a disconfirmation test rejected',lambda:parse_graph_record(changed('pattern_hypothesis',disconfirmation_tests=[])))
reject('Diagnostic certainty is not an allowed motive state',lambda:parse_graph_record(changed('association_candidate',motive_status='proven_narcissistic_intent')))
reject('Duplicate bundle revisions rejected',lambda:CandidateBundle.model_validate({**bundle,'records':bundle['records']+[bundle['records'][0]]}))
reject('Unknown top-level fields rejected',lambda:parse_graph_record(changed('behavior_observation',truth_probability=0.99)))
bad=changed('behavior_observation');bad['provenance']['source_span_refs']=[];bad['provenance']['input_revision_refs']=[]
reject('Source-free and input-free analytical record rejected',lambda:parse_graph_record(bad))
reject('Missing referenced revision is detected by fixture resolver',lambda:resolve_all({'item_id':'MISSING','revision_id':'MISSING@1'}))
def snapshot_preserved():
 for r in bundle['records']:
  parsed=parse_graph_record(r)
  assert parsed.temporal.knowledge_snapshot_ref.model_dump()==r['temporal']['knowledge_snapshot_ref']
ok('Knowledge snapshot references survive round-trip parsing',snapshot_preserved)
def typed_links():
 for r in bundle['records']:
  if r['type']=='evidence_assessment':
   assert all(index[(x['item_id'],x['revision_id'])]['type']=='evidence_relation' for x in r['evidence_relation_refs'])
  if r['type']=='behavior_annotation':
   assert all(index[(x['item_id'],x['revision_id'])]['type']=='behavior_observation' for x in r['observation_refs'])
ok('Example assessment and annotation endpoints have expected types',typed_links)
receipt={'status':'passed','checks':checks,'check_count':len(checks),'synthetic_record_count':len(bundle['records']),'record_type_count':len(set(r['type'] for r in bundle['records'])),'not_validated':['actual bitemporal queries','repository adapters or permissions','model extraction accuracy','classification reliability','factual truth','legal conclusions','production durability']}
(ROOT/'Validation_Receipt.json').write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt,indent=2))
