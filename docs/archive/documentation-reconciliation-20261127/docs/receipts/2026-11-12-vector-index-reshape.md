# Receipt: vector index reshape (`propria.index` on surreal-case)

> _Byline: Claude Code · Opus 5.5 · 2026-11-12. Matt approved the brief at 13:02 EST ("Go"). This was a subagent of the Propria orchestrator. All times below are UTC._

## Result

- **Counting is cheap.**
  - Count index `chunk_count` is on `chunk`.
  - `SELECT count() FROM chunk GROUP ALL` now takes 1 to 3 ms (447,730 records). Before the index it took 346.5 s.
- **Paths are no longer tied to the vectors.**
  - New table `chunk_file` maps every locator (479,886) to the catalog `casevault.index.files` by rename-stable keys: `catalog_original_location` and `sha1`.
  - Not one `chunk` record was rewritten.
- **Search shows where a file is now.**
  - `fn::vector_search` also returns `id` and `files` per hit.
  - The Workbench resolves `files` to the current location through the catalog. Rows carry `path` (now), `recorded_path` (at embed time) and `resolved`.
- **Upkeep is designed, not built:** `docs/planning/unity-conversion-20261109/VECTOR-INDEX-UPKEEP.md`.
  - The stored vectors are `nvidia/nemotron-3-embed-1b`, not Matt's primary `nemotron-3.5-embed-1b`.
  - The re-embed cost is stated there. The re-embed is Matt's call.
- **Two OOM kills of surreal-case.** Both were caused by this work (below).

## Incident: surreal-case OOM-killed twice

| When (UTC) | What |
|---|---|
| 18:30:58 | `DEFINE INDEX chunk_count ON chunk COUNT CONCURRENTLY` started. The 20-second watcher log shows surreal at 3.4 GiB, flat to 3.8 GiB while the build went through 200k records. |
| 18:37:17 | I started a read-only sample script that ran `SELECT locators FROM chunk:\`0000\`.. LIMIT 400` (five open-ended record ranges). surreal memory then climbed about 1.3 GiB per 20 s: 4.7, 5.9, 7.3, 8.7, 10.3 and 15.6 GiB at 18:40. Host swap was already full (7/7 GiB). |
| 18:43:39 | **First OOM kill** of the `surreal` process (anon-rss 16.4 GB, global OOM). Coolify restarted the container, and it was healthy within about a minute. |
| 18:44 to 18:47:16 | After the restart, the count-index build resumed and finished. surreal went from 3.1 to 4.0 GiB, and the host had 13.4 GiB available. |
| about 18:53 | I ran one more probe, `SELECT meta::id(id) AS id, locators FROM chunk:\`4000\`.. LIMIT 400`, to time a "small" range read. |
| 18:57:01 | **Second OOM kill** (anon-rss 17.1 GB). The container was healthy again at 18:57:13. |

- **Cause:** on SurrealDB 3.3.4, an open-ended record-id range on `chunk` materialises the whole range before `LIMIT` applies. These records are about 30 KB each, mostly the 2048-float embedding. The count index was not the cause: memory was flat during its build and again after the restart.
- **Impact:** every tenant of surreal-case (Docstore, the shared agent memory, the Brain, Container Studio, the case store, geo) lost its connection for about a minute, twice.
- **Recovery check (parent orchestrator, after the first restart only; nobody checked the tenants after the second):**
  - all 10 namespaces present;
  - the Brain ready;
  - the platform, docs and workspace table counts intact.
- **What changed afterwards:**
  - No reads of the live `chunk` table except full-id point lookups.
  - Ids and locators come from the B4 source in PostgreSQL. 20 of 20 random hashes were proven identical by point lookup: id, chunk_ids, paths and sha1.
  - Writes go in batches of at most 1,000 with `TIMEOUT 30s`.
  - Memory gates before every batch: container above 6 GiB pauses and above 8 GiB aborts; host MemAvailable floor 6 GiB.
  - These rules are recorded in `propria_index.surql` and in VECTOR-INDEX-UPKEEP.md.

## Before any change

