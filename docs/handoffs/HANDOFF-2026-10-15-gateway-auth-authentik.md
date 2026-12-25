# HANDOFF — Gateway auth: Authentik identity for ContextForge, databases, and management tools (2026-10-15)

> _Byline: Claude (cloud session) · Opus 5.5 · 2026-10-15; step 0 finished by Claude Code (desktop) · Opus 5.5 · 2026-10-15_
STATUS: SERVER CONFIGURATION APPLIED — revised browser-OAuth/native-machine design below; browser end-to-end acceptance pending
BUILD_STATUS: N/A (infrastructure configuration; verify with live calls)
Plan doc (owner-facing): https://claude.ai/code/artifact/ad7d313e-e5d9-4c8d-96f8-07ccfc3081e6

## Current owner decision and implementation — supersedes the historical plan below

Owner revised the scope in this chat: **Authentik OAuth for ChatGPT and Claude.ai;
ContextForge-issued tokens for machine clients; retain ContextForge 1.0.4; defer
direct database/application access.** PostgreSQL recovered and remains in use;
the briefly discussed SQLite migration was not performed.

One combined **propria** endpoint now exposes 192 tools from the ten existing groups:

`https://mcp.mitechconsult.com/servers/320572d2bdd440f3ac61c8b64418d7b3/mcp`

Authentik app `propria-gateway` / provider 12 and the human ContextForge account are
configured. All existing group endpoints retain native-token access and now advertise
OAuth. The new exact ChatGPT callback ending `fFFB8f_kK4HX` is registered alongside
the earlier callback and Claude callbacks. A subsequent owner-authorized, anchored
regex now accepts generated ChatGPT IDs under the exact HTTPS
`chatgpt.com/connector/oauth/` prefix; live positive and negative checks passed.
New callback IDs no longer require manual registration. Real Docs and Coolify calls through the
combined endpoint passed. Browser token exchange still needs user acceptance:
the first ChatGPT login succeeded, but its submitted client secret was rejected.
The live/saved secret match; a plain secret-only local file was provided to correct
the client setting. No secrets were printed or committed.

Full applied-state receipt, checks and unresolved PostgreSQL reliability finding:
[gateway-auth-20261015.md](receipts/gateway-auth-20261015.md).

Byline: Codex · GPT-6 · 2026-10-15; current owner decisions and live readback.

## Historical goal (superseded by the current scope above)

Turn on OAuth for external MCP connections to ContextForge (`mcp.mitechconsult.com`), with **Authentik as the single identity provider for people AND machines**, so machines get their own verified identity into ContextForge and the databases. Owner rule: **"Once they're in the system, they can access whatever they need."** Authentik is the only gate; a verified identity gets full access. No per-account permission work.

## Locked decisions (owner, 2026-10-15)

