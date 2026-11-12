# Receipt: daily SurrealDB backup fix (surreal-intake-backup)

> _Byline: Claude Code · Opus 5.5 · 2026-11-12_
> Owner approval: 2026-11-11 22:55 ("fix the failing daily SurrealDB backup before its next run at 07:15 UTC").

## Scope

| Item        | Value                                                                                                        |
| ----------- | ------------------------------------------------------------------------------------------------------------ |
| Coolify app | `surreal-intake-backup`, uuid `uxi5cmgxztxwq3gfbse4drgv`, ovh-files, build pack dockercompose, branch `main` |
| Compose     | `modules/Probata/probata/deploy/surreal-intake-backup/surreal-intake-backup.yaml`                            |
| Source DB   | surreal-case (SurrealDB v3.3.4), `100.91.190.107:8473`, label `com.docker.compose.service=surreal-case`      |
| Destination | `b2:salem-data/server-staging/ovh-files/backups/surrealdb/surreal-case/<UTC>/` (unchanged)                   |
| Commits     | `f30262ca8` (rewrite), `0b827be0e` (`no_check_bucket`)                                                       |

## Causes found

1. **Credentials (the 2026-11-11 failure).**
   - The job ran `surreal sql/export --auth-level root` inside surreal-case through `docker exec`, so the CLI read the container's bootstrap env.
   - `docker inspect` of surreal-case shows `SURREAL_USER=fct`. That login was removed on 2026-11-10.
   - The 07:15 job log said `ERROR surrealdb_server::cli: There was a problem with authentication`, then `no_namespaces`.
   - `propria_admin` with `/root/.secrets/surreal-case-propria-admin.pass` answered `INFO FOR ROOT` over HTTP (checked 04:0x UTC on 11-12).
