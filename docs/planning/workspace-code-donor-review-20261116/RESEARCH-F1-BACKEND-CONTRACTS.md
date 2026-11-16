# F1 backend contracts and handoff discrepancies

Research: `/root/backend_outputs`. Persisted by Codex · GPT-6.1 Sol · 2026-11-16.

Inspected534855f852068b2f69e3024d6475975669621d4e in the isolated frontend worktree. Indexc88add8a8 predates this source. No backend changes/runtime checks. Pending review and typed decision wiring are implementable; applied-decision readback is now in source. Owner capability discovery, durable run discovery and stored-but-unapplied decision rediscovery remain backend-dependent limitations.

## Wire shapes

Sources under `modules/Probata/probata/`: `server/review/models.py:115`, `routes.py:109,138,330`, `temporal_client.py:49,193`, `plan_routes.py:94,126`, `modules/engine/packageprocess/reviews_types.go:227,260,364`, `types.go:164`, `workflow_reviews.go:76,524,761`.

```ts
type JsonValue = null | boolean | number | string | JsonValue[] | {[key:string]:JsonValue};
type ReviewPause = "P1" | "P2" | "P3";
type StoredPause = "metadata" | "chunks" | "candidates";
type Relevance = "relevant" | "irrelevant" | "unmarked";
type P1Field = "file_created_at" | "device_timezone" | "tz_source" | "discovered_at"
  | "source_type" | "source_party" | "device_holder" | "device_id" | "platform"
  | "export_tool" | "acquired_at" | "acquisition_method" | "identifier_person"
  | "document_author" | "document_date" | "document_court" | "document_type";
type SourceType = "messaging" | "ai_chat" | "document" | "media" | "other";
type SourceParty = "first" | "second" | "third" | "unresolved";
interface ProposedField {field:string;value:JsonValue;source:string;targets?:string[]}
interface MetadataProposal {file_key:string;revision:number;fields:ProposedField[]}
interface PendingReview {
  file_key:string;batch_key?:string;path:string;pause:ReviewPause;revision:number;
  waiting_since:string;reminders_sent:number;proposal?:MetadataProposal;plan_ref?:string;
}
interface PendingReviews {workflow_id:string;package_id:string;reviews:PendingReview[]}
interface PendingRun {workflow_id:string;run_id:string|null;pending:PendingReviews|null;error:string|null}
interface PendingResponse {runs:PendingRun[];truncated:boolean}
interface MetadataCorrection {field:P1Field;value:JsonValue;target?:string|null;raw_id?:string|null;note?:string|null}
interface MetadataDecisionBody {
  request_key:string;file_key:string;revision:number;approved_fields:P1Field[];
  corrections:MetadataCorrection[];relevance:Relevance;
}
type DeliveryState = "stored" | "applied" | "rejected" | "send_failed";
interface DecisionResult {
  decision_id:string;pause:ReviewPause;file_key?:string;batch_key?:string;revision:number;
  outcome:"released"|"rechunk"|"committing";next_stage:string;actor:string;actor_kind:string;
}
interface DecisionView {
  decision_id:string;workflow_id:string;pause:StoredPause;
  update_name:"metadata_decision"|"chunk_decision"|"candidate_decision";
  target_key:string;revision:number;decided_by:string;is_test:boolean;delivery_state:DeliveryState;
  attempts:number;run_id:string|null;outcome:DecisionResult|null;error:string|null;created?:boolean;
  retry?:{method:"POST";path:string};
}
interface StoredMetadataPayload extends Omit<MetadataDecisionBody,"request_key"> {
  decision_id:string;decided_by:string;decided_at:string|null;test_mode:boolean;
}
interface DecisionReadback extends DecisionView {
  file_key:string|null;batch_key:string|null;actor_subject:string;actor_kind:"owner"|"test_client";
  stored_at:string|null;payload:StoredMetadataPayload|Record<string,JsonValue>;
}
```

These are source-derived documentation, not generated OpenAPI types. Limits: request_key1..256,file_key1..1024, strict integer revision>=0,approved_fields<=64,corrections<=1000. Discriminate readback by outer pause before interpreting metadata payload.

## Pending and package binding

`GET /api/review/pending?workflow_id=&limit=1..200` accepts signed-in reads. Global mode lists running PackageProcessWorkflow executions; explicit workflow mode queries the latest execution and currently returns null run_id. Global mode includes execution run_id. Individual failures have pending:null/error. No container/package filter or cursor exists.

Filter successful pending.package_id against `new Set(containerView.packages.map(p=>p.unit_id))`. Never compare container ID or path. A globally truncated empty filtered page does not establish no reviews. Failed unattributable queries retain visible uncertainty; do not claim they belong to the selected package. Check nested workflow/package pins.

Proposal producer `activities_reviews.go:109`: file_created_at is proposed from version-pinned B2 object last-modified, not established native creation truth. discovered_at derives from it; source_type comes from registry; other fields are null with explicit unproposed basis. Document fields only for documents. Current producer does not add identifier_person. No conflict marker or per-field approved status exists.

## Submission, retry and readback

`POST /api/review/runs/{workflow_id}/metadata-decision`: accept or correct a field, never both. Identifier correction target must occur in advertised targets; other fields cannot carry target. source_party unresolved requires raw_id; other corrections cannot carry it. An empty choice is refused unless relevance changes from unmarked. Any accepted decision releases the entire file; no partial save. The workflow checks revision and field/target membership.