| Decision | Value |
|---|---|
| Identity provider | Authentik (`auth.int.mitechconsult.com`, publicly reachable) for humans and machines. Owner rejected a ContextForge-only machine lane. |
| Access model | Authenticated = full access to every virtual server and database. No per-account scoping. |
| OAuth scope on ContextForge | Every virtual server, `coolify-write` included |
| Machine identity shape | **Option A (owner, 2026-10-15):** one Authentik OAuth2 provider `propria-gateway`, one service account per machine (`svc-<client>`, own app password, `client_credentials` static method). One issuer, one audience, one JWKS for every door. Revoke a machine by disabling its account. Replaces the earlier "one client per machine" plan. |
| Machine token lifetime | **180 days** (`access_token_validity = days=180` on `propria-gateway`). No refresher script. Record each token's expiry date in the build receipt. |
| Service-account emails | `svc-<client>@mitechconsult.com`, create as needed (the owner's catch-all mailbox receives them) |
| Neo4j | **Option (a):** machines use ContextForge tools (Door 1) + the HTTP API behind an Authentik gate (Door 3). Bolt :7687 stays tailnet-only. Auth stays off per the owner rule of 2026-09-23 ("on the tailnet Tailscale is the only barrier"). |
| Postgres | Machines reach it through ContextForge tools only (no native token support) |
| Tailnet | Tailscale = network fence; Authentik = identity, stacked. New AI hosts join with tag `tag:ai-agent`. claude.ai connectors cannot join the tailnet; the public ContextForge MCP endpoint behind OAuth is the only public door. |

## Three doors (design)

| Door | Token checked by | Targets |
|---|---|---|
| 1. ContextForge (MCP tools) | ContextForge, once (Authentik registered as a trusted issuer) | All virtual servers: Neo4j/Graphiti tools, Docstore, n8n, coolify-write, family-court-console, SurrealDB tools |
| 2. Database checks the token itself | Database, against Authentik's signing keys | SurrealDB x3 (`DEFINE ACCESS … TYPE JWT URL <jwks>`), Weaviate (built-in OIDC) |
| 3. Authentik gate at Traefik | Authentik proxy outpost (forward-auth; accepts machine tokens) | Neo4j HTTP API + Browser, Attu, pgAdmin, DbGate, CloudBeaver, Surrealist, Weaviate-UI, Metabase |

## Step 0 results — verified live 2026-10-15 (do not re-derive)

| Target | Result |
|---|---|
| ContextForge | **1.0.4** live (`/version`, MCP protocol `2025-11-25`), matching the compose pin in `modules/Probata/probata/deploy/contextforge.yaml`. Public: `/.well-known/oauth-protected-resource` → 404; MCP 401 sends bare `WWW-Authenticate: Bearer` (no `resource_metadata`). All 10 virtual servers are already `visibility: public`, `oauth_enabled: false`: family-court-console, n8n, memsearch, surrealdb, atomic-tools, advocatio, coolify-write, propria-docstore, agent-memory, dev-docs. |
| Authentik | **2026.8.0**, capabilities include `is_enterprise`. Apps: `contextforge` (OAuth2 provider 6: confidential, `grant_types` = authorization_code + refresh_token, `issuer_mode: per_provider`, 1-hour access tokens), `coolify`, `openlist`, `temporal` (OAuth2), `probata-workbench` (proxy provider 3, below), `infisical`/`portkey`/`n8n` (no provider). Service accounts: `devbox`, `propria-automation`, both with empty email. |
| Authentik proxy (Door 3 sibling) | Proxy provider 3 "Propria Portal (domain-wide SSO)" already exists: `mode: forward_domain`, cookie domain `int.mitechconsult.com`, `intercept_header_auth: true`, `jwt_federation_providers: []`, served by the embedded outpost. Door 3 can extend this provider instead of adding one provider per route. |
| Tailscale ACL | Grants are `* → *` (every node reaches every node), plus the `svc:workbench` app grant. `tagOwners` has only `tag:docker` and `tag:files`. The owner's SSH rule already covers every tagged node. Snapshot taken 2026-10-15, not committed (it names the owner's account). |
| SurrealDB | 3.2.4 on all three (surreal, surreal-docs, surreal-intake) |
| Weaviate | 1.38.7; OIDC **off** (`/v1/.well-known/openid-configuration` → 404); `/v1/schema` answers 200 unauthenticated on the tailnet |
| Neo4j | `graphstack/dozerdb:5.26.27.0`; reports edition "enterprise", but `SHOW SETTINGS` has **zero `oidc` settings** → DozerDB gives no SSO. Option (a) stands. Auth disabled (HTTP query API answers without credentials). |

## Credentials (desktop, verified 2026-10-15)

Run the build from a Claude Code session on the Windows desktop. These work (regex-parse, never `source`, never print values):
- Coolify: `COOLIFY_API` + `COOLIFY_API_TOKEN` in `~/.secrets/coolify-ionos-api.env` → 200 (Coolify 4.4.6)
- ContextForge: `CF_MCP_CLIENT_TOKEN` in `~/.secrets/contextforge.env` (also the Windows user env var) → 200 on `/version` and the admin `/servers` API. `CF_BASIC_AUTH_PASSWORD` → 401 (stale).
- Authentik: `AUTHENTIK_URL` + `AUTHENTIK_API_TOKEN` in `~/.secrets/authentik.env` → 200
- Tailscale: OAuth client in `~/.secrets/tailscale.env` → token + ACL read 200

The cloud session's `.Secrets/dashboard.env` / `infra-access.md` copies are stale; don't use them.

## Draft: `tag:ai-agent` (not applied)

Grants are already `* → *`, so the tag only needs an owner. Add to `tagOwners`:

```hujson
"tag:ai-agent": ["autogroup:owner"],
```

