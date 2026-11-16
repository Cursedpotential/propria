# Geo raw ingestion continuation — November 14, 2026, 09:42 EST

> **Status 2026-11-16 (Claude Code · Opus 5.5): dated history, not a current plan.** Still NOT INGESTED. The Go
> `GeoRawFlattenWorkflow` it describes was never registered and is parked on branch `wip/georaw-20261114` (not merged).
> Its Python Activities poll the `evidence-pipeline` queue, which conflicts with the 2026-11-16 one-engine rule (Python
> runs as a memory-capped child process inside a Go Activity; the engine is a langchaingo agent). The rework waits on
> the Go step runner (E1, "App planning handoff"). Live `analysis/geo` already has a read-only `fn::geo_raw_flat`
> (`0025_geo_raw_flat.surql`); the rework replaces or reuses it rather than adding a second raw-flat feature.

Responsible root: codex-Propria-e2aa2ddfdf04, current owner chat. Shared Engram topic
`conv_KOQxygGvtNJYRR4XNwRF_`. Read its full latest messages, not only summaries.

## Actual status — NOT INGESTED

At 08:53 EST root read actual analysis.geo from VPS devbox hostname6a54ca90b877:
NO geo_raw_* or ingest tables/receipts. Canonical readiness staged/false. No fresh
import/reset/deployment has occurred. Do not report parser reads or prepared source
as ingested. Owner was told this explicitly. Verified assignments are DEFERRED and
must not be a prerequisite or distraction from loading raw data.

## Owner's current contract

Build an application workflow, no manual/one-off loader. Source may enter from Unity,
container, landing, upload or another origin. Original JSON and actual retained API
responses are the only raw seeds; never copy old Geo/graph/calculated data into the
fresh load. First stage only: raw flat rows, then independent readback. Calculation,
rounding, time, grouping, provider association and map issues are handled afterward.

REAL QUERYABLE DATABASE COLUMNS, not a flat_json text blob pretending to be columns.
Full original entry JSON is meta, last displayed column and Source-panel content.
Receipt holds filename/location/version/full SHA/source user/date coverage/counts.
Source user for main file is Katrina Kinzel, distinct from uploader/login actor.
Source coverage dates differ from ingestion timestamps.

Owner flat event fields: event_id,receipt_id,event_type,start_time,end_time,
start_timezone_offset,end_timezone_offset,visit_probability,place_id,semantic_type,
location_probability,activity_probability,activity_confidence_raw,activity_type,
distance_meters,start_latlng,end_latlng,point_time,point_latlng,path_sequence,
trip_distance_km,destination_place_id,activity_probability_text,meta.
Actual source audit also requires hierarchy_level,visit_latlng,parking_latlng,
parking_start_time,is_timeless_visit, plus all destinations and retained path arrays.
Unknown fields must survive too. No floats for exact source decimals.

LATEST ID DECISION: one public event_id. Path17/1200, its point17/1200.3. Store text,
not decimal. receipt_id remains the file link. No separate public parent/child ID
pair. Current root helper encodes this. Internal parser/worker row_id and parent_row_id
still support checkpoints/order; decide separately whether to retain these internal
storage fields, without reopening the public ID design. Native record keys currently
remain numeric[ingest,row_id]. No IDs have been allocated in live raw tables yet.

## Exact main original — ready for workflow

bucket salem-data
key archive/casevault/SourceCorpus/_Incoming/Copy of K- Timeline.json
version4_z114e88e7f165bde198f00913_f118dd0ac244ac57e_d20261112_m164401_c004_v0402019_t0006_u01794501841931
bytes13344587
SHA256 a2426ebf4e1003c3cb300ef0539ba3d2263d4c0bf599ae2b304b643b7b40f098
Explicit adapter root_array=[semanticSegments],point_arrays=[[timelinePath]].
Actual original counts20160entries(7236visits,6375activities,6545paths,4timelineMemory),
39974pointchildren,2topmetadata=60136rawrows. Root ran pre-final pure parser against
this full original and every emitted meta matched its exact original byte span.
No database import was part of that check. Top fields semanticSegments,rawSignals,
userLocationProfile. Entire original supplied values equal Records.json decoded
values, but full file hashes differ and must stay distinct. K-Timeline2 has one path
and15points fewer. All three16.8MB K-Timeline3 B2 variants failed strict reading;
two decoding failures and one missing comma. Do not silently repair/substitute.

## Current source packets and ownership

All paths local under E:/AI_Workspace/Projects/Propria.

