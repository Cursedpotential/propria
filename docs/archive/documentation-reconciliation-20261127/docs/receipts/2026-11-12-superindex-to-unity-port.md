# Receipt: Superindex → Unity port

> _Byline: Claude Code · Opus 5.5 · 2026-11-12/13_

What Matt asked for:

- "get b2 index and catalog asap. its supposed to power search" (2026-11-12 11:24 EST).
- "Repoint and unity" (12:50).
- "Explicit approval to drop Superindex tables once each is verified copied. Ok" (17:15).
- Split R2 out of the file table (2026-11-13 02:27).

The plan is `docs/planning/unity-conversion-20261109/SUPERINDEX-TO-UNITY-PORT.md`.

The scripts are in `modules/Consignatio/casebible/tools/` and run on ovh-files:

- `unity_index_port.py`
- `delta_stream_write.py`
- `unity_files_refresh_b2.py`
- `si_archive_to_b2_20261112.py`

The search code is in `modules/Probata/probata/modules/workbench/api/app/service/`:

- `search_core.py`
- `search_catalog.py`
- `search_cache.py`

## Unity tables: what was read back

All of these are in `casevault.index`. Each is an external Delta table at `s3://salem-data/propria/unity/<name>`. The read-back was done 2026-11-13 ~07:45Z, from both the Unity API and Delta.

| Table          | Delta version | Rows      | Columns | Unity table_id                       | Writer                                                                                            |
| -------------- | ------------- | --------- | ------- | ------------------------------------ | ------------------------------------------------------------------------------------------------- |
| files          | 4             | 3,694,329 | 16      | 12a7836c-a7b7-492c-b06c-2b221279a513 | b2 rows: `unity_files_refresh_b2.py`; local/gdrive/onedrive rows: `unity_index_port.py providers` |
| files_r2       | 0             | 1,618,692 | 16      | ef43c3a0-bf5b-4195-9df2-07056e800b5f | `unity_index_port.py split_r2`                                                                    |
| content        | 1             | 1,875,433 | 14      | 59650a80-0ae2-4aad-81b1-affc3e21a261 | `unity_index_port.py content`                                                                     |
| copies         | 0             | 5,038,026 | 9       | f1f86832-55d6-4e71-9a54-61e3b632a8fe | `unity_index_port.py copies`                                                                      |
| classification | 0             | 5,305,850 | 11      | 6c4b40cc-0662-476b-ae1d-b20df61c4577 | `unity_index_port.py classification`                                                              |
| integrity      | 0             | 178,204   | 9       | 7baecfe3-ad85-4bfb-a985-09f61e500e17 | `unity_index_port.py integrity`                                                                   |
| media_faces    | 0             | 6,911     | 11      | c6c6a80b-9c6c-46fd-bedc-7aba22c31eea | `unity_index_port.py media_faces`                                                                 |

### files: how the table changed

