# Receipt: every Parquet file in B2 (live listing)

> _Byline: Claude Code · Fable 5.2 · 2026-11-09 23:10 EST. Asked for by Matt Salem at 22:59 ("find all the parquet files in B-2"). Read-only: one `rclone lsf -R --fast-list --include "*.parquet"` over `b2:salem-data`. Nothing was moved, copied or deleted. This also answers queued chunk L1 (the lake)._

## Totals

- **603 Parquet files, 5.38 GB**, in bucket `salem-data`.
- The catalog (`si.si_bucket_objects_current`) reported 2,122 Parquet files and 36.3 GB earlier today. That figure is stale: older lake generations were purged on 2026-10-28 and the catalog listing has not been refreshed since.

## Where they are

| Folder | Files | Size |
|---|---|---|
| `consignatio/_system/lake/refresh-01a1815c-b9e6-740a-b34c-08bd91c414c5/` | 97 | 1.73 GB |
| `consignatio/_system/lake/2026-10-04/` | 90 | 1.68 GB |
| `consignatio/_system/lake/2026-09-27/` | 102 | 1.52 GB |
| `consignatio/vault/v1/_system/` | 53 | 0.14 GB |
| `consignatio/casevault/Recovered/_Incoming/` | 13 | 0.07 GB |
| `consignatio/vault/v1/Case Bible Backups/` | 5 | 0.07 GB |
| `consignatio/timeline_mvp_20260918/` | 2 | 0.10 GB |
| `consignatio/_system/source-preservation/r2/` | 12 | 0.05 GB |
| `cleanup-archive/ovh-files-20261104/` | 110 | 0.006 GB |
| `server-archives/ovh-files/devbox-rescued/` | 104 | under 1 MB |
| other small folders under `consignatio/` | 15 | under 0.01 GB |

## The lake: three generations of the same tables

`consignatio/_system/lake/` holds 289 files, 4.93 GB, in three sets. They carry mostly the same tables; the `refresh-01a1815c…` set is the newest (the published pointer recorded on 2026-10-28). Largest tables, the same in all three:

| Table | Size |
|---|---|
| `reconcile_occurrences_*` | 355 MB |
| `intake_catalog_fs_*` | 195 MB |
| `reconcile_r2_occurrences_*` | 179 MB |
| `source_occurrences` | 148 MB |
| `bucket_objects_current` | 88 to 109 MB |
| `vault_index_source_*` | 94 MB |
| `reconcile_objects_*` | 72 MB |
| `r2_b2_proof_*` | 63 MB |
| `vault_delete_v7` | 62 MB |
| `comm_events_*` | 48 MB |
| `vault_occ_v1` | 46 MB |
| `comm_event_provenance_*`, `reconcile_packages_*` | 39 MB each |
| about 75 to 85 smaller tables per set | the rest |

These are catalog and reconciliation tables: the list of bucket objects, where each file occurs, hash bridges, and the earlier communication-event tables. What was not checked: row counts, schemas, and how the three sets differ beyond file names and sizes.

## What is not in B2

- **The Superindex's own Parquet datasets** (`si_datasets` on ovh-files: `vectors/text_nim` 906 files and 3.7 GB, `chunks` 6,822 files, and five smaller sets, 4.5 GB in all). No file under any folder matches them; the only "superindex" hits are 20 tiny files in a devbox rescue archive. Those datasets exist only on the server. The vectors and chunks in them are also in the PostgreSQL dump at `b2:salem-data/superindex/_backup/20261109/si-vectors-messages.dump`.

## Not decided

- What from the lake is incorporated, and into what. That is Matt's call. The tables are already Parquet on B2, so they can be registered in Unity where they sit; nothing has been registered.
