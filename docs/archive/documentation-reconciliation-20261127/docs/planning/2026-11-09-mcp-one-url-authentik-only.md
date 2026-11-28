# MCP access: one URL shape, Authentik as the only authorization server

> _Byline: Claude Code · Fable 5.1 · 2026-11-09. Owner statements 08:46–08:51 EST: "almost all of the MCP servers served by ContextForge are broken … OAuth doesn't dynamically discover … VIP servers not accessible"; "they're all supposed to have normalized URLs that match `https://mcp.mitechconsult.com/docstore/mcp`"; "Authentik is supposed to be the authentication server … I don't even know why we have a 3rd authentication gateway"; "pull the newest specifications for MCP, apps, plugins for Claude, ChatGPT and Codex."_

## What the live sweep found (08:47 EST, all 16 `<name>.mcp.mitechconsult.com` hosts)

| Leg | Result |
|---|---|
| Transport (ContextForge, bearer JWT) | **All 16 hosts correct**: 401 + `resource_metadata`, metadata 200, `initialize` ok, `tools/list` count = expected on every one (advocatio 10, coolify 45, court 31, n8n 54, search 10, superindex 4, surrealdb 28, …). All 18 upstream gateways enabled and reachable. |
| Sign-in (OAuth) | **Broken for every dynamic client.** The hosts advertise Authentik `propria-gateway` as authorization server. Authentik 2026.8.0 publishes **no `registration_endpoint`** (DCR) and **no `client_id_metadata_document_supported`** (CIMD). claude.ai "Register automatically", Claude Code `/mcp`, Codex `codex mcp login` and ChatGPT without static credentials all stop there — "does not support dynamic client registration". |
| Path form `https://mcp.mitechconsult.com/<name>/mcp` | Exists for 20 names, but it is served by **propria-tool-runner** (the third gateway): it proxies to ContextForge and advertises **its own** authorization server `https://mcp.mitechconsult.com/oauth/<name>` (DCR + CIMD shim in front of Authentik). `docstore.mcp` also points at that shim (`/oauth/native-docstore`). Names not in its registry (superindex) get a bare `Bearer` challenge. |
| Local clients | Claude Code and Codex configs point at three different shapes: `/servers/<uuid>/mcp` (most), `/docstore/mcp` (one), `superindex.mcp…` (one). The `octopoda` entry points at a deleted server id on `100.72.169.40:4444` → 404 at session start. |

## What the current specs say (pulled 2026-11-09)

