# Linode restoration handoff — December 9, 2026

[Stele TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308) · [Accepted scope](../decisions/2026-12-09-minimal-linode-restoration.md)

## Current outcome

Workbench serves the current December data from the existing Linode. The preferred fully authenticated entry is **https://workbench.tilapia-skilift.ts.net**. Actual owner identity, current Cells, packages, indexes, runs and Holdings search have passed. The normal **https://workbench.int.mitechconsult.com/** address also serves the application; its existing tailnet-owner alias retains the Holdings subject-authorization403, so use the native Tailscale entry for the verified full owner identity.

This checkpoint is **20:34 UTC / 3:34 p.m. Eastern**. Data restoration, all five off-host backup sets, the two-binary worker rebuild, PostgreSQL shared-memory activation and the supported kernel reboot are complete. Post-boot storage, database identities, actual Workbench data, native file reads, Think and model-catalog checks passed. Public Logto and public MCP DNS remain approval-gated.

## Authority and verified services

| Capability | Current authority and evidence |
| --- | --- |
| Workbench / Platform API / Cell Studio | Linode, source API image from `29c52ba24b27fecd9e79d4787cb2211ff45a9c64`. Six Cells,26 runs,17 packages in the SMS Cell index, the59-member package, and six Studio containers read successfully. Existing review decisions remain intact. |
| PostgreSQL | One shared PostgreSQL18.7 process. All nine operational restores completed. The distinct large Casebible recovery completed its required PK/ACL repairs and exact data comparison. Final names are described below. |
| SurrealDB | One exact-source4.0.1 process with15 namespaces. Current43GB cold store passed full source/target checksum comparison. Think's two existing databases are present in this same process. |
| Temporal | Restored namespace and three existing PackageProcess/Studio workflows, all RUNNING. Existing history and queued work were retained. A previously scheduled Studio reminder completed through its existing workflow; no new workflow or review decision was launched for testing. |
| Proffer worker | Original runtime and artifacts preserved. One activity at a time,3,584MiB step budget,4GiB container limit. Final validation required one model-gateway address correction. Both existing consumers were rebuilt from exact deployed baseline `2ba5313004413aa8fd16f63b545b1b2d523ba326`; the final image is `sha256:b2817d17f54f1ff6041f974bcb70bba7143e73ec13df85fcaf21629b797cdfa8`. The equality gate, model and key remain unchanged. |
| Holdings / Filestash | Backend, broker, existing Filestash native MCP and original OAuth2 proxy run on Linode. Native authenticated B2 browse and a177-byte read passed through ContextForge with an exact independent hash match. Existing Exchange data matches26,324 entries and21,831 file hashes; its verified mount identity is rebound. After the kernel reboot, a native 1,383-byte Exchange read passed with an exact independent hash match. |
| Docstore | Exact0.9.0 image,2,529 documents and31,746 chunks. API recall, protected six-tool discovery/search and actual governance flags passed. Existing private API/MCP service names moved to Linode. |
| Unity Catalog | Exact0.7.0 image and current H2 metastore. Two catalogs read successfully; Platform's placement reader resolved the existing vault volume and original B2 locator. |
| Think | Exact source image and original embedded private-service identity restored.25 tools, two hosted graphs and six run graphs read successfully. Saved run `dbbc8cd85e44410b9e704b2362065123` retained its four entries and two edges. |
| Dawarich | Live through https://dawarich.tilapia-skilift.ts.net. Current1 user,55,919 points,5,436 tracks; authenticated health and point read passed. Original64,261 queued jobs retained with background geocoding paused. |
| ContextForge | Linode is the sole current registry writer. Private ContextForge addresses work.26 gateways,17 servers,202 tools and217 associations retained. Real time, Coolify, Holdings, Docstore and agent-worker operations passed. Public DNS still points to paused OVH. |
| LiteLLM | Authoritative on Linode at https://litellm.tilapia-skilift.ts.net.80 database model entries,six virtual keys and802 exposed aliases retained. Existing credentials passed non-generating model-list checks. |
| Logto | OVH remains live and authoritative. A fresh Logto-only rehearsal passed on Linode, then the target was stopped after public DNS approval was rejected. |
| Devbox / native agents | Persistent headless devbox with original CLI credentials/session state,36-row worker registry, private OpenCode bridge and original NIM relay. Isolation, SQLite integrity and non-generating model checks passed. Historical work is backed up compactly. |
| MemSearch / Milvus | Deferred under the owner's explicit instruction; original data remains preserved. |

## Host and storage

Existing instance `113053697`, `linode-propria`, Newark:4 vCPUs,8GB RAM,160GB root. Public `45.79.189.78`; Tailscale `100.124.0.81`; node `nq8HmnQAmF11CNTRL`. No new instance, disk or resize was purchased.

