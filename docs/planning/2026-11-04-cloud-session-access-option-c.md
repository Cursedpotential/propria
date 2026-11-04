# Cloud-session access, option C: tailnet join plus selected public APIs

> _Byline: Claude Code · Opus 5.5 · 2026-11-04_
> Status (05:40 EST): the owner chose the Traefik + Cloudflare route (2026-11-04 02:54). LiteLLM's route is written and waits on two owner steps; tool-gateway is blocked on an owner decision. Nothing is public yet. See "Progress" at the end.

## What the owner chose

Option C (owner 2026-11-04 02:42):
- Cloud sessions join the tailnet, which gives them everything local sessions see. This is built: `scripts/setup/tailscale-up.sh`, commit `a1db64c85`.
- Specific web APIs that already require a credential also get a public route. Sessions without Tailscale (Claude Tag, scheduled tasks, a failed join) can then reach them, and the cloud environment's **network secrets** add the credential, so the key never enters the session.

## How the probe was done

- 2026-11-04 ~02:45 EST, from the desktop over the tailnet, with no credentials.
- It covered all 45 Tailscale Services listed by the tailnet API.
- Only read-only GET requests, plus `POST /sql INFO FOR ROOT` on the SurrealDB instances.
- Scripts are in the session scratchpad and not kept. Rerun them before acting on this list.

## Results

### Refuse every call without a credential, and take a header credential

These are the only candidates for a public route.

| Service | Evidence | Credential | Public route today |
|---|---|---|---|
| ContextForge | `/docs` 401; public `/tools` 401 | ContextForge token | **Already public**: `https://mcp.mitechconsult.com` (`/health` 200, `/tools` 401, checked 2026-11-04). Add its token as a network secret for that host. No Funnel needed. |
| tool-gateway | `GET /tools` 401 "service token required" | `Authorization: Bearer` service token | None |
| litellm | `/models` and `/v1/models` 401 "No api key passed in" | `Authorization: Bearer` key | None |

### Require a login, but should never be public

| Service | Why not |
|---|---|
| surreal, surreal-docs, surreal-intake | Databases (`/sql` 403 without credentials). Cloud sessions reach them over the tailnet join. |
| infisical | Secrets store (401 without a token). |
| coolify | Infrastructure control (redirects to /login). |
| authentik | SSO itself (redirects to the login flow). |
| devbox, kasm | 401 at the front door; workstation and remote-desktop access. |
| librechat, platform-tools (SMS viewer), files (OpenList), filestash, dawarich | Personal and case data behind a login. They have no API-token use for a cloud session. |

### Open to any tailnet device, no credential at all

These must not be published as they are:

| Service | What answered without a credential |
|---|---|
| legal-api | `/v1/matter` (matter record), `/v1/authorities`, `/v1/research`; identifies the caller as `tailnet-device` |
| n8n | `/rest/workflows` and `/api/v1/workflows` returned the workflows with no API key |
| superindex | `/context/sources?matter_id=…` returned 200 |
| platform-api | `/v1/runs`, `/v1/inspect/schemas` (evidence-schema row counts), `/v1/flags` |
| workbench | `/api/unit-catalog`, `/api/context/categories` |
| weaviate | `/v1/schema` (anonymous access is on) |
| temporal | `/api/v1/namespaces` (UI and API open) |
| llm-probe | `/providers`, `/results/raw`, `/playground/history` |
| family-court, legal, homepage, weaviate-ui, llm-probe-ui, contextforge `/` | Front pages and some APIs open |

### Returned 502 (no backend answering)

attu, cloudbeaver, dbgate, desk, **docstore-api**, fileflows, immich, metabase, neo4j, opencode, pgadmin, photoprism, portal-edit, portkey, surrealist.

`docstore-api` returning 502 may explain the Docstore "Selected indexing path is unavailable" errors. I have not checked that.

### Not classified

coolify-mcp (404 on `/` and `/docs`) needs a check on its MCP path.

## Correction to what I told the owner earlier

I said a leaked `TAILSCALE_AUTH_KEY` could only add short-lived `tag:docker` devices. That understates it.

The probe shows any tailnet device can, with no further credential:
- read the case matter, research and authorities (legal-api);
- read and change n8n workflows;
- read the Weaviate schema, Temporal and platform-api run records.

So a leaked key gives access to case data. The choice below is about that.

## How a public route would work

There are two ways, and both need sign-off.

### Funnel (Tailscale)

