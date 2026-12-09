# Current core database backup — Linode consolidation

Completed **2026-12-09 18:30:27 UTC**.

## Durable copy

Existing Chicago S3-compatible storage:

- Endpoint: `https://us-ord-10.linodeobjects.com`
- Bucket: `main`
- Prefix: `backups/propria/linode-20261209/current-core-20261209T180458Z/`
- Payload: **33 objects, 32,873,508,051 bytes**, plus the final manifest.
- Manifest SHA-256: `9c00b670cf163c2d71e715ca8cf70f88cd8cee0552709b1bf9f28c846c34a063`.

Every payload object was read back in full through authenticated S3 GET, with both byte count and SHA-256 checked against the local dump or streaming archive. The uploaded manifest was read back and compared with the local manifest.

## Scope

The backup contains the frozen Surreal store and the nine completed operational PostgreSQL database dumps:

`contextforge`, `dawarich`, `platform`, `temporal`, `temporal_visibility`, `archive`, `casebible`, `traceiq`, and `holdings_ducklake`.

Only dumps whose completed restore receipts reported exit zero were selected. Their receipt sizes and SHA-256 values were checked before upload. Corresponding receipts, restore logs, Platform compatibility list, and operational role/global import material were retained. The operational database named `casebible` is distinct from the large Casebible recovery database; the latter requires its own completed receipt and backup.

### Cold Surreal archive

| Property | Verified value |
|---|---|
| Source host | `ubuntu@100.91.190.107` |
| Source directory | `/data/probata/volumes/surreal-analysis/analysis.db` |
| Source raw file bytes | 42,705,262,087 |
| Source container | `surreal-analysis-nosb3vihzf4rmqlkpasidifo-20261202T220516` |
| Source frozen since | 2026-12-09 17:52:25.554013164 UTC |
| Object | `surreal-analysis.tar.zst` |
| Compressed bytes | 32,507,726,244 |
| SHA-256 | `7db0dfaf981063e576a651064dde81fbbc6335f7de7b39ac1c014c9f850f7680` |

The source container was stopped before capture and remained stopped with the same start/finish timestamps after capture. GNU tar preserved numeric ownership, ACLs and extended attributes. Its stream was compressed with Zstandard and transferred directly from OVH through Linode to Chicago object storage. No large local archive or Windows data transfer was used.

This verifies the preserved archive bytes. A separate full database restore from that archive was not performed. The original cold source remains preserved.

## Access and interrupted-upload verification

All uploads requested a private ACL. The bucket ACL was owner-only, no bucket policy was present, and anonymous HEAD requests for the payload objects returned 403.

This E3 endpoint returns `NotImplemented` for `GetObjectAcl`. The receipt explicitly records that per-object ACL inspection was unavailable; it records the private upload request, bucket checks and denied anonymous access instead.

A host package installation caused Ubuntu `needrestart` to restart the streaming unit at 18:18:52 UTC. The incomplete stream was started again, and the final archive and manifest completed with full readback verification. A prefix-scoped multipart-upload listing at 18:32:48 UTC found **zero incomplete uploads**. No cleanup deletion or abort was needed, and no completed backup object was removed.

## Reproducible records

- Capture implementation: `modules/Probata/probata/deploy/linode/backup-current-core.py`
- Live implementation: `/data/probata/deploy/linode/backup-current-core.py`
- Private local evidence: `/data/probata/migration-20261209/current-core-backup/`
- Final evidence files: `manifest.json`, `progress.json`, `multipart-cleanup.json`, and the job/upload logs.

This was a bounded migration backup using existing storage. No additional backup service, scheduler, storage tier or monitoring container was introduced.
