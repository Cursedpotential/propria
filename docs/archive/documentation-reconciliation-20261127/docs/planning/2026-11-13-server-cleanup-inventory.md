# Server cleanup inventory (read-only), 2026-11-13

> _Byline: Claude Code · Sonnet (inventory) and Opus 5.5 (review) · 2026-11-13. Nothing was changed by this inventory; actions wait for Matt's decisions. Correction from review: `proffer-worker`'s `http://surreal-case:8000` still works, because `surreal-analysis` carries the Docker alias `surreal-case` (checked from inside the container)._

Hosts: ovh-files 100.91.190.107, ovh-app 100.72.169.40. Coolify also lists ovh-trial-data, ovh-trial-app, ion-control (not inspected; outside brief). Nothing was changed. Numbers come from commands I ran today (du -sxk, df, docker system df, rclone lsf, Coolify API).

## Summary
- Brief correction: `surreal-ziqumophzp4bmqjrkxwm7mwn` is NOT unmanaged. Its labels say `coolify.type=service`, `coolify.resourceName=unity-casevault-message-trial`, project `propria`. It is Coolify service "unity-casevault-message-trial" (status running:unknown), SurrealDB v3.3.4, `start --unauthenticated memory` (in-memory, nothing persisted), created 2026-11-05, started 2026-11-10, no published ports, on its own network `ziqumophzp4bmqjrkxwm7mwn`. It sits beside `reader-ziqumophzp4bmqjrkxwm7mwn` (python:3.12-slim). I found no env of any other container referencing it. Only truly non-Coolify container: `coolify-tailnet-forward` (alpine/socat, ovh-app, 4 weeks, 127.0.0.1:8001 -> 8000, restart unless-stopped). Likely Coolify API access from the host; leave.
- ovh-files `/` is 17% used, but the data disk `/mnt/data` (sdb) is 72% (348G used, 141G free). `/data` is on that disk. `/data/probata/volumes` = 215G, mostly LIVE stores: memsearch-milvus 72G, casebible-pg18 55G, surreal-analysis 35G, devbox 25G, proffer 24G. Large reclaimable item: docker build cache 43.06G (reclaimable), images 12.45G reclaimable.
- ovh-app `/mnt/data` (sdb) 87G used, mostly docker's containerd store (`/mnt/data/containerd` 34.7G, live) plus old leftovers: `/mnt/data/recover-20260801` 4.45G, `_quarantine-bad-docker-copy-20260924` and `_superseded-20260924/containerd.old-20260924` (du did not finish in 25s; `df` leaves about 47G unexplained, which is probably these two, not measured). ovh-app also has docker build cache 15.56G reclaimable and `/root/propria/to_be_deleted` 2.2G + `/root/to_be_deleted` 0.1G.
- Retired products still running on ovh-files: `superindex` (+ worker), `data-weaviate-native-v1`, `weaviate-ui`; on ovh-app: `librechat` is on ovh-files and still carries PORTKEY_* env; `workbench` env still carries PORTKEY_* and IMPORTED_WEAVIATE_URL; `propria-platform-api` (ovh-app) still has WEAVIATE_URL and CS_SUPERINDEX_DSN_FILE env; `legal-workspace` containers (5) still carry AUTHENTIK_* env.
- Dependency bug: `proffer-worker` (running) still has `ANALYSIS_SURREAL_URL=http://surreal-case:8000` plus SURREAL_CASE_* credential file env, and surreal-case is gone (update from parent, and note the DNS name no longer exists). `surreal-analysis` MCP allowed-hosts still lists surreal-case/surreal-docs/surreal-intake names (harmless).
- Coolify apps that cannot rebuild: `workbench` (compose now only at `deploy/_retired/workbench.yaml`) and `family-court-console` (no compose file anywhere in git ls-files). Both exited:unhealthy. `parser-activity-runtime` exited (Exited (1) 2 days ago).
- B2 already holds most earlier cleanup (prefixes below). Several ovh-files paths are symlinks into `/mnt/b2/cleanup-20261111/...` and `/mnt/b2/to-be-deleted/probata` (B2 FUSE, already moved, so they take no local space; they are live links into the bucket).

## Table A: Coolify applications and services (status from API; 47 apps + 9 services)
Healthy apps with their compose present in git are omitted from the problem rows and listed as "leave" at the end. Every Propria-repo app builds from `main`.

