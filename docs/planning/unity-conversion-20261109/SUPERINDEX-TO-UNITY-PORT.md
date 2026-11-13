# Superindex → Unity port plan

> _Byline: Claude Code · Opus 5.5 · 2026-11-12_

**Owner rulings this plan follows (Matt, 2026-11-12):**
- "get b2 index and catalog asap. its supposed to power search."
- 12:50: "Repoint and unity".
- The Superindex (PG `casebible`, schema `si`) is retired, and Unity Catalog is the catalog.

This plan says, for each si table, whether it is ported into Unity, which Unity table it goes to, or whether it stays as history. Counts were read live on 2026-11-12. They are exact (`count(*)`) unless marked `~`, which means a `pg_class.reltuples` estimate.

The receipt is `docs/receipts/2026-11-12-superindex-to-unity-port.md`.

## Unity targets

All targets are in catalog `casevault`, schema `index`. Each is an external Delta table on B2 at `s3://salem-data/propria/unity/<name>`, registered in Unity at `100.91.190.107:8078`.

| Unity table | One row is | Writer (the only one) |
|---|---|---|
| `files` (exists) | one object or file at one place: b2, local, gdrive, onedrive | b2 rows: `casebible/tools/unity_files_refresh_b2.py`; local/gdrive/onedrive rows: `casebible/tools/unity_index_port.py providers`. The two never run at the same time. |
| `files_r2` | one R2 object, split out of `files` (owner 2026-11-13 02:27) | `unity_index_port.py split_r2` |
| `content` | one set of distinct bytes, with every hash known for it | `unity_index_port.py content` |
| `copies` | one `files` row → its content | `unity_index_port.py copies` |
| `classification` | one earlier decision about one file, with who decided and when | `unity_index_port.py classification` |
| `integrity` | one integrity finding on one file | `unity_index_port.py integrity` |
| `media_faces` | one detected face in one photo (no embedding) | `unity_index_port.py media_faces` |

**The `file_id` rule** is `sha256("<provider>:<bucket>/<key>")`, the same as the 2026-11-10 load. `current_location` is the same string.

**Paths that refer to old locations** are resolved at write time:
1. against `files.current_location`;
2. otherwise against `files.original_location`, which the refresh carries across the vault move (2026-11-11) and the archive move (2026-11-12).

Rows that do not resolve are counted per source and per location in the receipt.

**Order of work:**
1. `content` comes first, because it has no `file_id`.
2. The provider rows and the file_id-keyed tables wait until the vault folder of the `consignatio/` → `archive/` move has passed and the parent has run the refresh. Until then 549,530 keys would change `file_id` right after being written.

## Choices made (each can be vetoed)

The parent decided the first four on 2026-11-12 after I reported that the brief's source tables did not match the data. The rest are mine.

1. **Sources for local, gdrive and onedrive.**
   - OneDrive (`od:`) and Google Drive salemnet (`gd_salemnet:`) come from a fresh live `rclone lsjson -R --hash` on ovh-files. This lists metadata only; nothing is downloaded or staged. si hashes are merged in by path.
   - Google Drive salem85 and the local disks D: and F: come from `si_copy`, because the server cannot list them.
   - Every path known in si but missing from the live listing is still loaded, with its own `last_seen`. That covers `si_copy`, the Aug-06 OneDrive full scan (`si_catalog_od_manifest`, trees `od_fullscan` and `od_fullscan_hashed`) and the Aug Drive listing `si_gdrive_gd_net_rw`. The reason is Matt's hard rule: folders and prefixes never decide what counts, and quarantine is context.
2. **One physical row per file on local disks.**
   - `si_copy` locations `drive:D:` (the Oct-7 listing, no hashes) and `local:D-Backup` / `local:D-root` (hashed occurrences) describe the same disk: 879,332 of 890,091 D-Backup paths equal `drive:D:` `Backup/<path>`.
   - They merge into provider `local`, bucket `D:`, key `Backup/<path>` (or `<path>` for D-root).
   - F: works the same way: `local:F-case` → `F:` + `case/`, `local:F-Disk-Drill` → `F:` + `Disk Drill/`, `local:F-Downloads` → `F:` + `Users/matts/Downloads/`. The roots come from each row's recorded `original_path`.
   - Hashes from a row are merged only where its size equals the chosen row's size. The chosen row is the newest observation.
