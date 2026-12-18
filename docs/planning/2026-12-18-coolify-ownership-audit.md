# Live Coolify ownership audit | December 18, 2026

The audit compared live Docker metadata and Coolify records on Hetzner, Linode, OVH App, and OVH Files. The two OVH trial hosts are recorded as unreachable in Coolify. Host services appear separately from Docker applications.

## Verified adoption

- Hetzner Filestash and its sign-in proxy. DNS moved to Hetzner in `9c94825ef` while production still ran under the host's Compose project. Coolify's old preview stayed stopped. The existing storage and sign-in ports are now served by Git-backed Coolify application `propria-filestash-hetzner` at `2a4bb5e1e`. Deployment `i4tnngjnh0sj6lfcq9xhbleu` finished and both active containers belong to the Coolify application. ContextForge MCP listed the Drive root. People Discovery re-read the three placed originals and verified all three pinned digests. Filestash registered 101 MIME mappings across nine viewer archives. Theme appearance and an individual file round trip for each viewer were not checked. The two old containers are stopped and available for rollback.

## Other workloads found outside Coolify at audit

| Host | Workload | Evidence and next step |
|---|---|---|
| Hetzner | SMS Vault worker | Dedicated Temporal queue on the existing worker. Adopt Git recipe with exact image, credential mounts, read-only Seafile metadata mounts, and persisted state. Check queue before cutover. |
| Linode | MCP runtime | Host-local deployment of active children. Preserve the exact child manifest, service identities, mounts, and upstream endpoints. The running Coolify resource of a similar name is on OVH App. |
| Linode | Docstore | Active host-local app. Its old stopped Coolify record is on OVH. Preserve both ports, current search state, and ContextForge route. |
| Linode | Devbox | Active host-local app. Directly depends on host mount propagation and OpenCode, NIM relay and remote Codex services. Verify existing queue and mounts before transfer. |
| Linode | Temporal | Serves two namespaces and backs both Platform and the worker. Keep the private listener, archives and existing managed PostgreSQL databases. |
| Linode | Holdings and provider broker | Both serve Platform today. Adopt in one app or retire only after consumers verify the replacement. |
| Linode | Unity Catalog | Platform and worker retain live bindings. Verify Studio placement consumers before moving or retiring it. |
| Linode | Old Filestash and sign-in proxy | Both still running. Confirm dependency and ingress cutover separately from the Hetzner change before retirement. |
| Linode | Dawarich Dragonfly | The Dawarich web process is already managed. Its live Dragonfly dependency has established connections and persistent snapshots. Preserve the state and verify the web app after adoption. |
| Linode | Marmot | Running, with zero assets, lineage, ingestion schedules, or runs at this check. Follow TASK-330 sequencing. |
| OVH App | UTM skills container, Coolify tailnet forwarding helper | Both have no application owner label. Recheck traffic or dependents before any retirement. |
| OVH Files | Docker inventory | All 13 running containers had Coolify ownership labels. |

Hetzner ContextForge, its UI, Logto, Seafile, shared Dragonfly, SurrealDB, LiteLLM, and MCP runtime had Coolify ownership or a matching resource. Coolify's own controller, database, and Redis are part of the controller installation. Docker's build helper is infrastructure for builds. Linode also runs separate systemd units for storage mounts, Devbox vault and relay, OpenCode, remote Codex, and Seafile search metadata. Their callers and mounts must be checked as part of the dependent app moves.

## Acceptance

Transfer one live service at a time. Verify the current Git revision, Coolify target host, preserved volumes and routes, and the live consumer after each switch. Keep recovery receipts and a usable prior container until readback. Do not treat an old Coolify record, an image tag, or a green deployment as proof of ownership.
