"""Build small fictional graph fixtures; no real case evidence is included."""
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'contracts'))
from analysis_contracts import CandidateBundle, graph_record_adapter

def ref(name):return {'item_id':name,'revision_id':name+'@1'}
external=[]
def ext(name,kind,**payload):
    external.append({'ref':ref(name),'kind':kind,'synthetic':True,'payload':payload})
    return ref(name)

snap=ext('SNAP-1','knowledge_snapshot',description='Synthetic available-record snapshot, not a real repository temporal token.')
author=ext('ANALYST-1','actor',display='Synthetic analyst')
parent=ext('PERSON-B','entity',display='Fictional Parent B')
recipient=ext('PERSON-A','entity',display='Fictional Parent A')
witness=ext('PERSON-C','entity',display='Fictional Witness C')
conversation=ext('CONV-1','conversation',description='Synthetic partial conversation')
s1=ext('SRC-1','source',text='I love you. I want us to work things out.')
s2=ext('SRC-2','source',text='I remember B telling me that A never asks about visits. I do not remember the exact day.')
span1=ext('SPAN-1','source_span',source=s1,start=0,end=38,exact_text='I love you. I want us to work things out.')
# Derive offsets from exact strings; character indexing is Unicode code points.
external[-1]['payload']['end']=len(external[-1]['payload']['exact_text'])
span2=ext('SPAN-2','source_span',source=s2,start=0,end=len(external[-1]['payload'].get('exact_text','')),exact_text='I remember B telling me that A never asks about visits. I do not remember the exact day.')
external[-1]['payload']['end']=len(external[-1]['payload']['exact_text'])
statement1=ext('STATEMENT-1','attributed_statement',speaker=parent,source_span=span1,proposition='B expressed affection and a desire to reconcile.')
statement2=ext('STATEMENT-2','recollection',speaker=witness,source_span=span2,proposition='C remembers B saying A never asks about visits; date uncertain.')
event1=ext('EVENT-1','event_candidate',description='Affectionate message sent.')
event2=ext('EVENT-2','event_candidate',description='Reported discussion between B and C; date and contents unresolved.')
event3=ext('EVENT-3','event_candidate',description='Another discussion that might be distinct.')
tm1=ext('TIME-1','temporal_interval',description='Illustrative occurrence interval bound by host temporal adapter.')
tm2=ext('TIME-2','temporal_interval',description='Approximate interval reported by C; overlap is unresolved.')
definition=ext('DEF-AFFECTION','behavior_definition',label='Affection or reassurance',inclusion=['Explicit affection or reconciliation wording'],exclusion=['Does not establish sincerity, manipulation, concealment or motive'])
patterndef=ext('DEF-PATTERN','pattern_definition',label='Affection coinciding with adverse third-party accounts',criteria=['Independently grounded episodes','Temporal overlap evaluated by existing engine','Comparison population and counterexamples considered'],limitations=['Overlap alone does not establish purpose or motive'])
prop=ext('PROP-1','proposition',text='The affectionate message overlapped with adverse statements about A to a third party.')
issue=ext('ISSUE-1','issue',question='What can be established about timing and third-party statements?')
coverage=ext('COVERAGE-1','coverage_receipt',population='Two synthetic source passages; no complete longitudinal corpus.',selection='Illustrative purposive selection; not suitable for recurrence estimates.')
counter=ext('COUNTER-1','counterexample_candidate',description='An alternative is that affection was sincere and the reported conversation was unrelated; no contrary episode is established by this fixture.')
run=ext('RUN-1','processing_run',description='Synthetic construction run, no LLM execution.')

def common(name,inputs,spans=None,times=None):
 return {'item_id':name,'revision_id':name+'@1','matter_ref':'SYNTHETIC-DEMO','container_ref':None,'temporal':{'occurrence_time_refs':times or [],'knowledge_snapshot_ref':snap,'unresolved':['Actual repository temporal bindings have not been mapped.']},'provenance':{'origin':'ai_proposal','author_ref':author,'source_span_refs':spans or [],'input_revision_refs':inputs,'run_ref':run},'review_state':'candidate','sensitivity':'restricted_analysis','uncertainties':[]}
records=[]
def put(name,kind,inputs,spans=None,times=None,**payload):
 r={**common(name,inputs,spans,times),'type':kind,**payload};records.append(r);return ref(name)
