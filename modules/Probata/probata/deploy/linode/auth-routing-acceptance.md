# Linode auth and model gateway acceptance

TASK-308 deployed shared PostgreSQL and the auth-routing service on Linode on 2026-12-09. The latest result supersedes the initial 13:48 UTC rehearsal.

## Current authority after the 17:36 UTC Logto-only cutover window

| Workload | Current authoritative runtime and storage | Retained recovery side |
| --- | --- | --- |
| Logto | OVH Logto resumed healthy on PostgreSQL 14. Existing issuer and admin DNS still point to OVH. | Linode Logto is stopped. Its fresh 17:36 UTC restore passed TLS, issuer, JWKS and RLS checks before source resumption. |
| LiteLLM | Linode LiteLLM is healthy and the sole writer on PostgreSQL 18. Tailscale auto-approved Linode for the original `svc:litellm` endpoint at `litellm.tilapia-skilift.ts.net:443`. | OVH's app is stopped and advertisement drained. Its PostgreSQL 16 database remains available for recovery. |
| Existing OVH Platform API | The running container still uses `http://100.72.169.40:4110/v1`. Its existing credential obtained HTTP 200 and 802 model aliases through the active native bridge. | The bridge binds only the original OVH tailnet address and verifies TLS against the stable service hostname. Its source container and FUSE bind were untouched. |

The public DNS patch was rejected by automatic approval review, which requested explicit user-authored approval for the public change. No public DNS changes were applied. Plain public curl from both Windows and Linode confirmed discovery and the RFC metadata alias at HTTP 200 and the admin route at HTTP 302 on the unchanged DNS. Python urllib received Cloudflare error 1010 for the same URLs, an edge browser-signature denial. Direct OVH origin TLS returned the expected 200 and 302 responses. The remaining [cutover procedure](auth-routing-cutover.md) is Logto-only and starts with another fresh snapshot after approval. The paired snapshot is historical. Linode LiteLLM has received requests since that snapshot and its database must remain authoritative.

A second Logto-only snapshot and restore completed at **17:36:02 UTC** after the owner resumed the build. Automatic approval review again rejected the public DNS change. Target Logto was stopped and source Logto resumed healthy; public discovery and its RFC alias returned HTTP 200 and admin returned HTTP 302 at 17:38 UTC. The fresh 11-file snapshot has a verified private off-host copy. See the [Logto-only receipt](../../../../../docs/receipts/2026-12-09-linode-logto-cutover.md) for checksums, retained database and acceptance. No LiteLLM data or lifecycle changed. Another fresh Logto-only snapshot is required after explicit public approval because the source has resumed.

A fresh final paired export at `/data/probata/migration/linode-20261209/auth-routing-final-20261209T144600Z` ended at **14:46:27 UTC**. The manifest SHA-256 is `6a7e179e3e6ccd21aa476966275c34350b784b092943ab977420ea3e2305e5bd`. The archives moved directly from OVH to Linode, passed verification, and have a verified private recovery copy in Chicago storage. The private rehearsal databases remain `logto_staged_20261209_144706` and `litellm_admin_staged_20261209_144706`. The final restore preserved the original role memberships through two PostgreSQL 18 grantor mappings. Logto read back 14 apps, two tenants, two users and 153 policies, and LiteLLM read back 80 DB-managed models and six virtual keys.

The final Linode Logto off-DNS issuer discovery returned HTTP 200 with the exact source JWKS. The source and Linode public key-set fingerprints matched `4e54e6b1a544d23936061c860712388642bc6848a0da9e96eee832e046391884`. Each tenant role saw one own user and zero cross-tenant rows. The admin HTTPS route returned HTTP 302 and discovery advertised `/oidc/reg`.

LiteLLM's free Nemotron 3.5 Lightning alias was verified with synthetic input. The first request returned HTTP 200 and incurred zero cost, but its `length` finish used all 32 tokens on reasoning, so it did not establish a final answer. The authorized bounded correction returned HTTP 200 with nonempty assistant content, `finish_reason=stop`, 132 completion tokens including 129 reasoning tokens, zero cost, and zero retries or fallbacks. Its upstream generation ID was `gen-1796828122-CQO94dQ9E6wR0ICgXn5e`.

## Initial private deployment

| Resource | Coolify UUID |
| --- | --- |
| Linode server | `snqgfjkhypwrseewksjhlava` |
| Propria project | `nbg0ocqqrf91xag492yjqf5i` |
| Production environment | `pqol69twwx07ln6c6ucoplkb` |
| Shared PostgreSQL | `1rwrhnojdeu8fze8b724zeze` |
| Logto and LiteLLM | `bpjfimuqjkqmjdutksizfwfu` |

