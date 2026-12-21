# SMS raw copy: platform API contract

Byline: Claude Code · Sonnet 5.5 · 2026-12-02 (Stele TASK-21). Also published live in the platform API's OpenAPI (`/openapi.json`, tag `sms`).

The Platform API serves Workbench, agents and MCP from `server/api/sms_routes.py`. Studio's committed Package placement supplies the provider, bucket, key, version and size. The API uses the historic `b2_address` and `source_b2_version_id` field names for provider addresses and versions.

Process streams the pinned XML into SBV's temporary SQLite cache and writes the thread index into the Package's `.PACK/` directory. If the stored lint for that exact Linode version failed, Process streams recovery to staging in `.PACK/repairs/` and checks it with strict XML lint. It verifies an exact `<name>.xml.bak` copy of the original before publishing the repaired bytes as a new version of `<name>.xml` at the Package root. `.PACK/repair.json` records the original, backup, staged and canonical repaired pins. Ordinary Package preview and Process open the pinned repaired root version. Historical placement and run receipts retain the exact versions they recorded.

`sms_raw_start_workflow` starts `sms_raw_copy_workflow` with the run ID as its workflow ID. The worker applies the thread selection to the committed SQLite cache before copying rows. It reads attachment bytes for the selected messages from the exact version and flushes SQLite after the raw write succeeds. `GET /v1/activity/{run_id}` shows the workflow state.

## What a run is

The `run` record tracks one export. Matt's raw SMS and MMS rows live in `analysis/main/sms_raw`. Katrina's rows live in `katrina_sms_raw`. A raw row's `run` identifies its first import and `runs` lists each export in which it was found. A repaired import records the actual object's key in `source_read_key`. The receipt distinguishes newly inserted rows from previously present rows and records `cache_flushed_at` after cleanup.

The worker publishes the selected attachments under `<package>/attachments/<thread>/<file>` in the Cell bucket. Each raw message carries its MMS parts and their relative file pointers. The attachment reader resolves those pointers against the first import's Package. The cache holds the parsed records and attachment coordinates while the copy runs. [Raw-copy and thread decisions](../../../../../docs/decisions/2026-12-02-sms-raw-copy-run-tables.md).

Thread keys use the backup's device lines. Process saves those lines with the source version in `.PACK/threads.json`, and Copy uses that same grouping. The cache identity includes the exact provider pin and the normalized line set. Unknown lines can be left empty.

## Operations

| Method | Path | Body / query | Returns |
|---|---|---|---|
| GET | `/v1/sms/sources` | none | `{items:[{source_id, file_name, b2_address, size}]}` from committed Package placements for configured stores. Originals match `sms-<digits>.xml`. |
| GET | `/v1/sms/sources/{source_id}/threads` | none | `{items:[{thread_key, participants[], names[], sms, mms, first_date, last_date}]}` from the saved SBV thread index, largest first. Dates are Unix seconds. |
| POST | `/v1/sms/sources/{source_id}/process` | Optional `{own_lines: string[]}`. An omitted body reuses the available saved grouping. | `{source_id, cell_id, package, threads, thread_index, source_b2_version_id}` for the version read into SQLite. |
| POST | `/v1/sms/runs` | `{source_id, cell_id, thread_keys[]}` or `{source_id, cell_id, use_kept_threads:true}` for Matt's SMS Cell. | 202 `{run_id, status:"running", counts:{messages:0, attachments:0}, tables[]}`. The copy runs in the background. |
| GET | `/v1/sms/runs` | `?source_id=` | `{items:[run row]}` newest first. |
| GET | `/v1/sms/runs/{run_id}` | none | The run row: `run_id, status (running, completed, failed), error, source_file_name, source_b2_address, source_b2_version_id, source_file_size, cell_id, selected_threads, threads{key:{messages,sms,mms,attachments,participants}}, row_counts{table:n}, claimed_count, encountered_count, selected_count, tables[], source_head, parse_started_at, parse_finished_at, created_at`. A failed staged run reports `staged_row_counts` separately from destination rows. |
| GET | `/v1/sms/runs/{run_id}/messages` | `?cursor=0&limit=200` (limit 1 to 1000) | `{items:[{idx, ...SBV messages fields}], next_cursor}`; `next_cursor` is null on the last page. |
| GET | `/v1/sms/runs/{run_id}/attachments` | none | `{items:[{index, message_index, file_name, mime_type, byte_count, link}]}`. `link` is the row's `bucket_file` pointer. To open a file, use the content route below. |
| GET | `/v1/sms/runs/{run_id}/attachments/{index}/content` | none | The file, read from the cell bucket through the row's `bucket_file` pointer, with its MIME type. |

