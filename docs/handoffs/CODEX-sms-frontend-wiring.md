# Codex prompt: wire the SMS package screen to the settled flow

Written 2026-12-02 20:50 EST by Claude (session d48de57f-b4b9-4152-98d4-b5b71453647b), at Matt's request: "Then write me a prompt so that Codex can start wiring." Stele: TASK-299, TASK-21, TASK-72.

## Your job

Make the Workbench SMS package screen follow Matt's SMS flow and nothing else. You own the front end. Claude owns the API, the worker and the database. Call only the Platform API. Do not query SurrealDB or B2 from the front end.

## The flow Matt settled (2026-12-02, 18:23 to 19:14 EST)

His words: "duck reads the threads.. i select threads./.. sbv parses selected threads to raw tables with a runid.index on the rows in a fresh table" and "cause im going to select it in the flow before it goes to extract".

1. Open an SMS package. See its backup file.
2. See the thread list for that backup.
3. Select threads. This is the only human step.
4. Start the copy. Watch it finish.
5. Read the copied messages.

There is no metadata review, no chunk review, no candidate review, no commit review and no "Prepare workspace" step for an SMS package. Rulings: `docs/decisions/2026-12-02-sms-raw-copy-run-tables.md` and `docs/decisions/2026-12-02-cells-are-surreal-buckets-on-b2.md`.

## What is broken on the screen today (measured 20:45 EST)

Screen: `modules/Probata/probata/modules/workbench/web/src/components/review/package-next-step.tsx`.

- `sms_20251102` and `sms_20251021` show "Reading and splitting it, since Dec 2, 2026, 6:15 PM." They are not reading. Both `PackageProcessWorkflow` runs are at step `verified`, pause `commit`. The screen has branches for pauses `P1`, `P2` and `P3` and none for `commit`, so it falls through to the "run is open" sentence (line 166).
- The home screen lists both as "Waiting on you: Review commit". "Open activity" leads to that same dead-end page.
- "Prepare workspace" shows on every placed package. It writes SurrealFS pointer files and has no part in the SMS flow.

Claude is asking Matt for his go to stop `PackageProcessWorkflow` from running on SMS packages and to end those two runs. Do not add a commit control for SMS.

## What to build

For a package whose file is an SMS backup, the package screen shows the five steps above and none of the package-process controls.

- Thread list: name, number, text count, MMS count, first and last date. Multi-select.
- One "Copy selected threads" action. It sends the selected thread keys and the Cell id.
- Run status from the run row: running, completed or failed, with the error text when failed, and the counts.
- Messages for a completed run, paged.
- Do not show "Prepare workspace", "Process", or any review control on an SMS package.
- Hide the "Waiting on you" entries whose pause is `commit` for an SMS package only once Claude confirms the runs are ended. Until then leave the home list as it is.

## API that is served now

Read the served OpenAPI first and treat it as the source of truth: `https://workbench.int.mitechconsult.com/openapi.json`. Checked live on 2026-12-02:

| Call | What it returns |
|---|---|
| `GET /v1/sms/sources` | Backups: `source_id`, `file_name`, `size` |
| `GET /v1/sms/sources/{source_id}/threads` | Threads: `thread_key`, `participants`, `names`, `sms`, `mms`, `first_date`, `last_date` (dates are Unix seconds). Took 41 s for the October backup. |
| `POST /v1/sms/runs` | Body `{source_id, thread_keys: [...], cell_id}`. Answers 202 with `run_id`, `status: "running"`, `counts`, `tables`. |
| `GET /v1/sms/runs`, `GET /v1/sms/runs/{run_id}` | The run row: `status`, `error`, `selected_threads`, `row_counts`, `claimed_count`, `encountered_count`, `selected_count`, `source_file_name` |
| `GET /v1/sms/runs/{run_id}/messages` | Raw rows, paged by cursor |
| `GET /v1/sms/runs/{run_id}/attachments`, `.../attachments/{index}/content` | Attachment rows and file bytes |
| `GET /v1/cells`, `GET /v1/cells/{cell_id}` | Cells and their packages |

Real data to test against (cell `sms`, id `ctr_d9feba22c8f10210714f39ab3ffd2dd3`):
- `run_ddb9e2babc87`: completed, thread `+18103533592`, 4,011 messages, 145 attachments, from `sms-20251102230302.xml`.
- `run_f0c2a501bd99`: completed, thread `+18103481799`, 21 messages, no attachments, from `sms-20251021220238.xml`.
- `run_87d804a9c8eb`: failed, `unexpected EOF`. Use it to check the failed state.

## Not served yet. Do not build against these until they appear in the served OpenAPI.

- **Normalized messages.** The database now builds `message` and `thread` rows from a run, with sender and recipients as people (`fn::normalize_run` in `modules/Probata/probata/sql/surreal/analysis-main`). Live has 4,032 of them. No API route starts that build or reads the result yet. Claude will add both. Until then the screen reads the raw rows from `/v1/sms/runs/{run_id}/messages`.
- **Thread list from the SQLite cache.** Matt ruled that SBV imports the whole backup into SQLite once and the thread list comes from there. Not built. The thread list call above stays the same path and shape; it will get faster.
- **Attachments path.** Files will move to `<package>/attachments/<thread>/<file>`. Use the `content` URL the API gives you and never build a path yourself.
- **Device holder field.** Not needed. The owner is worked out from the sending numbers through the identity table.

## Rules

- Matt, 2026-12-02 19:46: the front end is going to change, so wire to the API and keep the screen thin. Do not rebuild layout that TASK-72 will replace.
- Starting a copy writes to the live database. Do not start one in testing without Matt's go; use the three runs above for reads.
- Commit to main with explicit paths. Other agents have files open in the tree.
- When something you need is missing from the API, say so on TASK-299. Do not work around it in the front end.

## Done looks like

On the deployed Workbench, opening `sms_20251021` shows the thread list, lets Matt tick threads and start a copy, shows the run finishing with its counts, and shows that run's messages. No review control, no "Prepare workspace", and no "Reading and splitting it" on an SMS package. Checked in the browser at desktop and phone width against the real runs above.
