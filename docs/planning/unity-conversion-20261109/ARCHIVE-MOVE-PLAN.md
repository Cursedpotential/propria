# archive/ move plan (for Matt's sign-off)

> _Byline: Claude Code · Opus 5.5 · 2026-11-12. Plan only. Nothing has moved, and nothing moves until Matt says yes._
>
> **Sources:**
> - The bucket listing `b2:salem-data/server-staging/ovh-files/inventory-20261111/salem-data-listing.tsv.gz` (receipt `docs/receipts/2026-11-11-b2-bucket-inventory.md`), summed on ovh-files at about 00:10 EST.
> - Live Unity reads on `100.91.190.107:8078`.
> - Repo search at `cb0ff3702`.

## 1. What moves

The ruling (CHAT-CONTEXT, 18:30–21:42) is that `archive/` = everything that is not `vault/` and not a system folder, **kept as it is**. Two top-level prefixes move, with their contents unchanged:

| Source | Destination | Objects | Size |
|---|---|---:|---:|
| `consignatio/vault/` | `archive/consignatio/vault/` | 551,394 | 2,345.29 GB |
| `consignatio/casevault/` | `archive/consignatio/casevault/` | 141,997 | 107.93 GB |
| `consignatio/intake/` | `archive/consignatio/intake/` | 6,495 | 28.54 GB |
| `consignatio/_quarantine/` | `archive/consignatio/_quarantine/` | 4,311 | 5.69 GB |
| `consignatio/_system/` | `archive/consignatio/_system/` | 132,569 | 5.15 GB |
| `consignatio/reconciliation/` | `archive/consignatio/reconciliation/` | 6 | 1.13 GB |
| `consignatio/timeline_mvp_20260918/` | same under `archive/` | 3 | 0.10 GB |
| `consignatio/.propria/` | same under `archive/` | 5 | 0.01 GB |
| `propria/service-retirement/` | `archive/propria/service-retirement/` | 12 | 16.38 GB |
| `propria/unity/` | **see question B** | 7 | 0.54 GB |
| `propria/temporal-archive/` | `archive/propria/temporal-archive/` | 2,298 | 0.17 GB |
| `propria/proofs/`, `docstore/`, `infra/` | same under `archive/` | 18 | <0.01 GB |
| **Total** | | **839,115** | **2,510.9 GB** |

**Not touched:**
- `vault/`.
- `server-staging/`, `db_backups/`, `server-archives/`, `cleanup-archive/`, `superindex/`, `validation/`, along with their Unity volumes and anything that depends on them.

## 2. Method

- **Tool and host:** `rclone move --checksum` on ovh-files, as user `ubuntu` with remote `b2:`. It runs detached under `nohup`, never as a child of an agent's shell, with one run per row of the table, smallest first and `consignatio/vault/` last.
- **Server-side:** within the one bucket, rclone uses B2's server-side copy and then deletes the original. No bytes pass through the server.
- **Before each run:** write a manifest of path, size and SHA-1 from `rclone lsjson --hash`, stored at `server-staging/ovh-files/archive-move-<date>/<prefix>-before.jsonl`.
- **After each run:**
  - Write the same manifest for the destination and diff the two.
  - The run passes only when the path set (minus the prefix), sizes and SHA-1 all match, and `rclone lsf` of the source prefix returns 0.
  - Large files uploaded without a SHA-1 are compared on size plus `large_file_sha1` where B2 has it. Any file with neither is listed in the receipt.
- **If a run fails verification:**
  - Stop.
  - Nothing is re-run blindly.
  - Copies already at the old path stay where they are.
- **Old versions:** the delete leaves hidden versions, because `salem-data` has no lifecycle rule. You remove the hidden versions yourself afterwards. Nothing is deleted by versionId.
- **Receipt:** `docs/receipts/<date>-archive-move.md`, with counts, sizes, the manifest locations and the diff result per prefix.
- **Cost:**
  - **Storage:** hidden versions keep about 2.51 TB billed until you remove them. That is roughly $15 a month at $6/TB (assumed rate).
  - **Transactions:** one server-side copy per object (about 839k) plus listing calls. If copy is billed as a Class C call at $0.004 per 1,000, that is about $3.40. I have not confirmed B2's class for `b2_copy_file`.
- **Duration:** UNKNOWN. I'll measure it on the small prefixes first and give you an ETA before starting `consignatio/vault/`.

## 3. What has to be re-pointed

These are in order. The data move happens at step 4.

