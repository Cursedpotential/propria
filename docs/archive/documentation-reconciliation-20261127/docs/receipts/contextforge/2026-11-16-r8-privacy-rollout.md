# ContextForge r8 privacy rollout — 2026-11-16

Byline: Micah / Letta Code, agent-d5a07de2-6158-4524-8bc3-0550d7b65650.

## Result

Reviewed privacy repair committed and pushed on **main** as
`9800ea0df0009babe0fc4afe458c9f2bca224bd4` and deployed through the existing Coolify
application `k272znxpa4gh6drmolut723w`. Deployment
`tqc6laih2wk7bamxgkjkkuyj` finished on that exact commit.

- Image: `local/propria-contextforge:1.1.0-plugins-20261116-r8`
- Image ID: `sha256:0d235dc865bdee714f7015c71e2c48df6acf070c07b594e46bdcee9603108ff2`
- Container: `contextforge-k272znxpa4gh6drmolut723w-20261116T211625`
- Healthy and invariants verified at **2026-11-16T21:18:02Z** on ovh-app.

The previous startup behavior could reclassify explicitly private, owned rows
when their team was null. r8 limits bootstrap assignment to fully unscoped
public/default legacy rows, rechecks under PostgreSQL row locks, inherits gateway
scope for new federated children, and preserves existing child overrides during
automatic discovery. Explicit operator policy APIs remain available.

## Verification

| Check | Result |
| --- | --- |
| Real-code serial privacy fixture | 26 passed, 0 failed |
| Two actual PostgreSQL connection races | 2 passed, 0 failed; real lock wait observed in after-lock case |
| Complete production scope before/after | 534 rows, **zero** owner/team/visibility differences |
| Thinking children | Same 79 tools, 3 resources, 10 prompts; all Matt-owned/private |
| Authentication environment | Unchanged; only container-name/source-commit metadata changed |
| Server OAuth configuration, including issuer/resource audience | Unchanged across all servers |
| Team memberships and server access-check source | Unchanged |
| Published ports and mounted storage | Unchanged |
| Live actual 401 challenge-follow + installed-client SDK validation | 73 passed, 0 failed; 37 aliases / 21 canonical paths |
| Root behavior | Preserved 401 without server-scoped metadata; interleaved probes passed |

Scope inventory: 3 A2A agents, 25 gateways, 0 gRPC services, 19 prompts,
178 resources, 21 servers, 288 tools. Snapshots used PostgreSQL repeatable-read,
read-only transactions. No production refresh was invoked by impersonating Matt.
No tool catalog expansion, issuer/audience change, or access-policy widening was
performed. Source editing was on Windows; execution and builds were on VPSs.

**Still unverified:** ordinary-user browser registration/login/callback/token
exchange and an authorized tool call in the intended client. Discovery success
and administrative readback are not end-to-end OAuth success. Refresh behavior
is established by isolated real-code fixtures, not a live impersonated refresh.

## Protected evidence and rollback

On ovh-app, `/var/backups/contextforge-privacy-20261116T2113Z/` contains:

- Protected before/after container inspections and exact scope snapshots.
- `deployment-config.private.tar`, index verified, SHA-256
  `7b1ef67c20a67a68a49174d190028616af4be968f8139d975187163f2ed2db0f`.
- `scope-differences.private.json` (empty) and `verification-receipt.json`.

The archive/inspections may contain secrets; do not publish their contents.
Rollback is the prior r7 image/configuration through Coolify, **not** a database
restore over concurrent changes. Prior image ID:
`sha256:331ac3cff45dca1290938c01e5158b97f160686b8a3d887d445a728a8efa1142`.

Deployment request/result and real PostgreSQL race evidence are under
`/home/debian/diagnostics/mcp-oauth-20261116/` on ovh-app. Live SDK report:
`/tmp/mcp-oauth-resource-metadata-20261116/live-sdk-matrix-r8.json` in the preserved
devbox on ovh-files. Actual client SDK fixture remains private, not in the image.

Shared Engram topic: `conv_Av7rtW7Ywn8Go-R1uRkb5`.