| Name | uuid | Status | Problem | Proposed action | Risk | Depends on it |
|---|---|---|---|---|---|---|
| workbench | xjbuo6drbwjfby75lalk8bk7 | exited:unhealthy (ovh-app) | Compose `deploy/workbench.yaml` missing from main; only `deploy/_retired/workbench.yaml`. Env has PORTKEY_BASE_URL/MODEL_ID/ENVIRONMENT set (PROVIDER/API_KEY/CONFIG empty) and IMPORTED_WEAVIATE_URL | Owner decision: delete app (retired compose) or repoint to the live compose | Low if truly replaced; confirm which app now serves the Workbench UI | Portal links, if any |
| family-court-console | sokv65ibdq2y8xdaqmd6p4rq | exited:unhealthy (ovh-files) | Compose `deploy/family-court-console.yaml` not in repo at all; parked on purpose | Delete app (parked, per owner rule) | Low | none found |
| parser-activity-runtime | o11nxvzqwskxrqmtbvup7iet | exited:unhealthy (ovh-files); container "Exited (1) 2 days ago" | Compose exists in repo; crashed | Owner decision: delete, or read logs to see why; I did not read logs | Low/unknown | Intake parse path, unknown |
| superindex | f12skzwshwp85b1k4lbgm0pp | running:unknown, containers up 7h (superindex + superindex-worker) | Retired 2026-11-11; builds from `modules/Consignatio/Intake/backend` `/deploy/superindex.compose.yml`; INTAKE_WEAVIATE_* env set | Stop, then delete app after dependents are cleared | MEDIUM: `propria-platform-api` has `CS_SUPERINDEX_DSN_FILE` / `CS_SUPERINDEX_PREFIXES_JSON`, so something may still read it; confirm | platform-api (ovh-app) |
| data-weaviate-native-v1 | v43tfq25o7i561n4lnc124p2 | running:healthy (ovh-files) | Weaviate retired. Volume `/data/probata/volumes/weaviate-native-v1` 0.1G | Stop then delete | MEDIUM: `proffer-worker` has CONTEXT_SEARCH_WEAVIATE_URL, `platform-api` has CONTEXT_*_WEAVIATE_URL / IMPORTED_WEAVIATE_URL, superindex has INTAKE_WEAVIATE_* | those three |
| weaviate-ui (service) | e12ibkrlfoh3xz64040pehd6 | running:unknown | Retired product UI | Delete with Weaviate | Low | none |
| librechat | lli8dzbvgj4wdwrhx7x0foe0 | running:healthy (ovh-files) | PORTKEY_* env set (6 keys); Portkey retired | Owner decision: remove PORTKEY env / repoint to LiteLLM; leave the app | Low | LibreChat users |
| librechat-mongo | vufosz1huopk0k60d1rucoq5 | running:healthy | Tied to librechat | leave with librechat | | librechat |
| proffer-starter | r1084s1lsm80fsv4ol9ocij0 | running:healthy | `PLATFORM_DEV_AUTH_BYPASS` IS SET (value not read or printed). Dev mode removed 2026-10-31 | Owner decision: delete the env var; check its value first | MEDIUM (security flag) | proffer UI |
| proffer-worker | d24bb9eoo47qtw9eq1xc6u64 | running:healthy | Env points at removed `surreal-case:8000` (ANALYSIS_SURREAL_URL, SURREAL_CASE_*) | Repoint to surreal-analysis, then redeploy | Medium: calls to that URL will fail | proffer flows |
| legal-workspace | gvghzivfmctev8dloetfssnj | running:unknown (5 containers) | AUTHENTIK_* env on api/web/gateway/office/renderer; Authentik retired | Owner said legal workdesk store is known broken, ignore; AUTHENTIK env is cleanup only | Low | portal |
| keycloak | oormkofhbsd8itzhevjdwlqs | running:unknown | Not retired; listed because auth stack is in flux | leave | | |
| casebible-pg | oli1nf8wmj5atb9o7oylj4um | running:healthy | `/data/probata/volumes/casebible-pg18/18` 55.2G. Superindex `si` schema retired, but the DB may hold other Case Bible data | Owner decision; do not touch without confirming `si` already archived (`b2:salem-data/server-archives/casebible-pg-si` exists) | HIGH | casebible-inventory-refresh, lake-reader |
| casebible-n8n (service) | ddjgrmys36d9n8xwcwj0mml2 | running:unknown; sandbox-certs container exited(0) | N8N_TRUSTED_AUTHENTIK_USERS env | leave | | |
| unity-casevault-message-trial (service) | ziqumophzp4bmqjrkxwm7mwn | running:unknown (ovh-files) | Name says "trial"; in-memory unauthenticated SurrealDB 3.3.4, no ports, unreferenced | Owner decision: delete the service | Low (memory-only, nothing persists) | none found |
| unity-real-message-trial (service) | dio6yjahkyx3bro0b3p6quim | exited (ovh-trial-app) | Trial leftover | Delete | Low | none |
| unity-catalog-message-trial (service) | yyjkxa8vmsdlw1nfeef40ikz | running:unknown (ovh-trial-app) | Trial | Owner decision | Low | none |
| crewai-semantica-trial (service) | sgt5xivnxeqv7qamoasf4xgq | running:healthy (ovh-trial-app) | Trial | Owner decision | Low | none |
| propria-filestash-preview (service) | rde5k1xdda3q5fb73o8r9if5 | running:unknown (ovh-app); container up 4 weeks, image eb4cc83cc8d0 | Preview | Owner decision | Low | none |
| devbox | pd3xc78ahqkfswq12bpfqgy1 | running:unknown | Dev environment, volume 25.5G (home 24.6G, root 0.87G) | Leave; its volume is flagged in Table C | | |
| temporal-stack | llv5zt8phx1xf4devwqugk3y | running:unknown (containers Up 3 days) | status unknown only | leave | | temporal archive sync |
| oauth2-proxy, tool-gateway, legal-workspace, keycloak | | running:unknown | status "unknown" only (no healthcheck) | leave | | |