- **Version 2** (parent's refresh, 2026-11-12): 1,544,121 b2 rows and 1,618,692 r2 rows.
- **Version 3** (providers load, 05:43Z): it kept the 3,162,813 b2 and r2 rows and loaded 2,150,208 rows from other providers. Total 5,313,021, with every file_id unique.

| Provider                    | Rows      | From the live listing                           | From si history only |
| --------------------------- | --------- | ----------------------------------------------- | -------------------- |
| local (D:, F:)              | 1,225,582 | 0 (the server can't list these disks)           | 1,225,582            |
| onedrive (931D4045BC640ED2) | 784,910   | 495,582 (`od:`, listed 2026-11-12 23:19–00:27Z) | 289,328              |
| gdrive                      | 139,716   | 14,113                                          | 125,603              |

- **Drive, by account:**
  - live: salem85 12,544, salemnma 1,543, caminstaller85 26
  - history only: salemnet 125,034 from si_copy plus 170 from si_gdrive_gd_net_rw, and salem85 399
- **Local, by bucket:**
  - D: has 1,002,095 rows. 991,336 come from the Oct-7 D: listing, and 878,910 of those carry hashes merged in from D-Backup. 10,759 are D-Backup paths that aren't in that listing.
  - F: has 223,487 rows (case, Disk Drill, Users/matts/Downloads).
- **OneDrive history rows:** 278,329 from the Aug-06 full scan (`od_fullscan`), 3,797 from `od_fullscan_hashed`, 7,077 from si_copy "Case Bible", 125 from "AI Space", and the rest from si_copy's smaller folders.
- **Listing errors:** OneDrive "Personal Vault" refused the listing (invalidResourceId). Paths under it are covered only by history rows.
- **Version 4** (R2 split, 07:39Z): the 1,618,692 r2 rows went to files_r2 (read back 1,618,692), and files read back 3,694,329 = 5,313,021 − 1,618,692.

### content (version 1)

- 1,875,433 contents in total:
  - sha1: 1,185,918, of which 753,067 are also in si and 237 exist only in si history
  - md5: 459,782
  - quickxor: 229,733
- Every si_content id is kept: 1,212,844.
- Hashes held: md5 on 896,060 contents, sha256 on 435,610, quickxor on 246,526.
- 38 contents have more than one md5; 4 have more than one size.

### copies (version 0)

5,038,026 rows: one per catalog file that has a content or an si lineage. This was built before the R2 split, so it covers the r2 rows as well.

| Provider | Basis              | Rows      |
| -------- | ------------------ | --------- |
| b2       | sha1               | 1,543,995 |
| local    | sha1               | 1,074,161 |
| local    | md5                | 29,735    |
| onedrive | quickxor           | 482,988   |
| onedrive | sha1               | 26,925    |
| gdrive   | sha1               | 138,652   |
| r2       | md5 linked to sha1 | 1,027,772 |
| r2       | md5                | 590,791   |

- 274,995 catalog files have no hash and no si lineage, so they have no copies row. 121,686 of them are local.
- 19 si content ids differ from the content id recomputed from the current hashes.

### Old locations that don't map to a current file

- **si_copy → file_id**, at the dry run on files v2 (before the providers load):
  - b2: 3,255 of 835,760 unmapped (keys gone from B2 since 2026-10-28)
  - r2, other: 0 unmapped
  - Local, Drive and OneDrive map after the providers load (copies with si lineage: local 1,225,582, onedrive 323,183, gdrive 137,085).
- **classification:**
  - Every r2 decision maps to a file_id (losers 650,356 of 650,462; survivors 334,132 of 337,067; all the others in full).
  - vault_keep_v7: 500,062 of 504,458 targets map.
  - vault_delete_v7: 298 of 1,172,978 targets map. Those targets are copies that the onecopy pilot deleted.
  - The canonical_key subjects of both vault sets are the `consignatio/intake/...` keys, emptied 2026-09-16, so 0 of them map.
  - Codex work items: 109,451 of 146,246 map.
- **integrity:** 178,204 rows. Unmapped by location: local:F: 9,207, b2 6,377, gdrive 166, vendor 3, other 1.
- **media_faces:** all 6,911 faces (4,093 photos) matched more than one catalog file, all copies of the same photo. file_id is the B2 copy first, then the smallest location; `match_count` keeps the number.

## The si schema: archived, verified, dropped

- **Archive:** every si relation went to Parquet at `b2:salem-data/server-archives/casebible-pg-si/<name>/<name>.parquet`: 177 objects, 10.24 GiB. For each one, the PG count equals the Parquet read-back count, and the stored object's sha256 was computed by streaming it back. Manifests:
  - `.../_manifest/si-archive-20261112.tsv` (rows, bytes, sha256 and view definitions)
  - `.../_manifest/si-drops-20261112.tsv`

| Class                       | Relations | Rows       | Parquet bytes | Dropped                                                                                                          |
| --------------------------- | --------- | ---------- | ------------- | ---------------------------------------------------------------------------------------------------------------- |
| archive                     | 116       | 29,076,094 | 1,004,394,762 | 113. Kept: si_location, si_unit and si_inventory_atomic_detection_run, because live tables still depend on them. |
| live (read by code on main) | 57        | 73,777,655 | 4,926,898,579 | none                                                                                                             |
| keep (chunk text, vectors)  | 2         | 929,991    | 5,066,744,536 | none: si_chunk_text_20261015 and si_text_vector_nim_20261015 stay until the chunk text is in SurrealDB           |

- **Dropped:** 113 relations, 29,075,460 rows, 9,232,187,392 PG bytes. ovh-files `/data` went from 411,651,481,600 to 402,419,150,848 bytes used, which frees 9.23 GB.
- **Live tables and the code that still reads them on main**, for repointing to Unity:

| si relations                                                                     | Read by                                                                                                                   |
| -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| si_atomic_units, si_atomic_unit_members, si_intake_catalog_fs/dirs_20260917      | Workbench API `app/repo/intake_discovery.py`                                                                              |
| si_msg_bouts / bout_labels / conversation_registry _20260924, si_msg_identity views | Workbench `app/repo/conversations.py` |
| si_identity_event_counts_20261001                                                | Workbench `case_identity_catalog.py`                                                                                      |
| si_catalog_current | ContainerStudio `catalog.py`, `api.py` |
| si_bucket_objects(_current), si_superindex_source_current                        | Intake backend `discovery.py`, `vault_source.py`, `container_tree.py`; engine `catalog_versions.go`, `contacts_import.go` |
| si_vault_index_source_20260918, si_vault_moves_20260924                          | engine `catalog_versions.go`                                                                                              |
| si_source_occurrences                                                            | engine `toolkit_working_catalog.go`                                                                                       |
| si_catalog_reconcile_* views (and the si_reconcile_*_20260920 tables under them) | Legal-desktop `consignatio_catalog.py`                                                                                    |
| si_copy                                                                          | `chat-rag-surreal/src/chat_rag/catalog.py`                                                                                |
| si_intake_mark                                                                   | Intake `container_accept.py`                                                                                              |
| si_casevault_placement                                                           | engine tests                                                                                                              |
| si_chunk_text_20261015, si_text_vector_nim_20261015                              | Probata `retrieval_casebible.py`, `retrieval_readers.py`; Intake `pg_search.py`; `chunk_file_map.py`                      |

- **Named in code but already missing from PG before this work.** These are not in schema `si` or anywhere else in the database, so their readers already fail:
  - si_comm_events_20260918 (Workbench `case_identity_catalog.py`, `conversations.py`; Intake `message_search.py`, `api.py`)
  - si_msg_bout_messages_20260924, si_msg_files_20260924 (Workbench `conversations.py`)
  - si_b2_objects (engine `catalog_versions.go`)
  - si_catalog_children (Intake `container_tree.py`)
  - si_cf_*_20261002 (engine cfjobs)
- **Doc drift for the owner to rule on:**
  - `~/.claude/AGENTS.md` (the "NO ARCHIVES ON SERVERS" rule) and `casebible/tools/server_archive_manifest*.{sql,py}` still name `si.si_server_archive_manifest`.
  - That table was dropped: archived, 2,548 rows. Unity's `casevault.placement.repo_archive_manifest` is where these records go now.

## Search

- `search()` with kind `both` returns exact file-name matches first, then vector hits, then substring name hits. Name rows carry `exact`.
- Name, copies and current-location lookups answer from `search_cache.py`. That is a local DuckDB copy of `files`, `content` and `copies` at `/var/cache/propria-search` in the platform-api container (container disk). It rebuilds when the Delta versions move.
- Cache size and memory: the cache file is 0.99 GB for files v2, and about 1.7 GB built for files v3. The container used 0.7–1.2 GB of RAM against a 7.6 GB limit. ovh-app has about 2.6 GB available.

**Latency**, measured live through `https://workbench.tilapia-skilift.ts.net/api/intake/discovery/search` (`/health` takes 0.15 s on its own):

| Kind    | Before (Delta read per query) | After (cache warm)                                                     |
| ------- | ----------------------------- | ---------------------------------------------------------------------- |
| names   | 6.8–7.4 s                     | 0.28–0.60 s (DuckDB: exact name 0.13 s, substring 0.01–0.3 s)          |
| vectors | 7.9–8.4 s                     | 4.3–6.1 s (embeddings plus SurrealDB; the catalog lookup takes 0.04 s) |
| both    | 9.1–11.4 s                    | 2.6–3.0 s                                                              |

- **Live ordering check:** `q=IMG_0105.HEIC&kind=both` returns three exact name rows (b2 `archive/vault/...`, two r2), then the vector hits.
- **Not met:** the parent's targets of under 300 ms for names and under 1 s for both. Names is at or near the target. Both is limited by the vector side.
- **Tests:** Workbench API suite: 1,095 passed, 1 failed. The failure is `test_intake_http_errors_keep_their_status`, which needs `casebible_index`, a module that isn't installed locally. It fails the same way without these changes.

### Outage, and the cache switched off (2026-11-13)

- **Outage:** platform-api went down on ovh-app at about 08:15Z (502, no container), while the in-process cache build for files v4 was running. ovh-app has 7.7 GB of RAM with about 2.6 GB available. An OOM kill is likely but not proven: dmesg can't be read there.
- **Recovery:** redeployed from main.
- **Now:** a72386bd7 sets `search_cache_build` to false by default. Lookups read the Delta tables directly, and no cache is built in the API. Where to build the cache instead is the owner's choice (pending).
- **Live with the cache off:**
  - /health: 200, 0.16 s
  - names `IMG_0105.HEIC`: 200, 36.2 s (exact matches first)
  - names `kinzel`: 200, 22.3 s
  - both: 200, 42.8 s
- **Why it's slower than 7 s:** the exact-name pass scans the whole table instead of stopping at the limit.
- **Refresh, also in a72386bd7:** `unity_files_refresh_b2.py` carries lineage across non-prefix moves (Google Takeout zips going to `vault/google-takeout/<export id>/`). A key new to the table takes the original_location of a vanished B2 key when sha1+size match uniquely. This was checked on sample rows, not yet on a live refresh. The copy on ovh-files has sha256 94d8c4e9c9659d146aa26ed76aad132d0d62db290f6325b901f57e10ce571fc0.
- **R2 and search:** R2 stays out of search for now (owner, option B, 2026-11-13 03:16 EST).

### Uncached name search (2026-11-13 ~08:55Z)

- **Two fixes:**
  - fc7e9351d: the Delta scan stops at the first *limit* hits again, exact matches first among them.
  - `files` rewritten as version 5 with 250k-row Parquet row groups instead of 50k: same 3,694,329 rows, version moved by one. On B2, each column chunk costs one ranged GET, so the smaller groups had made a full scan take 32 s.
- **Live after the fixes:**
  - /health: 0.20 s
  - names `IMG_0105.HEIC`, a rare term that scans the whole table: 9.5 s
  - names `kinzel`: 3.7 s
- **`both` returns 502:** the vector side fails with "The table 'chunk_file' does not exist" in SurrealDB `propria.index`. That is other work in progress, not the catalog.
- **platform-api was stopped and removed twice, at ~08:15Z and 08:47:27Z.** dockerd logged "stopping restart-manager", which is an explicit stop, not an OOM kill. The cause is unknown. Each time it was redeployed from main.

## Memory and process notes

- **The deltalake writers:** both engines in deltalake 0.22.3 held far more memory than the data (writes peaked at 3.3–4.4 GB). `delta_stream_write.py` writes one Parquet file of at most 500k rows at a time, then makes one commit.
- **Peak memory** of every table write under the 3.2 GB watchdog was 2.0–2.8 GB.
- **/tmp:** on ovh-files `/tmp` is a 12 GB RAM tmpfs. The working DuckDB files now live in `~/unity-port/work` on the root disk. One classification run failed with "Disk quota exceeded" before that move.
- **OneDrive listing:** it took 67–68 min each time and was done twice. Run 1 died on a SQL reserved word after the listing finished. Since then the listing is kept in its own file until the write succeeds (`--reuse-live`).

## Choices made (veto any)

- **Choices the parent decided on 2026-11-12:**
  - OneDrive and Drive (salem85, salemnma, caminstaller85) come from live listings. Salemnet and the local disks come from si history.
  - One physical row per local file (bucket `D:` / `F:`).
  - New columns sha256 and quickxor.
  - The face embedding is not moved.
  - Live tables are archived, never dropped.
- **Content and classification:**
  - Content identity extends si's sha1/md5 rule with `sha256:` and `quickxor:` ids.
  - Classification is built from `si_sort_decisions` and the Codex work items, not from `si_opinion` (which is a lossy roll-up).
  - `si_decisions` is identical to `dec4`, so it was not ported twice.
  - `decided_at` is the si load date.
- **Mapping:**
  - Where several catalog copies match one si row, the B2 copy is chosen first (media_faces).
  - `read_only` is false for the new providers, matching the b2 and r2 rows.
- **Not done:**
  - The writers do not sort by original_location. The sort went past 4 GB RSS, and the search cache makes it unnecessary.
  - si_enrichment and si_media_enrichment (model classifications) were archived and dropped, not ported. They are candidates for a later `enrichment` table built from the Parquet copies.
- **Code layout:**
  - One port script with a subcommand per table.
  - A shared streaming writer module.
  - The search cache as its own module (file-size rule).
