# F2B exact backend contract and safe display boundary

Research `/root/backend_outputs`; persisted by Codex · GPT-6.1 Sol · 2026-11-16. Source-only audit, no edits/application execution/decisions. Isolated Git base534855f85 plus frontend edits; API source unchanged.

**Superseding reconciliation, 2026-11-16:** the initial recommendation below to block speaker/date/conversation-label/relevance controls because the immutable plan is unchanged was incorrect for the agreed review contract. F2 handoff lines 113–120 explicitly require stored owner choices alongside the immutable plan; G2 now supplies that readback. Go passes the applied decision IDs downstream. Engram donor sequences 31–32 record the correction. The original finding is retained below as analysis history, not an instruction to rewrite the plan or block those controls. Created-work targets and the missing Brain consumers remain separate gaps.

## Reader and plan shape

GET `/api/review/runs/{workflow_id}/chunk-plan?file_key=&plan_ref=&revision=`. Always supply expected revision from actual P2 pending review. Response is immutable stored plan plus plan_revision and echoed workflow_id. File/revision are checked; workflow ownership is not. Compare returned package/file/reference/revision and available generation pins. Errors403unsigned,400malformed,404missing,409mismatch,500broken/overlong chain,503store. Chain maximum100revisions. Source `server/review/plan_routes.py:50–119`.

Minimal actual shapes (JsonValue as in review-client):

```ts
interface PlanTurn {
  ordinal:number;conversation_id:string;message_id:string;native_id:string;role:string;
  raw_speaker:string;branch_id:string|null;chars:number;
  base_occurred_at:string|null;base_time_source:string;speaker:string|null;speaker_source:string;
  occurred_at:string|null;occurred_precision:string|null;time_source:string;
}
interface PlanSegment {
  segment_id:string;conversation_id:string;first_ordinal:number;last_ordinal:number;
  turn_count:number;route_label:"keep"|"leave_behind"|null;
}
interface PlanChunk {
  chunk_id:string;index:number;segment_id:string;conversation_id:string;first_ordinal:number;
  start_offset:number;last_ordinal:number;end_offset:number;turn_ordinals:number[];chars:number;
  speakers:string[];roles:string[];occurred_from:string|null;occurred_to:string|null;turns_without_date:number;
}
interface CorrectionTrace {
  decision_id:string;kind:string;target:string;value:JsonValue;
  scope?:"item"|"identifier"|"file";note?:string|null;reason?:string;
}
interface ChunkPlanRead {
  contract:"package-chunk-plan/v1";workflow_id:string;plan_revision:number;plan_ref:string;
  digest:string;created_at:string;matter_id:string;package_id:string;file_key:string;
  occurrence_id:string;version_id:string;generation_id:string;source_type:"ai_chat";platform_store:string;
  generation:{template:JsonValue;record_count:number;records_sha256:string;text_chars:number};
  counts:{rows:number;text_turns:number;skipped_without_text:number;conversations:number;
    order:Record<string,"native-parent-chain"|"ordinal">};
  recipe:string;chunker:string;segmenter:"conversation-v1";max_chunk_chars:number;min_chunk_chars:number;
  basis:{metadata_decision_id:string;rechunk_decision_id:string|null;previous_plan_ref:string|null};
  corrections:{applied:CorrectionTrace[];refused:CorrectionTrace[]};
  this_round:{applied:number;refused:number};turns:PlanTurn[];segments:PlanSegment[];chunks:PlanChunk[];
  chunk_starts:[number,number][];overrides:Record<string,JsonValue>;
  p1:{decision_id:string;device_timezone:string|null;identifier_people:Record<string,string>};
}
```

No turn text/full source locator is stored. Geometry uses explicit turn_ordinals in actual native-parent/ordinal order; never enumerate numeric ranges or sort timestamps. Python offsets are Unicode code points within individual turns,exclusive end; chars includes double-newline separators. Do not recreate chunk text with JS UTF16 slicing. Full source-turn links are sufficient for this frontend increment; exact chunk-text preview needs a backend projection if later required.

