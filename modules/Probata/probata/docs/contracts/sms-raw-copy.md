# SMS raw copy: platform API contract

Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21). Also published live in the platform API's OpenAPI (`/openapi.json`, tag `sms`).

One API for the Workbench, agents and MCP (TASK-299 part C, 2026-12-02). Backend: platform API `server/api/sms_routes.py`.
- Backups come from B2. Runs, rows and attachment files come from SurrealDB `analysis/main` (the one analysis database; its namespace and database are the shared variables `SURREAL_ANALYSIS_NS` and `SURREAL_ANALYSIS_DB`). Each attachment file is in the cell's bucket.
- Thread listing resolves the selected original through the current Studio Package placement and reads its saved B2 version. The first read streams the full XML through lxml recovery and uploads it through the native Cell bucket at `<package>/repaired/<original filename>`. No source or repaired XML is staged on disk.
- The retained XML carries its source-version identity. The API holds Studio's existing execution lock for the exact B2 destination while it checks for an existing repair and streams a new one. It reuses a verified repair of that version and returns 409 if the repair path contains an object with another identity. Repaired copies never appear as selectable originals.
- DuckDB ELT reads the exact B2 version of the retained repair. Webbed `read_xml` reads its in-memory thread projection. The API groups the results with the same key used by the SBV copy.
- `sms_raw_start_workflow` starts `sms_raw_copy_workflow` with the run id as its workflow id. SBV reads the exact original B2 version and stages the selected threads in a private temporary SQLite database. The database is committed and closed before publication starts. The worker then reopens it for copying, verifies destination counts and attachment sizes, and removes the stage after successful publication. `GET /v1/activity/{run_id}` shows the copy's live state.

Nothing waits on a device, holder, P1 or review. A copy always runs. Errors are JSON `{"error", "detail"}` with the HTTP status.

## What a run is

A run copies the chosen threads of one backup into **new tables in SurrealDB `analysis/main`**, in SBV's own table shapes, with
nothing added to the rows. Nothing requires a device or sender; raw goes in as SBV reads it. `metadata`, `participants` and `recipients` of `<run_id>_import_records` are objects and arrays, not JSON text. Table = run:

| Table | Holds | Row id |
|---|---|---|
| `<run_id>` | SBV `messages` rows (SMS, MMS) | the row index 1, 2, 3, ... |
| `<run_id>_import_records` | SBV `import_records` rows; `seq` is the element order in the file | the same index as the message row |
| `<run_id>_import_attachments` | SBV `import_attachments` rows; `record_seq` joins to `import_records.seq`; `bucket_file` is the file pointer `f"<ctr_id>:/<key>"` into the cell's bucket | attachment index |
| `<run_id>_import_attachment_references` | SBV `import_attachment_references` rows | reference index |
| `run` | one row per run | `run_id` |

Attachment files go into the **cell's Surreal bucket** (the bucket is named by the cell id `ctr_...`, backed by B2; ADR
[cells are Surreal buckets](../../../../../docs/decisions/2026-12-02-cells-are-surreal-buckets-on-b2.md)). The copy puts each one with
the native bucket HTTP endpoint at `/<package folder>/attachments/<run_id>/<index>_<name>`. The attachment row's `bucket_file`
holds the corresponding `f"<ctr_id>:/<key>"` pointer. `<package folder>` is the folder name the original source file sits in.
The platform API reads the attachment through that pointer. The temporary SQLite stage retains the attachment jobs and their files
until publication succeeds. If publication fails, the run reports failure and the complete stage can be inspected on the worker.
Tables are retained and never overwritten.

