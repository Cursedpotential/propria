# Linode supplemental app backup — 2026-12-09

## Result

Completed at **2026-12-09 19:40:59 UTC**. Four payload objects totaling **489,076,598 bytes** and their manifest are stored in the existing private Chicago bucket:

- Endpoint: `https://us-ord-10.linodeobjects.com`
- Bucket: `main`
- Prefix: `backups/propria/linode-20261209/supplemental-apps-20261209T194015Z`
- Manifest SHA-256: `ec4ddbdccfc31b6f6370a66210b79ef7e36e0bf3ed767c71bd3203c08efb0e4c`

Every payload passed a full authenticated readback with exact byte count and SHA-256. The uploaded manifest was also read back and compared byte-for-byte. The final prefix-only audit at 19:41:58 UTC found exactly five objects and **zero unfinished multipart uploads**.

This was a single backup job using the existing native object-storage tooling. It did not add a container, scheduler, storage tier, or monitoring service. Data streamed directly from the frozen source servers through bounded buffers on Linode into object storage. No full archive was staged on the 100 GB data volume or on the Windows workstation.

## Captured state

### Frozen Filestash and Think source

The capture includes these exact OVH-app paths:

- `/var/lib/docker/volumes/rde5k1xdda3q5fb73o8r9if5_propria-filestash-preview/_data`
- `/data/probata/config/filestash-direct`
- `/data/probata/secrets/filestash-auth`
- `/var/lib/docker/volumes/scxvgdkfpaf9tqq2nzh5aypv_think-data/_data`
- `/var/lib/docker/volumes/scxvgdkfpaf9tqq2nzh5aypv_thinking-execution/_data`
- `/data/probata/secrets/think`

The source inventory contained **191 entries**, including **125 regular files totaling 186,200,374 bytes**. The three earlier Filestash/Think container IDs were absent following the coordinated Coolify stop. Before and after capture, no running source container had a writable mount overlapping these paths, and every recorded file hash and filesystem metadata value remained unchanged.

Think's shared graph/backend namespace is preserved by the separate completed current-core Surreal backup. This supplemental archive preserves Think's application volume, readonly legacy volume, and source secrets.

### Frozen Holdings exchange

The exact OVH-files directory `/data/probata/exchange` is a separate archive. Its provider-broker source container was also absent after the coordinated Coolify stop.

The inventory contains **26,324 entries**, including **21,831 regular paths** representing **19,087 distinct file inodes**. Regular-file bytes total **758,819,706** when each path is counted, or **673,678,175** when the **2,744 genuine hardlink aliases** are counted once. GNU tar preserved the existing hardlinks; no content-based deduplication or file rewriting was performed.

No running source container had a writable mount overlapping the exchange directory. The complete source inventory, file hashes, and metadata matched before and after capture.

### Private recovery evidence and preserved earlier Think copy

A separate private evidence archive contains 15 explicit Linode recovery paths:

- Both applications' original `source.inspect.json` files, preserving exact source runtime/environment recovery information.
- Completed Filestash copy/freeze/image/acceptance/private-service receipts and the selected source configuration snapshots.
- Completed Think copy, image, acceptance, and source-summary receipts.
- The original Holdings provider-broker inspection.
- The whole earlier `/data/probata/migration-20261209/think/preexisting-target-think` directory, which was preserved before the authoritative source restore.

The local evidence inventory has **104 entries**, including **61 regular files totaling 3,942,689 bytes**. Its before/after hashes and metadata match. The earlier Think directory was neither merged into the authoritative restored data nor deleted.

## Object evidence

| Object | Bytes | SHA-256 |
|---|---:|---|
| `capture-inventory.json` | 12,362,079 | `db5430a939dd41d92c8030590f79ce48e5e06bb1b5d69131a340d36363bbb65b` |
| `frozen-filestash-think.tar.zst` | 114,060,067 | `1af4caf70a1024cac9b36745ede40abaa23c240f039901f4e441f3882ea6eb5c` |
| `frozen-holdings-exchange.tar.zst` | 362,144,782 | `b2cc0a298ecba3d91bc2da488e54166875c9066db1870b3efb09d274f02a1827` |
| `private-migration-evidence.tar.zst` | 509,670 | `94838815d3e3218ff959a06de85e6fe0a0542675983caa43f1c4f47fdeaa3a7f` |

Archives retain relative source paths, numeric ownership, permissions, ACLs, extended attributes, symlinks, and genuine hardlinks. The private inventory provides the per-file SHA-256 and source metadata.

## Privacy and recovery limits

Each upload requested the private ACL. The bucket ACL was owner-only, no bucket policy existed, and unauthenticated HEAD requests returned **403** for every payload and the manifest. This object-storage endpoint does not implement per-object GetObjectAcl, so the receipt does not claim that unsupported check succeeded.

Existing encrypted application fields were preserved unchanged. The tar archives do not add a separate client-side encryption layer; private recovery configuration and secret files remain inside the private object backup. They were not written to Git or printed in chat.

The archives preserve the exact selected state. For recovery, extract into an empty recovery directory and select the required paths after reviewing the private manifest; do not unpack the absolute source layout over a running deployment.

This supplement does not replace the separately verified current-core, devbox-recovery, or immutable large Casebible capture backups. It does not claim completion of the independent Casebible target database repair.

## Durable evidence and implementation

- Implementation: `modules/Probata/probata/deploy/linode/backup-supplemental-apps.py`
- Private plan, inventories, progress, logs, manifest and final audit: `/data/probata/migration-20261209/supplemental-apps-backup/`
- Native execution unit: `propria-supplemental-apps-backup-20261209.service`
- Resource bounds: 512 MB memory cap, one CPU quota, low process priority, no restart policy.
- Python compilation passed before execution. The actual capture and complete readback finished successfully. Source originals remain preserved.