No grant or SSH change is needed: new hosts reach everything (the owner's access rule), and the owner's SSH rule covers every tagged node.

## Why option A (step 0 findings)

- Authentik OAuth providers use `issuer_mode: per_provider` and set `aud` = the provider's client ID, while ContextForge (`api_audience`), SurrealDB (`DEFINE ACCESS … URL <jwks>`) and Weaviate (`AUTHENTICATION_OIDC_ISSUER`, `CLIENT_ID`) each trust one issuer and one audience. One provider per machine would have meant N of each.
- Authentik's machine flow is account-based: `client_credentials` with `username` = service account and `password` = its app password, against one provider's `client_id`. Using a provider's own `client_secret` auto-creates a fixed `ak-<provider>-client_credentials` account (name and settings not editable).

Still to verify live during build (needs a test account, so not done in step 0): a static-method token carries the account's `email` claim; proxy provider 3 accepts a `propria-gateway` token once `propria-gateway` is listed in its `jwt_federation_providers` (the field exists on 2026.8; the proxy docs only promise tokens issued for the proxy provider itself). Fallback for Door 3: HTTP Basic with the service account and app password, which the docs say works for forward auth.

## Overlap with Codex (found 2026-10-16)

On 2026-10-15 a Codex workstream (scripts and receipts in `.runtime/gateway-auth-20261015/`, rollout `~/.codex/sessions/2026/10/15/rollout-2026-10-15T13-12-45-01a1408d-*.jsonl`) already did the browser/human part of steps 2–3:
- Authentik app `propria-gateway`, provider 12 "Propria MCP Gateway": confidential, RSA signing key, `grant_types` = authorization_code + refresh_token, 1-hour access tokens, redirect URIs for claude.ai, claude.com, ChatGPT and `https://mcp.mitechconsult.com/runner/auth/callback`.
- The owner's ContextForge user, `oauth_enabled` on the virtual servers (`server-verification.json`), a combined `propria` virtual server (105 tools) and separate vendor servers (`current-endpoints.json`, all `oauth_discovery: true`).

Not done by either session: the machine half — `client_credentials` on provider 12, one service account per machine with a ContextForge user each, the access-token lifetime for machines (provider 12 is 1 hour; the locked 180 days would also lengthen browser tokens, so the owner must decide), Door 2 and Door 3. Pick one owner for the rest before continuing; don't run both.

## Next steps (in order; confirm with the owner before each change)

1. **ContextForge version (owner decision pending).** Target instance: Coolify app `exec-contextforge` (`k272znxpa4gh6drmolut723w`) on ovh-app, image `v1.0.4`, Traefik route `mcp.mitechconsult.com`, registry in Postgres `contextforge` on ovh-files. (`trial-contextforge` on ovh-trial-app is a separate copy; leave it alone.) Source review of 1.0.4–1.0.11 (2026-10-15) found:
   - The MCP endpoint `/servers/{id}/mcp` checks outside tokens only through per-server `oauth_config`, and that code is already in 1.0.4 (same as 1.0.5+ except one JWKS redirect-hardening line). So Door 1 for claude.ai and machines works on 1.0.4 without an upgrade.
   - `trusted_for_api_auth` + `api_audience` (1.0.5+) cover only the REST/admin API, and only with `SSO_API_TOKEN_AUTH_ENABLED=true`.
   - Upgrading to 1.0.11 adds roughly six releases of security fixes, but brings 14 migrations (one rewrites role rows; one can fail on duplicate `oauth_tokens` rows), stricter secret checks, `tools/call` argument validation against each tool's schema, CORS allowlisting, and the MCP SDK 2.x move. Existing ContextForge tokens keep working (tokens without an `env` claim are accepted; keep `DERIVE_KEY_PER_ENVIRONMENT=false` and `JWT_SECRET_KEY` unchanged).
   - If upgrading: back up Postgres first (`pg_dump` on ovh-files), check `SELECT gateway_id, app_user_email, COUNT(*) FROM oauth_tokens GROUP BY 1,2 HAVING COUNT(*)>1`, bump the image in `modules/Probata/probata/deploy/contextforge.yaml`, deploy manually, and confirm every client still answers `tools/list`. Open Claude Code sessions lose their ContextForge connectors at the restart.
2. **Authentik:**
   - App `propria-gateway` with an **RSA signing key** assigned: ContextForge rejects HS256 tokens (Authentik falls back to HS256 when no signing key is set).
   - claude.ai client: confidential, PKCE, redirect URIs `https://claude.ai/api/mcp/auth_callback` and `https://claude.com/api/mcp/auth_callback`, scopes `openid profile email`.
   - One service account per machine (Codex, Claude Code, n8n, LibreChat, agents): `svc-<client>`, email `svc-<client>@mitechconsult.com`, own app password. Add `client_credentials` to `propria-gateway`'s `grant_types`; `access_token_validity = days=180`.
   - Door 3: extend proxy provider 3 (domain-wide forward auth) — add `propria-gateway` to its `jwt_federation_providers`.
   - Credentials go to `/data/probata/secrets/authentik/` (mode 600), never printed.
3. **ContextForge:**
   - `APP_DOMAIN=https://mcp.mitechconsult.com` (currently `https://contextforge.int.mitechconsult.com`). Add the admin-SSO callback on the new domain to the existing Authentik `contextforge` client.
   - `WELL_KNOWN_ENABLED=true`, keep `SSO_ENABLED`.
   - Each virtual server: `oauth_enabled: true`, visibility public (already public), `oauth_config` = `authorization_servers: [<propria-gateway issuer, https>]` + `client_id`. Leave `resource` unset or set it to the client ID: an explicit `resource` is enforced exactly, and Authentik's `aud` is the client ID. ContextForge writes the first accepted `aud` into `resource`.
   - Create a ContextForge user for each service account email and for the owner's claude.ai identity before first use: the MCP path never auto-creates users (it maps `email`, then `preferred_username`, then `sub`).
   - Only if on 1.0.5+ and the REST/admin API should also accept Authentik tokens: set `trusted_for_api_auth: true` and `api_audience` = client ID on the existing Authentik SSO provider row, and `SSO_API_TOKEN_AUTH_ENABLED=true`.
4. **SurrealDB x3 and Weaviate:** turn on Authentik token checking (SurrealDB `DEFINE ACCESS` JWT via JWKS, full access; Weaviate `AUTHENTICATION_OIDC_*`).
5. **Traefik:** add the Authentik forward-auth gate to each Door 3 route, one route at a time.
6. **Move clients over one at a time**, keeping each old ContextForge token until its replacement is verified. ContextForge-issued tokens (`iss` = `JWT_ISSUER`) keep working on `oauth_enabled` servers, so old and new tokens run side by side.
7. **Verify end to end:**
   - claude.ai connector makes a real tool call
   - Codex and Claude Code each make a real tool call
   - direct SurrealDB, Weaviate and Neo4j HTTP queries with a machine token
   - metadata URLs use `https://`; the 401 carries `resource_metadata`
   - the token's `email` claim matches a ContextForge user (the MCP path needs it; no auto-create)

## Open questions for the owner

- Shared `tag:ai-agent` for all new AI hosts, or a tag per host? (Asked as a comment in the plan doc.)

## Known gotchas (from research)

- Never `PUT` a ContextForge gateway; it clears stored auth (Docstore outage 09-28). Use `POST /gateways/<id>/tools/refresh`.
- RFC 9728 metadata returns 404 unless the virtual server's visibility is public.
- Metadata needs `APP_DOMAIN` plus Traefik's `X-Forwarded-Proto`, or it advertises `http://` and claude.ai rejects it.
- Audience must match: Authentik sets `aud` = client ID, so put `client_id` in `oauth_config` (and `api_audience` = client ID if the REST path is turned on).
- `oauth_enabled: true` with an empty `authorization_servers` fails closed with 503 for every token, including ContextForge's own. Set both in one update.
- ContextForge rejects tokens carrying `nonce` or `at_hash` (ID tokens); send access tokens only.
- An existing local ContextForge user whose `auth_provider` is `local` blocks SSO linking; set it to the provider ID.

## Sources

- https://github.com/IBM/mcp-context-forge/blob/main/docs/docs/architecture/rfc9728-compliance.md
- https://blog.ryanmellmer.com/connecting-claude-connectors-ios-desktop-web-to-a-self-hosted-mcp-gateway-with-contextforge-pocket-id/
- https://github.com/IBM/mcp-context-forge/issues/2022
- https://neo4j.com/docs/cypher-manual/current/access-control/sso-integration/
- Prior: `docs/HANDOFF-2026-10-01-contextforge-coolify-surreal.md`, `modules/Probata/probata/docs/planning/2026-09-08-contextforge-federation-inventory.md`, `modules/Consignatio/docs/handoffs/RECEIPT-2026-09-14-native-authentik-sso.md`

## Owner working-style contract

- Answer-first, structured replies; front-load questions; no unsolicited risk warnings.
- Confirm before each change; never hard-delete (quarantine); byline every artifact; verify live before claiming done.