1. **Before the move:**
   - **Whole-bucket access on ovh-app.** This is the approved volume-plugin item: a `[b2]` remote in the rclone plugin's config. It makes the two per-prefix mounts unnecessary:
     - `vault-v1-mount-ovh-app` (`bw29n3jnopmtwosz7iqcduzm`, mounting `consignatio/vault/v1` at `/mnt/b2-vault-v1`);
     - the casevault mount (`consignatio/casevault`).
   - If we moved without it, both mounts would go empty.
   - **Pause the writers.**
     - Uploads into `consignatio/casevault/`: the Studio scan root `casevault`, and today's three exports.
     - The Temporal archive writer, `deploy/temporal/archive-sync/temporal-archive-sync.sh`, which targets `b2:salem-data/propria/temporal-archive`. Its timer reads `inactive` on ovh-files today; I'll check whether it runs from somewhere else.
     - Anything writing `consignatio/intake/`. The Intake projection is hard-coded to that database name (`Intake/backend/src/casebible_index/projections/surreal.py:192`). That is a database name, not a B2 path, but I'll check it.
2. **Unity**
   - Volumes `b2_consignatio` (`s3://salem-data/consignatio`) and `b2_propria` (`s3://salem-data/propria`) are replaced by one external volume, `casevault.placement.archive`, at `s3://salem-data/archive`. That gives the two working volumes you ruled: `vault` and `archive`.
   - The other six `b2_*` volumes are system folders and are left as they are.
   - The catalog's own table, `casevault.index.files`, lives at `s3://salem-data/propria/unity/files` (question B).
3. **The catalog rows.**
   - `casevault.index.files` holds paths under `consignatio/` and `propria/`. After the move, every one of those paths is out of date.
   - Plan: rewrite the prefix (`consignatio/` → `archive/consignatio/`, `propria/` → `archive/propria/`) in one Delta write, with a single writer, and check the counts before and after.
4. **The move**, per section 2.
5. **Candidate records** in `container_studio.workspace`: 1,015 packages have a first member at `b2://salem-data/consignatio/vault/v1/…` and 297 at `file:///mnt/b2-vault-v1/…` (question D).
6. **Platform API env:** `CS_SCAN_ROOTS_JSON` (the `casevault` root) and `CS_SUPERINDEX_PREFIXES_JSON`. The Superindex prefixes go away anyway with the Unity reader.
7. **Live code that names the old paths.** These change in the same commit as step 6.
   - Container Studio `src/propria_containerkit/{home.py, catalog.py, preview.py, cli.py, studio_models.py}`.
   - The Go engine's `consignatio/casevault/...` prefixes.
   - `temporal-archive-sync.sh`.
   - Advocatio `api/legal_workspace/services/family_court_toolkit.py`.
   - Root `AGENTS.md`.
   - About 200 dated one-off tools under `casebible/tools/` name the old paths too. They are history and stay as they are.
8. **The pilot.** If you adopt a package before the move, its platform rows also carry old URIs and have to be rewritten. Moving first avoids that.

## 4. Questions for Matt

- **A. casevault.** I read "leave that where the fuck it's at" as: casevault keeps its contents and layout and moves along with the rest of `consignatio/` into `archive/consignatio/casevault/`. Is that right, or should `consignatio/casevault/` stay exactly where it is today?
- **B. `propria/unity/`.** This is the catalog's own Delta table, 7 objects and 0.54 GB.
  - (a) **Default.** Move it with `propria/`, then re-register the table at the new location. Delta's log uses relative paths, so a byte-identical copy reads back. I'll prove that with a read before re-registering.
  - (b) Treat it as a system folder and leave it in place.
- **C. `propria/service-retirement/`.** 12 objects, 16.4 GB. Archive it, or count it as a system folder?
- **D. Candidate URIs.**
  - (a) **Default.** Rewrite the prefix in place in one transaction, so your tags and review state survive.
  - (b) Drop them and re-detect when you point Studio at the archive.
- **E. Order.** I'm proposing the move after studio-fix, store-build and the volume plugin, and before the first adoption. Is that OK?

## 5. Choices I made (not yours; veto any)

- Running the move on ovh-files with `rclone move --checksum`, one prefix at a time, smallest first.
- The manifest-diff pass rule, and comparing large files on `large_file_sha1`.
- Rewriting catalog rows instead of reloading the listing.
- One `archive` Unity volume replacing `b2_consignatio` and `b2_propria`.
- Doing the volume plugin first.
- The cost figures, which rest on assumed B2 rates.
- Leaving the dated `casebible/tools/` scripts unedited.