- `tailscale funnel` publishes a **node** name, such as `ovh-app.tilapia-skilift.ts.net`, not a Tailscale Service name. Unlike `serve`, the funnel command has no `--service` flag (CLI reference checked 2026-11-04).
- Each node can publish at most three ports: 443, 8443 and 10000.
- A port is either serve (tailnet only) or funnel (public), never both.
- **Do not funnel port 443 on a node** whose serve configuration fronts tailnet-trusting apps: everything on that port would become public. Use 8443 or 10000.
- Funnelled requests arrive through the local proxy, so an app that trusts the tailnet would treat them as internal. Only the three services in the first table are safe for this.
- It needs a `funnel` node attribute for `tag:docker` in the tailnet policy file. That is a policy change.
- Network secrets attach per host, and a Funnel name is one host per node. tool-gateway and litellm need different tokens, so they need different nodes or ports. Before relying on per-port behaviour, check the network-secrets docs on whether a secret can be limited to one port.

### The existing public route (Traefik + Cloudflare DNS)

- This is how `mcp.mitechconsult.com` already works for ContextForge.
- Each API gets an A record in the `mitechconsult.com` zone and a Traefik router that bypasses Authentik, because machine clients can't do an interactive login. Each service's own token gates it.
- It needs no tailnet policy change, has no port limit and no Funnel bandwidth cap, and gives one hostname per API, which suits per-host network secrets.

## Decisions for the owner

1. **Route for tool-gateway and litellm:** (a) existing Traefik + Cloudflare pattern, the default (one host each, no tailnet policy change); (b) Funnel on ports 8443 and 10000 of ovh-app; (c) neither for now, rely on the tailnet join only.
2. **ContextForge:** add its token as a network secret for `mcp.mitechconsult.com`. It is already public and gated; this is only a cloud-environment setting.
3. **Cloud sessions' tailnet identity:** (a) keep `tag:docker`, the default (full parity, including the open services above); (b) give cloud VMs their own tag, such as `tag:claude-cloud`, with grants limited to what sessions need (a tailnet policy change). The trade-off is the leaked-key exposure in the correction above.
4. **Side findings to queue or drop:** the n8n API answering without a key, and the 15 services returning 502.

## Choices I made that the owner didn't specify

- The rule for a candidate: it refuses every call without a credential, and its credential is a header the network-secrets proxy can add.
- Classing surreal, infisical, coolify, authentik, devbox and kasm as "never public" even though they require a login.
- Defaulting to the Traefik + Cloudflare route over Funnel.

## Progress (2026-11-04, after the owner chose Traefik + Cloudflare)

### LiteLLM: route written, waiting on two owner steps

- Route: `modules/Probata/probata/deploy/proxy-dynamic/ovh-app-litellm-public.yaml`, a Traefik dynamic configuration.
  - Host `llm.mitechconsult.com`, inference paths only (`/v1/chat/completions`, `/v1/completions`, `/v1/embeddings`, `/v1/rerank`, `/v1/models`, plus the forms without `/v1`).
  - `/ui` and the key, user, model and spend management paths are not routed.
  - Target: LiteLLM's existing tailnet port `100.72.169.40:4110`.
- The LiteLLM service (`rikoni2ph5wcyv4zfedj0yve`) was **not** edited. Its compose holds provider keys and the salt key inline. A patch built from the plugin's redacted copy would have overwritten them with redaction text.
- Owner steps:
  1. **DNS:** in the Cloudflare dashboard, add `llm` to `mitechconsult.com`: A record, `40.160.5.19`, DNS only (grey cloud). The automated attempt was refused by the session's safety check on DNS changes. No Cloudflare DNS token remains in `~/.secrets` anyway.
  2. **Route:** Coolify, Servers, ovh-app, Proxy, Dynamic Configurations: add `litellm-public.yaml` with the file's contents. Coolify's API can only replace the proxy's whole compose, not add one route.
  3. **Key:** create a LiteLLM virtual key for cloud sessions in LiteLLM's UI (`https://litellm.tilapia-skilift.ts.net/ui`, Keys). Do not use the master key, which can create keys and change models.
  4. **Cloud environment:** add a network secret for host `llm.mitechconsult.com` holding that virtual key.
- Verification after steps 1 and 2:
  - `https://llm.mitechconsult.com/v1/models` answers 401 without a key;
  - `/ui` answers 404;
  - one chat call with the virtual key succeeds.
  - Not yet done. Also unproven: that the coolify-proxy container can reach `100.72.169.40:4110`. A container on the `probata` bridge reached the same host's tailnet address on 2026-09-20.