3. **Bucket identities.**
   - gdrive: the bucket is the account (`salemnet`, `salem85`).
   - onedrive: the bucket is the drive id `931D4045BC640ED2`, and the key is the path from the OneDrive root, for example `Case Bible/...`.
4. **Schema.** `files` gains nullable `sha256` (native for local disks and Drive) and `quickxor` (native for OneDrive).
   - `unity_files_refresh_b2.py`'s SCHEMA carries both, or its next run would drop them.
   - The Unity registration is replaced: DELETE, then POST of the same external location.
5. **Face embeddings are not moved.** "Don't move vectors"; the parent confirmed this. `media_faces` ports everything else.
6. **Content identity** follows si's rule, extended:
   - `sha1:<sha1>` when the sha1 is known, or linked from the md5 through `si_hash_link`;
   - else `md5:<md5>`;
   - else `sha256:<sha256>`;
   - else `quickxor:<quickxor>`.

   The last two are new. Without them, roughly 296K OneDrive files that have only a quickxor would have no content row.
7. **Classification is built from `si_sort_decisions`, not `si_opinion`.**
   - `si_opinion` is a roll-up of `si_sort_decisions`. It drops `loaded_at`, `rule_version`, tier, score and the keys, and it collapses `vault_keep_v7` and `vault_delete_v7` (1,677,436 decisions) into one row each.
   - The Codex work items (`si_reconcile_work_items_20260920`, 146,246) are added as opinions on no file, as `si_opinion` holds them.
   - `si_decisions` (337,018) is the same data as the `dec4` slice: all 337,018 rows join on path and md5. It is not ported a second time.
   - **Earlier keep, junk and delete labels are recorded, never applied.** This is the owner's 2026-11-02 rule, kept in the table comment.
8. **One port script with a subcommand per table** (`unity_index_port.py <table>`) rather than five files. Each subcommand is that table's only writer and rewrites the whole table on every run (overwrite, re-runnable). After a commit, the script asserts that the Delta version moved by exactly one.

## Per-table decisions

### Ported

| si table | Rows | Goes to | How |
|---|---|---|---|
| `si_copy` | 5,020,594 | `files` (non-bucket rows), `copies` | Non-bucket rows (2,583,767) become provider rows as in choices 1–3. Every `files` row gets a `copies` row with its content_id; `si_copy.id` is kept as lineage where a si copy resolves to the `file_id`. |
| `si_content` | 1,212,844 (753,067 sha1-ids, 459,777 md5-ids) | `content` | Every si content is kept, including content no longer in any current place. `si_copies` and `si_locations` are kept as si's counts. `copies` and `locations` are recounted from the live catalog. |
| `si_hash_link` | 436,247 | `content` (md5 ↔ sha1), `copies` | Used to give md5-only R2 rows their sha1 content. |
| `si_sort_decisions` | 5,159,604 in 11 source tables | `classification` | One row per decision, with `decided_by` = source table and rule version and `decided_at` = load or decision date. `vault_keep_v7`/`vault_delete_v7` have no path: their subject is `canonical_key` and their target is `dest_key` (an old `consignatio/vault/...` key, now `archive/vault/...`). |
| `si_reconcile_work_items_20260920` | 146,246 | `classification` | Codex's open work items, with no file_id (as in `si_opinion`). |
| `si_integrity` | 178,204 | `integrity` | Resolved to file_id through `copy_id` → si_copy location and path. |
| `si_media_faces` | 6,911 (4,093 photos) | `media_faces` | Without `embedding`. `source_path` is a desktop-relative path; it resolves when exactly one catalog key ends with it. Ambiguous and unmatched paths are counted. |
| `si_drive_objects` | 1,982,182 (2 listing generations; 991,336 current) | `files` via `si_copy` `drive:D:` | Already folded into `si_copy`. |
| `si_source_occurrences` | ~1,557,432 | `files` via `si_copy` | Already folded into `si_copy`: local D/F, OneDrive, Drive ×2. |
| `si_catalog_od_manifest` | 1,868,827 rows (935,382 distinct paths) | `files` (onedrive, history rows) | Only trees `od_fullscan` and `od_fullscan_hashed` (480,562 paths), the whole-OneDrive scan of 2026-08-06. Other trees are scans of other roots and stay history. |
| `si_gdrive_gd_net_rw` | 125,719 | `files` (gdrive salemnet, history rows) | Only paths absent from both the live listing and `si_copy`. |
| `si_catalog_current` | 2,454,452 | already `files` (2026-11-10 load) | The bucket rows. B2 has been replaced by the live listing (refresh); R2 is unchanged. |