The existing100GB volume `19681527`, label `store`, is ext4 at `/data`, UUID `3a28121c-8c50-4ddc-9b4e-ba3ca7ffb2f1`. Docker requires that mount. Current Surreal and Proffer working artifacts use existing root capacity under `/srv/propria/volumes`.

| Provider | Application-facing mount | Host alias |
| --- | --- | --- |
| B2 salem-data | /srv/openlist/b2/salem-data | /mnt/b2 |
| Google Drive | /srv/openlist/gdrive | /mnt/gdrive |
| Chicago object bucket main | /srv/openlist/linode/main | /mnt/object |

All three are native systemd/rclone mounts, with shared host propagation and recursive-slave application binds. Each has a2GiB soft cache target. Existing cloud object keys and versions remain unchanged.

B2 passed a1,875-byte Cell-manifest comparison. Drive listed61 root entries. Native Filestash additionally read the existing B2 SHA256SUMS file:177 bytes, SHA-256 `5ba49bd15d8e2ab42818b2ddf142f93c33d954b96ccab4382d153b8e9e438d0a`.

The Exchange source has2,744 hardlink aliases that were expanded in the existing target copy. Full inventory/hash comparison found zero missing, extra, type, content or ownership/mode differences. The apparent673.7MB versus758.8MB size difference is explained by those expanded links. No overwrite was performed. Its root remains owned by root with mode01777; only the verified mount-identity fingerprint changed, and source `cap_drop: ALL` was restored.

Ubuntu's supported `linux-generic-hwe-24.04` kernel is running as **7.0.0-44-generic** after the controlled reboot. Boot ID is `64342255-e50d-4221-8225-3d694b39c316`. Actual Landlock ABI8 and errata15 meet the existing local-folder admission; its check remains enabled. Linode's existing profile already used GRUB2, and the old 6.8 kernel remains as fallback. [Host reboot and capacity evidence](../receipts/2026-12-09-linode-host-postboot.md).

## Restart acceptance

[Storage](../receipts/2026-12-09-linode-storage-reboot.md), [native auth/worker reads](../receipts/2026-12-09-linode-postboot-auth-workers.md), [core data](../receipts/2026-12-09-linode-core-restoration.md) and [Think](../receipts/2026-12-09-linode-think.md) contain the detailed receipts.

Docker became active at 20:24:46 UTC. The first Drive read exceeded its bounded deadline, then recovered without any remount or credential change. All three mounts and actual application propagation passed. The worker made three automatic dependency-readiness retries before becoming stable; those counters are preserved and no OOM occurred.

The proxy's original low static address collided with SurrealDB's dynamically allocated address at boot. The proxy now uses `172.19.255.254`; the API trusts only `172.19.255.254/32` for that peer. Existing native Tailscale trust values remain unchanged. This corrected the startup failure without interrupting SurrealDB.

At 20:30:10 UTC, the host had 33.1 GB available on root, 39.5 GB available on the data volume and about 3.18 GiB available memory. There were 21 running containers; the prepared target Logto was intentionally stopped. All running containers with Docker healthchecks were healthy. Existing runtime checks covered the services without those healthchecks.

## Database identity and completed data recovery

Two different source clusters originally used the same database name. They remain separate:

| Source dataset | Original name | Final Linode name | Preserved database OID |
| --- | --- | --- | --- |
| Small operational dataset | casebible | casebible_operational |112542 |
| Large current Casebible cluster | casebible | casebible |132930 |

The large database must retain `casebible` because the deployed worker's existing security admission checks that identity. An active-consumer audit found no consumers of the small operational database. The target-only rename completed19:53:13UTC with both OIDs, owners and ACLs unchanged. No dataset was merged, copied over the other, or reset. Actual large-database DSNs and FDW settings were retargeted; original credential reads and FDW views passed.

The nine operational datasets are `contextforge`, `dawarich`, `platform`, `casebible_operational`, `archive`, `temporal`, `temporal_visibility`, `traceiq` and `holdings_ducklake`. The immutable current-core backup captures the small operational database under its original source name `casebible`; use the mapping above when restoring it alongside the separate large dump.

All130 large Casebible tables match the frozen source:62,897,073 rows, including48,694,021 bucket rows and447,730 vector rows. Both required primary keys and exact ACL/default-ACL repairs completed successfully. All181 relation metadata/effective-ACL comparisons passed. The original failed restore attempt and subsequent repair receipts are preserved.

The unused retired HNSW index remains explicitly deferred. Its exact DDL, all vector rows, immutable dump and original source survive. The source index was3,667,812,352 bytes with zero recorded scans, and the deployed API/worker audit found no reader. This is a derived-index deferral, not full source-index parity.

