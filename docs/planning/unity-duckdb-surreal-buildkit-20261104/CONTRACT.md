# Proposed operation contract v0.1

This is the integration delta. The listed catalog-ingest routes are proposed, not deployed. Existing root browsing, scanning, container views, and unit navigation remain available through their current routes. Resolve precise composition with server/studio/mount.py during P0; never register two competing handlers for one path.

Requests use the existing same-origin Workbench authentication and internal tailnet trust. No new bearer token is introduced between Propria services. Credentials stay on the server. A browser receives opaque references and authorized source-opening links, not storage keys or connection strings.

## Commands and reads

| Method / proposed path | Input | Output and effect |
|---|---|---|
| POST /api/catalog-ingest/runs | root_id, subpath, provider=auto, idempotency_key | 202 with run_id/status_url; schedules a scoped run through Go/Temporal; does not relocate sources |
| GET /api/catalog-ingest/runs/{run_id} | run ID | 200 RunStatus; readonly, no job-start side effect |
| GET /api/catalog-ingest/runs/{run_id}/findings | cursor, limit | items, next_cursor, coverage_complete, searched_scope; includes unassigned/missing/ambiguous findings |
| GET /api/catalog-ingest/runs/{run_id}/conversations | cursor, limit | conversation references, title, source type, message count, batch_id, next_cursor; only published generations |
| GET /api/catalog-ingest/conversations/{conversation_id} | optional generation/cursor | conversation plus paged messages with message_id/version_id/parent_id/parts/source_occurrence_ids and explicit branch information |
| GET /api/catalog-ingest/records/{record_id}/sources | optional occurrence_id | exact source version, archive member, record pointer, resolution status and authorized open reference; never silently use newest version |
| POST /api/catalog-ingest/placement-plans | run_id, container_id, expected_membership_revision | 201 plan_id/revision, member actions, destination, collisions, unresolved, expires_or_revalidate; plans only |
| POST /api/catalog-ingest/placement-plans/{plan_id}/execute | expected_plan_revision, expected_membership_revision, idempotency_key | 202 operation_id; future explicitly scoped placement, not part of this scaffold |
| GET /api/catalog-ingest/placement-operations/{operation_id} | operation ID | member copy/verify results, source and destination versions, location revision, receipt and readback status |

## RunStatus

See contracts/run-status.schema.json and examples/run-status.json. Required fields: contract_version, run_id, state, stage, source_scope, membership_revision, batch_id, projection_state, placement_state, counts, findings_count, updated_at, error. State represents processing, while projection_state and placement_state remain independent. completed means completed context processing with truthful findings; it does not imply physical placement or evidence promotion.

Counters are explicit: observed source occurrences, detected conversation packages, published logical messages, message occurrences. Do not report one undifferentiated file/message count. Coverage for discovery has its own flag/cursor. Missing hashes do not block initial context availability.

## Error shape

All command/read failures return an actionable error object: code, message, retryable, stage, run_id (nullable), source_occurrence_id (nullable), expected_revision (nullable), observed_revision (nullable). Use 409 for stale revisions/idempotency-key payload mismatch, 404 for unknown references, 422 for invalid scope/unsupported inputs, 503 for an unavailable dependency. Error detail must not contain secrets or entire transcripts. Return a scoped finding for incomplete content when the operation can still produce usable context.

## Idempotency and pagination

The server binds an idempotency key to one exact command payload. Same key/same payload returns the same run/operation; same key/different payload returns 409. Persist the binding. Cursors pin a scan or publication generation; a page size is not a claim of complete coverage. Store UTC observation times separately from source timestamps and their original timezone/precision.

The UI never converts a selected detector proposal into a physical move just by opening it. Normal context processing needs no per-message approval. Physical placement uses the concrete reviewed plan and its expected revisions.
