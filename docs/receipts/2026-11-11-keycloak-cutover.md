# Keycloak cutover: forward-auth, Workbench identity, agent service account, app logins

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (run 2026-11-12 05:00–08:00 UTC). Owner: 2026-11-09 08:56–09:05 EST "Replace it with something that works. Make it work."; 2026-11-11 23:08–23:17 EST agent writes use a Keycloak service-account token; 23:17 "key cloak… have an agent finish that". Plan: `docs/planning/2026-11-09-keycloak-replaces-authentik.md` steps (d), (e). Authentik removal (g) is NOT done and waits on Matt's click-tests._

## State at start (checked live, 05:00 UTC)

- Keycloak 26.8.2 up (`id.int.mitechconsult.com`, realm `propria`, 17 clients, one user `msalem85` with his own password and a live session). Anonymous DCR open (protocol-mapper allowlist excludes audience and hardcoded-claim mappers).
- All 24 forward-auth routers in `propria-public-portal.yaml` (deployed copy byte-identical to the tracked copy, sha256 `f19ff658…`) used `authentik-forwardauth`; `workbench.int` and `legal.int` 302'd to `auth.int`.
- Platform API (`propria-platform-api`) machine-JWT path pointed at Authentik; Legal's JWT verifier env was empty (its public route could not verify a bearer).
- Authentik serves 11 OIDC/proxy providers: ContextForge (already on Keycloak SSO since 11-09), Coolify, Dawarich, LiteLLM, OpenList, Propria MCP Gateway, Temporal UI, Propria Portal (domain-wide proxy), the Workbench machine client, and Immich and PhotoPrism (dead: no Coolify app, hosts do not answer).

## What changed

### 1. Forward auth: oauth2-proxy replaces `authentik-forwardauth`

- **oauth2-proxy v7.15.6** (provider `keycloak-oidc`): Coolify app `oauth2-proxy` (`aarflwqxkcgvkixy9lfzwsr9`, ovh-app, from `main`, `modules/Probata/probata/deploy/oauth2-proxy.yaml`), tailnet `100.72.169.40:9078`. Keycloak client `propria-portal` (confidential, PKCE S256, redirect `https://homepage.int.mitechconsult.com/oauth2/callback`, audience + `groups` mappers). Cookie `_propria_auth` on `.int.mitechconsult.com`, refreshed every 4 minutes. Secrets only in the app's Coolify env.
- **Traefik** (`modules/Consignatio/docs/receipts/portal/propria-public-portal.yaml`, installed by `mv` after checking the live hash each time): middlewares `oauth2-forwardauth` (user, email, preferred username, groups), `oauth2-forwardauth-token` (adds the access token; Legal only), `strip-legacy-identity` (blanks every `X-authentik-*` request header); router `oauth2-proxy-paths` (`homepage.int` `/oauth2/*`). The Authentik definitions stay until removal.
- Moved: all 24 routers (portal-editor, homepage + progress path, progress, metabase, attu, neo4j, filestash, files, fileflows, n8n, temporal, contextforge, portkey, llmprobe, opencode, infisical, databasement, devbox, kasm, librechat, family-court, workbench, legal). 0 routers remain on `authentik-forwardauth`; legal.int moved last (about 07:30 UTC) once Legal was healthy. Final deployed file sha256 `bf04bcf5…` = tracked copy (comment-only update after `e3853831e`, second-pass commit).
- **Portal token narrowed (second pass):** `propria-portal` has full scope off and no `mcp-gateway` default scope, so the access token Legal receives carries only `aud propria-portal`, Matt's `sub`, `email_verified: true` and `groups [advocatio-users]`, no realm-admin roles and no MCP audience (checked with Keycloak's evaluate endpoint). Realm sessions: 30-day idle and max, longer than the 168 h cookie.
- **Evidence:** every `*.int` host answers an unauthenticated browser request with 302 to `id.int…/realms/propria/protocol/openid-connect/auth?client_id=propria-portal…`; Keycloak serves "Sign in to Propria" (`kc-form-login`) for that request; JSON/XHR without a session gets 401; `homepage.int/oauth2/callback` reaches oauth2-proxy (its own 500 page without a code); sign-out 302s home. Spoofed `X-Auth-Request-User`/`X-authentik-uid` on `workbench.int` → 401 at forward-auth.

### 2. Workbench / Platform API identity

