# SMS raw copy: platform API contract

Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21). Also published live in the platform API's OpenAPI (`/openapi.json`, tag `sms`).

One API for the Workbench, agents and MCP. Backend: platform API `server/api/sms_routes.py` starts the engine's workflows on the
worker with its Temporal client (`server/temporal_bridge.py`); `modules/engine/smsraw/flow.go` defines them and runs SBV
(TASK-299 part C, 2026-12-02: the Proffer starter is deleted). Reads run `sms_raw_query_workflow`; `POST /runs` runs
`sms_raw_start_workflow`, which starts the copy as `sms_raw_copy_workflow` with the run id as its workflow id, so
`GET /v1/activity/{run_id}` shows the copy's live state.

Nothing waits on a device, holder, P1 or review. A copy always runs. Errors are JSON `{"error", "detail"}` with the HTTP status.

## What a run is

A run copies the chosen threads of one backup into **new tables in SurrealDB `analysis/raw`**, in SBV's own table shapes, with
nothing added to the rows. Table = run:

| Table | Holds | Row id |
|---|---|---|
| `<run_id>` | SBV `messages` rows (SMS, MMS) | the row index 1, 2, 3, ... |
| `<run_id>_import_records` | SBV `import_records` rows; `seq` is the element order in the file | the same index as the message row |
| `<run_id>_import_attachments` | SBV `import_attachments` rows; `record_seq` joins to `import_records.seq`; `stored_path` is a Surreal file pointer `f"<run_id>:/<index>_<name>"` | attachment index |
| `<run_id>_import_attachment_references` | SBV `import_attachment_references` rows | reference index |
| `run` | one row per run | `run_id` |

Attachment bytes live in B2 beside the source file: `<package folder>/attachments/<run_id>/<index>_<name>`, written and tracked by
a SurrealDB bucket named `<run_id>`. Tables are retained and never overwritten. Device owner and backup holder come later.
Thread keys use the phone's own line from config (`SMSRAW_OWN_LINES`, now `+18103535467`) for every backup.

## Operations

| Method | Path | Body / query | Returns |
|---|---|---|---|
| GET | `/v1/sms/sources` | none | `{items:[{source_id, file_name, b2_address, size, message_count}]}`. `message_count` is null until the backup's threads were listed once. Backups are listed straight from B2 (`vault/propria-containers/`, files named `sms-<digits>.xml`). |
| GET | `/v1/sms/sources/{source_id}/threads` | none | `{items:[{thread_key, participants[], names[], sms, mms, first_date, last_date}]}`, largest first. Dates are unix seconds. The first call for a backup parses the file once (minutes for a large backup) and caches the result. |
| POST | `/v1/sms/runs` | `{source_id, thread_keys[]}` | 202 `{run_id, status:"running", counts:{messages:0, attachments:0}, tables[]}`. The copy runs in the background. |
| GET | `/v1/sms/runs` | `?source_id=` | `{items:[run row]}` newest first. |
| GET | `/v1/sms/runs/{run_id}` | none | The run row: `run_id, status (running, completed, failed), error, source_file_name, source_b2_address, source_file_size, selected_threads, threads{key:{messages,sms,mms,attachments,participants}}, row_counts{table:n}, claimed_count, encountered_count, selected_count, tables[], attachment_backend, source_head, parse_started_at, parse_finished_at, created_at`. |
| GET | `/v1/sms/runs/{run_id}/messages` | `?cursor=0&limit=200` (limit 1 to 1000) | `{items:[{idx, ...SBV messages fields}], next_cursor}`; `next_cursor` is null on the last page. |
| GET | `/v1/sms/runs/{run_id}/attachments` | none | `{items:[{index, message_index, file_name, mime_type, byte_count, link}]}`. `link` is the content URL below. |
| GET | `/v1/sms/runs/{run_id}/attachments/{index}/content` | none | 307 to a time-limited B2 link (`SMSRAW_LINK_SECONDS`) that serves the file with its MIME type and file name. `<img>`, `<video>` and downloads follow it. |
| PUT | `/v1/sms/runs/{run_id}/holder` | `{device_owner, backup_holder}` | Not built. Later. |

## Errors

404 unknown source, run or attachment. 422 invalid body. 502 the engine, B2 or SurrealDB failed (detail says which). 503 Temporal
is not configured or unreachable, or the worker did not answer in time. A run that fails after starting is not an HTTP error: its run row has `status: "failed"` and `error`.

## Differences from the planned table in the Codex handoff

- Lists return `{items:[...]}`, not a bare array.
- `/sources` has no `backup_date` yet and `message_count` is null until the first thread listing.
- `POST /runs` returns before the copy finishes: `counts` is zero and `status` is `running`. Read the run for final counts.
- Threads give `participants` (addresses as SBV gives them) and `names` (contact names from the backup); the alias-table lookup is not wired.
- The `messages` page cursor is the last row index read, and `next_cursor` is the string index for the next page.
