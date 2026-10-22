# Gateway authentication — 2026-10-15

Byline: Codex · GPT-6 · 2026-10-15. Authority: current owner conversation.

## Applied configuration

ContextForge remains **1.0.4** on ovh-app. PostgreSQL remains the registry backend.
Authentik handles browser OAuth for ChatGPT and Claude.ai; machine clients retain
their existing ContextForge tokens. Direct database/application authentication is deferred.

The combined **propria** virtual server is the single connection entry point:

`https://mcp.mitechconsult.com/servers/320572d2bdd440f3ac61c8b64418d7b3/mcp`

It contains the union of the existing ten groups: 192 tools, 10 resources and two
prompts. Existing group endpoints remain available. This is a snapshot of their
associations; future registrations must also be associated with the combined server.
MCP clients discover its current catalog through `tools/list`.

Authentik application `propria-gateway`, provider **12**, uses the existing RSA
signing key, authorization code and refresh-token grants, one-hour access tokens,
30-day refresh-token validity, and `openid profile email offline_access` mappings.
There are no Authentik machine-service-account changes. The owner's Authentik email
now has an active administrator account in ContextForge, matching the approved
full-access model.

Strict redirect URLs registered:

- `https://claude.ai/api/mcp/auth_callback`
- `https://claude.com/api/mcp/auth_callback`
- `https://chatgpt.com/connector_platform_oauth_redirect`
- `https://chatgpt.com/connector/oauth/6JfQW8puD59A`
- `https://chatgpt.com/connector/oauth/fFFB8f_kK4HX`

Owner-authorized callback compatibility update: provider 12 also accepts this
anchored regex (authorization callbacks only):

```text
^https://chatgpt\.com/connector/oauth/[A-Za-z0-9_-]+$
```

This permits new ChatGPT connection IDs without a provider edit. It is broader
than one connection's strict callback, limited to the exact HTTPS ChatGPT host
and one callback-ID path segment; it does not assert ownership of a ChatGPT account.
Existing strict callbacks, client secret, grants and machine tokens are unchanged.
Live authorization requests accepted the current callback and a newly generated
test ID (302 to login). Other host, lookalike host, wrong path, additional path and
HTTP cases all returned 400 redirect-URI errors. Receipt:
`.runtime/gateway-auth-20261015/callback-regex-verification.json`.

Client credentials and the prechange server snapshot are private files beneath
`C:/Users/matts/.secrets/gateway-auth-20261015/`, never committed. Preserve the
existing signing/encryption secrets and native tokens. No gateway PUT was used.

## Verification and remaining acceptance

- All ten original virtual servers: OAuth enabled and native-token `tools/list` passed.
- Combined endpoint: HTTPS protected-resource metadata and 192-tool listing passed.
- Combined endpoint: actual `docstore-capabilities` and
  `coolify-write-list-applications` calls passed with the existing native token.
- Anonymous Docs initialize: HTTP 401 with HTTPS `resource_metadata` challenge.
- ChatGPT and Claude S256 authorization requests: HTTP 302 to Authentik login,
  with no OAuth error in the redirect.
- Owner's ChatGPT attempt: Authentik login succeeded; token exchange failed with
  **Invalid client secret**. The saved credential was compared with the live
  provider and matched. A separate plain-text secret file was provided for copying.
- **Browser end-to-end acceptance remains pending:** successful callback, token
  exchange and a real tool call in both ChatGPT and Claude.ai are not yet proven.
- Docstore's stale offline status was recovered using the supported
  `POST /gateways/fd1736a804ea4dea94e672cd51b8b2af/tools/refresh`, followed by a
  successful real call. Discovery alone is not proof that every upstream works.

Local verification receipts: `.runtime/gateway-auth-20261015/server-verification.json`
and `combined-server.json` (ignored operational artifacts).

## PostgreSQL incident, separate from OAuth

During preflight, ContextForge returned HTTP 401 despite the existing token being
unexpired. `/health` identified PostgreSQL recovery mode. After recovery the same
token worked, without replacement; the hosted documentation connector recovered too.

PostgreSQL logs showed untracked child SIGPIPE at 17:11:47 UTC and an untracked
child exit code 2 at 17:23:34 UTC, each triggering recovery. It accepted connections
again at 17:25:21 UTC. Read-only investigation found PostgreSQL running as container
PID 1 without an init process. The likely fix is `init: true` plus an exec-form,
bounded `pg_isready` healthcheck. This fix is **proposed, not applied**; the exact
historical orphan executables were not proven. No shared-database redeploy occurred.

## References

- [OpenAI OAuth and callback requirements](https://developers.openai.com/plugins/build/auth)
- [Claude connector callback](https://support.anthropic.com/en/articles/11503834-building-custom-connectors-via-remote-mcp-servers)
- [Authentik OAuth provider configuration](https://docs.goauthentik.io/add-secure-apps/providers/oauth2/create-oauth2-provider)
- [Authentik regex redirect matching](https://docs.goauthentik.io/add-secure-apps/providers/oauth2/)
- [PostgreSQL container orphan-process issue](https://github.com/docker-library/postgres/issues/1349)

Governed decision/readback: `note:gateway_browser_oauth_native_machines_20261015`.