- **Brief checked against the live schema.**
  - It matched: one table `chunk`, fields `embedding` (`array<float, 2048>`), `locators`, `model`, index `chunk_hnsw` only, no events, function `fn::vector_search`.
  - Locators carry more keys than the brief listed: resolution, sha1, snapshot, source_id, version_id.
- **Schema export:** `INFO FOR DB` and `INFO FOR TABLE chunk` are reproduced here.
  - Table: `DEFINE TABLE chunk TYPE ANY SCHEMALESS COMMENT 'B4 2026-11-09: …' PERMISSIONS NONE`.
  - Index: `DEFINE INDEX chunk_hnsw ON chunk FIELDS embedding HNSW DIMENSION 2048 DIST COSINE TYPE F32 EFC 200 M 16 M0 32 LM 0.36067376022224085f`.
  - Previous function: `DEFINE FUNCTION fn::vector_search($embedding: array<float>, $limit: int) { RETURN (SELECT locators, model, vector::distance::knn() AS distance FROM chunk WHERE embedding <|100,100|> $embedding ORDER BY distance LIMIT $limit) } COMMENT 'Find-2: nearest stored vectors; returns file locators and cosine distance, no text.' PERMISSIONS FULL`.
- **Nightly backup present:** `b2:salem-data/server-staging/ovh-files/backups/surrealdb/surreal-case/20261112T071500Z/propria.index.surql`.
  - Size 13,752,743,900 bytes, with sidecar sha256 `d3a3e70391c2bff7e1667351fe2fdb7f836d6d97d2b68f8791b7b6694ff4a296`.
  - Not re-hashed by me: that would mean a full download.

## 1. Count index

- **DDL:** `DEFINE INDEX IF NOT EXISTS chunk_count ON chunk COUNT CONCURRENTLY COMMENT '…'`.
  - The syntax was proven first on a scratch table (`vr_probe`, removed): count correct after an insert and a delete.
- **Build:** 16 min 18 s of wall time, with the OOM restart in the middle (18:30:58 to 18:47:16). The build's own memory cost was small, as described above.
- **Proof:**
  - Three timed counts: 2.8, 1.6 and 1.1 ms, each returning 447,730.
  - Before the index: 346.5 s.
  - `EXPLAIN FULL` shows operator `CountScan` with `records_fetched: 0` and `elapsed_ns: 944730`.
  - On 3.3.4 the operator name is `CountScan` both with and without the index; the planner shows no separate `IndexCountScan`. The proof is the timing.

## 2. `chunk_file`

- **Schema:** `modules/Consignatio/casebible/tools/vector_index/propria_index.surql`.
  - SCHEMAFULL. One row per locator, `id` = the locator's `chunk_id`.
  - Fields: `chunk` (`record<chunk>`), `locator_path` (as recorded), `sha1`, `catalog_original_location`, `file_id` (as of `catalog_version` only), `catalog_version`, `match` (path_original / path_current / sha1 / none), `candidates`, `mapped_at`.
  - Indexes `chunk_file_chunk` (on `chunk`) and `chunk_file_count` (COUNT), both defined on the empty table before loading.
- **Why not `file_id` as the key:**
  - The catalog's `file_id` = `sha256("<provider>:<bucket>/<current key>")` changes on every move. Checked on a live row: `a7f39a1f…` hashes the `archive/` key, not the `consignatio/` one.
  - The parent orchestrator chose `catalog_original_location` plus `sha1`.
- **Script:** `modules/Consignatio/casebible/tools/vector_index/chunk_file_map.py`.
  - Runs on ovh-files, detached.
  - Reads PostgreSQL `si.si_chunk_text_20261015` (the B4 source) and the catalog's B2 rows.
  - Writes 1,000 rows per `INSERT … ON DUPLICATE KEY UPDATE … RETURN NONE TIMEOUT 30s`.
  - Memory-gated, resumable through `state.json`, idempotent.
- **Proof run:** 3,000 locators, read back. The rerun overwrote them in place, so there were no duplicates.

