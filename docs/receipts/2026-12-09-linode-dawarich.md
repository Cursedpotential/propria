# Dawarich restored to Linode — December 9, 2026

## Live endpoint and authority

Dawarich is serving from Linode at **https://dawarich.tilapia-skilift.ts.net**. The existing Tailscale service `svc:dawarich` retains its address and hostname. Only the Linode host approval was added; no ACL or auto-approval policy was broadened. Linode node `nq8HmnQAmF11CNTRL` is approved manually and configured ready. The old OVH service advertisement is drained.

The original OVH Rails application and Dragonfly container are stopped and retained. The source Coolify application `qydeoikhl57nxtqyepn05gyz` already had automatic deployment disabled; that setting was verified and preserved. Its prior configuration is saved privately on the owner's control workstation.

The target uses the [two-service deployment](../../modules/Probata/probata/deploy/linode/dawarich.yaml): one Rails web application and one Dragonfly process. It uses the existing shared PostgreSQL 18 container through `probata-db:5432`; no additional PostgreSQL or separate Sidekiq container was added.

## Exact runtime and current data

| Component | Restored version or content |
| --- | --- |
| Rails image | Exact source image `sha256:b8ee8d9fdff92a9d6ca570f98e0e875624f4bfb24b61363f8246bba124d5849d`, locally tagged `local/propria-dawarich:20261209-b8ee8d9fdff9`; no upgrade |
| Dragonfly image | Exact source image `sha256:9e1cef2265638959a81e43a96913b01f0532ace8665f3684fe24036a425ce68e`, Dragonfly 1.30.0 |
| PostgreSQL database | Current `dawarich`, original `dawarich` role and password retained, on the shared target PG18 |
| Source application freeze | `2026-12-09T17:44:26.559400093Z` |
| Final logical dump | Cutoff `17:45:11Z`, 40,489,989 bytes; SHA-256 `e89abe014bead63640ac177df74b8a3b1812be262cf56c30447db1db74d323ab` |
| Application files | 722 files, 49,548,354 bytes across `public`, `storage` and `watched`; complete source/target file hashes matched |
| Dragonfly files | 45 snapshot files, 91,742,208 bytes; complete source/target file hashes matched before starting the target |
| Existing user data | 1 user, 55,919 points, 5,436 tracks and 1 import |

Source files were copied directly between the two servers. The final application file synchronization occurred after the source Rails process stopped. Dragonfly received an explicit SAVE and a clean shutdown before the final snapshot copy. Its source queue had 18 queues, including 64,261 pending reverse-geocoding jobs; the other listed queues, scheduled set and retry set were empty.

The target PostgreSQL restore completed successfully. Source PostGIS was 3.6; the existing target PostgreSQL image provides PostGIS 3.7. The application accessed its real restored rows successfully.

## Live checks

At **17:57:15 UTC**, an independent request from `ovh-app` to the existing HTTPS service verified:

| Request | Result |
| --- | --- |
| Authenticated `GET /api/v1/health` | HTTP 200, status `ok`, authenticated response header |
| Authenticated `GET /api/v1/points?per_page=1` | HTTP 200, one actual point returned |
| `GET /users/sign_in` | HTTP 200, sign-in HTML |

The owner's Windows control endpoint also received HTTP 200 from the sign-in page. The first HTTPS probe timed out while Tailscale obtained the target's ACME certificate; issuance completed, and the subsequent authenticated checks passed with normal certificate verification.

The private verification payloads contain only HTTP statuses and record counts; no coordinates or API credentials were printed or placed in this repository.

## Background processing is deliberately paused

The source embedded Sidekiq concurrency was 8. It was reduced to 2 for the consolidated host. Once the restored worker started, its existing reverse geocoder repeatedly raised `Geocoder::OverQueryLimitError`. The deployed handler catches that error, so continuing would consume the pending queue without completing geocoding.

The target application was stopped cleanly and configured with **`SIDEKIQ_EMBEDDED=false`**. Its attempted-startup Dragonfly state was saved separately at:

`/data/probata/migration-20261209/dawarich/target-queue-before-pause-175023/`

The original, unchanged source Dragonfly snapshot was restored before user traffic moved to Linode. This restored the original **64,261 pending reverse-geocoding jobs**; a later live count confirmed they remained queued with workers off. During the startup attempt, 201 entries had been dequeued. The target database showed **zero point updates after the source freeze**; the latest point update remained `2026-12-09T03:50:24.920197`. The exact deployed fetcher also skips already-geocoded records unless explicitly forced.

Both the untouched source snapshot and the attempted target snapshot remain available. No queue snapshot was deleted. Before re-enabling embedded jobs, resolve the geocoder's existing quota/configuration problem and retain the target concurrency of 2. No paid provider plan, new geocoder, additional worker container or monitoring stack was added.

A settled sample with workers disabled used approximately **259.3 MiB for Rails and 54.37 MiB for Dragonfly**. This sample does not represent a full import workload.

## Authentication boundary

The existing API keys, password hash, application secret and OIDC configuration were preserved. The source OIDC configuration still names `Keycloak` at:

`https://id.int.mitechconsult.com/realms/propria`

That issuer hostname did not resolve from Linode during verification. The existing authenticated API and sign-in page work, but a new interactive SSO login has **not** been verified. A Logto transition must preserve the existing user's identity and data ownership; no new user or silent identity remapping was performed here.

## Private runtime paths

- Compose: `/data/probata/deploy/linode/dawarich.yaml`
- Environment file, root mode 0600: `/data/probata/secrets/dawarich/app.env`
- Application volumes: `/data/probata/volumes/dawarich/{public,storage,watched}`
- Dragonfly volume: `/data/probata/volumes/dragonfly`
- Migration evidence: `/data/probata/migration-20261209/dawarich/`
- Database restore receipt: `/data/probata/migration/linode-20261209/core-live/db/dawarich-receipt.json`

The target web port is bound only to `127.0.0.1:3000` and published privately through the existing Tailscale service. Dragonfly has no published host port.
