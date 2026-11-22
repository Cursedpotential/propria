# Logto cutover: replace Keycloak and Authentik

> _Byline: Claude Code · Opus 5.5 · 2026-11-22._ Matt, 12:14: "before anything else finish the logto cutover and drop authettik and keycloke". 12:34: "From what I cann tell it does it. Better / The oauth bridge should be able to go away". 10:49: Logto, not Keycloak.

## State found (12:20)

- Logto 1.46.0 (`svhd/logto`), Coolify service `logto` (`otj5marmhwyfgwls7rnwq7n7`) on ovh-app, deployed 2026-11-22 08:32 EST by another agent. Endpoint `https://logto.mitechconsult.com` (Cloudflare-proxied), admin console at `/admin` on the same public name.
- Empty: no applications, **no users at all (the admin account is unclaimed)**, no connectors. Only the built-in Management API resource.
- No earlier cutover plan in git, Engram or the session logs. The other agent's memory has only the open question "What's the migration plan/timeline?".

## What still signs in through Keycloak

oauth2-proxy (the 25 `*.int` routes), ContextForge (MCP OAuth; its admin sign-in still points at dead Authentik), Platform API / Workbench, legal-workspace, Temporal UI, LiteLLM UI, Dawarich web sign-in, tool-runner OAuth bridge, unified-thinking-mcp (compose mention).

Authentik leftovers: settings in ContextForge, Dawarich, Temporal, legal, Workbench; the `openlist-authentik` label on ovh-files; `~/.secrets/authentik.env`; docs.

## Logto features this uses (from the Logto docs)

- **Dynamic app (client ID metadata documents)** for MCP clients: no registration in Logto, no client secret, PKCE. Replaces the patched Keycloak and the tool-runner OAuth bridge.
- Third-party apps with user consent; API resources with roles (the audience each MCP server and API checks); machine-to-machine apps; device flow; token exchange.

## Done

| When | Change | Revert |
|---|---|---|
| 12:40 | ovh-app `/data/coolify/proxy/dynamic/logto.yaml` replaced: one HTTPS router (`logto-https`, Let's Encrypt). The other agent's file had only HTTP routers and an empty `services` block. | restore the HTTP-only file (in this document's git history) |
| 12:41 | Cloudflare configuration rule (zone `mitechconsult.com`, phase `http_config_settings`, rule `af0833a4982645a39ff6dcdaea51f2f2`): SSL **Full (strict)** for `logto.mitechconsult.com` only. The zone stays on Flexible. | delete the rule |
| 12:42 | Verified: discovery and authorization-server metadata now advertise `https://` for every endpoint (before: `http://`). `/api/status` 204. | — |
| 14:57 | Matt 14:55: `login` for sign-in, `logto` for the admin console. Cloudflare: new A record `login` → 40.160.5.19, proxied (`eeb32c15867b6c622b673e6f1db49e2c`); the Full (strict) rule now covers `login` and `logto`. | delete the record; narrow the rule |
| 14:57 | Coolify service `logto`: domains `https://login.mitechconsult.com:3001,https://logto.mitechconsult.com:3002` (before: `logto.mitechconsult.com` and a broken `logto.mitechconsult.com/admin:3002`, set by the other agent when it created the service, 07:00-07:34 EST; no redeploy happened in between); `LOGTO_ENDPOINT=https://login.mitechconsult.com`, `LOGTO_ADMIN_ENDPOINT=https://logto.mitechconsult.com`; service restarted. Coolify now generates both HTTPS routes (3001 and 3002). | set the old values back |
| 14:59 | Deleted the hand-written `/data/coolify/proxy/dynamic/logto.yaml` (Coolify's routes replace it). Verified: issuer `https://login.mitechconsult.com/oidc`, all endpoints https; `logto.mitechconsult.com` opens the admin console (`/console/welcome`, admin not yet claimed). | — |

Previous `logto.yaml` (the other agent's, 2026-11-22 13:36 UTC):

```yaml
http:
  routers:
    logto-http:   { rule: "Host(`logto.mitechconsult.com`)", entryPoints: [http], service: logto@docker, priority: 200 }
    logto-admin-http: { rule: "Host(`logto.mitechconsult.com`) && PathPrefix(`/admin`)", entryPoints: [http], service: logto@docker, priority: 201 }
  services:
    logto@docker: { loadBalancer: { passHostHeader: true, servers: [] } }
```

## Next

1. Matt claims the admin account at `https://logto.mitechconsult.com` and creates his user.
3. Enable Dynamic app; create API resources and apps; switch each app; Matt signs in once through each; ContextForge last.
4. Remove the tool-runner OAuth bridge, Keycloak (app and database), the Authentik settings, labels, secrets file and the `id.int` DNS name.

## Paused

Matt, 2026-11-22 17:01: "leave it for now". Logto runs on `login.` and `logto.`, admin claimed. No app is switched; Keycloak and the OAuth bridge still carry all sign-ins.