| Response | Required interpretation |
|---|---|
|200 applied|Show actual outcome; refresh pending/progress/readback. File can already have advanced beyond chunking|
|403 detail|Cannot decide; proposal stays readable; no stored-decision claim|
|422 detail|Structural validation before storage; show precise error|
|409 detail+decision|Same request key used for different content; preserve existing decision; new key only for a genuinely new body|
|409 rejected|Workflow rejected stale/invalid input; refetch/reconcile; same-content retry is final|
|404/503 send_failed|Stored decision exists; retry its stored-send route|
|503 detail only|Can precede storage; do not label stored without decision body|
|500 applied|Temporal applied but journal outcome write failed; preserve actual outcome and reconcile same decision/key; never manufacture a second decision|

`POST /api/review/decisions/{id}/send` takes no replacement body; reauthorizes, loads stored row and uses decision ID as Temporal Update ID. Applied rows return existing outcome. decision_view advertises retry even for rejected; UI must reserve Retry for stored/send_failed and reconcile rejected409. One logical body keeps its key through double clicks/timeouts.

New `GET /api/review/decisions/{id}` requires sign-in and merges decision_view with lookup_view: actual payload/actor/time/target/revision. It is registered by server/api/main.py;404 unknown,503 journal unavailable. Use browser /api rather than tailnet-open /v1. Payload is sent choices plus decision_id/decided_by/decided_at/test_mode, without request_key; it is not a merged metadata snapshot. Applied member decisions[] IDs are ordered. Read those IDs, filter metadata/applied and show actual accepted names/corrections/relevance. Original accepted-as-proposed values are not duplicated after the proposal disappears; do not reconstruct them from a local draft and call that server readback.

No decision-history list exists. attempts is a count, not attempt receipts. Stored-but-unapplied decisions are absent from members[].decisions: known failed ID must be retained in package-owned browser state or durable rediscovery remains a backend gap.

## Progress and discovery

The Intake backend has POST `/api/intake/packages/{package_id}/process` and GET `/api/intake/packages/{package_id}/process/{workflow_id}`; no process-list GET at this commit. Do not invent one or reuse older evidence-ledger `/v1/runs` as E1 history. Existing PackageProcessPanel requires its parent to supply workflow ID. Existing `wf_<package_id>` URL pins can reopen a known run.

The intake-client type needs optional file_key,stage,pause,revision,waiting_since,source_type,plan_ref,relevance,decisions[],stage_error; legacy runs omit them. Verification fields verify_result(verified/partial/mismatch),verify_message and package platform_store/registry_version/brain_stages_enabled/reminder_error also need declarations.

Stages: parsing,ended_at_parse,proposing_metadata,awaiting_metadata,chunking,awaiting_chunks,held_brain_stages_off,brain_documents,extracting_held,awaiting_candidates,committing,committed,failed,cancelled. Preserve unknown future values. Package progress contains package_id,state,temporal_status,members,pollers(nullable),error. Per-member path/b2_version/detected_format/route/step and occurrence/version/generation/record/native counts stay intact. Existing context_products carries contract/status/container/package/generation/publication IDs/counts/planner/plan_count/model_calls.

Reader authorizes package and refuses progress package-ID mismatch. Closed replay failure may return HTTP200,state:failed,members:[],error; a closed Temporal run cannot remain apparently running. Handle payload states and null pollers, not only HTTP failures.

## Owner identity and P2 plan reader

Review/Studio expose no browser can_decide projection. Readable pending does not establish owner permission. Review decisions use Studio is_owner: machine/device subject prefixes refused; configured CS_OWNER_SUBJECTS allowlist wins; otherwise known owners, old unprefixed human subjects and tailnet-owner remain permitted. Do not mirror allowlists in TypeScript or assume read success means ownership. Actual configuration/ordinary decision checks remain Claude-owned; agent never sends as Matt.

The new plan reader `/api/review/runs/{workflow_id}/chunk-plan` is built in source. It reads canonical plan_ref, checks file key, computes revision from previous-plan chain and returns plan_revision. It validates workflow prefix, not ownership of that plan by the echoed workflow ID. Only request a plan_ref supplied by the selected run; validate returned package/file/reference/revision pins.

## Handoff corrections and later addendum

G1 plan reader and G2 browser readback are source-built. G3 request bodies remain absent from OpenAPI because routes manually parse raw Request bodies. All “not deployed” statements in older handoffs require live readback. Later Engram assignment supersedes throwaway parity runs/test-client/purge instructions: real live app/data,chatgpt first, Matt alone ordinary decisions.

At baseline P1 only stores relevance and releases to chunking; it does not itself promote into analysis or hide reversibly (`workflow_reviews.go:790`). Coordinator-received recent owner memory reports13:07 semantics: Relevant moves into analysis; Not relevant hides while retained/reversible. The child could not independently locate that exact message in bounded Engram/OWNER-RULES reads (intermediate conversation33–34,51–58 checked). Attribute it to received owner memory until its root record is pinned. Do not label successful P1 as “Moved to analysis”/“Hidden” without actual persisted effect/readback; report backend integration gap.

Package-owned drafts are independently confirmed in donor Engram18–19,13:18. Package ID anchors source file/revision drafts; workflow is delivery/execution. Preserve drafts on polling/workflow changes; require explicit reconciliation rather than silent rebinding. Initial shorthand workflow/file/revision is superseded.
