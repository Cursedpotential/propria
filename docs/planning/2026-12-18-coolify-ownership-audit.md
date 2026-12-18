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

## Completed cutovers after the initial inventory

| Workload | Git-backed Coolify deployment | Consumer readback |
|---|---|---|
| Hetzner Filestash and auth | `i4tnngjnh0sj6lfcq9xhbleu` | Private Filestash redirected into owner sign-in. ContextForge listed Drive. Three placed originals matched their saved hashes. |
| Linode Docstore | `x6u3r2lrlipblnibtaex7p08` | Named authenticated MCP returned the same saved 1,124 bytes. Raw Compose reused the old project and replaced its container. The old configuration and image remain available for recreation. |
| Hetzner SMS Vault worker | `8rwcb0zrjgcw1nb2twtm63cw` | The new workload registered both workflow and activity pollers on the original queue. |
| Linode Dawarich Dragonfly | `bafmlkgdryszni4dywoqfpss` | Exact final snapshot restored 2,394 keys. Dawarich health and sign-in reads returned HTTP 200. Its own configured Redis connection got PONG. |
| Linode MCP runtime | `tra1clpikiv7pjnlqr2xidt8` | Same tailnet identity, image and manifest. Ten child route baselines matched. Authenticated People Discovery and File Toolkit calls succeeded. |
| Linode Temporal | `i8nozpu2zy0mjnzkzpelxfks` | All 11 prior workflow IDs read back. Both SMS worker pollers re-registered. The first acceptance script treated an empty poller response as an error and restored the prior container. The retry waited for registration and passed. |
| Linode Unity Catalog | `hz6feulecqrt2u3mtrcvz86q` | Authenticated network scope unchanged. The existing Catalog API returned the same two catalog identities. |
| Linode Holdings and provider broker | `y3jpdygpchivyd0is2vh8edf` | Search already returned 503 before the transfer. The signed broker browse returned the same 74 entries from the existing Drive root before and after. |

The isolated OVH App UTM skills trial stopped. Both mounts were retained. Its network contained no other containers and it had no published host port.

| Linode Filestash and Tailscale sign-in proxy | `etvml9ttwnlyfd2zqabsqaca` | The two local endpoints returned 200 and the advertised Tailscale SSE endpoint returned its existing 401 before and after. The existing block mount stayed attached. Prior containers retained stopped. |

## Still outside Coolify at handoff

- **Linode Devbox.** The live writable layer contains 15.14 GB of temporary files, four Git checkouts, and 202 added plus 15 upgraded packages. The data disk has about 17 GB free. Preserve the existing outputs and compile environment before replacing the container. The mount for the Cell Vault, plus the Codex, OpenCode and NIM host selectors, require coordinated readback. The audited worker ledger had no queued or running jobs.
- **Linode Marmot.** Actual database counts for assets, lineage, ingestion schedules and runs were zero. Existing TASK-330 sequences it after storage and search.
- **OVH App Coolify forwarding helper.** Its loopback target forwards to the former IONOS controller. No established connections and no successful HTTP response at the probe. The prior host inventory calls for checking route consumers before retirement. The container remains running.
- Host system services and the Coolify controller installation are separately documented above. The two retired trial hosts were unreachable in Coolify's server inventory.

People Discovery's queue now calls for a fresh Studio Package for every later source batch in the same Cell. The bidirectional Person of Interest flag and full contact cards were added to TASK-336 and the project to-do list. See `8c0eb3ca4`.

The existing native Linode Filestash Tailscale endpoint remains enabled under Coolify pending later consolidation. Direct WebDAV on the managed Hetzner listener returned HTTP 207 for both Drive profiles and the S3 profile. The separate Holdings-backed WebDAV route wrote, verified and removed a 63-byte verification file.
