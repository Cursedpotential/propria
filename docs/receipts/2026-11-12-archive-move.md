# Receipt: b2:salem-data/consignatio/ renamed to archive/

> _Byline: Claude Code · Opus 5.5 · 2026-11-12. Orchestrator session. Owner ruling 10:54 EST: "archive = consignatio"._

## What happened
- **10:40–10:46 EST.** Matt tried a rename in Explorer through the O: drive (OpenList WebDAV). OpenList began moving files one at a time on the server. It was stopped by an OpenList Coolify restart at about 10:47. By then it had moved 3,668 objects and copied 176, with 0 size differences (checked with `rclone check --one-way --size-only`).
- **15:56–21:13 UTC.** The move was finished server-side with `modules/Consignatio/casebible/tools/archive_move_20261112.sh` on ovh-files:
  - `rclone move --checksum`, B2 server-side copy, one folder at a time;
  - a pass needs the source empty and every (path, size, sha1) from the before-manifest present at the destination.

| Folder | Source objects | Already at destination | Result |
|---|---:|---:|---|
| .propria | 5 | 5 | PASS |
| timeline_mvp_20260918 | 3 | 0 | PASS |
| reconciliation | 6 | 0 | PASS |
| _quarantine | 4,311 | 165 | PASS |
| intake | 6,495 | 0 | PASS |
| _system | 131,717 | 852 | PASS 16:41Z |
| casevault | 141,045 | 952 | PASS 17:27Z |
| vault | 549,530 | 1,870 | PASS 21:13Z |

- **Manifests:** `b2:salem-data/server-staging/ovh-files/archive-move-20261112/`.
- **After:** `consignatio/` lists 0 objects. `archive/` holds 836,780 objects and 2,493,826,108,309 bytes, which equals the 2026-11-11 inventory count for `consignatio/`.

## Catalog
- Unity `casevault.index.files` is refreshed to version 2: 1,544,121 B2 rows and 1,618,692 R2 rows.
- `original_location` is carried across the rename for 688,698 rows.
- A duplicate refresh process, started at 21:26 UTC by an unknown caller, was killed before it wrote. The Delta log ends at version 2.
- The Unity volume `casevault.placement.archive` is at `s3://salem-data/archive` (volume_id `76edbe7a-5657-4bf3-8809-8467e29ee2ce`).

## Re-point
- Code, deploy files, mounts and five casebible SQL functions are re-pointed by the archive-repoint agent: commits `856a60a18`, `7af7b1f6b`, `ce6a81b71`, `b37a4bff1`, `dc9a6bb84`, `708cfd809`.
- See `docs/planning/unity-conversion-20261109/ARCHIVE-MOVE-PLAN.md`.

## Not done
- **Hidden B2 versions under `consignatio/`:** keep them. Stored refs pin the old version ids until the version-mapped rewrite runs (URGENT-TODO).
- **Unity volume `b2_consignatio`:** still registered. It points at an empty prefix and is to be removed.
- **Vector paths:** the vectors in SurrealDB `propria.index` still carry `consignatio/` paths. The vector-reshape agent is mapping them through `original_location`.
