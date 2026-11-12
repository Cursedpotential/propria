# archive/ move plan

> _Byline: Claude Code · Opus 5.5 · 2026-11-12. Written as a plan for Matt's sign-off. Conformed to his 10:54 EST ruling, "archive = consignatio", by Claude Code · Opus 5.5 · 2026-11-12._
>
> **Status:** ruled and running. The move runs on ovh-files as `~/archive_move_20261112.sh` (tracked copy `modules/Consignatio/casebible/tools/archive_move_20261112.sh`), log `~/archive_move_20261112.out`.
>
> **Sources:**
> - The bucket listing `b2:salem-data/server-staging/ovh-files/inventory-20261111/salem-data-listing.tsv.gz` (receipt `docs/receipts/2026-11-11-b2-bucket-inventory.md`), summed on ovh-files at about 00:10 EST.
> - Live Unity reads on `100.91.190.107:8078`.
> - Repo search at `cb0ff3702`.

## 1. What moves

Matt's ruling (2026-11-12 10:54 EST, "archive = consignatio") renames the top-level prefix `consignatio/` to `archive/`. The layout below it is unchanged: `consignatio/X` becomes `archive/X`.

| Source | Destination | Objects | Size |
|---|---|---:|---:|
| `consignatio/vault/` | `archive/vault/` | 551,394 | 2,345.29 GB |
| `consignatio/casevault/` | `archive/casevault/` | 141,997 | 107.93 GB |
| `consignatio/intake/` | `archive/intake/` | 6,495 | 28.54 GB |
| `consignatio/_quarantine/` | `archive/_quarantine/` | 4,311 | 5.69 GB |
| `consignatio/_system/` | `archive/_system/` | 132,569 | 5.15 GB |
| `consignatio/reconciliation/` | `archive/reconciliation/` | 6 | 1.13 GB |
| `consignatio/timeline_mvp_20260918/` | `archive/timeline_mvp_20260918/` | 3 | 0.10 GB |
| `consignatio/.propria/` | `archive/.propria/` | 5 | 0.01 GB |
| **Total** | | **836,780** | **2,493.84 GB** |

Counts are from the 2026-11-11 listing. The script takes its own before-manifest for each folder.

**Not touched:**
- `propria/`.
- `vault/`.
- `server-staging/`, `db_backups/`, `server-archives/`, `cleanup-archive/`, `superindex/`, `validation/`, along with their Unity volumes and anything that depends on them.

## 2. Method

- **Tool and host:** `rclone move --checksum` on ovh-files, as user `ubuntu` with remote `b2:`. It runs detached under `nohup`, never as a child of an agent's shell, one top folder at a time, smallest first and `vault` last.
- **Server-side:** within the one bucket, rclone uses B2's server-side copy and then deletes the original. No bytes pass through the server.
- **Before each folder:** a manifest of path, size and SHA-1 from `rclone lsjson --hash`, for both the source and the destination.
- **After each folder:**
  - A manifest of the destination.
  - The folder passes only when every (path, size, SHA-1) in its before-manifest is at the destination (size only where B2 has no SHA-1) and the source prefix lists empty.
  - Manifests and the log go to `b2:salem-data/server-staging/ovh-files/archive-move-20261112/`.
- **If a folder fails verification:** the run stops. Nothing is re-run blindly, and copies already at the old path stay where they are.
- **Old versions:** the delete leaves hidden versions, because `salem-data` has no lifecycle rule. You remove the hidden versions yourself afterwards. Nothing is deleted by versionId.
- **Version IDs:** a server-side copy gives each object a new B2 version ID at its new key. A reference pinned to an old key and version ID still reads the hidden version until it is removed. It does not resolve at the new key.
- **Receipt:** `docs/receipts/<date>-archive-move.md`, with counts, sizes, the manifest locations and the diff result per folder.
- **Cost:**
  - **Storage:** hidden versions keep about 2.49 TB billed until you remove them. That is roughly $15 a month at $6/TB (assumed rate).
  - **Transactions:** one server-side copy per object (about 837k) plus listing calls. If copy is billed as a Class C call at $0.004 per 1,000, that is about $3.35. I have not confirmed B2's class for `b2_copy_file`.

## 3. What has to be re-pointed

1. **Mounts on ovh-app** (`deploy/vault-v1-mount.yaml`, app `vault-v1-mount-ovh-app`, `bw29n3jnopmtwosz7iqcduzm`): `B:salem-data/archive/vault/v1` at `/mnt/b2-vault-v1`, and `B:salem-data/archive/casevault` at `/mnt/b2-casevault`. The mount points do not change, so platform-api's binds and `CS_SCAN_ROOTS_JSON` need no change.
2. **Unity:** volume `b2_consignatio` (`s3://salem-data/consignatio`) names the old prefix and has to point at `s3://salem-data/archive`. The `propria` volumes are unchanged.
3. **The catalog rows:** `casevault.index.files` paths under `consignatio/` become `archive/` paths. `propria/` paths are unchanged.
4. **Candidate records** in `container_studio.workspace`: 1,015 packages have a first member at `b2://salem-data/consignatio/vault/v1/…` and 297 at `file:///mnt/b2-vault-v1/…` (question D).
5. **Live code and deploy files** (pushed and deployed 2026-11-12 while the vault folder was still moving, on Matt's 12:48 EST "finish the re-point"; commits 856a60a18, 7af7b1f6b, b37a4bff1, dc9a6bb84):
   - the Go engine's `casevault` prefixes (AI context packages, AI work product, toolkit legal files, toolkit preservation and probes, approved walks and queries);
   - the platform API's walk and query readers and `server/analysis/approved_walk.py`;
   - Container Studio's placement guard and Superindex default prefix;
   - Intake's container move and accept keys;
   - Advocatio's catalog key prefix and toolkit legal root;
   - the family-court console's legal root;
   - the env in `proffer-starter`, `proffer-worker`, `tool-gateway`, the console's `compose.yaml` and the mount app.
   - About 200 dated one-off tools under `casebible/tools/` name the old paths too. They are history and stay as they are.
6. **Casebible catalog API functions** (`modules/Consignatio/casebible/tools/archive_prefix_db_functions_20261112.sql`, applied 2026-11-12 with a rollback file beside it): registration admits `archive/` keys only; reads accept a stored package's `consignatio/` root.
7. **Stored references:** platform rows and Temporal results that pin an old key and version ID (see "Version IDs" in section 2). Readers accept the recorded `consignatio/` refs (option c, Matt's go via the orchestrator). A version-mapped rewrite with resealed hashes (option a) is still to be built and run; hidden versions under `consignatio/` stay until it has run.

## 4. Questions for Matt

- **D. Candidate URIs.**
  - (a) **Default.** Rewrite the prefix in place in one transaction, so your tags and review state survive.
  - (b) Drop them and re-detect when you point Studio at the archive.

## 5. Choices I made (not yours; veto any)

- Running the move on ovh-files with `rclone move --checksum`, one folder at a time, smallest first.
- The manifest-diff pass rule.
- Rewriting catalog rows instead of reloading the listing.
- Re-pointing the two per-prefix mounts instead of a whole-bucket mount.
- The cost figures, which rest on assumed B2 rates.
- Leaving the dated `casebible/tools/` scripts unedited.