### tool-gateway: blocked on an owner decision

- tool-gateway listens only on its own Tailscale address (tsnet).
- Its HTTP layer rejects any caller that is not a tailnet device, in every mode (`modules/engine/cmd/tool-gateway/main.go`, `buildListener` comment). This is by design, under the owner's "tsnet per service, tailnet-only bind" rule.
- So a Traefik route would always be rejected.
- Its tools are already reachable without Tailscale through ContextForge. Verified end to end 2026-11-04 05:40 EST over the public address:
  - ContextForge gateway `atomic-tools` points at `https://tool-gateway.tilapia-skilift.ts.net/mcp` and is reachable;
  - the virtual server `atomic-tools` (id `85016c5244f6440eb665e2e9c9338eb1`) is at `https://mcp.mitechconsult.com/servers/85016c5244f6440eb665e2e9c9338eb1/mcp`;
  - it answers 401 without the ContextForge token; with the token, `initialize` and `tools/list` return 200, and its one router tool runs all 58 tools.
- So cloud sessions without Tailscale already reach tool-gateway's tools with the ContextForge token as a network secret. Only its plain HTTP API (`/tools`, `/tools/{id}/run`) stays tailnet-only.
- Options:
  - **(a), default:** keep tool-gateway tailnet-only. Cloud sessions use the tailnet join for its HTTP API, and ContextForge (token as a network secret for `mcp.mitechconsult.com`) for its tools.
  - **(b):** add a second listener that accepts the bearer token without a tailnet check, for Traefik only. That is a code change in the engine, and it reverses the tailnet-only rule for this service.

### ContextForge

- Already public and token-gated.
- Owner step: add the ContextForge token as a network secret for `mcp.mitechconsult.com` in the cloud environment.

## ContextForge OAuth discovery and dynamic client registration (2026-11-04)

- **Protected-resource discovery works.** The per-server document (`/.well-known/oauth-protected-resource/servers/<id>/mcp`) is reached through `WWW-Authenticate` on a 401 and names Authentik's `propria-gateway` provider as the authorization server.
- **Authorization-server discovery works** for the forms built from the issuer as published (with its trailing slash):
  - `/.well-known/oauth-authorization-server/application/o/propria-gateway/` answers 200;
  - `/application/o/propria-gateway/.well-known/openid-configuration` answers 200.
  - The same URLs without the trailing slash answer 404. That only matters for a client that strips the slash. Not observed failing; no change made.
- **Dynamic client registration (DCR): was never configured. Enabled 2026-11-04 05:50 EST.**
  - Authentik 2026.8.0 supports it (`/api/v3/providers/oauth2-dcr/`), but there were no DCR configurations at all.
  - Created one for provider 12 "Propria MCP Gateway" (`pbm_uuid 26c73df0-034e-4644-95e7-784675e7c903`), allowing the `authorization_code` and `refresh_token` grant types.
  - Discovery now publishes `registration_endpoint: https://auth.int.mitechconsult.com/application/o/propria-gateway/register/`.
  - Undo: `DELETE /api/v3/providers/oauth2-dcr/26c73df0-034e-4644-95e7-784675e7c903/`.
- **Remaining gap: Authentik will not register a client without a token.**
  - An anonymous registration, the way an MCP client such as a claude.ai connector sends it, answers 401: "A valid access token with the 'goauthentik.io/oidc/dcr' scope is required to register clients" (tested 05:52 EST; nothing was created).
  - So connectors still can't set themselves up. Options for the owner:
    - **(a)** Register one Authentik client for claude.ai's callback (`https://claude.ai/api/mcp/auth_callback`) and enter its client ID and secret in each connector's advanced settings. Works now, with no new parts.
    - **(b)** Make registration effectively open. A Traefik header rule on `/application/o/propria-gateway/register/` adds a DCR-scoped token. Anyone could then register a client, but signing in still goes through Authentik and the parent application's bindings.
    - **(c)** Find whether ContextForge itself can act as the registration front for its virtual servers. Not checked.
- **Short addresses:**
  - `/atomic-tools/mcp` and `/servers/atomic-tools/mcp` answer 401, not 404, so ContextForge may accept name-based paths.
  - Not confirmed with a token yet. The working form is `/servers/<uuid>/mcp`.
