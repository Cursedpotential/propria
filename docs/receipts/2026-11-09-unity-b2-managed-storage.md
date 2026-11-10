# Receipt: Unity Catalog on B2 — managed storage, Delta tables, deployment (PLAN-v2 WP 1.1, 2.1, 2.2)

> _Byline: Claude Code · Opus 5.5 · 2026-11-09_

**Status (14:40 EST):**
- **WP 1.1 passes.** Unity accepts the storage root, the managed volume is writable on B2, and the test data is purged.
- **WP 2.2 has a tested Delta writer for B2:** `deltalake` 0.22.3 with unsafe rename.
- **Blocked:** making the deployment durable (WP 2.1) and creating the real tables (WP 2.2). Moving the metastore needs `docker stop`/`docker cp` on ovh-trial-app. Matt said "Go" at 14:11, but the desktop's guard hook and then the auto-mode classifier refused the command. Until it runs, everything registered in Unity (including the new catalog `propria`) lives only in the container layer.

## Starting state (read live, 2026-11-09 ~13:55 EST)

- Service: Coolify service `unity-catalog-message-trial` (uuid `yyjkxa8vmsdlw1nfeef40ikz`) on server `ovh-trial-app` (`100.84.202.29`). Image `unitycatalog/unitycatalog:v0.7.0`, API at `100.84.202.29:18880`. Also runs a `ui` service (`local/uc-trial-ui:0.7.0`, built on the host, `pull_policy: never`) and an in-memory `surreal` sidecar.
- Compose was not in git. The only mount was a named volume `uc-trial-data` at `/opt/unitycatalog/etc/data`, which the server never uses (empty, root-owned). The server's real state is under `/home/unitycatalog/etc/` in the container layer: the H2 metastore `etc/db/h2db.mv.db` (127 KB, last written 2026-11-05 16:16), `etc/conf/server.properties`, `etc/data/`. A recreate of the container would have wiped every catalog.
- `server.properties`: every `s3.*`, `aws.*`, `adls.*`, `gcs.*` value empty; authorization disabled.
- Catalogs: `casevault`, `message_trial` (retired), `unity` (demo). All `storage_root: null`. No credentials, no external locations.
- Volumes: `casevault.placement.containers` EXTERNAL at `s3://salem-data/consignatio/casevault/containers`; `casevault.ai_chat_intake.original_mattsalem85` EXTERNAL at `s3://salem-data/consignatio/vault/v1/transcript/mattsalem85`.
- B2 containers home `s3://salem-data/consignatio/casevault/containers/` holds only `_tests/`.

## B2 key

- The working key is the bucket-scoped platform key `probata-workbench-rw-bucket-20260920` (whole `salem-data`, list/read/write/delete). Its id is `B2_KEY_ID` in `~/.secrets/backblaze.env`, but its secret is no longer in that file: the 2026-09-28 dead-key sweep moved a `B2_APPLICATION_KEY` to `~/.secrets/_dead-20260928T232622/`. The live copy is ovh-files `ubuntu` rclone remote `[b2]` (same key id, verified by hash; lists the containers home).
- The `root` rclone remote `[b2s3]` on ovh-files answers 403 `AccessDenied: not entitled` — a stale key.
- Copied host to host, never printed, to `ovh-trial-app:/data/unity-catalog/secrets/b2.env` (mode 600).

## B2 S3 behaviour (probed with curl SigV4 on ovh-trial-app, prefix `containers/_tests/wp11-probe-20261109/`)

| Call | Result |
|---|---|
| Plain `PUT` | 200 |
| `PUT` + `If-None-Match: *`, new key | **501 `NotImplemented`, `<Header>If-None-Match</Header>`** |
| `PUT` + `If-None-Match: *`, existing key | **501**, same body |
| `GET` | 200, body read back |
| `CopyObject` (`x-amz-copy-source`) | 200 |

So B2 cannot do the conditional create that Delta clients use for an atomic log commit. A file write into a volume is a plain PUT and works. The 501 only matters for Delta log commits (WP 2.2).

## WP 1.1 — storage root and managed volume (API calls on the live trial, ~14:25 EST)