The PostgreSQL service recreation completed at **20:17:31 UTC**. Its live shared-memory allocation is **512 MiB** and `max_parallel_maintenance_workers=0`. The exact image, data bind, system identifier, all database identities/owners/ACLs, role attributes/password hashes and all 498 large-database relation identities/files were preserved. Original credential reads and FDW reads passed again after reboot.

## Verified recovery copies

All five sets received full authenticated GET readback with byte count and SHA-256 verification. Anonymous reads were denied, manifests verified, and zero unfinished multipart uploads remained under each exact prefix. Total verified payload is **67,625,541,164 bytes**, approximately67.6GB, excluding manifests.

| Set | Payload bytes | Receipt |
| --- | ---: | --- |
| Current core / cold Surreal / nine operational dumps |32,873,508,051| [Current core](../receipts/2026-12-09-linode-current-core-backup.md) |
| Devbox historical work and session state |24,385,912,603| [Devbox](../receipts/2026-12-09-linode-devbox-restoration.md) |
| Immutable large Casebible dump and globals |9,877,026,996| [Large capture](../receipts/2026-12-09-linode-casebible-capture-backup.md) |
| Filestash, Think, Exchange and private recovery evidence |489,076,598| [Supplemental apps](../receipts/2026-12-09-linode-supplemental-apps-backup.md) |
| Final Casebible completion evidence |16,916| [Completion evidence](../receipts/2026-12-09-linode-casebible-completion-backup.md) |

All are in the existing private `main` bucket at `us-ord-10.linodeobjects.com`, under `backups/propria/linode-20261209/`. Earlier auth snapshots are separately preserved. No bulk archive was routed through Windows or staged on the100GB data volume.

## Existing capability limitations

Dawarich's geocoder raises `OverQueryLimitError`; background processing remains disabled with its original64,261 jobs intact. The old Keycloak issuer does not resolve, and no matching Logto app/provider identity was found. Existing API credentials and application data work; fresh interactive SSO is not claimed fixed.

The Desktop SMB mount was already absent/failed on OVH-files. Its original configuration and credentials are preserved. It remains unavailable in this minimum restoration; no local-directory substitute or broadened share permission was introduced.

The four historical CLI ContextForge entries were already disabled on source and their referenced token variable absent. They remain disabled, with no replacement identity minted.

Older starter8091, Brain8096, Case MCP9077, and the three old Surreal/docs MCP listeners8190–8192 were unavailable on source. Seven OpenList registrations are stale under the newer native Holdings decision. These older feature gaps are documented, not silently remapped to incompatible APIs. Optional probe/Temporal UI surfaces remain excluded.

## Public cutover approval gates

Automatic approval review rejected both production DNS cutovers and requires explicit user-authored approval naming the records. Unaffected restoration continued while the exact questions remained unanswered.

| Records | Current origin | Prepared destination | Authority |
| --- | --- | --- | --- |
| login.mitechconsult.com, logto.mitechconsult.com |40.160.5.19|45.79.189.78| OVH Logto live; Linode Logto stopped |
| mcp.mitechconsult.com, *.mcp.mitechconsult.com |40.160.5.19|45.79.189.78| Linode ContextForge current privately; source gateway stopped |

Do not bypass those rejections with another DNS tool, origin forwarding, or host overrides. Do not resume stale source ContextForge while the target accepts writes.

If Logto approval arrives, take a **fresh Logto-only** capture, then perform its guarded cutover. **Never replay the paired Logto/LiteLLM restore:** LiteLLM has accepted new writes on Linode. Preserve issuer, signing key, tenant policies and public metadata routes. Public MCP can move after its exact approval and final target readback.

See [auth acceptance](../../modules/Probata/probata/deploy/linode/auth-routing-acceptance.md) and [cutover procedure](../../modules/Probata/probata/deploy/linode/auth-routing-cutover.md).

## Retention and continuation

Original OVH volumes, snapshots and cloud objects remain preserved. Migrated source writers and private-service advertisements are stopped/drained. Source auto-deployment settings for the migrated applications were disabled where applicable. Logto intentionally remains on OVH pending its gate.

Unused Hetzner server `179740440` and250GB volume `107813685` remain allocated pending the earlier deletion-approval request. Earlier checks found zero containers and an empty volume. No provider billing resource was silently deleted.

The deployment omits chat UI, extra monitoring, separate ContextForge UI/Redis, Temporal UI and a devbox desktop. Coolify's required health reporter has metrics/traffic analytics disabled.

Canonical repository: `E:\AI_Workspace\Projects\Propria`, private GitHub `Cursedpotential/propria`. Preserve unrelated dirty work. Root publishes explicit-path restoration commits; all builds, data work and tests run on servers. Secrets remain outside Git.

Authorized private restoration and post-boot acceptance are complete. The exact public DNS cutovers remain the outstanding approval boundaries; TASK-308 stays in progress for them. Apply only the cutovers explicitly approved by the owner, following the fresh Logto-only procedure where required.
