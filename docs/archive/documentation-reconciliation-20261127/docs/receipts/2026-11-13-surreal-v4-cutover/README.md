# surreal-case → surreal-analysis (SurrealDB 4.0.1) cutover — 2026-11-13

> _Byline: Claude Code · Opus 5.5 · 2026-11-13. Owner: "update to v 4" (2026-11-12 18:22), option A "roll it into the other database" (22:40), "all the geo in case can be dropped" (22:43), "Run it now" (2026-11-13 02:58), "Migrate it too" for `propria/index` (03:10)._

## What changed

- Every non-geo database on `surreal-case` (SurrealDB 3.3.4, RocksDB, 22 GB) now lives on `surreal-analysis` (SurrealDB 4.0.1, SurrealKV), same namespace and database names. The `geo` databases that existed in every `surreal-case` namespace were dropped (owner).
- `surreal-analysis` took `surreal-case`'s addresses: host ports 8471, 8472, 8473 (so the Tailscale Services `svc:surreal`, `svc:surreal-docs`, `svc:surreal-intake` follow), and the Docker alias `surreal-case` on the `probata` network. No client configuration changed. Commit `20ee32a60` (`deploy/surreal-analysis.yaml`, `deploy/surreal-case.yaml`).
- `surreal-analysis` now has a 14 GB memory cap and a 4 GiB SurrealKV block cache (`SURREAL_SURREALKV_BLOCK_CACHE_CAPACITY`); the default cache (about 11 GB) ran the host out of memory during the rehearsal.
- `surreal-case` was removed after the owner's "Remove it" (2026-11-13 06:32 EST): its RocksDB data (173 files, 23,490,699,655 bytes) moved to `b2:salem-data/cleanup-archive/ovh-files-20261113/surreal-case-rocksdb/` (download-compare verified, then removed from the server), the Coolify app `qkcbapa8ozh4ynda2u69055z` was deleted, and its compose is in `modules/Probata/probata/deploy/_retired/surreal-case.yaml`.

## Databases moved (per-table counts at freeze vs after import)

| Database | Tables | Rows |
|---|---|---|
| brain/brain_system | 92 | 180 → 182 |
| brain/brain_tenant_context | 92 | 671 → 673 |
| consignatio/intake | 53 | 779,075 |
| container_studio/workspace | 17 | 175,834 |
| court_filing_system/documents | 9 | 20 |
| intake/context | 14 | 1,329 |
| probata/docs | 33 | 110,945 |
| probata_memory/memory | 5 | 80 |
| propria/platform | 15 | 0 |
| propria/index | 2 | 927,616 |

332 tables compared; the only differences are the four brain `stats_community_total` / `stats_entity_total` aggregate views, which 4.0.1 fills with a zero row.

## How

1. Writers frozen 08:13Z: Coolify stop of propria-docstore, superindex, brain, proffer-worker, proffer-starter, propria-platform-api, legal-workspace, probata-tool-runtime, family-court-console, surreal-intake-backup; Docstore nightly cron paused. (Another session redeployed platform-api at 08:31Z and 08:52Z during the freeze; counts still matched.)
2. Final export over `/export` with per-table counts (`final-20261113/counts.json`, `sha256.txt`): 10 files, 15,787,667,614 bytes.
3. 4.0 patches on the exports (`cutover_patch.py`): new random JWT keys for accesses `librarian` (probata/docs) and `agent` (probata_memory/memory), because 3.3.4 exports them as `[REDACTED]` (existing sessions sign in again); `fn::remember` binds its KNN vector to `$qvec`; `fn::todo_close` renames the protected `$before`. Source fixed in `e45b3070e`. `propria/index` split into five parts under the 4 GiB import cap.
4. Users recreated on `surreal-analysis` with the passwords their clients already hold: `root` (Docstore), `propria_admin` (platform search, backup), `brain_caller` and `brain_deployer` (namespace `brain`). `matt` kept its `surreal-analysis` password; `~/.secrets/surreal-case-admin.env` now carries that login (old file kept as `.before-cutover-20261113`). `intake_root` was not recreated (no client uses it).
5. Import into `surreal-analysis` 08:41–09:40Z, peak 6.5 GB, no restarts or OOM.
6. Apps started 09:41Z from `main`; platform-api deployed at `8ead7d188` (Container Studio accepts engine series 4, done by the orchestrator session). Docstore nightly cron restored.

## Verified live

- `/version` on `https://surreal.tilapia-skilift.ts.net` answers `surrealdb-4.0.1`; ports 8471/8472/8473/8479 healthy.
- Docstore health `ok`, store up, CDC verified 1,484/1,484; a search returns tonight's content.
- Every HNSW and full-text index on probata/docs, probata_memory/memory and propria/index reports `ready`.
- KNN on `propria/index` as `propria_admin` through port 8471: 143–201 s while its HNSW index compacted after the import; compaction ended 11:03Z, after which three queries took 0.18, 0.55 and 0.57 s.
- Healthy: propria-docstore, brain, proffer-worker, proffer-starter, platform-api, legal-workspace, tool-runtime, superindex.

## Not done / known

- `surreal-intake-backup` now backs up `surreal-analysis` (`ddb352370`); first run 20261113T160038Z exported 13 databases, all read back and sha256-matched, to `.../backups/surrealdb/surreal-analysis/`.
- `family-court-console` stays stopped (parked). The legal workdesk's toolkit store login (`advocatio_workdesk` on `fct/case`) was already gone before the cutover (`fct` removed 2026-11-10); the owner says leave both.
- Exports: rehearsal set in `b2:salem-data/cleanup-archive/ovh-files-20261112/surreal-case-export-20261112/`; freeze-time set (10 exports, counts, checksums, logs) in `b2:salem-data/cleanup-archive/ovh-files-20261113/surreal-case-final-export/`, byte-verified by download compare. Both folders were moved off the server; the derived patched and split files (19 files, 19.8 GB) were deleted. The temporary credential files on the server were removed.
- Scripts used: `scripts/` beside this receipt.