Canonical unit binding is explicit, not guessed: Intake investigation/package_process.py354–370 creates SourceVersion(unit_id=package_id) and projects it; Go packageprocess/workflow.go304 passes UnitID:in.PackageID; DuckDB writer422–424 verifies source.unit_id before publish_spool508; registration detect activities.go123 independently checks sameunit. Thus use retainedReaderHref(params,{unit_id:plan.package_id,occurrence_id,version_id,generation_id},turn.ordinal,turn.conversation_id). Omit optional numeric startOrdinal for native parent order. Canonical APIs resolve original locators from those exact pins.

## Decision grammar

POST `/api/review/runs/{workflow_id}/chunk-decision`, same durable journal/error/retry contract as P1. Body only request_key(1..256),file_key(1..1024),plan_revision(strictint>=0;actualplans>=1),approve(strictbool),corrections<=5000,relevance<=5000. Correction fields kind,target(1..1024),value(JSON),scope(item/identifier/file),note(optional<=4000). Relevance entries target and relevant/irrelevant/unmarked. Extra fields forbidden; no package_id,plan_ref,actor or flags. Source models.py178–229.

|Operation|Actual target/value|Constraints|
|---|---|---|
|Chunk boundary|item,chunk:<id>,one of split_before:turn:<ordinal>,merge_next:true,end_after:turn:<ordinal>|Split insidechunk;mergecannotcrosssegment;endwithinsegment;charceiling enforced|
|Segment boundary|item,segment:<id>,sameactions|Insideconversation;nextsegmentmustsameconversation|
|Speaker|item turn:<ordinal> or identifier exact raw_speaker;nonblankname or {person:name}|Itemoverride>identifier>P1;assistantitemrefused;assistant-onlyidentifierrefused,mixed-roleidentifierprotectionincomplete|
|Date|item turn/chunk or file exactfilekey;ISOwithoffset,null,or{value,precision}|Chunkaffectscoveredturns;filefillsmissingbasedates,doesnotreplaceexisting;noimplicittimezone|
|Route label|item conversation:<id>,keep/leave_behind|Conversationlabelonly;doesnotchangerouteorremovefromplan|
|Relevance|filekey,chunk/segment/conversation target;threevalues|Attributedoverride;doesnotimplementanalysispromotion/reversiblehide|
|Created work|APIacceptsitemscope,pureprocessorrecordsuncheckedtarget|Blocked:createdworksabsentfromplan,target_checked:false|

Sources: package_plan.py664–811; models.py212; workflow_reviews.go618,803; package_chunk_plan_activities.py481.

Boundary edits must send approve:false; approve+boundary is422. Accepted boundary returns rechunk/chunking; existing Activity applies prior-plan corrections without another neural-model call, stores new immutable revision and waits again. Corrections apply sequentially; earlier edits can invalidate later IDs. A refused correction rolls itself back and appears in corrections.refused. HTTP applied does not establish every correction took effect.

**Initial application-gap recommendation, superseded:** speaker/date/route/relevance-only without approve is accepted by API but rejected by Go because it neither approves nor reruns. With approve:true Go records decision and releases file without invoking Python correction Activity; stored plan does not reflect those edits. The initial recommendation was to block those controls. Subsequent comparison with the explicit F2 handoff established that plan immutability is intentional. Never add a dummy boundary edit.

The reconciled implementation requires explicit approval for non-boundary choices. It displays the original labels/geometry separately from the actual attributed decision payload and its delivery state; it does not claim that canonical source labels changed or recompute original aggregates. Boundary corrections use the new immutable plan and its applied/refused history. Downstream decision IDs establish delivery coordinates, not proof that currently absent Brain-stage consumers have applied the choices. Relevance readback does not establish the owner's requested analysis move or reversible hiding; that behavior remains a backend integration item.

Supported increment: actual geometry/labels/history, exact source-turn links, boundary edits with refusal readback, explicit approval and source-bound stored speaker/date/conversation-label/relevance choices. A real P2 plan and deployed reader are still needed for live acceptance. The read-only history path may omit an unknown expected revision; active pending review always supplies its actual plan revision. P1 member revision is never substituted for P2 plan revision.
