# Filestash and Holdings native files on Linode — December 9, 2026

[Stele TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308) · [Machine-readable evidence](2026-12-09-linode-filestash.json)

## Restored source state and access

The current Filestash app and its original OAuth2 proxy were moved from OVH-app to the existing Linode. The supported Coolify source stop completed before the final cold copy. All four state/configuration comparisons passed rsync checksum equality. Source volumes remain intact.

The exact application image is `propria-filestash:8a85e85b-plugins-f68540921d03`, SHA-256 `f68540921d03fd2225c82f197ea01b0d58bfd265454a23ba733591e75475855e`. Authentication retains `quay.io/oauth2-proxy/oauth2-proxy:v7.15.6`, SHA-256 `c3415e8660af553f5e18f5d90db050614c02493c0ac6260ac59442f6d9b12048`. Existing issuer, client, cookie, allowlist and upstream credentials are unchanged.

The private `filestash.int.mitechconsult.com` record now resolves to `100.124.0.81`. Existing `svc:filestash` and `svc:holdings` advertisements moved to the exact Linode node at 19:20:40 UTC, with the source advertisements drained. The source apps remain stopped. The original routes and authentication controls were retained.

At 20:30:10 UTC, after the kernel restart, Filestash's private origin returned HTTP 302 to the unchanged Logto authorization endpoint with valid TLS. Direct public-origin access returned HTTP 403. The original public Logto remains authoritative; this is not a completed public sign-in DNS cutover.

## Real native file verification

The original ContextForge `holdings-read` virtual server and its stored `holdings-filestash` credential performed actual native file operations:

| Existing content | Result |
| --- | --- |
| B2 root | Native directory browse returned the existing 15 directories |
| Existing B2 SHA256SUMS | HTTP200, no tool error, 177 bytes; hash matched the independently mounted file |
| Restored Exchange directory | Post-boot native browse passed |
| Existing Exchange API README | HTTP200, no tool error, 1,383 bytes; hash matched the restored host file |

B2 SHA-256: `5ba49bd15d8e2ab42818b2ddf142f93c33d954b96ccab4382d153b8e9e438d0a`.

Exchange SHA-256: `8af5c2358689238ce8147aacc56bb11556d1c4735066eff64b884210dd5b4a5e`.

[Post-boot native acceptance](2026-12-09-linode-postboot-auth-workers.md) records the final Exchange result at 20:27:49 UTC. No file or identity was created for these read checks.

## Exchange identity and isolation

The existing target Exchange copy was verified before any configuration change: all 26,324 entries, 21,831 regular-file hashes, owners and modes match the frozen source. There were zero missing, extra, type or content differences. The 2,744 expanded source hardlinks account for the larger target byte count. No overwrite was performed.

Only the verified mount fingerprint was rebound to the actual Linode `/probata/exchange`, ext4, `/dev/sdc` identity. Root ownership and mode 01777 remain intact. The broker runs as UID/GID10001 with `cap_drop: ALL` and no privileged mode. Ubuntu's supported HWE kernel now supplies Landlock ABI 8 and errata 15; the existing strict admission checks remain enabled. [Host restart evidence](2026-12-09-linode-host-postboot.md).

The Desktop SMB mount was already absent/failed on the source. Its configuration and credentials are preserved; it remains outside this minimum restoration.

## Deployment and recovery

The committed deployment is `modules/Probata/probata/deploy/linode/filestash.yaml`; the retained private routing is `filestash-owner-logto.yaml`. Holdings' existing broker gains only localhost 8316 publication for its private service and the restored source capability drop. Credentials remain outside Git.

Filestash, Think and Exchange recovery copies are included in the [verified supplemental backup](2026-12-09-linode-supplemental-apps-backup.md). Full private copy evidence remains under `/data/probata/migration-20261209/filestash/`.
