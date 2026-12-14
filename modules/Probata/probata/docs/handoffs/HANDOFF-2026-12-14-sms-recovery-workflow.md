# SMS Drive recovery and canonical repair

Session: `01a23798-43c5-78d2-9253-319c9a9dbb6c`. December 14, 2026, Eastern. [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21), [TASK-20](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-20). Engram `conv_b9RlqZ3GwtoCBGYW__6pI`.

| Field | State |
|---|---|
| DEAD | The Linode recovery root's accidental binding to the B2 quality catalog was removed. Historical catalog bindings and source identities remain recorded. |
| PIVOTED | The connected Drive account supplied exact originals. Studio used checksum-verified operational recovery copies on Linode through the normal Prepare, Apply, Process and Copy commands. |
| RULINGS | The original stays in the Package as `.xml.bak`. The repaired `.xml` is the current canonical file. See the [live contract](../contracts/sms-raw-copy.md) and the [Drive-first storage direction](../../../../../docs/decisions/2026-12-11-google-drive-source-recovery.md). |
| UNCOMMITTED | The shared checkout still has independent edits and a local branch behind remote main. This session's release and documentation use explicit paths and separate Git indices rooted at remote main. |
| BLOCKED ON OWNER | Continued backfill needs a readable new source. The managed Drive grant is unavailable. The existing connector can supply smaller originals and rejects the 1,341,547,410-byte November 10 export above its 256 MiB ceiling. The native storage handoff holds the Drive-primary cutover. |

## Live placement and repair

The existing Cell is `sms` (`ctr_d9feba22c8f10210714f39ab3ffd2dd3`). Each source was downloaded from the authorized Drive connection, matched against its Drive SHA-256, and read back from its exact versioned Linode recovery copy before Studio prepared it. The original Drive files were preserved. Studio verified each Package's XML and `.PACK/` in the Cell.

| Package | Apply operation | Original placed version | Verified .bak version | Repaired root version | Strict-lint XML records |
|---|---|---|---|---|---|
| `sms_20260529` | `placement_d0a30a3802740bebd33708723f20f08c` | `O-rZC-QVxJaiOGLeA5WHeKJBhpHys5T` | `TjrLB-ifn5kdWNAASfPTB6vviHw.znx` | `WhwFD-5jJrbS-dWgvRAmaIrrAMS-MXX` | 2,421 SMS and 554 MMS |
| `sms_20260531` | `placement_a7c870ac8a2acd3bdd68d682c9d108d7` | `k.t8vT3jM0k6qTXy06xmem5fATEJS-0` | `osEtj.hmD0K0oQWImV-Tzc.HYVjIlHC` | `MBx-qJ01lqs3wDzk10My8cXc3R7XlnT` | 2,421 SMS and 3,538 MMS |
| `sms_20260110` | `placement_0753ab935a1cb4d3b8662805e526f359` | `XPD.G3lJjxc2viF6jbWbtUiDOLRL8lh` | `Vd3PKKnM9Ks7TOYJXHbLUmh8aMSXdLf` | `HAxPdxQHh6azUhKiW0StnwSgNuvmpkI` | 2,388 SMS and 2,613 MMS |

The native repair streams through memory into object storage, checks the staged XML with strict lint, verifies the .bak checksum against the exact original, and verifies the published repair checksum against the stage. The May 31 and January repairs initially ran from repaired siblings. The canonical repair promoted the same verified bytes to the original filename and retained the earlier exact sibling pins for run history. Workbench Package Preview returned 200 and Open raw file returned 206 with the repaired bytes for all three Packages. Studio placement verification reported the active repaired version. All three historical Apply receipts still returned their original published versions through `GET /v1/activity/{id}`.

## Live raw copy and cleanup

The normal saved-Keep workflow completed four times. The run reader and a read-only query in `analysis/main` confirmed these results.

| Run | Result | SQLite flush UTC |
|---|---|---|
| `run_39276b35d882` | May 29 original, 705 previously present rows, zero new | 11:04:35 |
| `run_8d4666058aee` | May 31 repaired source, 3,246 previously present rows, zero new | 11:22:48 |
| `run_cfb02c5c75b4` | January 10 repaired source, 2,412 previously present rows, zero new | 11:28:05 |
| `run_4db4d71926e2` | May 29 verified canonical repaired root, 705 previously present rows, zero new | 11:40:50 |

Every linked row matched a saved Keep key. Queries returned zero Always Remove rows for each run. The worker showed one SQLite cache before Copy and zero matching files after completion. A Linode devbox browser opened and displayed a kept message from the canonical run in the live [Workbench SMS viewer](https://workbench.tilapia-skilift.ts.net/sbv/?table=sms_raw). Matt's raw table remained at 45,115. The parsed record counts reflect recoverable records in the supplied bytes. They establish neither completeness of the backup header's count nor full date coverage. The read-only coverage query still found zero Matt raw rows in 2023 and 2024.

## Released

- `166fb9247` routes exact Linode Package placements through the existing SMS workflows. `7eba7e05b` pins the accepted worker base. The protected worker base at `main/backups/propria/linode-proffer-worker-20261214/platform-proffer-worker-linode-base-8fbe0cdee848.tar.zst` was read back at SHA-256 `cfd1d78b6a257a1781302e83c7459ad0a3c400d138f3c1c7ffccd44bfe3ce182`.
- `d60e8a09a` supports exact repaired pins in Process and Copy and cleans up a successful empty Keep run. Worker deployment `llykqwni75ud7qzlmaf90ju1` and API deployment `ymglkgmheh9slt4ltnc9gt7d` finished at that revision.
- `d995f5575` publishes the repaired file at the Package root after preserving the original. `7adb023f5` makes historical Apply readback use the actual Cell-relative repair receipt. Coolify API deployment `iyfzonxbkd4ilrakrj7mijpp` finished at `7adb023f5`. Python syntax and the targeted Go build passed in the existing Linode devbox. Live services supplied the placement, repair, raw, cache and browser acceptance evidence.

Resume with the first readable verified source that fills a missing period or supplies messages after the current raw coverage. Keep the original provider/version, use the normal Studio and SMS commands, and require a positive raw readback to claim a backfill. [Drive-primary handoff](../../../../../docs/handoffs/HANDOFF-2026-12-14-studio-drive-primary.md).
