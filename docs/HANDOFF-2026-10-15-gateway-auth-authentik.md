# HANDOFF — Gateway auth: Authentik identity for ContextForge, databases, and management tools (2026-10-15)

> _Byline: Claude (cloud session) · Opus 5.5 · 2026-10-15; step 0 finished by Claude Code (desktop) · Opus 5.5 · 2026-10-15_
STATUS: PLANNED — step 0 (read-only checks) done; one design question open (identity shape, below); nothing on any server has been changed
BUILD_STATUS: N/A (infrastructure configuration; verify with live calls)
Plan doc (owner-facing): https://claude.ai/code/artifact/ad7d313e-e5d9-4c8d-96f8-07ccfc3081e6

## Goal (owner, 2026-10-15)

Turn on OAuth for external MCP connections to ContextForge (`mcp.mitechconsult.com`), with **Authentik as the single identity provider for people AND machines**, so machines get their own verified identity into ContextForge and the databases. Owner rule: **"Once they're in the system, they can access whatever they need."** Authentik is the only gate; a verified identity gets full access. No per-account permission work.

## Locked decisions (owner, 2026-10-15)

| Decision | Value |
|---|---|
| Identity provider | Authentik (`auth.int.mitechconsult.com`, publicly reachable) for humans and machines. Owner rejected a ContextForge-only machine lane. |
| Access model | Authenticated = full access to every virtual server and database. No per-account scoping. |
| OAuth scope on ContextForge | Every virtual server, `coolify-write` included |
| Machine token lifetime | **180 days** (`access_token_validity = days=180` on each service-account client). No refresher script. Record each token's expiry date in the build receipt. |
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

## Design question (owner) — identity shape for machines

Step 0 found two facts that bear on the locked "one `client_credentials` client per machine" decision:
- Authentik's OAuth providers use `issuer_mode: per_provider`, and its `aud` is the provider's client ID. One provider per machine means N issuers and N audiences, while ContextForge (`api_audience`), SurrealDB (`DEFINE ACCESS … URL <jwks>`) and Weaviate (`AUTHENTICATION_OIDC_ISSUER`, `CLIENT_ID`) each trust one issuer and one audience.
- Authentik's machine flow is account-based: `client_credentials` with `username` = service account and `password` = that account's app password, against one provider's `client_id`. The token carries that account's identity. Using a provider's own `client_secret` instead auto-creates a fixed account `ak-<provider>-client_credentials` (name and settings not editable, so no `svc-<client>@` email).

Options:
- **A (default): one provider `propria-gateway`, one service account per machine.** Each machine gets account `svc-<client>` (email `svc-<client>@mitechconsult.com`) and its own app password. One issuer, one audience, one JWKS for every door. Revoke one machine by disabling its account. The provider's 180-day `access_token_validity` covers all machines.
- **B: one provider per machine (as locked).** Each door must trust every machine's issuer and audience; SurrealDB and Weaviate take one each, so B needs extra work there (several `DEFINE ACCESS` per database, or `issuer_mode: global` plus a shared audience).

Still to verify live during build (needs a test account, so not done in step 0): a static-method token carries the account's `email` claim; proxy provider 3 accepts a `propria-gateway` token once `propria-gateway` is listed in its `jwt_federation_providers` (the field exists on 2026.8; the proxy docs only promise tokens issued for the proxy provider itself). Fallback for Door 3: HTTP Basic with the service account and app password, which the docs say works for forward auth.

## Next steps (in order; confirm with the owner before each change)

1. **Back up + upgrade ContextForge** to the first release with per-server `oauth_enabled`/`oauth_config`, RFC 9728 metadata (`/.well-known/oauth-protected-resource/servers/{id}/mcp`) and `trusted_for_api_auth` SSO providers with `api_audience`. Read the release notes from 1.0.5 up first. Back up the Postgres registry. Deploy manually (auto-deploy is off by design). Verify every existing client still answers `tools/list` on its current token. Every open Claude Code session loses its ContextForge connectors at the restart.
2. **Authentik:**
   - App `propria-gateway`.
   - claude.ai client: confidential, PKCE, redirect URIs `https://claude.ai/api/mcp/auth_callback` and `https://claude.com/api/mcp/auth_callback`, scopes `openid profile email`.
   - Machine identities (Codex, Claude Code, n8n, LibreChat, agents), service-account email `svc-<client>@mitechconsult.com`, 180-day token validity — shape per the design question above (A: service accounts on `propria-gateway`; B: one provider each). Add `client_credentials` to the provider's `grant_types`.
   - Door 3: extend proxy provider 3 (domain-wide forward auth) — add `propria-gateway` to its `jwt_federation_providers`.
   - Credentials go to `/data/probata/secrets/authentik/` (mode 600), never printed.
3. **ContextForge:**
   - `APP_DOMAIN=https://mcp.mitechconsult.com` (currently `https://contextforge.int.mitechconsult.com`). Add the admin-SSO callback on the new domain to the existing Authentik `contextforge` client.
   - `WELL_KNOWN_ENABLED=true`, keep `SSO_ENABLED`.
   - Register Authentik as an SSO provider with `trusted_for_api_auth: true` and `api_audience` = client ID.
   - Each virtual server: `oauth_enabled: true`, visibility public, `oauth_config` = `authorization_servers` + issuer + `client_id`.
   - Create a ContextForge user per service account, full access.
4. **SurrealDB x3 and Weaviate:** turn on Authentik token checking (SurrealDB `DEFINE ACCESS` JWT via JWKS, full access; Weaviate `AUTHENTICATION_OIDC_*`).
5. **Traefik:** add the Authentik forward-auth gate to each Door 3 route, one route at a time.
6. **Move clients over one at a time**, keeping each old ContextForge token until its replacement is verified.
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
- Audience must match: Authentik sets `aud` = client ID, so put `client_id` in `oauth_config` and `api_audience` = client ID.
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
