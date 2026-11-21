# Keycloak replaces Authentik — one authorization server that MCP clients can register with

> _Byline: Claude Code · Fable 5.1 · 2026-11-09. Owner, 08:56–09:05 EST: "Then replace it … Or Keycloak. Fine. Replace it with something that works. Make it work." and "include Muse AI by Meta". Supersedes plan A in `2026-11-09-mcp-one-url-authentik-only.md` (its URL-shape and tool-runner-removal parts carry over; its "pre-registered client in every app" part is dropped)._

> **Status 2026-11-12 (Claude Code · Opus 5.5):** (a), (b) done 11-09; (d) done, all 24 public routes on oauth2-proxy; (e) done for the Workbench, Family Court, Legal, Dawarich, OpenList, ContextForge and the agent client `propria-agents`; LiteLLM needs one more deploy, Coolify needs Matt's OAuth setting; (c) and (f) not touched by this run; (g) done 2026-11-12 (owner "kill authentik": backed up to B2, unrouted, stopped); deleting the stopped Coolify app and its volumes waits on Matt. Receipt: `docs/receipts/2026-11-11-keycloak-cutover.md`.

## Clients that must sign in

claude.ai, ChatGPT, **Meta Muse**, Claude Code, Codex. Muse adds a hard requirement: it is added by URL and signs in with OAuth only — there is no field for a client ID ([Meta Muse custom connectors](https://anythingmcp.com/guides/clients/muse)) — so the authorization server **must** accept anonymous dynamic registration (DCR) or Client ID Metadata Documents (CIMD).

## Why Keycloak

Authentik 2026.8 cannot do that: its DCR needs a Bearer token (no anonymous registration) and it has no CIMD. Keycloak 26.8.2 (2026-11-05) has RFC 7591 DCR **supported**, anonymous registration available through client-registration policies, CIMD **experimental**, and an [official MCP authorization-server guide](https://www.keycloak.org/securing-apps/mcp-authz-server) with Claude Code and VS Code walk-throughs. Every client above falls back to DCR when CIMD is absent. **Amendment 2026-11-21:** CIMD is disabled in the deployed 26.8.2 configuration because its strict metadata parser rejects unknown extension properties, including Codex/ChatGPT's `token_endpoint_auth_methods_supported`, contrary to RFC 7591. Anonymous DCR remains the selected cross-client path until the upstream lenient-parser fix is available in a stable Keycloak release.

## Two things the owner must know

1. **Open registration.** The realm's anonymous "Trusted Hosts" policy is removed (claude.ai, ChatGPT and Muse register from their clouds, so hosts cannot be listed). Registration only creates a client record; a **token still requires the owner's Keycloak login**, and ContextForge still validates every token. Cap: the Max Clients policy.
2. **New identities in the SSO apps.** Keycloak's `sub` is a UUID; Authentik's was a hashed id. Client IDs and secrets are carried over so each app only changes its issuer URL, but Coolify, LiteLLM, Temporal UI, Dawarich and OpenList may see a "new" user on first login; admin rights are re-granted in each as part of that step.

## Defaults chosen here (owner can veto any)

| Item | Default |
|---|---|
| Hostname | `https://id.int.mitechconsult.com` (new; `auth.int` stays Authentik until removal). Public through Traefik on ovh-app, Let's Encrypt. |
| Deployment | Coolify compose from Git, `modules/Probata/probata/deploy/keycloak.yaml`: `quay.io/keycloak/keycloak:26.8.2` + its own `postgres:18-alpine`, bind mounts under `/data/probata/volumes/keycloak/`, tailnet port `${BIND_IP}:9076`, credentials from the Coolify environment. |
| Realm | `propria`. Users: Matt (`msalem85`), service accounts `propria-automation`, `devbox`. |
| Audience | One stable audience, `https://mcp.mitechconsult.com`, emitted by a default client scope's Audience mapper so every dynamically registered client's token carries it; every ContextForge server's `oauth_config.resource` = that value. Resource Indicators stay off so Keycloak ignores the `resource` parameter instead of rejecting unknown values. |
| Registration | DCR is the proven and deployed path. CIMD is disabled on Keycloak 26.8.2 because its experimental parser rejects valid extension properties used by Codex/ChatGPT; automatic clients fall back to anonymous DCR. |
| Forward-auth | `oauth2-proxy v7.15.6` (keycloak-oidc provider, cookie domain `.int.mitechconsult.com`) replaces the `authentik-forwardauth` middleware on the ~24 public routes; it sits on the Docker network, so the Tailscale-VIP raw-TCP hop in `propria-public-portal.yaml` goes away. |
| Overlap | Keycloak and Authentik both run for hours, not days; Authentik is removed when the last consumer has moved. Stated exception to "no parallel stacks". |

## Sequence (each step verified alone)

- **(a)** Deploy Keycloak; build realm, clients (same ids/secrets), scopes, audience mapper, DCR policies; **prove on one existing host**: discovery shows `registration_endpoint`; anonymous `POST …/clients-registrations/openid-connect` returns a client; a token carrying the audience passes `tools/list` on `superindex.mcp` with its `oauth_config` pointed at Keycloak. One owner login click (Claude Code `/mcp`) closes the loop.
- **(b)** Repoint all 16 ContextForge servers' `oauth_config` to Keycloak (`docstore` included); ContextForge UI SSO to Keycloak.
- **(c)** Path routers `https://mcp.mitechconsult.com/<name>/mcp` on the ContextForge container; tool-runner loses `/oauth/*`, `/<name>/mcp` and `/.well-known/...` (keeps `/runner`); per-host `<name>.mcp` routers kept 7 days as aliases.
- **(d)** oauth2-proxy deployed; `propria-public-portal.yaml` middleware swapped; `X-authentik-*` header consumers checked first.
- **(e)** OIDC apps re-pointed one by one: Coolify, LiteLLM, Temporal UI, Dawarich, OpenList, Workbench API (machine clients).
- **(f)** Clients: claude.ai, ChatGPT and Muse connectors added at the path URLs with automatic registration; Claude Code / Codex / plugin `.mcp.json` entries rewritten to the path form (bearer-token entries keep working).
- **(g)** Authentik stopped and removed (Coolify app, Tailscale `svc:authentik`, Traefik routes, `*.bak` files to B2 per the archive rule), DNS for `auth.int` retired; LOG entry; docs conformed.

## Receipts
`docs/receipts/keycloak/` — realm export (no secrets), DCR proof, token/tools-list proof, per-step live checks.