Leave (running:healthy, compose present in git unless noted): b2-mount-ovh-app vhizdxjyuz7xyymhie6ctrcv, b2-mount-ovh-files ybdjfyxsxxbjo2f9rl1gpnhe, brain gqvp41flx6eri9ltcvdbu32o, contextforge-docs zaykmh4yvtvivwpkxbjs6cde, coolify-mcp oyzznioap03u34xz125l90oq (repo propria-plugins), data-pg-files w10gg3an43jvry4y79n6sxi1, dragonfly 9ht86t1lm2alhnvoxuvrw8tg, duckdb-elt 6xjiaoeqy5czdag6dkltdixr, dwarich qydeoikhl57nxtqyepn05gyz, exec-contextforge k272znxpa4gh6drmolut723w, infisical sp2ueak6dpul09ao8ul5k2z4, intake-engine dbae59tufgs5zqvb7ym9fozk, litellm-db md5fh5vfqfpcthdqkibbskv3, llm-probe c26fveiswdhb77b6dpd7zgdp, llm-probe-ui z5rjgzn1agph1qo2jm55tr40, memsearch-mcp a09j5j6tu7tt2tjrlfkw0gne (repo memsearch), memsearch-milvus d725i1io2o1dwlfjdz09lo87, openlist pn6t3nsdrhnxnueuwe7756g5, probata-tool-runtime e1mshujml6bv8ldtoe8n7je0, propria-docstore ywo2qvc5catoa79zgdur5o2j, propria-platform-api rz41wqhpjfh1rj796ixvjhfs, propria-portal tvnv932wjspjd6xj8uvb2r0f, propria-tool-runner bd12dh0rta210otkr98xlxuv, superset 6suoz2rkelaqsuaqydojxyem, surreal-analysis nosb3vihzf4rmqlkpasidifo (v4.0.1), surreal-intake-backup uxi5cmgxztxwq3gfbse4drgv (now backs up surreal-analysis), temporal-archive-sync xhrrt0ntb9c73bjallqxepei, unity-catalog qf6nxovmoarcrxaytbxykhk5, vault-v1-mount-ovh-app bw29n3jnopmtwosz7iqcduzm, litellm-model-gateway (service) rikoni2ph5wcyv4zfedj0yve, casebible-inventory-refresh (service) 5kwlmmqairdvimt0f6j8omqr.
All compose paths checked against `git ls-files`: only `workbench` and `family-court-console` are missing. Coolify databases list: not printed in my run (no DB rows output; the /databases call returned an empty set).

## Table B: containers not Coolify-managed
| Container | Host | What | Proposed action | Risk | Depends on it |
|---|---|---|---|---|---|
| coolify-tailnet-forward | ovh-app | alpine/socat, 127.0.0.1:8001 -> 8000, created 2026-09-23, up 4 weeks, restart unless-stopped | leave (it appears to be how the host reaches the Coolify API over the tailnet; not confirmed) | Medium if removed | Coolify access |
| (none on ovh-files) | ovh-files | every container has a coolify label, including `surreal-ziqumophzp4bmqjrkxwm7mwn` | | | |
Also on ovh-files: `sandbox-certs-ddjgrmys36d9n8xwcwj0mml2` exited (0) 33h ago (normal init container); `parser-activity-runtime` exited (1).

