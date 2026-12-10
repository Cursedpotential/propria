# Immutable large Casebible capture backup — 2026-12-09

The large source Casebible dump and its role/global definitions are backed up and fully verified. This capture is distinct from the smaller operational PostgreSQL database also named `casebible`.

## Verified private backup

Completed **2026-12-09 18:57:31 UTC**.

- Endpoint: `https://us-ord-10.linodeobjects.com`
- Bucket: `main`
- Prefix: `backups/propria/linode-20261209/large-casebible-capture-20261209T185342Z/`
- Source database: `casebible`
- Intended target database: `casebible_recovery`
- Source dump began 17:53:30 UTC and completed 18:05:38 UTC.
- Payload: **9,877,026,996 bytes**, plus the manifest.

| Object | Bytes | SHA-256 |
|---|---:|---|
| `casebible.dump` | 9,877,021,114 | `a247cb9f8b9e4c3598e93f3cabb83bbfc94f94af61ae9f4f6dc4b4c5ce6f5a9e` |
| `globals.sql` | 5,882 | `90efd23397c37ffc2fa54643e5fee24099ea723461d8b74e39e823eb5ad6691c` |

Manifest SHA-256:

`ccecc5359057acf933cc377102b2db3ba2b0edbb32964a8e6f2803256fc0f310`

The dump's already verified source size/hash was enforced before upload. Both objects were then read back in full through authenticated S3 GET and checked for exact byte count and SHA-256. The final manifest was also read back and compared.

Private ACLs were requested, the bucket ACL was owner-only, no bucket policy was present, and anonymous HEAD requests returned 403. The endpoint's unsupported `GetObjectAcl` operation is explicitly recorded. A final listing found zero incomplete multipart uploads under this exact prefix; no object was deleted.

## Target restoration status recorded separately

The original target restore attempt exited 1 after the default 64 MiB Docker shared-memory limit interrupted a parallel primary-key build. The immutable dump was not changed or discarded.

At **18:58:11 UTC**, `table-data-comparison.json` recorded **130 compared tables and 62,897,073 rows on both source and target**. Core verification reported all table counts matched. Primary-key repair remained underway at the latest coordination checkpoint. A retired HNSW index was explicitly deferred, with its exact DDL and deferred-index record preserved by the core restoration lane.

This backup's manifest therefore describes a verified source capture and retains the historical **target repair pending** status. It does not claim that the original restore attempt succeeded. The core restoration receipt remains authoritative for final constraints, deferred indexes, application cutover and target readiness. Final restoration evidence can be appended separately without replacing the original-attempt history.

## Evidence and implementation

- Immutable dump and role material: `/data/probata/migration/linode-20261209/core-live/casebible/`
- Backup evidence: `/data/probata/migration-20261209/casebible-capture-backup/`
- Capture implementation: `modules/Probata/probata/deploy/linode/backup-casebible-capture.py`

The backup used existing storage and retained the source capture. No additional database or monitoring container was created for this backup.
