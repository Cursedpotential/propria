# Restore the minimum Propria services on one Linode

Accepted on 2026-12-09. Deployment and data recovery are tracked in [Stele TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308).

## Decision

Combine the required services from `ovh-app` and `ovh-files` on the existing Linode in Newark. The owner selected Linode and created instance `113053697` (`ubuntu-us-east`, `45.79.189.78`). It has 4 vCPUs, 8 GB RAM, 160 GB root storage and Ubuntu 24.04. The attached 100 GB volume is `19681527` (`store`, `/dev/disk/by-id/scsi-0Linode_Volume_store`). Use this capacity for the restoration. The larger-machine request remains deferred; no new instance or resize was purchased.

The owner renewed the instruction to finish the restoration and explicitly confirmed that B2 and Google Drive should remain mounted. The source files server became reachable through its existing Tailscale SSH identity during this continuation. Current December data is therefore available and is the restoration source. The earlier suspension no longer blocks recovery.

The Hetzner work reached base package and SSH setup only. No application data was migrated there. Its unused server and volume remain preserved pending disposition; all restoration work continues on Linode.

## Services

| Capability | Restoration scope |
| --- | --- |
| Platform and processing | Keep Workbench and Cell Studio in the existing Platform API. Restore required Go/Temporal processing, workers, task queues and persistence. Omit Temporal UI. |
| Identity and MCP | Restore Logto, ContextForge, LiteLLM, Think and required existing MCP backends. Think retains its original saved graphs, private service identity and the shared SurrealDB. Preserve caller identities, protected ingress and tool authorization. Omit separate ContextForge UI and Redis containers. |
| Location | Use one Dawarich web application with its existing embedded-worker capability and one Dragonfly process. Preserve the current database, queues and credentials. The observed geocoder quota failure requires the embedded worker to remain paused until that failure is resolved; the original queue is retained. |
| Development | Restore the existing CLI workflows, configuration, sessions and unique work into the headless server devbox. Keep the workstation for source inspection, editing and orchestration. Preserve historical unique work compactly rather than creating hundreds of active checkouts. |
| Databases | Run one SurrealDB 4 process and one shared PostgreSQL 18 process. Restore logical databases with their owners, roles, grants and RLS. The large current Casebible database keeps its original `casebible` name, which its existing security admission requires. The distinct small operational dataset is preserved as `casebible_operational`; an active-consumer audit found it had no consumers. Database OIDs, owners, ACLs and contents are preserved through the target-only rename. Never merge the two datasets by their original shared name. |
| Storage and document services | Retain Holdings, its existing Filestash native MCP backend, the current Unity metastore backend and Docstore where live application dependencies still require them. Use their existing exact images and current data. Do not add their optional UI surfaces or replace current catalog state with a fresh empty catalog. |

The scope excludes chat UI, extra monitoring and optional admin frontends. MemSearch/Milvus remain deferred under the owner's conditional instruction because the installed connector problem has not been resolved. Preserve their existing volumes for [TASK-292](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-292).

Use modest cache and worker concurrency settings for the combined 8 GB host. Keep one running process per required capability and share the compatible database services. The final count follows the actual dependencies, not a new collection of helper containers.

The separate Casebible recovery preserves all 130 source tables and 62,897,073 rows. Its unused retired HNSW index is deferred: the exact definition, all 447,730 vector rows, immutable dump and original source remain available. The source index had zero recorded scans, and the deployed API/worker audit found no reader of that table. Both required primary keys and the exact database/relation ACLs are restored. Active readers use the final database names while retaining their original identities and security checks. This is an explicit derived-index deferral, not a claim of full source-index parity.

The existing Holdings local-folder worker requires Landlock ABI 8. Use Ubuntu 24.04's supported Linux 7.0 HWE kernel on this host, retaining the previous kernel as a fallback. The runtime isolation requirement remains enabled; do not replace it with a permissive compatibility mode.

## Storage and recovery

- The existing 100 GB volume is ext4 at `/data`, with persistent UUID mounting and Docker ordering. Shared PostgreSQL and small application state use this volume.
- Current SurrealDB and Proffer working artifacts use the existing root disk under `/srv/propria/volumes`. This uses the already-purchased 160 GB root capacity for the roughly 43 GB Surreal store and 36 GB of artifacts instead of purchasing another disk.
- Mount B2 at `/srv/openlist/b2/salem-data`, Google Drive at `/srv/openlist/gdrive`, and the Chicago object bucket at `/srv/openlist/linode/main`. Preserve the host aliases `/mnt/b2`, `/mnt/gdrive` and `/mnt/object`. Applications bind the shared provider tree with slave propagation.
- Keep the designated Drive connection and root ID `0AIo7sH_1WKoOUk9PVA`. Preserve existing B2 Cell keys and object versions under the [Cell bucket decision](2026-12-02-cells-are-surreal-buckets-on-b2.md). The mounts do not relocate the bulk corpus.
- The Linode Object Storage bucket is `main` at `us-ord-10.linodeobjects.com`. Credentials stay outside Git. Current database recovery copies use a private prefix in this existing bucket; no new backup server or monitoring service is required.
- Use current logical PostgreSQL dumps and a quiesced, checksum-verified Surreal data copy. Preserve frozen source files during verification. The November exports remain historical recovery material and are not substituted for the recovered December state.
- Preserve current source identities, review state, package IDs, workflows, credentials and user data. Transfer data directly between cloud servers. No original server, volume, corpus or backup is deleted as part of these copies.

See the [host configuration and live mount receipt](../../modules/Probata/probata/deploy/linode/host/README.md).

## Cutover and acceptance

Private Workbench and ContextForge DNS were switched to the Linode tailnet address after protected HTTPS checks. Existing private Tailscale service names are retained. The source and target writers are coordinated per database; a stopped source is preserved for recovery, not resumed against stale data after the target accepts writes.

Automatic approval review separately blocked the public Logto and public MCP DNS changes pending exact user confirmation. Those actions must not be routed through another tool or an origin-forwarding workaround. Logto remains on its original live source until the two sign-in records are approved; the guarded continuation takes a fresh Logto-only snapshot and leaves the already-live Linode LiteLLM database alone.

Acceptance uses the normal HTTPS clients, actual current Cell/package/index/run reads, existing actor identity, real MCP operations, authenticated Dawarich reads, preserved job state, and restored Temporal workflow state. Record actual limitations, data cutoffs and remaining gates in [the handoff](../handoffs/HANDOFF-2026-12-09-linode-restoration.md) and TASK-308.
