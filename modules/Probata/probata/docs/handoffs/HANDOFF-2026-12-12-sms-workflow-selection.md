# SMS workflow selection and SQLite cleanup

Session: 01a23798-43c5-78d2-9253-319c9a9dbb6c · 2026-12-12 (Eastern)

- **DEAD** — The approved feature belongs to the existing SMS Process and Temporal copy workflow.
- **PIVOTED** — An operator can start that workflow using the saved Keep decisions for one exact adopted backup.
- **RULINGS** — Match the entire saved thread key before SQLite rows or attachments leave for `sms_raw`. Flush the temporary SQLite cache after the raw write succeeds. [Decision](../../../../../docs/decisions/2026-12-02-sms-raw-copy-run-tables.md#matt-sms-thread-decisions-2026-12-12). Owner messages are indexed in Engram `conv_wr2MrGIZHztNdqjFVfekS`.
- **UNCOMMITTED** — Concurrent edits to the API’s analysis connection remain the other lane’s changes. The new worker/API behavior requires the lookup schema and approved seed before release.
- **BLOCKED ON OWNER** — No open choices about Keep or Always Remove. The remaining blockers are service and rollout state.

## Checked on real services

- The private Drive seed parsed as 23 Keep and 232 Always Remove entries, with 255 distinct full keys and zero overlap. The live `/v1/sms/tables/sms_raw/conversations` result contained exactly the 23 kept keys and 45,115 messages, with zero Always Remove keys present.
- The normal Process request for the previously imported `sms-20221104024709.xml` returned 502 reading `sms_20221104/.PACK/repair.json` before Temporal could start. The source list independently returned 500. Its production log records B2 denial: `B2 Storage API(s) not Enabled`. The live Platform API and worker lack an active modular primary-storage override.
- The Go SMS package built with FTS5 in the existing VPS devbox. The same devbox compiled the Python route. The isolated SurrealKit dry-run detected a pre-existing rollout snapshot-chain gap and included unrelated changes, so there was no schema apply or seed load.

## Resume through the existing workflow

1. Coordinate with the active analysis/main rollout under [TASK-310](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-310). Produce a clean additive rollout for the exact-key lookup and load the verified private seed from the [earlier handoff](HANDOFF-2026-12-12-sms-thread-decisions.md).
2. Restore exact source and `.PACK` reads through the existing configured primary-storage cutover. A prior B2 pin cannot attest a recovered Drive copy. Establish the exact placement before starting Process.
3. Run `POST /v1/sms/sources/{source_id}/process`, then `POST /v1/sms/runs` with `use_kept_threads: true`. Verify the run receipt, actual added and already-present rows, selected attachments, and `cache_flushed_at`. Verify a normal copy request containing an Always Remove key cannot write it. Reopen the kept conversation through [Workbench SMS](https://workbench.tilapia-skilift.ts.net/sbv/?table=sms_raw).

[Stele TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21)