Rulings (Matt 2026-12-02, 09:37-10:15 and 13:42-13:43):
- Each run gets an id. The raw dump adds only an identifier: `run.index#` for each row. Everything else is added later. "The run index key is row id."
- The user selects the threads; all of them are brought over into a single table per run. Katrina gets her own tables at the normalized stage.
- Device owner and backup holder go in one new table, one row per run, joined by run id. Nothing gates anything; it is a simple join. The owner/holder mechanism is worked out later.
- Graphs are built from normalized tables later, not from the raw copy.
Thread keys use the selected backup's device lines. Process saves them in the backup's `.PACK/threads.json` with its exact B2 version. Run reuses those lines and that version. The SQLite cache identity includes the source version and the normalized line set. Unknown lines can be left empty.

## Operations

| Method | Path | Body / query | Returns |
|---|---|---|---|
| GET | `/v1/sms/sources` | none | `{items:[{source_id, file_name, b2_address, size}]}`. Backups are listed straight from B2 (`SMSRAW_SOURCE_PREFIX`, files named `sms-<digits>.xml`). |
| GET | `/v1/sms/sources/{source_id}/threads` | none | `{items:[{thread_key, participants[], names[], sms, mms, first_date, last_date}]}`, largest first. Dates are Unix seconds. DuckDB reads the recovered thread metadata. |
| POST | `/v1/sms/sources/{source_id}/process` | Optional `{own_lines: string[]}`. With no body, reuse the saved lines for the same version when present. | `{source_id, cell_id, package, threads, thread_index, source_b2_version_id}`. SBV saves the thread index for that version. |
| POST | `/v1/sms/runs` | `{source_id, cell_id, thread_keys[]}` or `{source_id, cell_id, use_kept_threads:true}` for Matt's SMS Cell. | 202 `{run_id, status:"running", counts:{messages:0, attachments:0}, tables[]}`. The copy runs in the background. |
| GET | `/v1/sms/runs` | `?source_id=` | `{items:[run row]}` newest first. |
| GET | `/v1/sms/runs/{run_id}` | none | The run row: `run_id, status (running, completed, failed), error, source_file_name, source_b2_address, source_b2_version_id, source_file_size, cell_id, selected_threads, threads{key:{messages,sms,mms,attachments,participants}}, row_counts{table:n}, claimed_count, encountered_count, selected_count, tables[], source_head, parse_started_at, parse_finished_at, created_at`. A failed staged run reports `staged_row_counts` separately from destination rows. |
| GET | `/v1/sms/runs/{run_id}/messages` | `?cursor=0&limit=200` (limit 1 to 1000) | `{items:[{idx, ...SBV messages fields}], next_cursor}`; `next_cursor` is null on the last page. |
| GET | `/v1/sms/runs/{run_id}/attachments` | none | `{items:[{index, message_index, file_name, mime_type, byte_count, link}]}`. `link` is the row's `bucket_file` pointer. To open a file, use the content route below. |
| GET | `/v1/sms/runs/{run_id}/attachments/{index}/content` | none | The file, read from the cell bucket through the row's `bucket_file` pointer, with its MIME type. |
| PUT | `/v1/sms/runs/{run_id}/holder` | `{device_owner, backup_holder}` | Not built. Later. |

## Errors

The copy workflow checks Matt's saved exact thread decisions before any cached records or attachments are published. Explicit selection rejects a request containing any Always Remove key. Saved Keep selection intersects the Keep keys with the exact source's SQLite cache. A successful raw copy flushes that cache after the raw rows, attachments and run receipt are persisted.

404 unknown source, run or attachment. 422 invalid body. 502 the engine, B2 or SurrealDB failed (detail says which). 503 Temporal
is not configured or unreachable, or the worker did not answer in time. A run that fails after starting is not an HTTP error: its run row has `status: "failed"` and `error`.

## Differences from the planned table in the Codex handoff

- Lists return `{items:[...]}`, not a bare array.
- `/sources` has no `backup_date` and no `message_count`.
- `POST /runs` returns before the copy finishes: `counts` is zero and `status` is `running`. Read the run for final counts.
- Threads give `participants` (addresses as SBV gives them) and `names` (contact names from the backup); the alias-table lookup is not wired.
- The `messages` page cursor is the last row index read, and `next_cursor` is the string index for the next page.
