# HANDOFF — one analysis database, cell `sms`, backend slice with Codex (2026-12-02, evening)

Session: 120eb2de-9ecf-4486-a705-706f60ad394d
Task: Stele TASK-299 (P0), with TASK-20 and TASK-21. Matt's words: "SO CAN WE RUN MESSAGES YET?" / "CELL THEN READ THE THREWADS" / "AND THEN SELECT AND RUN KATRTRINA" / "one data base was the goal right" / "JUST MAKE SHIT FUCJKING WORK@!!"

Continues `HANDOFF-2026-12-02-cells-buckets-and-api-contract.md`.

## Where it stands

### Done and verified
- **Global B2 bucket:** `surreal-analysis` runs it, enforced (08f116241). A `global://` bucket read B2, and a local-disk bucket was refused.
- **Everything ingested is copied into `analysis/main`:** cells, the in-use platform tables, people and identifiers. Row counts matched (c2e973b81). Details: `docs/decisions/2026-12-02-one-analysis-database.md`, "Executed" section.
- **Config points at `analysis/main`:** `CS_DB_*`, `SURREAL_CASE_*`, `SURREAL_ANALYSIS_NS`/`SURREAL_ANALYSIS_DB` and `PLATFORM_STORE`. It is in Coolify and on main, not yet deployed.
- **SMS copy:** rows go to `analysis/main`, and attachments go to the cell bucket with a Surreal `put` (c2ce673da, 012d4fa3b). Tested live with 2 messages and 2 attachments, then cleaned up.
- **Cell `sms`:** it is `ctr_d9feba22c8f10210714f39ab3ffd2dd3`, the old `SMS-M_SALEM`, renamed. It holds both backups. Its bucket in `analysis/main` reads both files: 802,558,289 and 987,064,739 bytes.
- **Start fresh** (7c9c47aeb):
  - Old SMS runs are gone from `analysis/raw`.
  - 147 attachment files are hidden in B2.
  - `sms_backup_*` and `overleaf_probe_*` are removed.
  - 3 stale Temporal workflows are terminated.
  - The failed Nov 25 proposal is deleted.
- **Dead apps removed:** the metabase, nocodb and octopoda files and data folders, 4 dead yamls, and LibreChat's files and tests (13e40f9b1, 03f939580, 7c9c47aeb).
- **API spec:** it has descriptions, PATCH routes and the settled names (8a9d91737). The storage questions are all answered (e66aea9ef, 2f3da3a1c).
- **B2 reader:** httpfs wins at about 110 MB/s. `webbed` read the raw Boost backup without repair and counted 9,263, the same as SBV.

### Not done or not verified
- **Backend slice 1 is with Codex** (`docs/handoffs/CODEX-backend-slice-1.md`, 9cb54feba). It covers:
  - the Cell routes
  - the thread list fix
  - the `sms_routes.py` changes
  - the re-copy before deploy
  - the deploy
  - the Katrina run (thread `+18103533592` from `sms-20251102230302.xml`, `cell_id` `ctr_d9feba22…`)

  Codex started at about 17:34. Its uncommitted files in the tree are `deploy/duckdb-elt/*` and `server/tools/repair/sms_backup.py`. Leave them.
- **Nothing is deployed since the config changes.** The worker and API still run the old builds against the old databases.
- **Re-copy before deploy:** the 17:10 copy goes stale as live services write. Empty the target tables and re-copy right before the deploy.
- **Package rename verified after this handoff.** Studio approved both renames, completed `placement_862aff1bdf46a0ee81281514fc4225a1`, and persisted the destination versions at Cell revision 5. Native B2 readback showed each original and both `.PACK/` files under `sms_20251021` and `sms_20251102`. [Slice 1](CODEX-backend-slice-1.md#live-run-after-a-verified-deploy)
- **The `sms` cell's B2 folder** is still named by its id. That is the known bug.
- **`katrina_data` cell:** not created.
- **Schema drift:** DDL 03 still puts the device in message and thread ids, against Matt's Q12 answer.
- **Not started:** the normalized tables and the SurrealKit rollout (Q14 B). I said I would start them, then `/handoff` came first.
- **LibreChat removal:** the remaining tests were not re-run.
- **Held, still referenced by live code:** `llm-probe.yaml`, `portal.yaml`/`portal/`, and the PG role `metabase_ro`, which is in use despite its name.
- **Old source databases** (`container_studio/workspace`, `propria/platform`, `reference/case`, `analysis/raw`) are still there. Matt removes them after the deploy is verified.
- **Stale analysis:** `docs/planning/surreal-storage-design-20261202.md` is committed with this handoff as the analysis. Where it differs from Matt's answers, `2026-12-02-storage-design-answers.md` wins.

## Tried and failed (do not repeat)
- **Re-asking what follows from a settled goal** (asking to "point SURREAL_CASE at analysis/main?" after one database was settled). Matt was furious. Act and report. Memory: `settled-means-act-dont-reask`.
- **Resuming long agents for small jobs:** each resume cost about 110–200k tokens. Use a fresh short-briefed Sonnet or Haiku agent. Memory: `small-jobs-fresh-agent-not-resume`.
- **Restarting an agent that had not died:** the API spec agent survived the `/clear`, and the duplicate had to be stopped. Check the task list first.
- **Making a new `sms` cell and planning to re-Apply:** the backups were already placed in `SMS-M_SALEM`. Look at what exists first; renaming was the fix.
- **Renaming packages with `rename()` directly:** it changes the recorded folders without moving the files. Go through the approved-rename route with the move.
- **Reading "start over" as "delete the SMS cells":** Matt stopped it ("leave it"). Nothing was deleted.
- **A plain (non-interactive) artifact for questions:** Matt wants answers taken on the page.
- **"Create-only raw":** this was Claude's idea, and Matt rejected it (N6). No bucket permissions (Q7), no ACLs (N8), no presigned links (Q8).

## Next step
Read Codex's report on TASK-299. Verify it against the live system:
- the routes
- the deploy
- the Katrina rows in `analysis/main`
- the attachments in the `sms` bucket

If Codex has not deployed, check that the re-copy was done first.

## Changed this session
- **ADRs:**
  - `docs/decisions/2026-12-02-cells-are-surreal-buckets-on-b2.md` (Cell route rulings, naming, descriptions, live proof)
  - `docs/decisions/2026-12-02-one-analysis-database.md` (reaffirmed, plus the "Executed" section)
  - `docs/decisions/2026-12-02-storage-design-answers.md` (all 20 answers, Q10 verified)
- **Specs:** `docs/specifications/platform-api-spec.md`, `platform-api.openapi.yaml`, and the PRP-002 storage row.
- **Planning:** `docs/planning/surreal-storage-design-20261202.md`, and `docs/planning/extraction-bakeoff-brief-20261130.md` (DuckDB extensions by stage).
- **DEAD-PIVOTED:** metabase, nocodb, octopoda; LibreChat files; the `reference` → `knowledge_base` rename; old runs cleared.
- **Stele:** TASK-299, TASK-20, TASK-21, TASK-22, TASK-17, TASK-23, TASK-37, and TASK-302 (new).
- **Engram:** `conv_yHXvd-atykjm7vUINwBmF`.
- **Questions page:** https://claude.ai/artifact/PTUdphk6Ct5ncZWtJSByeu
