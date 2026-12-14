# SurrealDB Studio private DNS

December 14, 2026 · [TASK-293](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-293) · [DOC-319](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-319) · Engram `conv_MY90MvU-qLTDSYbu7rpcA`

- **DEAD** — No service retired.
- **PIVOTED** — Studio uses `wss://surreal.int.mitechconsult.com`. The existing `svc:surreal` MagicDNS address is the proxy upstream.
- **RULINGS** — Follow the existing private DNS plan and keep the database on the tailnet.
- **UNCOMMITTED** — The live file is [propria-surreal.yaml](../../modules/Probata/probata/deploy/linode/proxy/propria-surreal.yaml) in Linode Coolify's watched proxy directory. No database deployment was required.
- **BLOCKED ON OWNER** — None for the route.

Both CoreDNS servers already returned the Linode ingress and its wildcard TLS certificate validated. The missing host rule caused the 404. The new rule uses the existing tailnet allowlist and sends HTTPS to the named Tailscale Service with the upstream Host header.

Two existing logins each connected over the custom WebSocket endpoint from the workstation with Studio's browser origin and read 127 tables from `analysis/main`. Hetzner received SurrealDB 4.0.1 through the private hostname and HTTP 403 when targeting the public origin with the same hostname. The Studio desktop interface was outside the protocol check. If that client fails, check its saved connection profile against this base URL.
