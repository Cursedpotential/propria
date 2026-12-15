# Dawarich private hostname verification

## Approved web transfer and retest

After owner approval, I compared all 286 schema migrations and 24 data migrations with the live database immediately before the stop. Neither set had pending entries. The [web-only application](../../modules/Probata/probata/deploy/linode/dawarich-web.yaml) came from Propria commit `91b494211dbb105120675c62a449542922a39027`. The hosted Coolify connector queued deployment `ul0blvsp5jxjr0u22epagdmm` for [the Linode application](https://coolify.int.mitechconsult.com/project/nbg0ocqqrf91xag492yjqf5i/environment/pqol69twwx07ln6c6ucoplkb/application/c5z6dw9soxa05cvnj6sm1y8k). Coolify returned that commit and finished. Both hosted CLI and API then reported `running:healthy`.

The web image is still `sha256:b8ee8d9fdff92a9d6ca570f98e0e875624f4bfb24b61363f8246bba124d5849d`. All three host mounts and the loopback binding remain. Embedded workers remain paused. PostgreSQL and Dragonfly retained their December 9 start times. After the switch the migration comparison still passed. Before and after, the database contained one user, 258 countries, 55,919 points and 5,436 tracks.

The [watched proxy configuration](../../modules/Probata/probata/deploy/linode/proxy/propria-private-apps.yaml) now sends the original Host to Rails on the private network. Live SHA-256 is `d9b19d4630d4aa0f965748580e2786c9e577e82857bc767bccb5ee99228ee3e7`. Windows, Hetzner and Linode each received the same HTTPS results with certificate validation enabled.

| Request | Current result |
| --- | --- |
| Fresh root, then root and map with the app-issued session cookie | 302 to `https://dawarich.int.mitechconsult.com/users/sign_in` in all three cases |
| Sign-in, recovery, unlock and health pages | 200 |
| Map via Linode public address with private TLS name | 403 |
| Password form with existing Windows service profile and fresh authenticity token | 422. The signed-in map remains unverified. No credential was changed. |

The prior Keycloak issuer is retired. A Logto identity migration was outside the authorized web-only transfer. The former unmanaged Rails container remains stopped for rollback. Its proxy backup is outside the watched directory at `/data/coolify/proxy/propria-private-apps.before-91b494211.bak`. The older combined definition is historical for the web process. Do not start it alongside the Coolify web process because the port, aliases and files are shared.

## Before the transfer

Verified from Linode on December 14, 2026 Eastern with TLS certificate validation enabled. The requested app origin is `https://dawarich.int.mitechconsult.com`.

| Live request | Result |
| --- | --- |
| Fresh `GET /` | 302 to the custom hostname at `/users/sign_in` |
| `GET /users/sign_in` | 200 and a host-only `_dawarich_session` cookie |
| `GET /` replaying the app-issued cookie | 302 to `dawarich.tilapia-skilift.ts.net/users/sign_in` |
| `GET /map/v2` with or without that cookie | 302 to `dawarich.tilapia-skilift.ts.net/users/sign_in` |
| `GET /users/password/new` and `GET /users/unlock/new` | 200 on the custom hostname |
| `GET /map/v2` forced to the Linode public address with the private TLS hostname | 403 |

The sign-in form and its account links use relative paths. Its OIDC form still names Keycloak, whose [retired issuer was already documented](2026-12-09-linode-dawarich.md#authentication-boundary). The session-cookie check used an anonymous session issued by the live app. An authenticated browser session remains unverified.

The [Linode Traefik route](../../modules/Probata/probata/deploy/linode/proxy/propria-private-apps.yaml) replaces the client Host with the MagicDNS upstream. Its root redirect applies only before the session cookie has been issued. The deployed Rails production config reads `APPLICATION_HOSTS` at startup, and that allowlist excludes the custom hostname. Direct requests to live Rails returned 403 when either `Host` or `X-Forwarded-Host` contained the custom hostname. The same request with the MagicDNS hostname in both headers returned its absolute MagicDNS redirect. Rails explicitly exempts `/api/v1/health` from the host check.

The live Linode Rails container belongs to Compose project `propria-dawarich` at `/data/probata/deploy/linode/dawarich.yaml` and reads its startup environment from `/data/probata/secrets/dawarich/app.env`. The live Compose file matches the [repository source](../../modules/Probata/probata/deploy/linode/dawarich.yaml) at SHA-256 `3ded60297d44cbec94bf29d3cc6b9943f0192359e84b8804e241df9f5e0de0e5`. The running container has no Coolify management labels. Coolify can reach `linode-propria` and lists the retained `dwarich` app on `ovh-files` as exited and unhealthy. That application uses the historical Compose path `/deploy/dwarich/docker-compose.yml`. Coolify's Services inventory showed no Dawarich service.

The existing Tailscale Serve service forwards to `127.0.0.1:3000`. The Linode Traefik instance uses 3.8 with no configured rewrite plugin. Its native headers middleware can assign a fixed response value, while its redirect middleware acts on the request URL. Neither it nor the existing Tailscale Serve configuration provides a scoped dynamic rewrite of the app's existing redirect targets. The Linode and Hetzner host-service and running-container inventories showed no Nginx, Caddy, HAProxy, or Envoy instance available for this route. Traefik resolves `dawarich-app` on the shared `probata` network and received the app's `ok` health response across that bridge. [Traefik middleware](https://doc.traefik.io/traefik/v3.8/reference/routing-configuration/http/middlewares/overview/), [Traefik header settings](https://doc.traefik.io/traefik/v3.8/middlewares/http/headers/), [Tailscale Serve options](https://tailscale.com/docs/reference/tailscale-cli/serve).

The watched proxy file and local file matched SHA-256 `0a615d395d22dd3e7a10e868dcf94e2ae83feb86ce29617fa66c795f7b8304f0`. The local Git blob matched `d924809c8`, including the existing Holdings routes. No runtime changes were made. A canonical-host repair requires updating the Rails allowlist and recreating the existing web container so it reads the new value, then forwarding the original host through Traefik to Rails on the shared `probata` network. The deployment change and authenticated sign-in verification remain open under [TASK-293](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-293).

Coolify's documented Git-backed Raw Compose mode starts the definitions supplied to it. A web-only ownership transfer would require a Git-backed definition scoped to the existing Rails image and host configuration, keeping the current PostgreSQL and Dragonfly connections, the external `probata` network and `dawarich-app` alias, the existing mounts, the loopback-only port, and paused embedded workers. The running Rails container would have to stop before Coolify starts the replacement, since both use `127.0.0.1:3000` and the same alias. The existing startup entrypoint also runs schema and data migrations and conditional seeds. The handoff would need explicit approval and a rollback path to the retained web container. [Coolify Git-backed Raw Compose documentation](https://coolify.io/docs/docs/applications/builds/docker-compose#raw-compose-deployment-for-an-application).
