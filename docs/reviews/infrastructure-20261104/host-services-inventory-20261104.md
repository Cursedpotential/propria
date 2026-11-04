# Host services outside Coolify
Observed 2026-11-04 05:45–05:53 UTC. Read-only SSH through Cursed-WS; no services, containers, schedules, firewall rules, or deployments changed.

## Update: backup repair verified at 06:48 UTC
- Replacement container 419eae57ec6f was created at 06:15:50 UTC and is running/healthy.
- Run 20261104T061551Z logged completion at 06:19:55 UTC: exported=16, failed=0.
- Independent read-only verification from /mnt/b2/backups/surrealdb/surreal-case/20261104T061551Z completed at 06:48:05 UTC: all 16 .surql files match their SHA-256 sidecars, totaling 1,352,773,937 bytes.
- This establishes mounted-file readback, not an independent direct B2 API durability check or a restore test. A fresh rclone exec had no remote configuration, while the host rclone config was permission denied; no credential or permission workaround was used.
- Old host service and timer now return LoadState=not-found, ActiveState=inactive.
- The backup-gap statements below describe the earlier 05:45–05:53 snapshot and are superseded by this update.

## Important findings
1. Intake backup repair now has a successful 16-export run and independent mounted-file hash verification as of 06:48:05 UTC. Direct B2 API durability and a restore test remain unverified. The earlier failed run is retained below as dated history.
2. rclone-openlist is a live dependency, not dead legacy infrastructure: SuperIndex API and worker mount /srv/openlist read-only; intake-engine mounts it read-write.
3. One unmanaged application container was found on ovh-app: coolify-tailnet-forward.

## Destination and ownership map
Destinations remain proposals except the Intake backup row, whose later verified state is explicitly dated.

| Host | Observed component | Current state and dependency | Proposed destination / disposition |
|---|---|---|---|
| ovh-app | coolify-tailnet-forward, alpine/socat | Running; no coolify.managed label or Compose provenance. 127.0.0.1:8001 -> container :8000 -> 100.98.98.38:8000. Restart unless-stopped. Created 2026-09-23. | Versioned Coolify Compose app on ovh-app, preserving loopback bind and target, after the deploy owner checks which ingress/service uses :8001. Do not retire as an orphan. |
| ovh-app | docker-user-firewall.service | Enabled, active/exited. Host Docker forwarding policy. | Keep host-native, managed as host bootstrap/configuration. Do not move host firewall enforcement into a regular app container. |
| ovh-app | containerd data-volume override and cloud-init SSH override | /etc/systemd/system/containerd.service.d/10-data-volume.conf and sshd-keygen template drop-in. | Keep host-native, version/document with bootstrap. |
| ovh-files | rclone-openlist.service | Enabled/running since Oct 11. rclone mount openlist: /srv/openlist; allow-other, VFS writes, 5-minute directory cache. SuperIndex API+worker consume /mnt/si_openlist read-only with rslave propagation; intake-engine consumes /srv/openlist read-write with rslave propagation. | Storage-owner lane. If migrated to a Coolify FUSE helper, preserve mount location, propagation, permissions, and three live consumers. Existing B2 mounts do not prove OpenList is replaceable. |
| ovh-files | propria-remote-codex.service | Enabled/running, user ubuntu; /opt/remote-codex-mcp/server.py in its venv. Restart on failure. Bound 100.91.190.107:8787. Depends on Docker and Tailscale ordering. | Keep host-native until the remote bridge/session owner validates container access and session continuity; a dedicated Coolify app is an option after that review. Treat persistent-access changes separately. |
| ovh-files | consignatio-surreal-intake-backup.service + timer | At 06:48 UTC the old service and timer are not-found/inactive. Replacement container 419eae57ec6f was deployed at 06:15:50 UTC; run 20261104T061551Z completed with 16 exports and zero failures. | Coolify replacement now has all 16 mounted-file SHA-256 checks passing, totaling 1,352,773,937 bytes. Direct B2 API durability and restore testing remain unverified. This documentation lane did not remove the old units. |
| ovh-files | temporal-archive-sync.service + timer | Host job succeeded 05:02:17–05:02:19 UTC. Hourly + up to 300 seconds randomized delay, persistent. Script moves files older than one hour from /data/probata/volumes/temporal-archive to b2:salem-data/propria/temporal-archive with checksum and immutable destination. | Knowledge-digest owns migration. Peer reports YAML modules/Probata/probata/deploy/temporal/archive-sync/temporal-archive-sync.yaml at commit 18d0c7c69. At this observation, host timer is still the verified live runtime; replacement deployment not independently established. Avoid overlapping movers. |
| ovh-files | kasm.service | Disabled/inactive. | Record as legacy, not a live app to migrate. Do not delete until Kasm owner confirms no requirement. |
| ovh-files | kasm-network-plugin.service + Docker plugins | Enabled/active-exited. Docker plugins kasmweb/logger:amd64-1.1-rolling-daily and kasmweb/sidecar:amd64-1.5-rolling-daily are enabled. Kasm sidecar bridge exists. Devbox is Coolify-managed. | Keep Docker plugin bootstrap host-native; verify devbox/logging/network use before any retirement. Do not infer that disabled kasm.service makes plugins unused. |
| ovh-files | docker-user-firewall.service; Docker/containerd data-volume drop-ins | Host infrastructure. | Keep host-native and version/document as bootstrap. |
| ion-control | Coolify, coolify-db, coolify-redis | Running bootstrap Compose project source; normal absence of Coolify-managed labels. Source paths /data/coolify/source/docker-compose.yml and docker-compose.prod.yml. | Remain Coolify's host bootstrap stack, not apps managed by that same control plane. |
| all three | Docker/containerd, tailscaled, SSH, time synchronization, OS maintenance | Standard host infrastructure. | Keep host-native. |

