# ContextForge admin update — 2026-12-03

Date: December 3, 2026 (America/New_York).
Owner task: [TASK-294](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-294).
Related deployment: [TASK-300](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-300).
Original owner conversation: Engram `conv_iGfmwtZKtfP8tm1Y6kBjf`.

## Outcome recorded so far

The missing private Web UI DNS record is repaired and independently resolves. Reviewed generic OIDC source is preserved as inactive build assets. The requested portal update is still incomplete: Logto login, actual owner-session acceptance, and the remaining feature checks have not passed.

## Completed live change

| Field | Before | After |
|---|---|---|
| Name | `contextforge-ui.int.mitechconsult.com` absent | Same name, A record |
| Address | No answer | Existing ovh-app tailnet address `100.72.169.40` |
| Cloudflare proxy | No record | `false` |
| TTL | No record | 300 seconds |

Cloudflare record ID: `1205000844e1905e0bbe5c210253cd07`.
The authenticated Cloudflare readback matched all fields. A separate uncached Google DNS lookup returned DNS Status 0 and the same A answer with TTL 300.
The existing private reverse-proxy route is recorded in [propria-public-portal.yaml](../planning/routing-auth-plan-20261129/traefik/propria-public-portal.yaml). Its tailnet-only policy was not changed.

No application restart, authentication-provider write, gateway deployment, Logto account change or MCP scope change accompanied this DNS repair.

## Existing deployment checked

Coolify reports application `exec-contextforge` running and healthy. Its latest completed deployment is `v0tbc1faxfgzp3xhkfywa1ka`, built from commit `350e09431c85b9dea2106e25f39925aa1d0bd346` and finished December 2 at 20:01:11 UTC.

The corresponding source pins ContextForge gateway 1.1.2 and the official standalone Web UI 0.3.2. Current Web UI container logs repeatedly return HTTP 200 for `/healthz`. These checks establish deployed state and process health; they do not establish successful login or authenticated feature acceptance.

TASK-300's prior December 2 receipt recorded 151 catalog entries, 13 virtual servers and 3 A2A agents. Those counts were not independently re-enumerated in this session.

## Why human login is unfinished

The production Coolify environment has `SSO_ENABLED=true`, retains the old generic Authentik configuration, and contains the old Keycloak configuration. The gateway's generic Authentik bootstrap flag is false in production; its preview value differs. The connector redacts Keycloak values, so their precise effective state is not inferred.

The gateway 1.1.2 login template reads saved enabled providers from its SSO API. Propria's Dockerfile does not patch that template. Migrating the virtual-server OAuth configurations to Logto did not migrate human admin SSO.

The replacement Web UI has its own BFF login flow. Version 0.3.2 constructs Keycloak realm discovery, labels that provider Keycloak, and validates RS256 ID tokens. It does not consume the gateway's provider list.

An uncached read of the existing public Logto discovery endpoint on December 3 returned:

- Issuer: `https://login.mitechconsult.com/oidc`.
- ID-token signing algorithms: `ES384`.
- Authorization endpoint: `/oidc/auth`.
- Token endpoint: `/oidc/token`.
- Userinfo endpoint: `/oidc/me`.
- JWKS endpoint: `/oidc/jwks`.
- Supported token authentication includes `client_secret_post` and `client_secret_basic`.

The Web UI therefore needs a focused generic OIDC adaptation, including the actual signing algorithm, before a working Logto login can be claimed.

## Identity and resource constraints

Reuse the existing Logto provider and any appropriate existing application/resource after live inventory. Gateway 1.1.2 indexes trusted API providers by issuer; adding a second trusted provider for the same issuer can conflict.

Preserve current ContextForge email, identity, roles, admin entitlement, server IDs, aliases, per-server resource audiences and approvals. TASK-35's real November 28 PKCE receipt already verified an issuer-signed owner-subject-to-ContextForge-email binding for Holdings. Inspect that existing claim customizer's resource coverage; do not replace it based on an assumption that email claims are missing.

Gateway 1.1.2's supported user-update API does not accept `auth_provider`. Do not send an ignored field and report a successful migration. Inspect the existing owner mapping before choosing a targeted migration. Do not delete and recreate the owner or globally enable account linking.

The unmodified Web UI callback path is `/auth/sso/callback`, with no `/api` prefix.

## Feature state observed

| Capability | Verified state | Remaining acceptance |
|---|---|---|
| Official Web UI | Deployed; process health 200; DNS repaired | Normal private URL, TLS, owner Logto login and session lifecycle |
| Full catalog | Prior TASK-300 receipt says IBM 135 plus Propria 16 | Fresh authenticated enumeration |
| MCP Apps | Production flag true | Actual app rendering and authorization |
| ToolOps | Production flag true | Dependency availability and existing model configuration, then real generation |
| Reverse proxy | Production flag false | Requested behavior and authenticated/private route verification |
| Client WebSocket relay | Production flag false | Requested behavior and authenticated/private route verification |
| Direct proxy | Production flag false | Per-gateway pass-through behavior and authorization; it is not merely a new public endpoint |
| Management CLI and desktop companion | Not verified installed or working | Verify current upstream artifact and runtime compatibility before installation claims |

## Reviewed source prepared, not activated

Four files under `modules/Probata/probata/deploy/docker/contextforge-web-ui/` are ready for VPS validation:

- `Dockerfile` rebuilds the official v0.3.2 backend from the exact upstream commit and keeps the digest-pinned official runtime and SPA.
- `oidc.patch` adds runtime-configured generic OIDC, exact-issuer discovery, advertised RS256/ES384 validation, resource propagation through authorization/code exchange/refresh, and callback tests.
- `compose-integration.patch` is an unapplied change for the existing Web UI service. SSO defaults to disabled until configured.
- `README.md` records runtime configuration and actual VPS build/session acceptance steps.

Implementation and independent source review completed. Patch whitespace, forward/reverse application checks and Compose patch applicability passed. No BFF test suite, typecheck, image build or live login acceptance was run. The active Compose file remains unchanged, blob `64d60f569690863723b65e231640ff2d387503b5`.

The upstream BFF can establish its own local session even when gateway profile lookup fails. A successful local session alone is therefore insufficient: acceptance requires an actual authorized gateway admin read and denial for an ungranted account.

## Execution access block and correction

The owner enabled the Terminal API and then directed: “just use the cli like everyone else”. The hosted Coolify CLI was used successfully to confirm the application was running and healthy. Its exposed interface contains only application inspection and description update; it does not expose arbitrary CLI commands or a server shell. The installed Coolify CLI v1.11.0 itself has no server execution command.

The earlier advice to add terminal permission to the existing management token was incomplete. Coolify 4.8.0-rc.1 requires a separate terminal-only token. A harmless read-only execution request initially returned HTTP 403, `Missing required permissions: terminal`. After the owner's credential changes, the same hosted connection returned HTTP 401, `Unauthenticated`.

The owner subsequently supplied replacement terminal and management credentials. Neither credential is copied into this receipt, source, project memory or handoff. The tools have no credential/header override and retain the token loaded by their hosted runtime. The replacement keys themselves were not tested. The relevant existing application is `coolify-mcp`, UUID `oyzznioap03u34xz125l90oq`; its existing management credential setting is `COOLIFY_API_TOKEN`. Updating a token in chat does not update that environment binding. A separate callable terminal connection is still needed for the supplied terminal credential.

The connected Remote Desktop Commander device was offline. The browser connection was unavailable because this chat had no originating extension browser context. An unauthenticated local HEAD request to the private Coolify URL returned proxy HTTP 503. No remote command executed. No jobs, deployment hooks or alternate sessions were used to bypass an access boundary.

An optional application configuration export was rejected by automatic approval review because the export could expose credentials in Compose and command fields. It did not execute. The ordinary sanitized application response was truncated, so the current configured source pin, watch paths and autodeploy setting were not independently confirmed. The owner's prior instruction remains manual deployments.

Builds, tests, live provider inventory and authenticated session verification still require authorized execution on the existing VPS. No deployment or auth change was made during this session.

## Upstream evidence

- [Gateway configuration and legacy UI notice](https://ibm.github.io/mcp-context-forge/latest/manage/configuration/): support ends January 27, 2027; notice does not automatically disable the old UI.
- [Gateway 1.1.2 login template](https://github.com/IBM/mcp-context-forge/blob/v1.1.2/mcpgateway/templates/login.html).
- [Gateway 1.1.2 SSO bootstrap](https://github.com/IBM/mcp-context-forge/blob/v1.1.2/mcpgateway/utils/sso_bootstrap.py).
- [Official Web UI 0.3.2 SSO setup](https://github.com/contextforge-org/contextforge-web-ui/blob/v0.3.2/docs/sso-keycloak-setup.md).
- [Official Web UI 0.3.2 discovery](https://github.com/contextforge-org/contextforge-web-ui/blob/v0.3.2/server/src/lib/oidc-discovery.ts).
- [Logto discovery](https://login.mitechconsult.com/oidc/.well-known/openid-configuration).
- [Coolify 4.8.0-rc.1 release](https://github.com/coollabsio/coolify/releases/tag/v4.8.0-rc.1).

This receipt distinguishes a completed DNS repair, deployed-version evidence, source findings and outstanding live acceptance. TASK-294 remains in progress.

## Follow-up: direct CLI token override verified

The owner clarified that the main CLI entry is fixed and `coolify_tty-Feb` is terminal-only. Coolify CLI v1.11.0 supports `--context` and a per-command `--token` override. Restoring the hosted wrapper's environment is not required when invoking the actual CLI with that override. The earlier guidance overstated the wrapper limitation.

This session downloaded the official v1.11.0 Linux CLI, verified the release archive against its published checksum, and ran an application read with the owner-supplied management token using `--token`. The token was not written into CLI context storage, source, this receipt or project memory. The CLI request to `https://coolify.int.mitechconsult.com` failed with HTTP 503 and an upstream connection failure before token validity could be established. An unauthenticated reachability check to the owner's main `ionos` URL, `http://100.98.98.38:8000`, returned HTTP 502 upstream failure. These are this session's network results, not evidence that the owner's repaired context or replacement key is invalid.

The task still needs a command runner connected to the existing private network. Use the actual CLI's management context and token override there; keep the terminal-only context for terminal operations. No additional token creation or management-token permission change is requested.

Official reference: [Coolify CLI token precedence](https://coolify.io/docs/cli/how-cli-works).
