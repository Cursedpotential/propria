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