| Run | Catalog version | Locators | path_original | path_current | sha1 | none | Chunks with a mapped locator | Time |
|---|---|---|---|---|---|---|---|---|
| Full, started about 20:37 right after the 20:35 proof (superseded by the rerun) | 1 | 479,886 | 390,421 | 0 | 0 | 89,465 | 380,537 of 447,730 | 270 s |
| Full rerun, started 21:35:49 (first row's `mapped_at`; after the archive move; catalog v2) | 2 | 479,886 | 390,421 | 0 | 88,762 | 703 | 447,556 of 447,730 | 359 s |

**Unmapped on version 1 (89,465):**
- 88,761 sit under `consignatio/casevault/Code/wiki/`. The v1 B2 listing ran while those files were being moved to `archive/`, so the catalog had them at neither key. They exist now: for example `archive/casevault/Code/wiki/assets/damage-report-20261007/damaged-files.jsonl`, sha1 `3d88520488f16c513552176e600f7f81f4437b01`, uploaded 2026-11-12 16:42:49.
- 703 sit under four `consignatio/_system/lake/refresh-*` folders (`01a12ef6…`, `01a1164b…`, `01a11604…`, `01a1142e…`). These no longer exist in B2 (only `refresh-01a1815c…` remains under `archive/_system/lake/`), and no catalog row carries their sha1.
- 1 sits under `consignatio/casevault/Code/forked-3rd-party`.

**After the v2 rerun (current state):**
- The 88,761 wiki locators and the forked-3rd-party one now match by sha1. Their `archive/` rows carry their own key as `original_location`, because the v1 table never listed the `consignatio/` key.
- Only the 703 locators of the four deleted lake refresh folders remain unmapped. The 174 chunks that have no mapped locator at all are all in those folders.
- No memory pause fired in either full run.

## 3. Search

- **`fn::vector_search` (live, `DEFINE FUNCTION OVERWRITE`):**
  - Additive: `locators`, `model` and `distance` are unchanged; `id` and `files` were added.
  - The `chunk_file` lookup is done per hit with a bound value, `$hits.map(|$h| … WHERE chunk = $h.id)`. The first form, a `$parent.id` subquery inside the KNN SELECT, was planned as a full TableScan of `chunk_file` and took 24.8 s. The bound form uses `chunk_file_chunk`: the whole call took 16 ms warm and 131 ms for K 10.
- **Workbench:** `search_core._vector_rows` and a new module `search_vector_paths.py` (`current_locations_sync`).
  - One filtered read of `casevault.index.files`: original_location or current_location in the hit keys, or sha1 in the hit hashes. B2 rows win.
  - Rows keep the one result shape. `path` is the current `b2:salem-data/<key>`, which the Search page already opens. Added fields: `recorded_path`, `file_id`, `resolved`.
  - At first I appended it to unity-port's `search_catalog.py` (placement agreed with unity-port, split 8eb5cdf54). That pushed the file to 315 lines and failed the Workbench CI size test (`tests/test_structure.py::test_file_size_limits`, max 300) on 15ddd25f8 and d12db4ad0. It was moved into its own module, leaving `search_catalog.py` as unity-port wrote it. The local suite then had 1,095 passed and 1 failed: `test_intake_http_errors_keep_their_status`, `No module named 'casebible_index'`, which also fails in CI on earlier commits that are not mine.
**Live check (2026-11-12 about 21:55 UTC)**

- **Deployed:** `propria-platform-api` (Coolify `rz41wqhpjfh1rj796ixvjhfs`). Two deployments:
  - `tvknxmt7…` at 15ddd25f8, the main change, picked up by Coolify after the push;
  - `bvjpowln…` at d12db4ad0, which trims the catalog read, run with `coolify deploy uuid`.
- **Container state:** the container shows `SOURCE_COMMIT=d12db4ad0dbd61e2f3f67f564c6df3e95c52743e` with 0 restarts. `/health` returns 200 `{"status":"ok"}`.
- **`GET /api/intake/discovery/search?kind=vectors&limit=10&q=Katrina Kinzel Facebook messenger conversation`:**
  - All 10 paths are under `b2:salem-data/archive/…`, all resolved by `original_location`.
  - `recorded_path` keeps the old `consignatio/…` key.
  - The top hit `archive/_quarantine/scrambled-20261002/consignatio/vault/v1/_backup_import/Takeout/My Activity/Gemini Apps/timeline_visualizer_with_exports-dcff79cfb44d8668.html` exists in B2 (10,069,784 bytes).
  - Its `file_id` `496e13ab…` is the same from the computed hash and from the catalog column.
- **`kind=both`, q `MyActivity.html`:** the five exact name matches (`exact: true`) come first, then the vector rows. unity-port's ordering is unchanged.
- **Not exercised live:** any hit on a sha1-mapped chunk (the 88,762 wiki locators), and the Workbench's sha1 branch. Sha1-mapped rows also store the matched row's `catalog_original_location`, so they resolve by `original_location` first; the sha1 branch only runs when that misses.
- **Also not verified:** 'Open file' from a vector row on the Search page.
- **Latency:**
  - `kind=vectors` takes 6.4 to 9.5 s (it was 14 to 21 s before the five-column trim); `names` 4.4 s; `both` 8.1 s.
  - The KNN plus chunk_file lookup takes about 0.13 s and the embedding about 0.3 s. The rest is the filtered Delta read of the catalog, which reads the whole table: 2.5 s from ovh-files.
  - The old vector-only latency was not measured before the deploy.
  - Structural fix, not done: the catalog writer sorts or Z-orders `casevault.index.files` by `original_location` and `sha1` so the filter prunes row groups, or a small lookup table keyed by `original_location` is added.

## 4. Upkeep design

`docs/planning/unity-conversion-20261109/VECTOR-INDEX-UPKEEP.md`:
- eight Activities;
- identity by content sha1 plus original_location;
- the model mismatch;
- the cost of option B (re-embed with `nemotron-3.5-embed-1b`): about 134M tokens, about 3.2 h of calls at the measured rate (rate limit unmeasured), +21 GB disk during the overlap, and an HNSW build plus about 2 h of merge on the shared instance.

## State after both kills (re-read 2026-11-12 about 22:05)

- `SELECT count() FROM chunk GROUP ALL` = 447,730.
- `chunk_count` and `chunk_hnsw`: `ready`, `initial` 447,730, `compacting` false.
- `chunk_file`: 479,886 rows.

## Clean-up

- Scratch table `vr_probe` was created and removed twice.
- The 3,000 proof rows of `chunk_file` were overwritten in place by the full runs, so no proof rows remain.
- `~/vector-reshape` on ovh-files has been removed: scripts, logs, `state.json`, `summary.json` and the watcher log. Its numbers are quoted in this receipt.
- `/tmp` probe files on ovh-files and ovh-app have been removed.
- The worktree `_worktrees/vector-reshape` is to be removed once the branch is merged; it is pushed to main.

## Choices the brief did not specify

- One `chunk_file` row per locator, keyed by `chunk_id`. A single row per chunk would not have fit, because 1 to 171 locators share one vector.
- Sha1 as a second match method, after an exact original_location or current_location match. For several copies, the pick prefers the same file name, then the smallest original_location; `candidates` records the count.
- Reading ids and locators from PostgreSQL instead of `chunk` (the parent orchestrator's decision after the OOMs).
- The memory gate reads the cgroup (`memory.current` minus `inactive_file`, the figure `docker stats` shows) rather than calling `docker stats` before each of 480 batches.
- `fn::vector_search` returns `id` as the bare hash.
- When resolution fails, the Workbench raises a clear error rather than silently falling back. A hit the catalog no longer lists keeps its recorded path with `resolved: "unresolved"`.
- The Workbench recomputes `file_id` as sha256 of `current_location`, using the catalog's own formula, and derives provider, bucket and key from `current_location`. This lets the catalog read take five columns instead of nine.
- Resolution matches `original_location` exactly; `current_location` is not matched. `chunk_file` stores a catalog row's `original_location` by construction.
- The schema file and the script live in `modules/Consignatio/casebible/tools/vector_index/`, beside `unity_files_refresh_b2.py`.
