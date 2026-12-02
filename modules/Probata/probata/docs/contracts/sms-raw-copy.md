# SMS raw copy: platform API contract

Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21). Also published live in the platform API's OpenAPI (`/openapi.json`, tag `sms`).

One API for the Workbench, agents and MCP (TASK-299 part C, 2026-12-02). Backend: platform API `server/api/sms_routes.py`.
- **Reads are plain lookups:** backups and attachment files from B2, runs and rows from SurrealDB `analysis/raw`.
- **Only the Go work runs on the worker as workflows** (`modules/engine/smsraw/flow.go`, names in `names.json`):
  - `sms_raw_scan_workflow` lists a backup's threads. Per Matt 2026-12-02 13:45-14:25, the listing reads the file where it sits with DuckDB (`read_xml`, webbed extension, in the duckdb-elt service) and returns only the head and the thread names. SBV parses only the accepted threads. (Status: the built listing still parses with SBV; rewire to match.)
  - `sms_raw_start_workflow` starts the copy as `sms_raw_copy_workflow`, with the run id as its workflow id. So
    `GET /v1/activity/{run_id}` shows the copy's live state.

Nothing waits on a device, holder, P1 or review. A copy always runs. Errors are JSON `{"error", "detail"}` with the HTTP status.

## What a run is

A run copies the chosen threads of one backup into **new tables in SurrealDB `analysis/raw`**, in SBV's own table shapes, with
nothing added to the rows. Table = run:

| Table | Holds | Row id |
|---|---|---|
| `<run_id>` | SBV `messages` rows (SMS, MMS) | the row index 1, 2, 3, ... |
| `<run_id>_import_records` | SBV `import_records` rows; `seq` is the element order in the file | the same index as the message row |
| `<run_id>_import_attachments` | SBV `import_attachments` rows; `record_seq` joins to `import_records.seq`; `stored_path` is the file's B2 key | attachment index |
| `<run_id>_import_attachment_references` | SBV `import_attachment_references` rows | reference index |
| `run` | one row per run | `run_id` |

> Superseded 2026-12-02 15:06-15:12 (Matt): attachments go through SurrealDB's B2-backed cell bucket, not a worker B2 client. See [ADR cells are Surreal buckets](../../../../../docs/decisions/2026-12-02-cells-are-surreal-buckets-on-b2.md). The paragraph below is the pre-ruling wording until the build changes.

Attachment files live in B2 beside the source file, at `<package folder>/attachments/<run_id>/<index>_<name>`. The copy puts
each one there with the worker's B2 client, and the attachment row's `stored_path` holds that key. Surreal never holds the
bytes. There are no public or presigned links and no Surreal bucket (Matt 2026-12-02 13:09: "Simplest fucking route." / "Move the fucking file."); the platform API streams the file from B2.
Tables are retained and never overwritten.

Rulings (Matt 2026-12-02, 09:37-10:15 and 13:42-13:43):
- Each run gets an id. The raw dump adds only an identifier: `run.index#` for each row. Everything else is added later. "The run index key is row id."
- The user selects the threads; all of them are brought over into a single table per run. Katrina gets her own tables at the normalized stage.
- Device owner and backup holder go in one new table, one row per run, joined by run id. Nothing gates anything; it is a simple join. The owner/holder mechanism is worked out later.
- Graphs are built from normalized tables later, not from the raw copy.
Thread keys use the phone's own line from config (`SMSRAW_OWN_LINES`, now `+18103535467`) for every backup.

## Operations

| Method | Path | Body / query | Returns |
|---|---|---|---|
| GET | `/v1/sms/sources` | none | `{items:[{source_id, file_name, b2_address, size}]}`. Backups are listed straight from B2 (`SMSRAW_SOURCE_PREFIX`, files named `sms-<digits>.xml`). |
| GET | `/v1/sms/sources/{source_id}/threads` | none | `{items:[{thread_key, participants[], names[], sms, mms, first_date, last_date}]}`, largest first. Dates are unix seconds. Read with DuckDB `read_xml` straight from the file's location (head and thread names only); SBV is not run until threads are accepted. |
| POST | `/v1/sms/runs` | `{source_id, thread_keys[]}` | 202 `{run_id, status:"running", counts:{messages:0, attachments:0}, tables[]}`. The copy runs in the background. |
| GET | `/v1/sms/runs` | `?source_id=` | `{items:[run row]}` newest first. |
| GET | `/v1/sms/runs/{run_id}` | none | The run row: `run_id, status (running, completed, failed), error, source_file_name, source_b2_address, source_file_size, selected_threads, threads{key:{messages,sms,mms,attachments,participants}}, row_counts{table:n}, claimed_count, encountered_count, selected_count, tables[], source_head, parse_started_at, parse_finished_at, created_at`. |
| GET | `/v1/sms/runs/{run_id}/messages` | `?cursor=0&limit=200` (limit 1 to 1000) | `{items:[{idx, ...SBV messages fields}], next_cursor}`; `next_cursor` is null on the last page. |
| GET | `/v1/sms/runs/{run_id}/attachments` | none | `{items:[{index, message_index, file_name, mime_type, byte_count, link}]}`. `link` is the file's B2 key. To open a file, use the content route below. |
| GET | `/v1/sms/runs/{run_id}/attachments/{index}/content` | none | The file, streamed from B2 by the platform API over the tailnet, with its MIME type. |
| PUT | `/v1/sms/runs/{run_id}/holder` | `{device_owner, backup_holder}` | Not built. Later. |

## Errors

404 unknown source, run or attachment. 422 invalid body. 502 the engine, B2 or SurrealDB failed (detail says which). 503 Temporal
is not configured or unreachable, or the worker did not answer in time. A run that fails after starting is not an HTTP error: its run row has `status: "failed"` and `error`.

## Differences from the planned table in the Codex handoff

- Lists return `{items:[...]}`, not a bare array.
- `/sources` has no `backup_date` and no `message_count`.
- `POST /runs` returns before the copy finishes: `counts` is zero and `status` is `running`. Read the run for final counts.
- Threads give `participants` (addresses as SBV gives them) and `names` (contact names from the backup); the alias-table lookup is not wired.
- The `messages` page cursor is the last row index read, and `next_cursor` is the string index for the next page.
