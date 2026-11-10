# B0 receipt: Superindex vectors and normalized messages backed up to B2

> _Byline: Claude Code · Sonnet · 2026-11-09_

## Result

One `pg_dump -Fc` of the 13 `si` tables was streamed from the PostgreSQL container on `ovh-files` straight to B2 with `rclone rcat`. Nothing was written to the server's disk. Nothing was deleted or cleared.

- B2 path: `b2:salem-data/superindex/_backup/20261109/si-vectors-messages.dump`
- Object size: 5,000,236,985 bytes (4.657 GiB)
- sha256 (computed while uploading): `8ef70d5ea09589d3c28b19310e3d37e4220a4f632c16cdba6685fb2b02b7c828`
- sha256 of the full object read back with `rclone cat`: identical to the upload value.
- `pg_restore -l` on the read-back stream lists 13 `TABLE DATA` entries, one per table below.
- Dump ran 19:45:18Z to 20:06:46Z (exit 0).

## Scope check (before running)

Sizes are `pg_total_relation_size` (table plus indexes, so the dump is smaller). Total about 11.6 GB, under the 15 GB stop line.

| Table | Rows | Size on disk (bytes) |
|---|---:|---:|
| si_text_vector_nim_20261015 | 447,730 | 7,629,045,760 |
| si_image_vector_jina_v4_20261015 | 28,733 | 21,782,528 |
| si_chunk_text_20261015 | 482,261 | 2,911,944,704 |
| si_comm_events_20260918 | 551,877 | 849,920,000 |
| si_msg_files_20260924 | 135,629 | 80,420,864 |
| si_msg_bout_messages_20260924 | 135,629 | 31,023,104 |
| si_recovery_documents | 40,557 | 20,652,032 |
| si_backup_message_records_20260920 | 11,678 | 18,653,184 |
| si_backup_message_occurrences_20260920 | 46,207 | 15,261,696 |
| si_exports_normalized_messages_full | 1,918 | 1,720,320 |
| si_exports_message_core_full | 1,918 | 499,712 |
| si_exports_labeling_workbook_imessage_2989 | 1,918 | 425,984 |
| si_missing_message_payloads_20260920 | 16 | 81,920 |

## Answers to the two read-only questions

**(a) Parquet `si_datasets` files in B2:** not found in the catalog. `si.si_bucket_objects_current` has no object whose key contains `si_datasets` (0 rows). The catalog does list 2,122 `.parquet` objects in `b2:salem-data` (36,267,250,078 bytes) and 12 in R2 `casebible-lakehouse`, but none are identifiable as the `si_datasets` set. Matt's statement that they are in B2 is not confirmed by the catalog; they may sit under another name, or the catalog may not have them.

**(b) Weaviate `ChatEvents20260918`:** that collection does not exist at `http://100.91.190.107:8082` (GraphQL says: did you mean `AiChatEvents20260918`, `MsgEvents20260918`, `DocEvents20261001`). The two nearest-named collections both report a count of 0 through the GraphQL Aggregate meta count: `AiChatEvents20260918` = 0 and `MsgEvents20260918` = 0. `DocEvents20261001` was not counted.

## Not done / notes

- The first read-back check was discarded: `pg_restore -l` closed the pipe early, so that sha covered a truncated stream. The sha above comes from a second, full read of the object.
- Server temp scripts and logs (`/tmp/b0_*`) were removed.
- Not touched, per scope: Parquet files, the HNSW index, SurrealDB, Unity, any deletion.

## Message tables deleted from the server (Matt, 19:25; confirmed in chat 20:08, 20:29, 20:40, 21:14)

Dropped on `ovh-files`, database `casebible`, schema `si`, in one transaction without `CASCADE`. Live counts matched the backup before the drop. The B2 dump `si-vectors-messages.dump` holds all nine tables.

- **Tables (9):** `si_comm_events_20260918`, `si_msg_files_20260924`, `si_msg_bout_messages_20260924`, `si_backup_message_records_20260920`, `si_backup_message_occurrences_20260920`, `si_exports_normalized_messages_full`, `si_exports_message_core_full`, `si_exports_labeling_workbook_imessage_2989`, `si_missing_message_payloads_20260920` (about 887,000 rows).
- **Dependent views (12), dropped in the same transaction with Matt's approval:** `si_ai_chat_events_20260918`, `si_catalog_reconcile_backup_message_occurrences`, `si_catalog_reconcile_backup_message_records`, `si_catalog_reconcile_missing_message_payloads`, `si_msg_bout_observations_cited_20260924`, `si_msg_events_20260918`, `si_timeline_20260918`, `si_timeline_day_counts_20260918`, `si_timeline_katrina_20260918`, `si_timeline_katrina_weak_20260918`, `si_timeline_daughter_20260918`, `si_timeline_catrina_landlord_20260918`.
- **View definitions saved first:** `b2:salem-data/superindex/_backup/20261109/dropped-views.sql` (6,063 bytes, 12 `CREATE OR REPLACE VIEW` statements, sha256 `3b1cd2e91a8ba4c7b3fd9781c92d04d6c09ead5a514fbe7f0a01a264732c9efc`). Definitions only; grants and comments were not saved. The views will not recreate until the tables are restored.
- **Before:** 156 tables and 39 views in `si`; database 64 GB; `/data` 392G used, 98G free (81%).
- **After:** 147 tables and 27 views in `si`; database 63 GB; `/data` 391G used, 99G free (80%). All 21 objects read back as gone.
- **Untouched:** `si_text_vector_nim_20261015`, `si_image_vector_jina_v4_20261015`, `si_chunk_text_20261015`, `si_recovery_documents`.
- **Notes:** the first two attempts aborted (one on view dependents, one on a rolled-back `DROP` that hit four more dependent views); nothing changed until the third. Disk is reclaimed only at the filesystem level as Postgres releases the files; the size drop is about 1 GB. No temp files remain on the server.