o1=put('OBS-1','behavior_observation',[statement1],[span1],[tm1],account_statement_refs=[statement1],actor_refs=[parent],recipient_refs=[recipient],described_conduct='B wrote affectionate and reconciliation language.',knowledge_basis='recorded_communication',context_span_refs=[span1],event_candidate_refs=[event1],missing_context=['Full surrounding thread unavailable.'])
o2=put('OBS-2','behavior_observation',[statement2],[span2],[tm2],account_statement_refs=[statement2],actor_refs=[parent],recipient_refs=[witness],described_conduct='C reports remembering B saying A never asks about visits.',knowledge_basis='reported_by_another',context_span_refs=[span2],event_candidate_refs=[event2],missing_context=['Exact date','B’s original words','Whether any statement about visits is accurate'])
annotation=put('ANN-1','behavior_annotation',[o1],observation_refs=[o1],definition_ref=definition,classification='candidate_match',matched_criteria=['Explicit affectionate and reconciliation wording'],unmet_or_unknown_criteria=[],rationale='The words match a narrow descriptive category.',alternative_readings=['Sincere reconciliation','Routine affectionate communication'])
association=put('ASSOC-1','association_candidate',[o1,o2],members=[{'record_ref':o1,'role':'affectionate communication'},{'record_ref':o2,'role':'reported adverse third-party communication'}],relation='temporal_overlap',proposed_connection='The two events might overlap, but the second date is unresolved.',alternatives=['Events occurred in different periods','Events overlapped without concealment or coordination'],unresolved_tests=['Resolve occurrence intervals','Retrieve surrounding communications'],motive_status='not_assessed')
edge=put('ER-1','evidence_relation',[statement2,prop],[span2],evidence_ref=statement2,target_ref=prop,stance='insufficient_to_assess',evaluated_question='event_occurred',rationale='A dated overlap is not established by an uncertain recollection.',limitations=['The source establishes an account, not temporal overlap.'],independence='unknown')
pattern=put('PATTERN-1','pattern_hypothesis',[association,edge],definition_ref=patterndef,proposition='Affection may coincide with adverse third-party communication.',episode_refs=[association],evidence_relation_refs=[edge],counterexample_refs=[],coverage_receipt_ref=coverage,comparison_population='Two illustrative passages; all other periods are outside this fixture.',selection_method='Purposive fixture construction, not corpus sampling.',alternative_explanations=['Sincere affection plus an unrelated disagreement','Misremembered date or wording'],disconfirmation_tests=['Show events occurred in different periods','Find broader records inconsistent with recurrence'],evaluation='insufficient_data')
reconcile=put('RECON-1','event_reconciliation',[event2,event3,statement2],candidate_ref=event2,compared_event_refs=[event3],match_evidence_refs=[statement2],conflict_evidence_refs=[],proposed_resolution='defer',selected_event_refs=[],rationale='Recurring conversation topics and uncertain dates do not establish identity.')
assessment=put('ASSESS-1','evidence_assessment',[prop,edge],proposition_ref=prop,evidence_relation_refs=[edge],assessment='insufficient_information',reasoning='Neither precise overlap nor meaning of the alleged relationship is established.',alternative_explanations=['Different periods','Unrelated events'],missing_information=['Complete communications','Event dates'])
gap=put('GAP-1','investigation_gap',[prop,event2],question='When did the reported discussion occur, and what original record exists?',target_refs=[prop,event2],why_it_matters='Temporal overlap and account accuracy determine whether the association is meaningful.',needed_information='Original communications or independent date anchors.',custodian_refs=[witness],proposed_acquisition_route='Review available records first; external contact requires its own authorized route.',discriminating_outcomes=['Non-overlap weakens the proposed association','Overlap permits comparison but does not establish motive'],status='open')
card=put('ISSUECARD-1','issue_analysis',[issue,assessment,gap],issue_ref=issue,proposition_refs=[prop],assessment_refs=[assessment],adverse_material_refs=[counter],gap_refs=[gap],scope='Only the supplied fictional passages.',conclusion='The proposed pattern remains unestablished.',limits=['No longitudinal sample','Unresolved event timing'])
impact=put('IMPACT-1','change_impact',[statement2,association,pattern],triggering_revision_refs=[statement2],affected=[{'target_ref':association,'dependency_path':[statement2,o2,association],'reason':'The recollection leaves timing uncertain.','proposed_action':'recheck'},{'target_ref':pattern,'dependency_path':[statement2,o2,association,pattern],'reason':'Pattern assessment depends on the proposed association.','proposed_action':'mark_stale'}],state='proposed')
packet=put('PACKET-1','conversation_analysis_packet',[s1,s2],spans=[span1,span2],processing={'run_id':'SYNTHETIC-RUN-1','recipe_version':'fixture-v1','prompt_version':None,'model_identifier':None,'code_version':'fixture-v1','input_snapshot_ref':snap,'idempotency_key':'synthetic-source-revisions-fixture-v1'},conversation_ref=conversation,context_span_refs=[span1,span2],extracted_record_refs=[o1,o2,annotation,association,pattern,reconcile,assessment,gap,card,impact],proposed_link_refs=[edge],coverage={'included_source_refs':[s1,s2],'search_or_selection_method':'Synthetic two-passage sample.','limitations':['Not a longitudinal corpus','Original third-party message unavailable']},unresolved_questions=['Does temporal overlap exist?','What source supports the reported communication?'],outcome='candidate_output')
bundle={'contract_version':'0.2-proposed','records':records,'external_refs':[x['ref'] for x in external]}
CandidateBundle.model_validate(bundle)
(ROOT/'examples'/'behavior_fixture.json').write_text(json.dumps(bundle,indent=2))
(ROOT/'examples'/'external_reference_fixture.json').write_text(json.dumps(external,indent=2))
(ROOT/'contracts'/'analysis_contracts.schema.json').write_text(json.dumps(graph_record_adapter.json_schema(),indent=2))
print(f'Built {len(records)} proposed records across 11 types; all data synthetic.')