### Not ported

Every relation in `si` was archived to Parquet on B2 and verified (see the receipt). The relations below were then dropped, except the ones read by code on main (class `live`) and the chunk text and its vectors (class `keep`). The receipt lists each class and the code that reads each live table.

**Superseded listings and older generations:**
- `si_bucket_objects` (~42M; every bucket listing generation), with views `si_bucket_objects_current`, `si_superindex_source_current`, `si_casevault_objects_current`, `si_drive_objects_current`
- `si_local_files` (1,281,361; the Aug-27 R2-pipeline "sources" listing, no hashes; its source roots are not physical paths)
- `si_r2_files` (~1,279,556), `si_raw_duck_d_r2_files` (~590,560), `si_catalog_r2_manifest` (~62,043)
- `si_b2_content` (~504,482; the Sep-14 intake area, emptied Sep-16)
- `si_vault_objects_20260916_r4`, `si_vault_index_source_20260918`, `si_tg_*`, `si_intake_catalog_fs_20260917`, `si_intake_catalog_dirs_20260917`
- `si_inventory_atomic_*`, `si_legacy_hashes_*`, `si_rootcsv_*`, `si_raw_misc_*`, `si_raw_sqlite_*`
- `si_catalog_od_ledger`, the `si_catalog_od_manifest` trees other than `od_fullscan*`

**Dated experiments and reconciliation runs:**
- `si_reconcile_*_20260920` (except the work items above), `si_catalog_reconcile_*` views
- `si_recovery_*`, `si_recovered_*_20260920`, `si_corrupt_recovery`, `si_backup_*_20260920`, `si_evidence_quality_20260920`
- `si_exports_*_202606*`, `si_backups_*_20260623`, `si_lake_publish_20261004`, `si_lake_publication_objects`
- `si_vault_moves_20260924`, `si_vault_onecopy_pilot_delete_20260916`, `si_source_placement_*`, `si_source_mount_candidates`, `si_casevault_*`

**Derived from tables that are ported:**
- `si_opinion` (3,628,416 → from `si_sort_decisions` + work items)
- `si_decisions` (337,018 = `dec4`)
- `si_b2_status` (4,184,834; a measurement of si copies against the Oct-28 B2 listing; `copies` replaces it)
- `si_integrity_hold`, `si_zero_hash` (sources of `si_integrity`)

**Media and enrichment** (candidates for a later `enrichment` table; out of this port's scope):
- `si_enrichment` (15,106), `si_media_enrichment` (15,252), `si_raw_duck_d_enrichment`
- `si_media_photos` (7,121), `si_media_screenshots` (3,113), `si_media_faces_scanned` (7,121)

**Messages, text and vectors** (owned elsewhere):
- `si_chunk_text_20261015` (~483,855) and `si_text_vector_nim_20261015` (~447,730) are already in SurrealDB `propria.index` and are not moved.
- `si_image_vector_jina_v4_20261015`
- `si_comm_events_20260918`, `si_msg_*`, `si_timeline_*`, `si_identity_event_counts_20261001`

**Bookkeeping:**
- `si_catalog_registry`, `si_merge_map`, `si_bucket_listing_receipts`, `si_drive_listing_receipts`, `si_derived`, `si_location`, `si_unit`, `si_alias`
- `si_intake_mark` (empty), `si_keep`, `si_relevance`, `si_date` (all empty)
- `si_server_archive_manifest`, now Unity `casevault.placement.repo_archive_manifest` and the cleanup-archive receipts

## Search

`modules/Probata/probata/modules/workbench/api/app/service/search_core.py` changes in two places:
- **`search()` with kind `both`:** exact filename matches come first, then vector hits, then substring name hits. The exact-match pass scans the whole key column, so it does not stop at the row limit.
- **`_copies_sync`:** resolves a hash through `content` and `copies`, so an md5-only R2 copy and a sha1-only B2 copy of the same bytes both come back. It falls back to the direct hash scan when those tables are absent.
