# B2 bucket inventory and move plan, 2026-11-11

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 18:56 EST._
>
> How this was made:
> - One read-only `rclone lsf -R --files-only` of all of `b2:salem-data`, run on ovh-files (`~/inv-20261111/inv_run.sh`).
> - The full listing (path, size, MIME type) was streamed to `b2:salem-data/server-staging/ovh-files/inventory-20261111/salem-data-listing.tsv.gz` (27,890,469 bytes).
> - A streaming roll-up (`inv_rollup.py`) summed count and bytes per folder.
> - The listing has no modification times: `--format psm` returns the MIME type, not the modtime.
> - Nothing was moved, written into existing folders or deleted.
>
> The layout rulings are recorded in `docs/planning/unity-conversion-20261109/CHAT-CONTEXT.md` (owner, 18:30–18:45).

**Total: 1,541,919 objects, 2,694.8 GB.**

## Top level

| Folder | Objects | Size | Destination (owner rulings) |
|---|---:|---:|---|
| `consignatio/` | 836,780 | 2,493.83 GB | `archive/` |
| `server-staging/` | 477,160 | 74.57 GB | stays (system) |
| `cleanup-archive/` | 2,652 | 50.29 GB | stays (system) |
| `server-archives/` | 222,752 | 36.07 GB | stays (system) |
| `db_backups/` | 89 | 17.97 GB | stays (system) |
| `propria/` | 2,335 | 17.08 GB | `archive/` |
| `superindex/` | 6 | 5.01 GB | stays (system) |
| `propria-vault/` | 136 | ~0 | `vault/` |
| `propria-containers/` | 2 | ~0 | `vault/` |
| `validation/` | 6 | ~0 | stays (system) |
| (root files) | 1 | ~0 | stays |

## Inside the folders that move

| Folder | Objects | Size |
|---|---:|---:|
| `consignatio/vault/` | 551,394 | 2,345.29 GB |
| `consignatio/casevault/` | 141,997 | 107.93 GB |
| `consignatio/_system/` | 132,569 | 5.15 GB |
| `consignatio/intake/` | 6,495 | 28.54 GB |
| `consignatio/_quarantine/` | 4,311 | 5.69 GB |
| `consignatio/reconciliation/` | 6 | 1.13 GB |
| `consignatio/timeline_mvp_20260918/` | 3 | 0.10 GB |
| `consignatio/.propria/` | 5 | 0.01 GB |
| `propria/service-retirement/` | 12 | 16.38 GB |
| `propria/unity/` | 7 | 0.54 GB |
| `propria/temporal-archive/` | 2,298 | 0.17 GB |
| `propria/docstore/`, `infra/`, `proofs/` | 18 | ~0 |
| `propria-vault/` (9 folders: structure and helper files only) | 136 | ~0 |
| `propria-containers/` (`.keep`, `.brain/` test file) | 2 | ~0 |

**Move size:**
- `vault/`: 138 objects, about 0 GB.
- `archive/`: 839,115 objects, 2,510.9 GB.

## What reads these paths today (must be re-pointed when each folder moves)

- **`consignatio/vault/v1`:**
  - the ovh-app read-only mount `/mnt/b2-vault-v1` (Coolify app `vault-v1-mount-ovh-app`);
  - Container Studio's scan root `vault-v1` and its catalog prefix `consignatio/vault/v1/`;
  - every candidate's file path;
  - the Superindex catalog keys;
  - the Unity registration `b2_consignatio`.
- **`consignatio/casevault`:** the ovh-app read-write mount `/mnt/b2-casevault` and Studio's scan root `casevault`.
- **`propria-containers`:** Container Studio's container home (`listing.py` `HOME_ROOT`), the Unity volume `containers`, and the Brain's file prefix `propria-containers/.brain`.
- **`propria-vault`:** the Unity volume `vault`.
- **`propria/`:**
  - the Unity registration `b2_propria`;
  - whatever wrote `propria/unity/` and `propria/temporal-archive/` (to be identified before the move: Unity table locations would break).

## Open before anything moves

- **Old versions:** check whether the bucket keeps old file versions. If it does, a move (copy, then delete) leaves the old copies stored as hidden versions, and storage roughly doubles until they are cleared.
- **Cost:** the price per server-side copy, from B2's price list, for 839,253 copies.
- **Names:** confirm the exact prefix names, `vault/` and `archive/`.
