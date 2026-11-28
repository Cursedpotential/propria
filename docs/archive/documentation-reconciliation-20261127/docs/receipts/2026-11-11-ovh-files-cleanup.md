# ovh-files storage cleanup, 2026-11-11

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-11_

## Why

Owner direction: storage is B2 (mounted); nothing stays on servers; agents left temporary processing data on `/mnt/data`. Every folder below was copied to B2, checksum-verified (`rclone check`), removed from the server and replaced with a symlink, in one job.

## Where everything lives

- `/mnt/b2/cleanup-20261111/<original path>` on ovh-files is the same object set as `b2:salem-data/server-staging/ovh-files/cleanup-20261111/<original path>` (`/mnt/b2` is the rclone mount of `salem-data/server-staging/ovh-files`).
- Each old path is now a symlink to its `/mnt/b2/cleanup-20261111/...` counterpart (`/data/probata/acceptance` is also a symlink, verified live; its log line lacks the `linked` word because it was first copied to the cleanup-archive prefix, then moved server-side in B2 to the staging prefix).

## Per-folder table (both logs)

| Path | Entries | Bytes | Result |
|---|---|---|---|
| `/data/probata/acceptance` | 1767 | 857,879,760 | verified, removed, symlinked |
| `/data/probata/ai-export-go-bounds-20261007` | 5547 | 297,368,441 | verified, removed, symlinked |
| `/data/probata/bin` | 2 | 9,967 | verified, removed, symlinked |
| `/data/probata/build` | 3490 | 135,743,224 | verified, removed, symlinked |
| `/data/probata/docs-private` | 1 | 9,164,828,672 | verified, removed, symlinked |
| `/data/probata/experiments` | 54 | 28,801,225 | verified, removed, symlinked |
| `/data/probata/kasm-installer` | 125 | 37,973,036 | verified, removed, symlinked |
| `/data/probata/narrative-context-dev-20261021` | 5770 | 233,795,280 | verified, removed, symlinked |
| `/data/probata/portal-stats-release-20261011` | 5 | 3,898 | verified, removed, symlinked |
| `/data/probata/reconciliation` | 1225 | 292,038,438 | verified, removed, symlinked |
| `/data/probata/scratch` | 12 | 554,129 | verified, removed, symlinked |
| `/data/probata/services` | 11 | 14,638 | verified, removed, symlinked |
| `/data/probata/source-preview-composed-starter-20261011` | 6133 | 198,447,538 | verified, removed, symlinked |
| `/data/probata/source-preview-composed-worker-20261011` | 6248 | 199,248,958 | verified, removed, symlinked |
| `/data/probata/source-preview-deploy-fixture-20261011` | 723 | 62,488,336 | verified, removed, symlinked |
| `/data/probata/source-preview-static-fixture-20261011` | 9 | 32,646 | verified, removed, symlinked |
| `/data/probata/source-preview-synthetic-20261011` | 10116 | 199,038,974 | verified, removed, symlinked |
| `/data/probata/source-preview-synthetic-20261011-v2` | 5415 | 136,036,213 | verified, removed, symlinked |
| `/data/probata/tools` | 6 | 15,124,653 | verified, removed, symlinked |
| `/data/probata/validation` | 53357 | 2,286,634,133 | verified, removed, symlinked |
| `/data/probata/volumes/analysis-receipts` | 6 | 34,036 | verified, removed, symlinked |
| `/data/probata/volumes/cloudbeaver` | 9 | 153,401 | verified, removed, symlinked |
| `/data/probata/volumes/dbgate` | 3 | 3,580 | verified, removed, symlinked |
| `/data/probata/volumes/docstore-control` | 0 | 0 | verified, removed, symlinked |
| `/data/probata/volumes/horizon-swift-scratch-pg-20260816` | 0 | 0 | verified, removed, symlinked |
| `/data/probata/volumes/intake-verify` | 259 | 24,935,566 | verified, removed, symlinked |
| `/data/probata/volumes/nocodb` | 1 | 2,940,928 | verified, removed, symlinked |
| `/data/probata/volumes/pgadmin` | 1 | 200,704 | verified, removed, symlinked |
| `/data/probata/volumes/photoprism` | 163684 | 13,041,698,813 | verified, removed, symlinked |
| `/data/probata/volumes/spacedrive-gate` | 0 | 0 | verified, removed, symlinked |
| `/data/probata/volumes/superindex-proof-20261004` | 219 | 2,248,594 | verified, removed, symlinked |
| `/data/probata/volumes/surreal-case` | 0 | 0 | verified, removed, symlinked |
| `/data/probata/volumes/timeline-mvp` | 27 | 2,102,083,531 | verified, removed, symlinked |
| `/data/probata/volumes/u15-importer-20261024` | 13 | 955,974 | verified, removed, symlinked |
| `/data/probata/volumes/universal-import` | 0 | 0 | verified, removed, symlinked |
| `/data/consignatio/migrations` | 37760 | 13,342,193,460 | verified, removed, symlinked |
| `/data/consignatio/receipts` | 2052 | 5,702,140,070 | verified, removed, symlinked |
| `/data/probata/volumes/openobserve` | 172985 | 10,176,127,287 | verified, removed, symlinked |
| `/data/probata/volumes/alloy` | 3 | 199,475 | verified, removed, symlinked |
| `/data/probata/config/alloy` | 2 | 8,601 | verified, removed, symlinked |

Totals: 40 folders, 58,541,986,179 bytes (tranche 1 log reports bytes_removed=47507771056 for 36 folders; observability job reports 10176335363 for 3).

## /data/agno

Archived and linked earlier the same day (owner-approved); not re-run here.

## Docker

- Build cache pruned: 62.01 GB.
- Unused images pruned: 44.75 GB reclaimed; images 86 to 43.

## Coolify deletions (CLI context `propria`)

| Resource | UUID | Notes |
|---|---|---|
| app `openobserve` | riacaawxkwyonkrzlbns9com | OpenObserve + Alloy collector for ovh-files |
| app `alloy-ovh-app` | 51wqdpck2eicewgx1pje8ywa | on ovh-app |
| service `temporal-workers-consolidated` | f6kiic6d1upammgioqqz2q3h | dead proffer-evidence container; volumes kept |

## Stale partial prefix purged

The interrupted first run left `b2:salem-data/cleanup-archive/ovh-files-20261111/`: 1,715 objects, 252,811,944 bytes (241.1 MiB), all under `data/probata/ai-export-go-bounds-20261007/`. `rclone check --one-way --checksum` against the complete copy under `server-staging/ovh-files/cleanup-20261111/` reported 0 differences, 1,715 matching, so the partial was a strict subset. Purged; re-listing shows 0 objects.

## Disk (`df -h /mnt/data`)

- This morning: 88% used.
- After tranche 1: 59%.
- Now (after observability job and purge): /dev/sdb 492G, 282G used, 208G free, 58%.