- `modules/Probata/probata/modules/workbench/api/app/runtime/auth.py`, `machine_jwt.py`, `app/config/settings.py` (commit `fcf73cc46`):
  - `TRUSTED_PROXY_IDENTITY` = `authentik` | `oauth2-proxy`: exactly one forward-auth header family is honoured. oauth2-proxy: `X-Auth-Request-User` (Keycloak `sub`; oauth2-proxy's default user claim, `providers/provider_data.go` at v7.15.6) → `subject_uid = keycloak:<sub>`, principal = `X-Auth-Request-Preferred-Username`.
  - Keycloak Bearer tokens: signature (realm JWKS), exact issuer, audience `propria-platform-api` (not a realm default scope) and `azp` on `KEYCLOAK_JWT_ALLOWED_CLIENTS` → principal `keycloak-sa:<client_id>`, subject `keycloak-sa:<sub>`. The unverified `iss` only picks the verifier; a failing Bearer is a 401 and never falls through.
  - Tailscale Serve identity unchanged.
  - Tests: `tests/test_keycloak_auth.py` (new) + existing auth suites: 125 passed.
- Live config: `WORKBENCH_TRUSTED_PROXY_IDENTITY=oauth2-proxy`, `WORKBENCH_KEYCLOAK_JWT_{ISSUER,JWKS_URL,AUDIENCE,ALLOWED_CLIENTS}` (JWKS `http://100.72.169.40:9076/…/certs`). Deployed 06:53 UTC (`o4kanbqcnmpymgfi2nzkdcxt`).
- **Evidence:** tailnet `https://workbench.tilapia-skilift.ts.net/health` and `/api/studio/api/scan-roots` 200 after every deploy (Matt's tailnet login); `workbench.int` → Keycloak.
- Family Court Console `web-auth.ts` got the same switch (`TRUSTED_PROXY_IDENTITY=oauth2-proxy`, subject `keycloak:<sub>`, tests 10/10); deployed 06:4x UTC; tailnet door 200, public route → Keycloak.

### 3. Agent service account

- Keycloak client **`propria-agents`**: confidential, client-credentials only (no browser flows, full scope off), audience mapper `propria-platform-api`, 15-minute tokens.
- Secret: ovh-app `/data/probata/secrets/keycloak/propria-agents.client-secret` (root:root 0600, 86 bytes; directory 0700). Desktop copy for agents: `~/.secrets/keycloak-agents.env` (token URL, client ID, secret). Never in Git, never printed.
- **Live proof** (Serve door `https://workbench.tilapia-skilift.ts.net`):
  - `propria-agents` token: `iss` realm, `aud ["propria-platform-api","https://mcp.mitechconsult.com"]`, `azp propria-agents`, `sub 052b7b25-85e4-4112-a247-0302a3160c93` → `GET /api/studio/api/scan-roots` 200.
  - Studio write `POST /api/studio/api/membership/enumerations` (`vault-v1/.claude`, direct, 4 entries) → 200, `enumeration_id 6d85519c115d36df4b14ae45101fc700` = `digest_id("enumeration", "keycloak-sa:052b7b25-…", key)`, i.e. recorded under the client's subject. Rows purged afterwards (4 `cs_occurrence` + 1 `cs_meta` deleted; recount 0).
  - Refused with 401 "Invalid machine token": a tampered signature; a real token from another service-account client (`propria-workbench-api`, `azp` not allowlisted, no Workbench audience).
  - An anonymously registered client asking for client-credentials is refused by Keycloak itself (`unauthorized_client`); the probe clients were deleted (realm back to 17 + 2 new clients).
- Container creation/adoption stays Matt's, checked live: the deployed Studio (`42485cdce`) refuses any `keycloak-sa:` subject and otherwise accepts only `CS_OWNER_SUBJECTS`, defaulting to `tailscale:matt.salemnet@gmail.com` and `keycloak:b9da3042-31cb-4f82-84b9-5e3f29290620`. Probe `POST /api/studio/api/proposals/<random>/approve` (the owner check runs before the lookup): agent token → 403 "Only Matt creates containers…"; Matt's tailnet login → 404 (passed the owner check, unknown proposal). Nothing was created.

### 4. App logins

| App               | Where configured                     | Change                                                                                                                                                                                    | Verified                                                               |
| ----------------- | ------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| ContextForge      | Coolify env (11-09)                  | Keycloak client also allows `/auth/sso/callback/keycloak` on `mcp.mitechconsult.com` and `contextforge.tilapia-skilift.ts.net`                                                            | SSO already Keycloak (LOG 11-09)                                       |
| Dawarich          | Coolify env                          | `OIDC_ISSUER` = realm, button "Keycloak"; redeployed                                                                                                                                      | login start → Keycloak login form                                      |
| n8n (`n8n.int`) | hook `deploy/n8n/tailnet-signin.js` + service compose | the hook signed Matt in from `X-authentik-username`, which the route now blanks; added a Keycloak source (`X-Auth-Request-Preferred-Username`, `N8N_TRUSTED_KEYCLOAK_USERS=msalem85`), copied to ovh-files `/data/probata/config/n8n/`, service redeployed once | log: `[tailnet-signin] active for Tailscale (1), Keycloak (1), Authentik (1)`; tailnet 200 |
| OpenList          | OpenList settings API                | `sso_endpoint_name` = realm, "Propria (Keycloak)"; client redirects widened to `…/api/auth/sso_callback*` (OpenList sends `?method=sso_get_token`)                                        | SSO start → Keycloak login form                                        |
| Temporal UI       | `temporal-stack` env                 | `TEMPORAL_AUTH_*` URLs + label → Keycloak (inert: `TEMPORAL_AUTH_ENABLED=false`; the UI is gated by the portal route, already on Keycloak)                                                | route → Keycloak                                                       |
| LiteLLM UI        | service env                          | `GENERIC_*` endpoints → realm; Keycloak client scope `litellm_role` + admin-only profile attribute (Matt = `proxy_admin`, as Authentik's mapping did)                                     | deployed 07:36 UTC (one blip, coordinator-approved, folded with the pending `config.json` removals). Liveliness 200; `brain-extract` 200 with `x-litellm-model-id 992b69ed…`; rerank 200; embedding 2048 dims (needs `input_type`). Container carries the Keycloak `GENERIC_*` URLs. **SSO not yet working:** `/sso/key/generate` 500 `GENERIC_CLIENT_SECRET not set` (never set under Authentik either); the secret is now in the service env and takes effect on the next deploy |
| Legal (Advocatio) | Coolify env + BFF code               | BFF reads `X-Auth-Request-Access-Token`; API verifies Keycloak tokens (issuer realm, audience `propria-portal`, JWKS `https://id.int…/certs`); Keycloak group `advocatio-users` with Matt | redeployed 07:27 UTC (second try, JWKS by name); `legal.int` → Keycloak login form; tailnet door 200; legal-api answers a Keycloak token with the wrong audience 401 (verifier live, not 503) |
| Coolify           | Coolify DB `oauth_settings` (no API) | not changed: Matt's click                                                                                                                                                                 | `oidc` provider stores the same client ID as Keycloak's carried client |

## Who still depends on Authentik (second pass, for removal readiness)

- Repo-wide search for `X-authentik*` readers (tests, docs and receipts excluded): direct forward-auth readers were the Workbench, Family Court, Legal's BFF and the n8n sign-in hook, all moved. The rest are internal hops that forward the already-resolved subject (Workbench service headers, engine, Intake, studio accept) or inert Traefik labels (`traefik.enable=false` in `metabase.yaml`, `openlist.yaml`, `family-court-console.yaml`).
- Env and compose sweep of all 46 Coolify apps and 9 services for `auth.int` / `authentik` values. Still on Authentik: **`propria-tool-runner` `OAUTH_ISSUER`** (the `/oauth/*` MCP shim, plan step (c)), the Platform API's Authentik machine-JWT path (devbox), ContextForge's disabled `SSO_GENERIC_*`, n8n's Authentik allowlist, Legal's `AUTHENTIK_*` variable names (Keycloak values), and preview-only copies on Dawarich and Temporal.
- Authentik activity: its containers log nothing, and its events API shows no login or authorization since 2026-11-10 00:41 UTC.

## Incidents during the run

- **Platform API down ~05:55–06:20 UTC.** Commit `92ccb58be` (another session, 00:44 EST) deleted `server/studio/accept.py` while `server/studio/__init__.py` on `main` still imported it; the first deploy after it (mine) crash-looped. Fixed forward by restoring the file (`12e0bcf9f`); that session later retired Accept properly (`ba3d5d9d5`).
- **My `12e0bcf9f` swept another session's staged deletion** (`ContainerStudio/web/src/pages/Platform.tsx`) into the commit; `main.tsx` still imported it. Restored on `main` index-only (`6d078486d`), leaving that session's working-tree deletion intact.
- **CI:** the Workbench file-size test failed on `fcf73cc46` because `settings.py` reached 311 lines (limit 300); trimmed to 300 in the second-pass commit. The `casebible_index` import failure in the same run predates this work.
- **A database DSN with password was printed into this transcript** by my env helper (Legal's `CONSIGNATIO_CATALOG_URL`); transcript-only, not in Git. The helper now masks credentialed URLs. Rotation is the owner's call.
- **Legal down after its first redeploy** (06:52 UTC): its config refuses tailnet IPs in service URLs; the JWKS URL was changed to `https://id.int…/certs` and Legal redeployed.

## Click-tests for Matt (browser; I cannot click through logins)

1. Open `https://workbench.int.mitechconsult.com` in a private window → Keycloak "Sign in to Propria" → `msalem85` → Workbench loads. Then `https://metabase.int…` in the same window opens with no second sign-in.
2. On `workbench.int`, do one write (for example an unpin or a note) and confirm it is recorded as you (subject `keycloak:b9da3042-31cb-4f82-84b9-5e3f29290620`).
3. `https://legal.int.mitechconsult.com` → loads after the same session (Legal reads your Keycloak token).
4. `https://family-court.int.mitechconsult.com` → loads.
5. Coolify: Settings → OAuth → **OIDC** → Base URL `https://id.int.mitechconsult.com/realms/propria` (client ID and secret unchanged) → save; disable the **Authentik** provider; log out and sign in with OIDC. Keep password login on. Re-grant admin if Coolify creates a new user.
6. LiteLLM UI `https://litellm.tilapia-skilift.ts.net/ui/` → SSO → lands as proxy admin. Only after the next deploy of `litellm-model-gateway` (its client secret was missing; now set).
7. Dawarich `https://dawarich.tilapia-skilift.ts.net` → "Keycloak" button → in.
8. OpenList `https://files.tilapia-skilift.ts.net` → SSO "Propria (Keycloak)". Your OpenList user is bound to Authentik's subject, so sign in with the OpenList password once and re-bind SSO in your profile (auto-register is off).
9. ContextForge admin `https://contextforge.int.mitechconsult.com` → SSO "Keycloak".

What "new user" looks like: Keycloak's `sub` differs from Authentik's, so an app keyed on `sub` makes a fresh account on first SSO. Coolify and ContextForge may show an empty, non-admin account (re-grant admin, or sign in with the password and link); Dawarich auto-registers a new user with no points (sign in with the old account's password, or merge later); LiteLLM takes the role from `litellm_role`, so it should land as proxy admin; OpenList needs the re-bind in step 8.

## Rollback (if click-test 1 fails; the tailnet doors keep working either way)

1. Put back the pre-cutover portal file: take `git show fcf73cc46^:modules/Consignatio/docs/receipts/portal/propria-public-portal.yaml` (sha256 `f19ff658…`), copy it to ovh-app `/tmp`, then `mv` it over `/data/coolify/proxy/dynamic/propria-public-portal.yaml`.
2. Set back `WORKBENCH_TRUSTED_PROXY_IDENTITY=authentik` (propria-platform-api) and `TRUSTED_PROXY_IDENTITY=authentik` (family-court-console), and redeploy both. Legal's BFF would need `fcf73cc46` reverted for its header.

## Left (not done here)

- **Authentik removal (plan step g): waits on Matt's yes after the click-tests.** Coolify app `authentik` (`ak206exj3esct2x6h8pdjo4g`), Tailscale `svc:authentik`, the `authentik-public` / `authentik-outpost-domain` routers, the `authentik-forwardauth` middleware and `authentik-internal` service, the inert Authentik labels in `deploy/openlist.yaml` and `deploy/family-court-console.yaml`, the `*.bak` files in `/data/coolify/proxy/dynamic/` (to B2 per the archive rule), DNS `auth.int`.
- `propria-tool-runner` `OAUTH_ISSUER` (the `/oauth/*` MCP shim) points at Authentik's `propria-gateway`: retire it with plan step (c) or repoint it before Authentik goes.
- Still on Authentik until moved: the devbox machine identity (`deploy/devbox.yaml`, `workbench-audit/audit.mjs` read `AUTHENTIK_*`; the Workbench keeps the Authentik Bearer path until then) and the Intake manual test scripts.
- After removal: drop the Authentik Bearer path and `TRUSTED_PROXY_IDENTITY=authentik` from the Workbench and FCC code; rename Legal's `AUTHENTIK_*` env names and its `authentik:` actor prefix (owner decision on the prefix).
- Plan step (c) (MCP path routers on ContextForge) is untouched by this run.
- `service-port-registry.json` models Tailscale Services only and already fails its validator on `HEAD` (family-court-console has no `svc:`); oauth2-proxy and Keycloak are not registered there.