- **MCP authorization 2026-07-28**: client registration order is pre-registered client → CIMD → DCR (deprecated) → ask the user. Pre-registration is the spec's answer "when client and server have an existing relationship".
- **Authentik** ([DCR doc](https://docs.goauthentik.io/add-secure-apps/providers/oauth2/dynamic-client-registration/), 2026.8): DCR exists but the registration call **must carry a Bearer token with the `goauthentik.io/oidc/dcr` scope** — "not an anonymous or open registration". MCP clients register anonymously, so Authentik's DCR cannot serve them. CIMD is an open upstream request ([goauthentik#27431](https://github.com/goauthentik/authentik/issues/27431)).
- **claude.ai** custom connectors: "Use your own OAuth client" (client ID, optional secret); callback `https://claude.ai/api/mcp/auth_callback` (already registered).
- **ChatGPT** custom MCP servers: "if static credentials are provided, they will be used" before CIMD/DCR; callback `https://chatgpt.com/connector/oauth/<id>` (regex already registered).
- **Claude Code 2.1.318**: `claude mcp add --transport http --client-id <id> --client-secret --callback-port 8080 <name> <url>`; callback `http://localhost:8080/callback`.
- **Codex 0.160.0**: `codex mcp add <name> --url <url> --oauth-client-id <id> --oauth-client-secret "$MCP_CLIENT_SECRET"`; callback `http://127.0.0.1:<port>/callback[/<callback_id>]`, port fixed with `mcp_oauth_callback_port`.
- **ContextForge 1.1.0** is a resource server (RFC 9728 metadata, token validation; audience = the Authentik client ID, auto-learned). Its "DCR" feature is ContextForge registering *itself* with upstream servers; it is not an authorization server.

**Consequence:** with Authentik as the only authorization server there is no zero-config sign-in today; every client is given the one pre-registered `propria-gateway` client once. That is the MCP spec's pre-registration path and every client above supports it. It becomes zero-config the day Authentik ships CIMD.

## Proposal (default A)

**A — one URL, Authentik only, pre-registered client everywhere.**
1. **Routing**: Traefik labels on the ContextForge container, one block per virtual server: `Host(mcp.mitechconsult.com) && PathPrefix(/<name>/)` → `/servers/<uuid>/mcp` (+ `/sse`), and `/.well-known/oauth-protected-resource/<name>/mcp` → the per-server metadata path. Same mechanism as today's per-host labels, no new code. ContextForge's own challenge path (`/.well-known/oauth-protected-resource/servers/<uuid>/mcp`) stays reachable as it is.
2. **Authorization server**: every virtual server's `oauth_config.authorization_servers` = Authentik `propria-gateway` (docstore's `native-docstore` entry changed to match).
3. **Authentik `propria-gateway`**: add loopback redirect URIs for the CLIs: `http://localhost:8080/callback` (Claude Code, fixed port) and regex `^http://127\.0\.0\.1(:\d+)?/callback(/[A-Za-z0-9_-]+)?$` (Codex). Delete the 20 `https://mcp.mitechconsult.com/oauth/<name>/callback` entries once step 4 is done. Upgrade Authentik 2026.8.0 → 2026.8.5 (it reports itself outdated) as a separate, later step.
4. **Remove the third gateway**: take `/oauth/`, `/.well-known/oauth-authorization-server/oauth/`, `/<name>/mcp` and `/.well-known/oauth-protected-resource/<name>/mcp` off the tool-runner's Traefik rule; it keeps `/runner` (human runner) only. `oauth_bridge.py`, `native_oauth.py` and the `native-docstore-discovery` router go; the domain registry stays as the human runner's map.
5. **Clients**: claude.ai and ChatGPT connectors re-added at `https://mcp.mitechconsult.com/<name>/mcp` with the `propria-gateway` client ID + secret (owner step). Claude Code and Codex: every `mitechconsult` entry rewritten to the path form; the bearer-token form (`CF_MCP_CLIENT_TOKEN`) keeps working and stays for headless use; OAuth entries use `--client-id/--oauth-client-id`. Plugin `.mcp.json` files in `propria-plugins` likewise. Dead `octopoda` entry removed.
6. **Per-host `<name>.mcp…` routers**: kept for 7 days as aliases, then removed, so nothing that still holds the old address breaks on the day.
7. **Verify live**: for every name, anonymous 401 + metadata naming Authentik; `tools/list` with the bearer token = expected count; one real OAuth sign-in each from Claude Code and Codex with the pre-registered client (owner clicks the browser consent; I run the commands and read the result); claude.ai and ChatGPT sign-in reported by the owner.

**Known risk, checked first:** with path routing ContextForge's metadata will name `resource = https://mcp.mitechconsult.com/servers/<uuid>/mcp` while the client connected to `/<name>/mcp`. RFC 9728 lets a client compare the two. If Claude Code or Codex rejects the mismatch on the first sign-in test, the fallback is per-server `oauth_config.resource` (ContextForge 1.1.0 admin setting) — not the tool-runner.

**B — keep the tool-runner shim as the DCR/CIMD front for Authentik**, URLs as in A. Zero-config sign-in for dynamic clients, at the price of the third gateway the owner wants gone. Not recommended.

## Out of scope here
The platform catalog MCP (post-intake catalog), Authentik upgrade, and the `search`/`dev-docs` content split (proposal 2026-11-04 D4).