When a completed XML run counted more selected attachments than it has stored links, the run reader can reopen the exact placed original. It reconciles the original's native timestamp, direction and address array with a unique RAW parent in the run, then identifies each additional part by its original record and part positions. Stored attachment indexes stay first. Additional entries link directly to the run content route. The original's saved size and digest are checked before returning bytes, and reads leave the first import's rows and attachment paths intact.
| PUT | `/v1/sms/runs/{run_id}/holder` | `{device_owner, backup_holder}` | Not built. Later. |
| PUT | `/v1/sms/runs/{run_id}/phone-confirmations` | `{phone, person}` with an international number and existing person record ID | Owner confirmation for a device line or selected thread in a completed run. Returns `{status:"confirmed"}`. Conflicting identities require review. |

## Follow a normalized SMS conversation

On successful publication to Matt's raw table, the Copy activity flushes the cache and checks that run's selected keys against the saved Keep decisions. It follows existing one-to-one SMS conversations and unambiguous phone aliases of their participants through `fn::normalize_run`. Normalization keeps a separate source link for each raw message and preserves the phone thread. This step runs within the Copy activity's deadline. Read the raw receipt for raw counts and `GET /v1/activity/{run_id}` for completion of the whole activity.

This does not attribute messages from the other holder's backups. Direct changes outside Copy do not trigger processing.

## Recover normalized attachment links

The authenticated file worker calls `POST /v1/studio/cells/{cell_id}/packages/{package_id}/retained-sms`
with the completed move's `operation`. Without `scope` this previews the missing parents and returns
counts, a scope digest and publication status. Supply the same operation and reviewed digest to apply
that exact selection. A retry checks the saved receipt and the existing links.

The SMS vault worker checks the audited original run, verified XML and attachment revisions, and the
current Keep decisions. It converts only missing MMS parents in Matt's RAW table. The transaction
creates their navigation threads, messages and a `retained_media` receipt on that run together.
These new threads do not enroll conversations or aliases in subsequent automatic normalization.
The operation does not import, rescan, rewrite RAW rows or modify Keep decisions.

## Raw conversation names

Use the backup XML's usable `contact_name` first. For a group, resolve each participant from individual conversations in that holder's raw table. A group MMS sender cannot name the whole group. When the exact thread has no name, use an unambiguous XML name for the same phone number before looking up the shared contact registry. Keep the original labels, participant addresses and thread keys intact.

## Review before SQLite cleanup

For Matt's SMS Cell, GET /v1/sms/sources/{source_id}/threads returns the exact version, cell_id and each thread's saved decision (keep, always_remove or review). Workbench /sms puts undecided threads first. The owner can save partial decisions through PUT /v1/sms/thread-decisions?append=true with keep and always_remove arrays containing thread_key objects. A conflicting decision requires review. Drop applies to the exact key across Matt's backups. Other holders remain separate.

POST /v1/sms/runs returns 409 before starting a copy if the supplied reviewed_version has changed or any thread still needs review. Copy independently checks the SQLite message keys, including when zero threads are kept. No pending thread is implicitly dropped. After review, submit the kept selection as usual. A completed copy including a confirmed empty selection can flush SQLite. Previously flushed backups retain their thread indexes and need a new cache for a subsequent copy.

## Errors

The copy workflow checks Matt's saved exact thread decisions before any cached records or attachments are published. Explicit selection rejects a request containing any Always Remove key. Saved Keep selection intersects the Keep keys with the exact source's SQLite cache. A successful raw copy flushes that cache after the raw rows, attachments and run receipt are persisted.

404 unknown source, run or attachment. 422 invalid body. 502 the engine, configured source store or SurrealDB failed. 503 Temporal
is not configured or unreachable, or the worker did not answer in time. A run that fails after starting is not an HTTP error: its run row has `status: "failed"` and `error`.

## Differences from the planned table in the Codex handoff

- Lists return `{items:[...]}`, not a bare array.
- `/sources` has no `backup_date` and no `message_count`.
- `POST /runs` returns before the copy finishes: `counts` is zero and `status` is `running`. Read the run for final counts.
- Threads give `participants` (addresses as SBV gives them) and `names` (contact names from the backup); the alias-table lookup is not wired.
- The `messages` page cursor is the last row index read, and `next_cursor` is the string index for the next page.
