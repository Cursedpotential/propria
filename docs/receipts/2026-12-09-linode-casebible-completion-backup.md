# Linode Casebible completion evidence backup — 2026-12-09

## Result

Completed at **2026-12-09 19:47:54 UTC**. The 19 completed database-recovery and connection-verification artifacts are preserved in the existing private Chicago object bucket:

- Endpoint: `https://us-ord-10.linodeobjects.com`
- Bucket: `main`
- Completion prefix: `backups/propria/linode-20261209/large-casebible-completion-20261209T194751Z`
- Manifest SHA-256: `4a76047069593a28ccfa4cb964dde634f1a7b6275adb25a9c5b77256a03d0852`

The two payload objects total **16,916 bytes**. Each passed full authenticated readback with exact SHA-256 and byte count. The manifest passed a byte-for-byte readback. The final prefix-only audit at 19:48:28 UTC found exactly three objects and **zero unfinished multipart uploads**.

The original immutable 9,877,021,114-byte source dump remains under `backups/propria/linode-20261209/large-casebible-capture-20261209T185342Z`. The source capture and its original restore-attempt history were preserved.

## Completion state preserved

The final database receipt records successful restoration into the distinct target database `casebible_recovery`, with final `restore_exit=0` and object ACL restoration exit 0. The original failed attempt is retained in `receipt-original-restore.json`.

The completed evidence records:

- Matching counts for all **130 tables**, totaling **62,897,073 rows** on both source and target.
- Matching effective permissions, owners, columns and row-level security for **181 source relations**.
- Successful required primary-key and ACL completion.
- The explicitly deferred retired HNSW index, including its exact source DDL and the source-reader audit supporting that limited restoration scope.
- The final database connection mapping and consumer verification, including the identical preexisting optional source-placement capability gap.

The source dump and vector data remain preserved. Application acceptance is recorded separately by the core-services restoration lane.

## Captured files

The following completed files were copied from `/data/probata/migration/linode-20261209/core-live/casebible/`:

- `receipt.json`
- `receipt-original-restore.json`
- `minimal-postdata-exit.json`
- `object-acls-receipt.json`
- `metadata-comparison.json`
- `postdata-comparison-final.json`
- `table-data-comparison.json`
- `source-hnsw-index.json`
- `legacy-vector-reader-audit.json`
- `deferred-index.json`
- `deferred-hnsw.sql`
- `deferred-hnsw.list`
- `database-acl-only.sql`
- `database-acl-only-apply.log`
- `object-acls.list`
- `object-acls-restore.log`

Three further completed files came from their parent `core-live/` directory:

- `final-connections.json`
- `final-database-consumer-verification.json`
- `source-placement-probe-parity.json`

All 19 files, totaling **23,710 uncompressed bytes**, had identical full-file hashes and filesystem metadata before and after archive creation.

## Object evidence

| Object | Bytes | SHA-256 |
|---|---:|---|
| `capture-inventory.json` | 9,503 | `9d2a4079df4ff5bd8bb60a4dd2f63963714bef9ee62354b80a736ccdd06de50e` |
| `private-migration-evidence.tar.zst` | 7,413 | `2ef045ea163779b055e5494519a367bee427202c8792878daa4f2a86294e23ea` |

## Privacy, execution, and durable evidence

Uploads requested the private ACL. The bucket ACL was owner-only, no bucket policy existed, and unauthenticated HEAD requests returned 403 for both payloads and the manifest. The provider does not implement per-object GetObjectAcl; that unsupported check is recorded rather than claimed as successful. The archive has no additional client-side encryption layer. Private recovery evidence remains in the private object bucket and was not copied into Git.

This used the existing `modules/Probata/probata/deploy/linode/backup-supplemental-apps.py` helper with a plan containing only the 19 explicitly completed local evidence files. No service deployment, database write, source deletion, scheduler, or extra storage service was performed.

Private plan, inventory, progress, capture receipt, manifest, logs and final audit are under `/data/probata/migration-20261209/casebible-completion-backup/`. The one-shot native unit was `propria-casebible-completion-backup-20261209.service`, capped at 384 MB memory and one CPU with low process priority.