## Timer and cron coverage at 05:45–05:53 UTC
- ovh-app: seven loaded system timers, all standard OS maintenance; zero user timers for debian. No crontab executable installed. No failed system units.
- ovh-files: 21 loaded system timers, including two custom timers above. User ubuntu has no crontab and one standard launchpadlib-cache-clean timer. /etc/crontab and cron directories contain standard OS jobs.
- ion-control: 17 loaded system timers, all standard OS maintenance. User debian has no crontab. Its user systemd bus was unavailable (No medium found), so active user units could not be established. No failed system units.
- Root crontabs and root user-unit directories were not inspected. No privileged workaround was used.
- ovh-files also reports failed leftover transient proof units: pivot-workspace-coexistence-689b-r1, propria-pivot-proof-r2 and r4; plus not-found failed rclone-casebible-sorted and rclone-object-storage. These are not proven active jobs. Preserve the records for their owning proof/migration lanes.

## Historical backup failure evidence at 05:45–05:53 UTC
Old unit:
- Last execution: 2026-11-03 08:35:38 UTC; Result=exit-code; ExecMainStatus=226.
- ReadWritePaths: /data/consignatio/backups/surreal-intake, /data/consignatio/to_be_deleted/surreal-intake-backups, /run/lock.
- ProtectSystem=strict; PrivateTmp=true. Exact namespace failure cause could not be read because normal SSH user has no system journal access.
- Next scheduled run at observation: 2026-11-04 08:42:25 UTC.
- Existing backup directories and backup.sh were permission denied. Historical backup objects were not independently enumerated.

Replacement:
- Container: surreal-intake-backup-uxi5cmgxztxwq3gfbse4drgv-20261104T053310; ID 1b0118495112.
- Created 05:33:20 UTC; image docker:29-cli; running/healthy.
- Logs: {"at":"2026-11-04T05:33:21Z","level":"error","event":"container_selection_failed","detail":"matches=0"}, followed by "first run failed".
- Compose source: modules/Probata/probata/deploy/surreal-intake-backup/surreal-intake-backup.yaml.
- Binds /mnt/b2 read-write with rslave propagation, plus Docker socket.
- No surreal-intake container was present. Consolidated surreal-case container 148e7213b40a runs surrealdb/surrealdb:v3.3.4 and serves host ports 8471, 8472, 8473.
- Container health alone was not evidence of backup success. This failed-run snapshot is superseded by the 06:48 update above: exports and mounted-file verification now pass; direct B2 API durability and restore testing remain unverified.

## Coolify description failure diagnosis
Read-only SQL against coolify-db:
public|applications|description|character varying|255

Container-local /var/www/html/storage/logs/laravel.log independently records:
- 2026-11-04 04:03:04: SQLSTATE[22001], value too long for character varying(255), update applications.description where id=54.
- 2026-11-04 04:03:07: same error updating applications.description where id=57.

Host /data/coolify was permission denied. The logs above were read from the container-local log directory, which is not one of its host bind mounts. No schema or description changes made. Recommendation: application-description updates must remain within 255 characters unless the platform owner deliberately changes the schema. This application-column observation does not establish the limit for every other Coolify resource type. See the companion Coolify review for subsequent repair status.

## Publication boundary
Provider billing details and private email links are intentionally excluded from this infrastructure report. They remain a separate owner-facing matter.

## Boundaries
The initial broad privileged inventory command was rejected by Desktop Commander's blocked-command policy. No sudo, configuration change, root login workaround, deployment, restart, cleanup, payment, or access change was performed. Unprivileged systemctl and authenticated Docker read APIs supplied the observations. Root-only files remain unverified.


## Publication provenance

Prepared 2026-11-04 from the completed read-only investigation. Original report SHA-256: `d5a3c7fccc56254864efdcfc67ce6b4cc19d7e8c37d5abaefa2aa17c7f66cda5`. This documentation copy preserves the dated findings; later live changes require new observations.

Updated source report SHA-256 for the 06:48 UTC delta: `26023f095c08143e8357a7d76d92fb3423a39646c6239d00beb70dd1ce7196a3`. The earlier source hash above identifies the initial snapshot.