- _worktrees/geo-next-local/raw-workflow-final: FINAL3backend files, manifest/HANDOFF.
  Service3ef44f3592cd76cc56608d0b799bdcfe611a56a377557ef06e70fccf72ff5b8b44113B;
  Activitiesc1824a8e05cef39e4490b871cb77964cb78f2be7310cfd2f9acef9ec6503c29b7198B;
  Sources7a77d148b55408fc7ae76c7f544d505f1c1adf73c68fe4359ec9e0e4523c139e28855B.
  Backend frozen, NOT yet copied to actual application in VPS. One prior auto-review
  rejection of broad rewrite was resolved with guarded patches; no remaining approval block.
- _worktrees/geo-next-local/raw-first-final: parser/tests unchanged final hashes in
  manifest. LATEST0037 DDL4bc1a6a7e71819c038f1c2b24e30bd941eecac8bb7de1b165e59078d1b6b06d6,
  23691B: SCHEMALESS actual source columns + metadata, no stored flat_json/source_fields
  blob; receipt person/date/count additions. LATEST SQL NOT yet copied to VPS.
- modules/Probata/probata/modules/engine/georaw: final Go workflow source with queue
  override. Manifest _worktrees/geo-next-local/raw-stage1-workflow-contract/MANIFEST.jsonv2.
  Root copied latest queue code to VPS, then gofmt ran THERE. Copy formatted files back
  before final commit; local hashes still represent pre-gofmt source.
- _worktrees/geo-next-local/raw-ui-final: ROOT-owned routes/schema initializer,
  Decimal-preserving raw_ingest_reader.py, raw_columns.py mapped real field conversion,
  browser client/component/CSS and three view/router integration files. This is current
  integration source. Many latest edits are NOT copied to VPS yet. Root helper now maps
  owner field names and one public hierarchical point event_id. UI has been partly
  changed to actual source_fields/cells instead of flat_json. Finish wiring/validation.
- repair-integration-final: existing repair.json-repair analysis/contract only, NO
  repair execution. Existing tool serializes through Python objects/json.dumps and can
  alter literal precision/duplicate keys; generic repair writer can drop wrapper fields.
  Reuse/improve through workflow when needed, retain original+derived+diff. Clean main
  file is available, so K3 repair is not a prerequisite to first load.

## VPS execution boundary and state

ALL project commands/tests/builds/formatters/browser/data jobs on existing devbox only.
SSH alias ovh-files-ts; docker devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913.
ROOT=/home/kasm-user/work/geo-workflow-20261113/Propria
VENV=/home/kasm-user/work/geo-workflow-20261113/preview-venv/bin/python
Old owned previewAPI78291 in ROOT/_worktrees/geo-data supplies PROPRIA_GEO_* config
through /proc in RAM; never print secrets. Current rootAPI preview5185 PID131338,
wrapper canonical_preview_api.py, uses ROOT source, localhost only. Vite5186 PID134738
routes Geo to5185 with dev-only vite.geo-acceptance.config.ts. Do not commit dev proxies.
Temporal100.91.190.107:7233 namespace default.

Raw source integration r1 copied17files (earlier schema/parser/UI plus Go) to ROOT,
receipt raw-stage1-source-integration-r1.json. Backend3files absent; root latest helpers
and latest physical-column SQL/UI not yet transferred.

Actual checks:
- web build PASSED with initial raw UI + r5 type/map-effect fixes.
- web lint had eqeqeq in raw UI and missing data effect dependency; eqeqeq source fixed
  locally, effect dependency still needs exact check. Source-spec unnecessary locationAll
  useMemo dependency and old FastRefresh warnings remain.
- FINAL raw parser tests22PASSED on VPS in0.61s (one literal escape SyntaxWarning).
- pytest9.2 installed ONLY in existing VPS previewvenv; no local install.
- Go fmt ran on VPS. Go test/vet have NOT reached source compilation: engine module
  copy initially lackedgo.mod/sum; these copied. Now missing replaced
  modules/Probata/probata/modules/forks/sbv/go.mod and stagegraph source. Copy exact
  source/config dependencies preserving monorepo paths, then rerun. No fake module,
  no local execution. stagegraph directory needed by georaw/stages.go; Go mod replace
  is github.com/lowcarbdev/sbv=>../forks/sbv. Root last read names/sizes in tool history.
- Actual native Surreal SDK Decimal28digits round trip PROVEN. Existing Geo plain()
  converts Decimal→float: NEVER pass _geo_raw_call to raw service. Use new raw_geo_read.