| Image | Verified identity |
| --- | --- |
| `probata-postgres:18-duckdb` | `sha256:a701611ea6a5716211a93ae2d933aa9cf8722b560ebf77bc80b0f796413888df` |
| `local/propria-logto:1.46.0-dcr-r3` | `sha256:8af0135f1d71144c05285cee98a38eb226a6e85cca7c8b6c4081f90afb3c5bef` |
| `docker.litellm.ai/berriai/litellm:main-stable` (1.111.1) | `sha256:83ead050a8e93842f3468a6cad3c43a0abb267915cdc84a0db8354cfd42dfd7c` |

The PostgreSQL Dockerfile at [deploy/docker/postgres/Dockerfile](../docker/postgres/Dockerfile) matched Git blob `7cb2115cf6fe096dfa9ad927b576a2b861eebfd5`. The running image reports PostgreSQL 18.7. Available extensions include pg_duckdb 1.1.0, PostGIS 3.7.0, pgcrypto 1.4, and pgvector 0.8.7. The app images were streamed from OVH and their local image identities checked after loading. Keep `pull_policy: never` for these locally loaded images.

## Snapshot and database readback

The source export at `/data/probata/migration/linode-20261209/auth-routing` was made online from 13:48:03 through 13:48:10 UTC and transferred directly between servers. The protected directory on Linode contains the same files. The SHA-256 of the bundle's `SHA256SUMS` is `0e4c6d95ddb2e6064550738811b75ead082c848a77aab32611be7aebc13fc702`. Both dumps passed archive listing, full SQL rendering, and checksum verification. The managed PostgreSQL restore readback completed at 14:10:44 UTC.

| Database | Source | Archive | Restored readback |
| --- | --- | ---: | --- |
| `logto` | PostgreSQL 14.25 | 1,141,806 bytes, 917 archive entries | 14 applications, 2 tenants, 2 users, 71 resources, 153 policies across 77 RLS-enabled tables |
| `litellm_admin` | PostgreSQL 16.15 | 1,780,023 bytes, 638 archive entries | 80 database-managed models, 6 virtual keys, 252 Prisma migrations |

The restore preserved database owners and ACLs. Two PostgreSQL 14 role membership statements required mapping their historical grantor to the new PostgreSQL 18 bootstrap role. Their granted roles, members and options were retained. The Metabase database in the source PostgreSQL 16 cluster was outside this export. Casebible remains a separate recovery lane.

## Loopback and ingress contracts

| Service | Backend on `probata` | Published on Linode loopback | Ingress contract |
| --- | --- | --- | --- |
| PostgreSQL | `probata-db:5432` | None | Private Docker network only |
| Logto issuer | `logto:3001` | `127.0.0.1:3001` | `login.mitechconsult.com` preserves its Host and forwarded HTTPS scheme |
| Logto admin | `logto:3002` | `127.0.0.1:3002` | Existing admin host `logto.mitechconsult.com` |
| LiteLLM | `litellm:4000` | `127.0.0.1:4110` | Private Tailscale service `svc:litellm`, now served by Linode |

Logto discovery is `/oidc/.well-known/openid-configuration`, JWKS is `/oidc/jwks`, and DCR is `/oidc/reg`. Its existing [OAuth metadata rewrite](../docker/logto/oauth-metadata.traefik.yaml) preserves the three additional discovery paths. The existing LiteLLM client address is `https://litellm.tilapia-skilift.ts.net`. The live service remains private and advertises on Linode. The original OVH advertisement is drained.

The private Logto discovery returned `https://login.mitechconsult.com/oidc`. The published JWKS matched the live source. The default and admin tenant roles each saw one tenant-local user and zero cross-tenant rows with RLS active. A malformed DCR request returned HTTP 400 and a valid request returned HTTP 201. The fixture was removed from Linode. LiteLLM liveliness returned HTTP 200 and the authenticated `/v1/models` returned 802 names. Interactive owner sign-in and public Logto cutover remain pending. The current authority section records the completed provider inference check.

## Coolify health reporting

Coolify 4.8.0-rc.1 reported Linode reachable and usable with metrics, traffic analytics and Sentinel debugging disabled. Coolify's required Sentinel health reporter remains enabled. The supported API exposes a metrics toggle and the server already matched the requested setting, so this check changed no flags or containers.