## Table C: server disk
df: ovh-files `/` 193G, 32G used; `/mnt/data` (also `/data`, docker data root metadata) 492G, 348G used, 141G free (72%). ovh-app `/` 50G, 24G used; `/mnt/data` 246G, 87G used, 147G free (38%). Docker system df: ovh-files images 53 (80.37G, 12.45G reclaimable), volumes 24 (1.958G, 717MB reclaimable), build cache 432 (49.51G, 43.06G reclaimable), 3 dangling images, 17 dangling volumes. ovh-app images 35 (34.66G, 1.214G reclaimable), volumes 7 (674.8MB, 0 reclaimable), build cache 252 (15.59G, 15.56G reclaimable).
Mounted FUSE (not scanned): ovh-files /srv/openlist, /mnt/b2 = `b2:salem-data/server-staging/ovh-files`; ovh-app /mnt/b2, /mnt/b2-casevault, /mnt/b2-vault-v1, /srv/openlist.

B2 prefixes found with `rclone lsf` (shallow): `cleanup-archive/{ovh-app-20261111, ovh-files-20261017, ovh-files-20261104, ovh-files-20261112, ovh-files-20261113}`, `server-archives/{authentik-final-20261112T155213Z, casebible-pg-si, ovh-app, ovh-files}`, `server-staging/ovh-files/{archive-move-20261112, backups, cleanup-20261111, cleanup-20261113, integrity-20261112, inventory-20261111}`, `superindex/{_backup/20261109, _migration}`. `b2:salem-data/to-be-deleted` and `b2:salem-data/backups` list EMPTY, yet ovh-files symlinks `/data/probata/to_be_deleted -> /mnt/b2/to-be-deleted/probata` and `/data/backups -> /mnt/b2/backups/root`; those resolve through the staging mount (`server-staging/ovh-files/...`), so the real prefix is `server-staging/ovh-files/backups`. I did not verify the `to-be-deleted` target.

