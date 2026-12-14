# Private DNS application routes

Verified on December 14, 2026 Eastern. The watched Traefik files use the existing HTTPS entrypoint and Tailnet allowlist. Requests to the Linode and Hetzner public addresses used each application's private hostname for TLS SNI. TLS verification remained enabled.

| Name under `int.mitechconsult.com` | Tailnet application evidence | Public-origin result |
| --- | --- | --- |
| `coolify` | Hetzner dashboard `/login` returned 200. The new routers use Coolify's existing dashboard, Reverb, and terminal services. A bare `/app/` request returned 404. | 403 |
| `dawarich` | A first-visit GET of `/` followed a same-host redirect and returned 200 at `/users/sign_in`. The existing session-cookie path keeps routing to the app. | 403 |
| `docstore-api` | `/health` returned 200 from the existing Docstore HTTP service. | 403 |
| `filestash` | Existing anonymous entry redirected to Logto, and `/oauth2/auth` returned 401 without a session. | 403 |
| `holdings` | An authenticated depth-zero WebDAV `PROPFIND /` returned a multistatus with one root entry. Anonymous requests carrying a caller-supplied Tailnet identity header returned 401. | 403 |
| `legal-api` | `/health` returned 200 through the existing Legal API service. | 403 |
| `litellm` | An authenticated `GET /v1/models` using the existing devbox gateway credential returned 802 model records. Anonymous calls returned 401. | 403 |
| `opencode` | An authenticated `GET /global/health` using the existing native Basic credential returned healthy and version 1.19.5. Anonymous calls returned 401. | 403 |
| `seafile` | The existing `/api2/ping/` returned 200 and `"pong"`. | 403 |
| `spacedrive` | The existing Logto client issued its authorization request with the new exact private callback. The original MagicDNS URL still used its original callback. The private `/oauth2/auth` returned 401 for an anonymous request. | 403 |
| `surreal`, `surreal-docs`, `surreal-intake` | `/version` returned `surrealdb-4.0.1` on each hostname. The Docs and Intake services also returned 200 from `/health`. | 403 each |
| `unity-catalog` | The existing Unity REST catalog-list endpoint returned two catalogs. | 403 |
| `workbench` | The existing `/health` recovered to HTTP 200 after the Linode resource pressure subsided. | 403 |

Dawarich uses the existing MagicDNS service upstream. The app can still generate absolute redirects to its configured MagicDNS hostname after its first sign-in page. The root redirect applies only to a GET without the app's existing session cookie. The Rails app and paused queue workers were left in their existing deployment.

Spacedrive's existing Logto application retains the original exact callback and adds `https://spacedrive.int.mitechconsult.com/oauth2/callback`. Its deployed OAuth proxy derives the absolute callback from each incoming origin using `redirect_url = "/oauth2/callback"`. The Coolify application restart targeted only `spacedrive-auth`. The owner email allowlist, native Basic authentication, and cookie configuration were preserved. The callback is verified through the live authorization response. A fresh owner browser login and file open remain to be verified.

An existing OVH `temporal.int` UI loaded HTML but its `/api/v1/namespaces` returned 503 because its configured `temporal-server` name no longer resolves. The private route work left its deployment to the existing Temporal lane. The active Linode devbox is explicitly headless. Its interactive OpenCode endpoint has its own verified private route.

The candidate `platform-api.int` alias through the existing Workbench upstream returned 200 from `/health` and `/v1/me` inside the Tailnet and 403 from the public origin. The live no-credential identity read granted `is_owner: true` and `may_decide: true` even though the route stripped caller-supplied identity headers. The candidate was removed from the watched file, and its private `/v1/me` returned 404 afterward. The same credential-free request to existing `workbench.int.mitechconsult.com` and `platform-api.tilapia-skilift.ts.net` still returned 200 with both owner flags set. Establish an identity-preserving upstream before serving the new alias.

Source files are [Hetzner private Traefik routes](../../modules/Probata/probata/deploy/hetzner/proxy/propria-private-apps.yaml) and [Linode private Traefik routes](../../modules/Probata/probata/deploy/linode/proxy/propria-private-apps.yaml).
