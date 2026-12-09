# Restore the minimum Propria services on one Linode

Accepted on 2026-12-09. Deployment and data recovery are tracked in [Stele TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308).

## Decision

Combine the required services from `ovh-app` and `ovh-files` on the existing Linode in Newark. The owner selected Linode after reviewing provider prices and created instance `113053697` (`ubuntu-us-east`, `45.79.189.78`). It has 4 vCPUs, 8 GB RAM, 160 GB root storage and Ubuntu 24.04. The attached 100 GB volume is `19681527` (`store`, `/dev/disk/by-id/scsi-0Linode_Volume_store`). Use this capacity for the restoration. The owner also requested a larger system later; that resize remains deferred while the selected resources are restored.

The Hetzner work reached base Docker, rclone and Tailscale installation and SSH-key setup. No applications, storage mounts or data were migrated there. Preserve that host pending the owner's disposition and perform all further restoration work on Linode.

## Services

| Capability | Restoration scope |
|---|---|
| Platform and processing | Restore the Platform API with Workbench and Cell Studio in the same API. Retain the required Go/Temporal processing paths, workers, task queues and persistence. Omit Temporal UI. |
| Identity and MCP | Restore Logto, ContextForge, LiteLLM and the required existing MCP runtimes. Preserve caller identity, protected ingress and tool authorization. Leave out a separate ContextForge UI and Redis instance. |
| Location | Keep Dawarich web and Sidekiq in one application container. Use the shared Dragonfly service for the compatible Redis-protocol dependencies and verify the existing jobs and queues. |
| Development | Provide the existing devbox workflows on the server without the desktop GUI. Use the workstation for source inspection, editing and orchestration. |
| Databases | Run one SurrealDB 4 server. Target one operational PostgreSQL 18 server using the compatible image and extensions. Restore Logto from PostgreSQL 14 and LiteLLM from PostgreSQL 16 into separate logical databases after checking compatibility, ownership, roles, grants and row-level security. Keep the Casebible PostgreSQL 18 server separate because both source clusters contain a database named `casebible`. |

The scope excludes chat UI, additional monitoring and separate optional admin frontends. Leave MemSearch and Milvus out of this restoration. The installed MemSearch connector remains unresolved, and the source containers are unavailable. Preserve the Milvus data and etcd volumes for the [existing repair task](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-292).

Validate service dependencies and combined memory and disk use on the existing Linode. The final container count depends on live acceptance.

## Storage and recovery

- Mount the designated Google Drive using the existing `matt.salem85` connection and root ID `0AIo7sH_1WKoOUk9PVA`. Verify access to the expected root using the established mount path and permissions.
- Preserve the existing Backblaze B2 Cell locators and object versions under the [Cell bucket decision](2026-12-02-cells-are-surreal-buckets-on-b2.md). Keep transfers server to server and scoped to the selected data.
- The Linode Object Storage bucket is `main` at `us-ord-10.linodeobjects.com` in Chicago. Its S3 credentials are held outside Git. Authenticated listing, write, range read and cleanup now pass for both cloud mounts; see the [host storage receipt](../../modules/Probata/probata/deploy/linode/host/verification.json). A bulk relocation of existing B2 or Drive objects is outside this restoration.
- The latest SurrealDB, operational PostgreSQL and Casebible data on `ovh-files` remain inaccessible while the source host is suspended. The November 20 and 24 B2 exports predate the December state. Keep them available for recovery assessment. Do not overwrite newer state with those exports. Any recovered November state must retain its backup date and identified coverage; it cannot be presented as the current December state.
- The accessible `ovh-app` host supplied logical backups for the authentication and model services. Verify the restores and the original service identities before redirecting callers. Preserve the source servers and volumes during this work.

## Acceptance and remaining work

1. Verify the attached disk, designated Drive mount and authenticated S3 access on Linode. Use current source paths and exact object versions in transfer checks.
2. Confirm that protected ingress, Logto sign-in and required MCP tools work through their normal clients. Verify Dawarich web and worker operation, a devbox task, and the equivalent model-gateway call.
3. Once current database state becomes accessible, restore and reconcile it against the source. Verify PostgreSQL roles, grants, extensions and RLS, and confirm the existing SurrealDB namespaces and databases. Exercise Workbench, Studio and the required Temporal processing paths with their recovered data.
4. Record the verified services, data timestamps and unresolved blockers in [TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308).