| Path | Host | Size | Files | In B2? | Proposed action | Why |
|---|---|---|---|---|---|---|
| /data/consignatio/volumes/superindex | ovh-files | 5.77G | 25,645 | PARTIAL: `b2:salem-data/superindex/_backup/20261109` holds 2 objects, 4.657 GiB (files dropped-views.sql, si-vectors-messages.dump); not a full copy of 25k files | Verify, then move to B2 `cleanup-archive/ovh-files-<date>/data/consignatio/volumes/superindex` and remove after the superindex app is stopped | Retired store; running superindex container uses it |
| /data/consignatio/lake-publish-20261004 | ovh-files | 3.16G | 322 | NO matching prefix found (`consignatio/lake` listing was empty; `consignatio/` has casevault, classification, content, copies, files, files_r2, integrity, media_faces, repo_archive_manifest) | Move to B2 verified, then remove; contains a 29.9MB binary `casebible-lake-publish` and logs | Dated run output |
| /data/consignatio/inventory-refresh-20261006 | ovh-files | 0.02G | 1,887 | NO (b2 has `server-staging/ovh-files/inventory-20261111`, a different job) | Move to B2 then remove | Run output |
| /data/consignatio/search-tools | ovh-files | ~0 | 4 | NO | Move or delete (60 KB) | Tiny |
| /data/consignatio/volumes/surreal-intake | ovh-files | 0.22G | 48 | unknown | Leave: surreal-intake-backup uses it (now backs up surreal-analysis) | Check with owner |
| /data/probata/volumes/proffer/derive-scratch | ovh-files | 10.50G (ai-native-source-transport-20261005-run01 9.65G) | 86,612 | NO check made | Move to B2 verified then remove | Run output scratch from 2026-10-05 |
| /data/probata/volumes/proffer/source-objects | ovh-files | 12.78G | 796 | not checked | Owner decision | Possibly live originals; "servers hold nothing" |
| /data/probata/volumes/proffer/{parser-bundles 0.76G, normalized-bundles 0.24G, to_be_deleted 0.03G, historical-processing-20261030, inflight, quarantine} | ovh-files | ~1.0G listed | 811+1,506+455 | not checked | Move to B2 verified, then remove (to_be_deleted and quarantine especially) | Owner rule: quarantine/to_be_deleted off servers |
| /data/probata/volumes/devbox (home 24.6G, root 0.87G, ~15 operator-repair-*.tar/py files) | ovh-files | 25.6G | 674,452 + 13,322 | `server-archives/ovh-files/devbox-rescued/<timestamps>` exists (earlier rescues); current home not verified | Owner decision; home holds ComfyUI-Colab-Pro, Desktop, Documents, Downloads, Music | Looks like a user home, 674k files |
| /data/probata/exchange | ovh-files | 0.68G (docstore-worker 0.29G, ai-scoped-retrieval-20261007-750eecb1 0.22G, spacedrive-src 0.10G, spacedrive-gate 0.06G) | 21,831 | no | Move to B2 then remove | Dated run output/test material |
| /data/probata/*.tar and *.js/*.py/*.tsx proof files (about 45 files) | ovh-files | ~0.01G | ~45 | no | Move to B2 then remove | One-off proof artifacts from Oct 2026 |
| /data/probata/config | ovh-files | 0.12G | 348 | no | Leave (mounted config; AGENTS.md says config lives at /data/probata/config/<app>/) | Live |
| /data/propria/build (116MB) and /data/propria/releases (22MB: docstore-0.8.1, r7-payload, _backup empty, docstore-0.9.0 empty) | ovh-files | 0.14G | 2,946 | no | Old release dir docstore-0.8.1 and r7-payload: move to B2 then remove; keep build/docstore-0.9.0 (running version 0.9.0) | Rollback copy |
| /data/propria/audits, receipts | ovh-files | 0.01G | ~18 | no | Move to B2 then remove | Receipts belong in repo |
| /data/milvus | ovh-files | 0.37G | n/a | n/a | Leave | |
| /data/probata/volumes/{memsearch-milvus 72.2G, casebible-pg18 55.2G, surreal-analysis 34.7G, pgdata 1.5G, librechat 0.9G, docstore-worker 0.5G, openlist 0.2G} | ovh-files | 165G | n/a | n/a (live DBs; backups exist under `server-staging/ovh-files/backups/{consignatio,surrealdb,temporal-archive}`) | Leave | Live stores |
| /data/probata/volumes/weaviate-native-v1 | ovh-files | 0.1G | n/a | n/a | Delete with app after export check | Retired |
| Symlinks `/data/agno`, `/data/probata/{validation,tools,source-preview-*}`, `/data/probata/volumes/{alloy,analysis-receipts,cloudbeaver,dbgate,intake-verify,nocodb,openobserve,pgadmin,photoprism,superindex-proof-20261004,timeline-mvp,u15-importer-20261024}` | ovh-files | 0 local (already in `server-staging/ovh-files/cleanup-20261111`, verified present at prefix level only) | n/a | YES | Leave; `source-preview-go-cache -> /root/propria/to_be_deleted/20261014-storage-relief/source-preview-go-cache` points to a LOCAL path on ovh-app? No: it is a local path on ovh-files, not checked | The symlinks keep the originals reachable through the FUSE mount |
| docker build cache | ovh-files | 43.06G reclaimable | 432 entries | n/a derived | Prune (derived) | Rebuildable |
| docker unused images (reclaimable) | ovh-files | 12.45G | 3 dangling | n/a derived | Prune dangling/unused after owner OK | Derived |
| /mnt/data/containerd and /mnt/data/docker | ovh-files | docker 3.99G (volumes 2.0G, plugins 1.05G, containers 0.77G); containerd du hit the timeout | n/a | n/a | Leave | Docker store |
| /mnt/data/dawarich | ovh-files | 0.16G | n/a | no | Owner decision: dawarich app runs from /data/probata/volumes/dawarich (0.0G); this outside copy is probably the old data | Odd location |
| /data/probata/to_be_deleted | ovh-app | 4.93G (du 5,153,588 KB) | n/a | symlink name exists on ovh-files into B2; ovh-app copy NOT matched | Move to B2 `cleanup-archive/ovh-app-<date>/data/probata/to_be_deleted`, verify, remove | Owner rule |
| /data/probata/config | ovh-app | 5.87G (6,150,500 KB) | n/a | no | Owner decision (live config mounts, but 5.9G is large; inspect subdirs) | Not inspected |
| /data/probata/{acceptance 0.7G, volumes 0.5G, backups 0.1G, validation, portal-*-20261011-v* dirs, casework-context-20261021} | ovh-app | ~1.4G | n/a | no check | Move to B2 then remove (acceptance, backups, portal-*-v*, validation) | Dated test/run output |
| /root/propria/to_be_deleted (container-retirement-20261015) | ovh-app | 2.10G (2,196,184 KB) | n/a | no | Move to B2 then remove | Quarantine |
| /root/to_be_deleted/platform-workspace-mistake-20260826 | ovh-app | 0.10G | n/a | no | Move to B2 then remove | Quarantine |
| /root misc (docker-before-pool-change.txt, iptables-backup-*.rules, ip6tables-backup-*, propria-public-portal.yaml.bak-20260928-familycourt, progress-board-backup-20260928-family-court, tailscale-serve-before-device-cap-20260921.json, seal-finish.*) | ovh-app | <0.1G | ~20 | no | Move to B2 then remove | Rollback files; owner rule |
| /data/dashboards/{homepage.bak-20260914T214133, progress-board.retired-family-court-preview-20260928, to_be_deleted} | ovh-app | ~0.0G (0.2G dashboards total; progress-board 0.2G) | n/a | no | Move to B2 then remove | Backups |
| /mnt/data/recover-20260801 | ovh-app | 4.45G (4,666,052 KB) | 170,990 (find at du2 run) | not found | Move to B2 verified, then remove | Recovery copy of agno/coolify/docker from 2026-08-01 |
| /mnt/data/_quarantine-bad-docker-copy-20260924 | ovh-app | NOT MEASURED (du timed out); inferred from df up to ~47G combined with next row | | no | Move to B2 (size first) or delete as derived (bad docker copy); owner decision | Quarantine by name |
| /mnt/data/_superseded-20260924/containerd.old-20260924 | ovh-app | NOT MEASURED | | no | same | Old containerd store |
| /mnt/data/containerd (live) | ovh-app | 34.7G | n/a | n/a | Leave | Live docker store |
| docker build cache | ovh-app | 15.56G reclaimable | 252 | n/a derived | Prune (derived) | Rebuildable |
| /var/log | ovh-app | 0.6G | | n/a | Leave | |

## Totals (measured only)
- GB to move to B2 (verified, then remove from server):
  - ovh-files: 5.77 (superindex) + 3.16 (lake-publish) + 0.02 + 10.50 (derive-scratch) + ~1.0 (proffer bundles/quarantine) + 0.68 (exchange) + ~0.04 (propria releases/audits) = about 21.2 GB, plus devbox home 25.6 GB and source-objects 12.8 GB only if the owner agrees (not counted).
  - ovh-app: 4.93 + 2.10 + 0.10 + 4.45 + ~1.4 = about 13.0 GB, plus up to ~47 GB (the two unmeasured `/mnt/data` quarantine dirs) once measured.
- GB freed: ovh-files about 21.2 GB from moves + 43.06 GB build cache + 12.45 GB unused images + 0.72 GB volumes = about 77 GB. ovh-app about 13.0 GB moves + 15.56 GB build cache + 1.2 GB images = about 30 GB, up to ~77 GB with the two unmeasured quarantine dirs.

## Risky or unclear
- `unity-casevault-message-trial` is a Coolify service, not an orphan (brief premise corrected).
- Superindex deletion: `propria-platform-api` still has `CS_SUPERINDEX_DSN_FILE` / prefix env; and Weaviate env remains in platform-api, proffer-worker and superindex. Stop-before-delete may break those paths; I did not test them.
- `proffer-worker` still points at the removed surreal-case host.
- `PLATFORM_DEV_AUTH_BYPASS` is present on proffer-starter; value not read.
- `/data/consignatio/volumes/superindex` B2 backup is 2 objects (4.657 GiB) and not obviously the same bytes; verify by checksum before removal.
- Several B2 prefix checks were shallow listings only; no `rclone check`/size on large prefixes (cost and time), so "yes" means a matching prefix exists, not that the content was compared. Dated source-to-destination sizes still need a dry run before any move.

## Could not check
- ovh-app `/mnt/data/_quarantine-bad-docker-copy-20260924` and `_superseded-20260924` sizes (du timeouts; a background du was still running when I wrote this).
- ovh-files `/mnt/data/containerd` size and `/data/probata/volumes/proffer/source-objects` contents.
- ovh-app `/data/probata/config` internals (5.87G).
- ovh-trial-data, ovh-trial-app, ion-control hosts (not in brief).
- Logs for parser-activity-runtime and why it exited.
- Coolify /databases returned no standalone databases in my output; not independently confirmed.