## Critical immediate integration steps

1. Copy final backend3files + latest raw_columns/reader/routes/UI and latest0037 with
   actual parent/hash guards. Packaged schema destination should be
   modules/Probata/probata/server/geo/schema/0037_geo_raw_stage.surql so API image owns
   its DDL. Commit ONEcanonical resource, not an inaccessible external-module copy.
2. Root raw_ingest_schema.RawSchema application initializer installs additive DDL and
   marker, not manual SQL. It is written but NOT executed/validated. Validate actual
   transaction syntax/rollback, then let actual application initialize schema. All
   current live raw tables absent. No data-reset/Verified work prerequisite.
3. register_raw_ingests(app,raw_geo_read) in Geo registration; imports after base reader.
   Root routes file currently accepts reader; be sure to pass nativeDecimal reader.
   Python worker activities +=build_raw_ingest_activities(). Go existing profferworker
   RegisterWorkflowWithOptions(georaw.Workflow,...GeoRawFlattenWorkflow).
4. PRIVATE real Temporal Go/Python queues for devbox run; production defaults retain
   proffer-v1/evidence-pipeline. Trusted env GEO_RAW_WORKFLOW_TASK_QUEUE and
   GEO_RAW_ACTIVITY_TASK_QUEUE; Go inputactivity_task_queue. Do not consume unrelated
   production tasks. Tests/harness may start real workers using same production
   functions, actual original/B2/DB/API. No mock or one-off loader.
5. Create receipt via actual API modeinspect, source_user KatrinaKinzel. Then resume
   modeingest with request_id,expected_revision,exactinspection_ref and explicit adapter.
   Root UI resumeRawIngest CURRENTLY omits expected_revision/inspection_ref/adapter:
   FIX this real workflow gap before claiming UI works. Server full contract HANDOFF.
6. Run main file through that workflow. Persist writes pending rows; independent Verify
   advances counts/cursor. Backend now merges ONEB2range perbatch, not60krequests.
   ContinueAsNew after128verifiedbatches; pending verifies before next Parse.
7. Read actual raw count/receipt/native fields/meta back; test SQL filtering on real
   columns and Source panel exactblob. Source values are original strings/native
   exactDecimal/int/bool/null/arrays, with explicit literal fallback for values outside
   DB numeric/text range; no source float conversions.
8. Merge onto fresh main preserving other chats' dirty work/common worker/API edits;
   explicit staging only. Deploy main through Coolify, then hosted raw workflow checks.

Do not call any of this done from source or parser tests. User repeatedly demanded
the actual data in the database. Broad prior60-gap UI repair remains unfinished and
is secondary to the owner-directed raw-first rebuild.

## Provider source discoveries (read-only samples, NOT ingested)

Unity-backed names search: /api/intake/discovery/search?kind=names&q=...&limit=100.
Native plugin superindex_catalog_search is LEGACY; do not use it as Unity.
Actual Unity casevault.index.files metadata200 at8078, tableid12a7836c-a7b7-492c-b06c-2b221279a513.
Provider/cache metadata receipts in ROOT geo-unity-*-search-r*.json and
geo-raw-source-validation-r2.json. Original JSON source-field inventory is
geo-main-source-field-inventory.json (actual raw fields/types/counts, not old DB).

Valid Google place_id_db_REPAIRED.json643entries:
archive/vault/v1/Backup/traaceiq_mess/caches/place_id_db_REPAIRED.json
SHA b34be550cf307b0532899f3f2c3b1fa2a488884f889e17dbce51b4361b62eaf0.
Other504846/504914B caches found; not all validated/equal, keep origins separate.
Radar master CSV actual api_metadata embeds full request/response; derived match/label
columns are not source truth. SHA4670cbf55fb058dcc66ec117e09ffcb255ccc12bbb190e485eb7d0274f1c6153.
Raw API batch found through its batch_file reference under
archive/vault/v1/TL (copy 1)/timeline_v2/demo_api_calls/raw_api_responses_20250712_105936_batch_12.json
SHA87d44878fbfeef5b7d0025127547fe974ff345ff544c72c042586cd7dff94990,
root metadata/responses. Retain this provenance, do not infer authenticity from name.
Parser supports explicit JSON arrays; Google keyed-object cache adapter is still needed
before claiming all API/Place cache ingestion works. No source/model/provider calls needed
for the already retained samples. Originals stay B2, no corpus disk staging.
