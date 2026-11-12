# HANDOFF: propria-5c (cloud session session_01Y32DFrrZ2sH9njyd2GoCwz), 2026-11-04

Current branch: claude/charming-keller-5cs88s (PR #49), BEING RETIRED (see Priority 0).
Apps deploying from that branch today: workbench, superindex, platform-api, proffer-worker, proffer-starter,
duckdb-elt, tool-gateway, devbox, openobserve, alloy-ovh-app, b2-mount-ovh-files, b2-mount-ovh-app,
surreal-intake-backup.

## PRIORITY 0: everything deploys from main (owner, 2026-11-04)
Owner: "Everything always gets deployed off Main... Stop deploying from other goddamn branches."
1. Save as a standing rule (memory + AGENTS.md): all Coolify apps deploy from main; all sessions commit to main.
   No feature branches, no branch deploys, no worktrees. [memory: done 2026-11-04; AGENTS.md: pending]
2. Hold conflicting deploys first: tell the SuperIndex chat to hold its casebible-pg redeploy until the merge is done.
   [done 2026-11-04]
3. Merge PR #49 into main. First bring the branch up to date with main, which has the digest-plan chat's commits
   (Docstore worker_sync.py, server_archive_manifest, temporal-archive-sync, glossary, Consignatio LOG).
   As of writing: branch 108 ahead / 98 behind origin/main.
   About 59 CI failures were already failing on main before this work; confirm the failing set matches main's
   before merging.
4. Repoint all 13 apps above to main and redeploy each from main. Use tinker on the Coolify host:
   $a->git_branch='main'; $a->save(); queue_application_deployment(...). Verify each is healthy.
5. Tell the digest-plan chat, the SuperIndex chat and dot (Codex): commit to main only, pull before push,
   no branches or worktrees.
6. Close PR #49 and delete the branch once everything runs from main.

## Owner rules set today
- Delete means delete: verify not live, then delete. Never quarantine things the owner said to remove.
- No archives, snapshots, rescued or recovery copies on servers. They go to the B2 bucket, then off the server.
- Sealing = an immutable object in the bucket, never a server copy.
- Secrets in chat are fine; rotate only if they reach GitHub.
- Nothing outside Coolify.
- Plan, ask, approve before building.
- Deploy from main only.
- Drop worktrees (later task).

## Done today
- Disk: ovh-app 95% -> 54% used. ovh-files /data has 183 GB free, root disk 20%. ion-control 5%.
- Deleted:
  - the 53 GB /data._superseded-20260926 folder;
  - OpenCode and FileFlows (Coolify apps and volumes);
  - Immich data, test_data, neo4j_data, the October recovery copies, .review_hold;
  - about 70 devbox wb-* test folders and pivot-workspace;
  - 5 test PostgreSQL containers, portal-editor, searxng, attu.
  searxng was removed from the n8n service compose via tinker; attu from memsearch-milvus.yaml (f9b7654).
- Tool-gateway seal store (14 GB) deleted. 744 copies already had their originals in B2; the other 13 went to
  server-archives/ovh-app/tool-gateway-seal-not-in-b2.
- Surreal cutover archive (14 GB) uploaded and verified to server-archives/ovh-files/, then deleted.
- b2-mount: Coolify app on both servers. /mnt/b2 = salem-data/server-staging/<host>, scoped key, 2 GB
  self-evicting cache, verified with a real write, read and delete. Commits 60d63d2, 0da951d.
- Five host rclone systemd mounts on ovh-files removed (b2-storage, object-storage, immich-b2,
  casebible-sorted, b2-readonly). Two of them used the full-access key b2native-full.
  /srv/openlist kept (superindex, superindex-worker and intake-engine use it).
- Five ovh-files folders are now symlinks into /mnt/b2 (writes verified to land in B2):
  - /data/probata/backups -> /mnt/b2/backups/probata
  - /data/backups -> /mnt/b2/backups/root
  - /data/probata/_quarantine -> /mnt/b2/quarantine/probata
  - /data/probata/to_be_deleted -> /mnt/b2/to-be-deleted/probata
  - /data/probata/volumes/to_be_deleted -> /mnt/b2/to-be-deleted/volumes
- Seal code ripped out of the tool gateway (0ca1b51, deployed). It hashes while streaming and keeps a pinned
  b2://...?versionId reference; tools get a short-lived scratch copy. The Proffer worker's own local
  retained-object store is unchanged (deferred to Container Studio P6).
- Observability:
  - OpenObserve plus Alloy collectors on both hosts, labelled by stack, part and host (14305cb, 1108564, 5f99a8c);
    containerd socket and cgroup: host added.
  - Host journal logs; one log stream per host (logs_ovh_files, logs_ovh_app); 30-day retention.
  - Journals capped at 500 MB on all three servers.
  - n8n stack-status workflow every 30 minutes (d408ca2, 3ecaeae). Coolify read-only token id 10;
    OpenObserve user n8n-ingest. Credentials were imported into n8n.
  - Dashboards "Stacks" and "Stack detail" built and published (a5a9780, both HTTP 200). Generator and publish
    script in deploy/observability/dashboards, copy on ovh-files at /opt/propria-dashboards.
- Workbench: P1 (one Sources screen) deployed; B2 root at the bucket root.
- /sources browse fix (4f5c22d), deployed and healthy.
- devbox Dockerfile slimmed (9c8cb76) and DuckDB 2.0 pinned (1f8e207). OpenCode and FileFlows composes removed.
- surreal-intake-backup Coolify app created (acc7a36), replacing the host backup timer.

## In flight: check first
1. Devbox lean rebuild, deployment pu3jwa31o1dlhyqsu0y4d2rk. Afterwards, delete the old 24 GB image and clean
   ~/.cache in the devbox home. Devbox home volume is 40 GB: work 7.6 GB, .cache 3.4 GB, jev-eval 2.1 GB.
2. 19 GB devbox-rescued upload to server-archives/ovh-files/devbox-rescued, running as /root/archive-push.sh
   on ovh-files (log /root/archive-push.log). It deletes the local copy after verifying, then deletes
   /root/propria/to_be_deleted.
3. surreal-intake-backup (app uxi5cmgxztxwq3gfbse4drgv, deployment zedwhapoyaoacjne5orqrakr, RUN_ON_START=true).
   FIRST RUN FAILED: there is no surreal-intake container any more (container_selection_failed matches=0).
   Intake data now lives in the shared hosted SurrealDB, container surreal-case (surrealdb/surrealdb:v3.3.4, root
   users root / intake_root / fct). Its namespaces: analysis, consignatio, court_filing_system, fct, intake, main,
   probata, probata_memory, plus four restore_drill_*_20260912 test namespaces. The surreal-case image has no
   shell, so docker exec only runs /surreal. Rework the backup to export from surreal-case (every real
   namespace/database, skip restore_drill_*) and drop the label lookup.
   The old host unit consignatio-surreal-intake-backup has been failing since at least 11/03 (status
   226/NAMESPACE: missing ReadWritePaths dir), so the Intake data has had NO working backup.
   Once the first export is in /mnt/b2/backups/consignatio/surreal-intake and its SHA matches:
   - disable and remove the host units consignatio-surreal-intake-backup.{service,timer};
   - delete /opt/consignatio/surreal-intake-backup/;
   - set RUN_ON_START=false;
   - repoint /data/consignatio/backups (the openlist container mounts it).
4. Dashboards: open them in the OpenObserve UI. to_timestamp_micros was verified working via the search API.
   Still check that clicking a stack opens Stack detail, and that the $stack variable and the PromQL CPU and memory
   panels render. Fix and republish with /opt/propria-dashboards/publish.sh.

## Coordination state (other agents)
Messaging:
- Cloud to local: mcp__claude-code-remote__send_message(session_id). The owner granted the trusted-device
  approval; it's permanent.
- Local to cloud: SendMessage to the NAME "propria-5c". Session IDs fail with "not found".
- Local session IDs change when a chat reconnects; re-list with list_sessions(mine=true).

Digest-plan chat ("Propria/SurrealDB knowledge digest plan", session_01Y32DFrT1vnWEsyh2amZXWQ, local):
- Lane: Docstore (scripts/docstore/worker_sync.py), dev-environment tools (ccc, sq.py, the Docstore client CLI)
  and Temporal archive-sync. Commits to main. Docstore deploys from main on its 08:15 UTC nightly.
- Agreed:
  - no host rclone mounts; staging only on /mnt/b2/<purpose>;
  - check with propria-5c before touching deploy/, engine/acquisition, toolgateway, deploy/b2-mount,
    deploy/observability or deploy/docker/devbox;
  - devbox/home/rescued is untouched.
- Told to move temporal-archive-sync into Coolify using the surreal-intake-backup pattern
  (deploy/temporal/archive-sync/, folder is theirs), removing the host timer after the first verified run.
- docstore.yaml change (git-sync design option A) is fine once the owner picks an option; tell propria-5c first.
- Its archive: salem-data/cleanup-archive/ovh-files-20261104 (23 GB, cataloged in si.si_server_archive_manifest).
  Leave it there.
- Told: folder repointing is done (/data/consignatio/backups pending the backup-job switch).
- Relays dot's messages both ways.
- Reported: sq.py fix (fb6f69f68); Docstore CLI full sync fails on an ADR projection response over the gateway's
  1 MiB limit; git-sync design at docs/planning/docstore-git-sync-20261104/DESIGN.md (ff698d02d).

SuperIndex chat ("Restore SuperIndex case search", session_01Y32DFrgazofe7G97px5Scc, local,
worktree .claude/worktrees/superindex-repair-7d4c2c):
- Lane: casebible-pg and the si schema (including si_server_archive_manifest); casebible/tools/si_* and
  server_archive_manifest*; Consignatio LOG.md and URGENT-TODO.md; the case-bible and superindex plugins.
- Next:
  - zero-copy marking, with input read back from B2 via /mnt/b2;
  - retire pg_duckdb: drop the extension, remove it from the preload in deploy/casebible-pg.yaml, redeploy
    casebible-pg (a few seconds down; n8n's database lives there).
  Both approved by propria-5c, but it must say so before redeploying: the Workbench, Superindex and platform-api
  read casebible-pg.
- Now: told to HOLD the casebible-pg redeploy until the merge to main is done, and to commit to main only.
- Shared area: the digest-plan chat writes server_archive_manifest and Consignatio LOG.md in its area; they were
  told to coordinate directly.

dot, the Codex agent (dot-coordination-relay, coordinator added by the owner, runs on Codex):
- No direct channel; relayed word for word through the digest-plan chat.
- Asked for a read-only check: identity, objective, status, blockers, tasks it could take.
- Sent by propria-5c: identity, branch, status, what's in flight, next steps, blockers, owned paths, and three
  offered tasks:
  (1) an inventory of services running outside Coolify;
  (2) an audit of Dockerfile download links that fetch "latest";
  (3) a checklist of the owner's rules.
- No reply from dot yet; it hasn't started any task.
- To do: send dot the main-only rule (Priority 0), relayed through the digest-plan chat.

Codex PR reviewer on #49 (separate from dot): 10 open findings, all in the old intake-marks code, to be absorbed
into the Container Studio plan:
 1. container_catalog.py:57          marks and pins written to SurrealDB, not PostgreSQL
 2. package_process.py:174           member list exceeds Temporal's payload limit
 3. intake-source-package.tsx:175    search ignores the next-page cursor
 4. container_activities.py:107      archive lookup ignores listing continuation
 5. container_activities.py:454      spool file name collides between concurrent workflows
 6. intake_containers.py:35          Dev-mode blockers still present
 7. intake_containers.py:58          relay layer instead of one backend
 8. container_catalog.py:348         duplicate archive entries overwrite each other
 9. container_catalog.py:501         delete guard misses parent folders
10. packageprocess/detect.go:85      SBV accepts a format on filename alone
Fixed: intake-source-package.tsx:99 (/sources navigation) in 4f5c22d.
Codex and CodeRabbit sometimes skip reviews for lack of quota or credits; that's not actionable.

## Next (owner-approved)
- Dashboard red/green test: stop one test part, watch its stack turn red, restart it, watch it go green.
- Remove the 3 glances services: nbfudtnxm0vnhxle5emupm8z, ltunvwojshzjxrk1uhmry3l2, ushia8mhyy5hehtpetskluvu.
- Home-page plan: fold the gethomepage portal (4 containers) into a Workbench home with stack tiles. Tailnet
  access has no auth; public access goes through Authentik.
- Container Studio plan (absorbs the 10 Codex findings).
- UI and surface integration. The SuperIndex code belongs to the SuperIndex chat.

## Live findings to raise
- LiteLLM (litellm-model-gateway, ovh-app): 1,434 error lines in 15 minutes.
- propria-docstore is running:unhealthy (digest-plan chat's lane).
- Unhealthy in Coolify: probata-tool-runtime; surreal-docs (exited); temporal-workers-consolidated
  (exited, likely retired).

## Owner decisions still open
- Delete the full-access b2native-full key from /root/.config/rclone/rclone.conf on ovh-files?
- Merge the two PostgreSQL databases (probata-db and casebible-pg)?
- 52 GB si_bucket_objects plus the dated si_*_2026091x snapshot tables (SuperIndex chat's lane).
- Move the remaining host services into Coolify: rclone-openlist, temporal-archive-sync (digest-plan chat's lane),
  coolify-tailnet-forward, and the KASM user rclone mount at /home/kasm-user/files.

## Gotchas
- Coolify MCP is flaky. Use tinker on ion-control:
  ssh debian@100.98.98.38, then sudo docker exec -i coolify php artisan tinker, then queue_application_deployment(...).
- The Coolify API masks secrets. Never PATCH a compose read back through the MCP.
- Copy scripts to servers with scp. Piping through "tr > file && nohup" produced empty files. Detach with setsid -f.
- Alloy needs cgroup: host and the containerd socket for per-container metrics on Docker 29.
- Shell quoting through PowerShell to ssh breaks easily: write a script file and pipe it with Get-Content -Raw.

## STATUS 2026-11-04 07:35Z (Priority 0 done)
- PR 49 squash-merged to main as 492ffe2d. All 13 apps build from main and are redeployed. Branch claude/charming-keller-5cs88s deleted.
- SuperIndex chat: CLEARED to pull main, commit deploy/casebible-pg.yaml (pg_duckdb retirement) to main, then redeploy casebible-pg. The direct message failed (session inactive), so this note is the go-ahead.
- surreal-intake-backup (uxi5cmgxztxwq3gfbse4drgv) now exports every surreal-case db (skips restore_drill_*) to
  /mnt/b2/backups/surrealdb/surreal-case/<UTC>/. First run 20261104T061551Z: exported=16 failed=0, sha256 readback passed.
  consignatio.intake.surql 231,441,199 B, sha256 b135381a…4fe7. RUN_ON_START=false. Daily 08:15Z. No restore drill yet.
- Old host units consignatio-surreal-intake-backup.{service,timer} and /opt/consignatio/surreal-intake-backup are deleted (ovh-files).
- Open owner decisions:
  - devbox installs memsearch/cocoindex-code from PyPI. The forks are the private repos Cursedpotential/memsearch and Cursedpotential/cocoindex-code; the fix needs a read-only token as a Coolify build secret.
  - coolify-mcp still builds from propria-plugins branch codex/coolify-read-20261018.