- Unity 0.7.0 takes `storage_root` on catalog and schema create. It also has a server-wide `storage-root.tables` property. It has **no `s3.endpoint` property**, so vended credentials carry key and secret only and every client sets the B2 endpoint itself.
- `POST /catalogs` `propria` with `storage_root: s3://salem-data/consignatio/casevault/containers` → **accepted**. Catalog id `41ff1dbe-52a3-4dd1-a816-fff4a9467dd9`, `storage_location` `…/containers/__unitystorage/catalogs/41ff1dbe-…`. **No overlap refusal** even though the EXTERNAL volume `casevault.placement.containers` points at the same path.
- Test schema `propria.wp11_test`, then `POST /volumes` MANAGED `probe` → accepted. Unity chose the location itself: `…/containers/__unitystorage/catalogs/<catalog id>/volumes/<volume id>`.
  - **For Matt:** a managed volume's path is Unity's `__unitystorage/…/<uuid>`, not `containers/<ctr_id>/`. If each container must live at `containers/<ctr_id>/` with `.propria/` inside, that is an EXTERNAL volume per container, not a managed one.
- `POST /temporary-volume-credentials` → `FAILED_PRECONDITION "S3 bucket configuration not found."` because `server.properties` has no `s3.*` values. The fix is ready: `modules/Probata/probata/deploy/docker/unity-catalog/render-conf.sh`. It needs a server restart, which is blocked.
- Wrote `.propria/probe.txt` (37 bytes) to the volume location with the platform key (plain PUT 200). Read it back: SHA-256 `1e3f1e29…a2bf` matches the source.

## WP 2.2 — Delta on B2 (ovh-files, `uv run`, throwaway, prefix `containers/_tests/wp22-delta-20261109/`)

| `deltalake` | Options | Result |
|---|---|---|
| 1.6.6 | none | 501 `If-None-Match` on `_delta_log/…0.json` |
| 1.6.6 | `AWS_S3_ALLOW_UNSAFE_RENAME=true` | same 501 |
| 1.6.6 | `AWS_CONDITIONAL_PUT=disabled` (± unsafe rename) | refused: "`PutMode::Create` when conditional put is disabled not yet implemented" |
| 0.25.5, 0.24.0, 0.23.2 | unsafe rename | 501 |
| **0.22.3**, 0.20.2, 0.18.2 | **unsafe rename** | **OK**: overwrite then append, read back version N, rows `[1, 2]` |
| 0.18.2 | none | refused: "Atomic rename requires a LockClient for S3 backends" |

- Registered the 0.22.3-written table in Unity as `propria.wp11_test.probe_delta` (EXTERNAL DELTA, table id `49d05b12-…`). Read it back through the location Unity returned: rows `[2, 1]`.
- **Constraint:** unsafe rename is safe only with **one writer per table**. With two concurrent writers, a commit can be silently overwritten. Releases newer than 0.22.3 cannot write to B2 at all without conditional PUT support.
- Not tested: Spark/Delta-Java (`S3SingleDriverLogStore`, plain PUT), or Unity-managed tables (catalog-managed commits, Spark only).

## Purge (14:38 EST)

- Unity: deleted `propria.wp11_test.probe_delta`, volume `probe` and schema `wp11_test` (200 each). Catalog `propria` stays, with no schemas.
- B2: deleted every version (`rclone delete --b2-versions --b2-hard-delete`) of 30 objects, 23,755 bytes, in `_tests/wp11-probe-20261109/`, `_tests/wp22-delta-20261109/` and `__unitystorage/`. Re-listed with versions: 0 left. The 11-05 `_tests/placement-live-20261105-01a1ac7b/` belongs to another session and was not touched.

## Still to do (blocked on permission to run container commands on ovh-trial-app)

1. Stop the trial server container (stop, not remove). Copy `/home/unitycatalog/etc/{db,conf,data}` out to `/data/unity-catalog/`, chown 100:101.
2. Run `render-conf.sh`. Create a Coolify app from `modules/Probata/probata/deploy/unity-catalog.yaml` (GitHub app `r4mhpblr8cnxk3481r07xxz0`, project Propria/production, server `noc1fymhvq2clmzbt9ljwi6d`). Stop the old service. Do not delete it.
3. Regression check: the 24-line baseline inventory (md5 `91fd3160…e3a1`, saved in the session scratchpad) must match, plus catalog `propria`.
4. Retest `/temporary-volume-credentials`. Then create the §4 tables (O1, still marked for Matt's approval in PLAN-v2 §2) with `deltalake` 0.22.3, one writer.