2. **Retention (deleted the previous day's run every morning).**
   - `stat` on the rclone mount reported `mtime=2000-01-01 00:00:00` for `20261110T071555Z`, and for the parent folder too.
   - The current run's folder showed a real time, but only because it sat in the VFS cache.
   - `find … -mtime +30` therefore listed `20261110T071555Z` (run read-only on 11-12). The next good run would have deleted it.
   - `events.jsonl` records six such deletions, each the previous day's run, on every good run since the first:
     `20261104T061551Z`, `20261105T071500Z`, `20261106T071501Z`, `20261107T071501Z`, `20261108T071501Z`, `20261109T071500Z`.
   - They survive only as hidden B2 versions. They were left alone.
3. **Staging.**
   - Exports were `tee`'d into `/mnt/b2/...`.
   - The b2-mount runs `--vfs-cache-mode writes --cache-dir /cache` (host `/var/cache/b2-mount`, max 2G), so every file was written to local disk before upload.
   - That was 13.75 GB for `propria.index` alone.
4. **Found on the first live run (04:12 UTC).**
   - `rclone rcat` with the scoped key failed: `S3: CreateBucket … 403 AccessDenied: not entitled`.
   - Fixed with `RCLONE_CONFIG_B_NO_CHECK_BUCKET=true`.
   - That run wrote nothing to B2. A listing afterwards showed only `20261110T071555Z/` and `events.jsonl`.

## What changed

- **Credentials.**
  - `SURREAL_USER` is `propria_admin` (env `SURREAL_BACKUP_USER` overrides it).
  - The password is read from the host file, bind-mounted read-only at `/run/secrets/surreal_pass`, on every call.
  - It is passed as `docker exec -e SURREAL_USER -e SURREAL_PASS`, by name only, so it never appears in argv, Coolify or Git.
- **Streaming.**
  - The pipeline is `docker exec … /surreal export … - | tee sum.fifo len.fifo | rclone rcat --s3-chunk-size 64M B:…/<run>/<ns>.<db>.surql`.
  - `rclone` is the host's static `/usr/bin/rclone` v1.74.3, bind-mounted read-only.
  - The B2 key is `/data/probata/secrets/casebible-b2.json` (the scoped key b2-mount uses), mounted read-only.
  - sha256 and bytes are counted in flight from the FIFOs.
- **Verification per file.**
  - The export exits 0, the upload exits 0, and bytes are above 0.
  - `rclone size` equals the in-flight bytes, and `rclone cat | sha256sum` equals the in-flight sha256.
  - Only then is the `.sha256` sidecar written and `exported` logged. Anything else logs `export_failed` with every value.
- **Retention.**
  - Folders come from `rclone lsf --dirs-only`. A name must match `^\d{8}T\d{6}Z$` and is compared as a string with `cutoff = now − BACKUP_RETENTION_DAYS` (same format). The name is never compared with mtime.
  - `RETENTION_MODE=dry-run` (the default) logs `retention_would_delete`; `delete` runs `rclone purge`.
  - Retention runs only after a run with `failed=0`.
- **Events.**
  - `events.jsonl` is still appended through `/mnt/b2` (one small file; S3 has no append).
  - Each line is also printed to the container log. New events: `run_started` and `retention_checked`.

## Commands and results

### Retention selection test (busybox awk, the job's image)

Boundary names were fed into the same `select_expired` function, with `now=20261112T041009Z` and `cutoff=20261013T041009Z`.

| Name                   | Age             | Result  |
| ---------------------- | --------------- | ------- |
| `20261012T041009Z`     | 31 days         | deleted |
| `20261013T040909Z`     | 30 days + 1 min | deleted |
| `20261013T041109Z`     | 30 days − 1 min | kept    |
| `20261014T041009Z`     | 29 days         | kept    |
| `20261110T071555Z`     | —               | kept    |
| `20261111T071500Z`     | —               | kept    |
| `2026111T071500Z`      | malformed       | kept    |
| `20261010T071500Z-old` | malformed       | kept    |
| `events.jsonl`         | not a run       | kept    |
| `19991231T000000Z`     | —               | deleted |

"deleted" in this table means "selected as expired". The test ran with `docker exec -i <old backup container> sh < sel_test.sh` on ovh-files.

### Deploys (Coolify, from `main`)

| Deploy                     | Commit                           | Settings                                      | Outcome                                                                                                                                                                                                                   |
| -------------------------- | -------------------------------- | --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `bmy6nn0lqo8rqvycu2x3htxe` | `94c6b98` (contains `f30262ca8`) | `RUN_ON_START=true`, dry-run                  | Auth worked and namespaces were listed. Every upload failed: 403 on `CreateBucket`, `exported=0 failed=11`. Retention did not run.                                                                                        |
| `tjsszigjibklopcsa3gp4ssc` | `0b827be0e`                      | `RUN_ON_START=true`, dry-run                  | Run `20261112T041825Z`, below                                                                                                                                                                                             |
| `sxoljmyyv1oss7uojejokcb9` | `cb435970a`                      | `RUN_ON_START=false`, `RETENTION_MODE=delete` | Container idle until 07:15 UTC. Env read back: `SURREAL_USER=propria_admin`, `RETENTION_MODE=delete`, `RUN_ON_START=false`, `BACKUP_AT_UTC=07:15`. Mounts read back: the pass file, the B2 key and rclone, all read-only. |

`RUN_ON_START` is set through `coolify app env update uxi5cmgxztxwq3gfbse4drgv RUN_ON_START --value true|false`. Deploys go through `coolify deploy uuid uxi5cmgxztxwq3gfbse4drgv`.

### Live run `20261112T041825Z` (events.jsonl, read from B2)

```
{"at":"2026-11-12T04:18:25Z","level":"info","event":"run_started","detail":"20261112T041825Z user=propria_admin dest=B:salem-data/server-staging/ovh-files/backups/surrealdb/surreal-case"}
{"at":"2026-11-12T05:30:41Z","level":"info","event":"run_completed","detail":"20261112T041825Z exported=20 failed=0"}
{"at":"2026-11-12T05:30:41Z","level":"info","event":"retention_checked","detail":"mode=dry-run cutoff=20261013T053041Z folders=2 expired=0"}
```

- **Contents.**
  - The run took 72 minutes.
  - It holds 20 databases and 20 sidecars: 40 objects, 15,309,156,419 bytes (14.258 GiB), per `rclone size` with the scoped key from the host.
  - Every database `surreal-case` lists (`INFO FOR ROOT` / `INFO FOR NS` as `propria_admin`) is present.
  - The large ones: `propria.index` 13,752,743,900 bytes (`d3a3e703…a4ff4a296`), `probata.docs` 1,108,866,623, `consignatio.intake` 231,441,199, `container_studio.workspace` 140,745,790, `analysis.geo` 48,089,554, `brain.brain_tenant_context` 19,322,250, `intake.context` 5,857,158, `probata_memory.memory` 1,827,994, `brain.brain_system` 193,655, `court_filing_system.documents` 40,489, `propria.platform` 25,162.
  - The other nine are 95-byte empty `geo` databases. They were not there at 04:12, when the failed run listed 11 databases, with no `main` namespace and no `geo` outside `analysis`. About two minutes later they were listed in every namespace.
  - The only activity in between was `USE NS <ns>; INFO FOR NS`, from the job and from this fix's read-only probes. `INFO FOR ROOT` shows the server default database is `geo`, so the listing query most likely creates them; that is inferred, not tested.
  - The 11-10 run had the same 95-byte `*.geo` and `*.main` shells, which the 11-10 cleanup had removed.
  - They were left in place. The job will probably recreate them after any future cleanup.
- **Independent read-back of `container_studio.workspace`** (host rclone, scoped key):
  `rclone cat …/20261112T041825Z/container_studio.workspace.surql | sha256sum`
  gave `f13f05478c9b2a785e1b5d661b070ac6bb92458697dd97366fa0487aaa5e80f9`. This equals the sidecar and the `exported` event.
- **No staging.**
  - `/var/cache/b2-mount` read 156 KB during `container_studio.workspace` (04:19) and `probata.docs` (04:40), and 160 KB at 04:50:4x, just as `propria.index` began. No reading was taken in the middle of the 13.75 GB transfer.
  - The job's `/tmp` held 12–20 KB at those times: two FIFOs and three one-line result files.
  - `export_one` has no code path that writes export bytes to a file. They only flow through `tee` into the FIFOs and `rclone rcat`.
- **Retention.**
  - The dry-run listed two folders, `20261110T071555Z` and `20261112T041825Z`, and selected none.
  - The 11-10 run is kept until its name falls 30 days behind, from 2026-12-10 07:15 UTC.
  - Deletes were enabled after this, in `cb435970a`.

### Count compared with 11-10

- The 11-10 run had 31 files.
- These are gone from `surreal-case` now:
  - `fct.case`, removed 2026-11-10;
  - `chatrag_test.*`;
  - the `*.main` defaults;
  - `court_filing_system.verification_*`;
  - `analysis.brain_*`, moved to the `brain` namespace.
- `docs/receipts/2026-11-10-surreal-case-fct-and-junk-cleanup.md` names `fct`, `chatrag_test`, `verification_20261014` and `analysis.brain`. This fix did not trace the `*.main` removals one by one; they are simply absent from the live `INFO FOR NS`.
- This run's 20 is the full live list: 11 real databases plus the nine `geo` shells.

### Auto-deploy

- The app has no `watch_paths`.
- `coolify app deployments list` shows only the three deploys above since 2026-11-04, despite 16 pushes to `main` between 04:00 and 05:45 UTC on 11-12. So pushes do not redeploy this app.
- A redeploy during a run would kill the run, so do not set auto-deploy without watch paths scoped to `deploy/surreal-intake-backup/**`.

### Still open

- The 07:15 scheduled path has not run yet. Retention deletes (`rclone purge`) first fire around 2026-12-10, and a failure there only logs `retention_delete_failed`.
- The surreal-case container's own bootstrap env still says `SURREAL_USER=fct` (`docker inspect`, 11-12). The job no longer uses it. Its Coolify app env says `propria_admin` (2026-11-10 receipt), so a redeploy of surreal-case would bring the two into line.
- The six runs deleted by the old retention survive only as hidden B2 versions.
- Upload throughput can stall on a single TCP connection to B2, as with the `probata.docs` tail part.
- `events.jsonl` is still written through the `/mnt/b2` mount.

### Upload speed

- `probata.docs` (1.1 GB) took 25 minutes. Its last 64 MiB part crawled on a single TCP connection to B2 (`149.137.130.10:443`, `cwnd` 1–3, about 12% retransmits).
- `propria.index` streamed at about 9 MB/s, measured over 30 seconds. It took 40 minutes in total (04:50:46 to 05:30:37), about 6 of them read-back.
- A download test from the same host ran at about 28 MB/s.
- The slow part was the network path on that one connection, not the job.
