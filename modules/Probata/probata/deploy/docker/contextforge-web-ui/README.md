# ContextForge Web UI OIDC

This image extends the official ContextForge Web UI v0.3.2. It rebuilds the Fastify
backend from upstream commit `48fa90958f18655ec4a18ecfa3398308f7f69a2d` with
`oidc.patch` and copies the compiled backend into the digest-pinned official image.
The existing SPA uses the provider name returned by `/auth/session`.
Generic discovery checks the exact issuer and accepts only advertised RS256 or
ES384 ID-token signatures verified with that issuer's JWKS.

`compose-integration.patch` stages the change to the existing
`modules/Probata/probata/deploy/contextforge.yaml` service. Apply it from the
Propria repository root once the VPS checks pass and the gateway trust settings
below are verified.

## Runtime configuration

Set these on the existing Coolify app. Reference the approved Coolify shared
variables for the issuer, resource and client configuration. Inject the client
secret at runtime. Changes take effect when Coolify recreates the Web UI
container with the revised environment.

| Coolify variable | Container variable | Value |
| --- | --- | --- |
| `WEB_UI_SSO_ENABLED` | `SSO_ENABLED` | `true` after issuer, credentials and gateway trust are configured. Defaults to `false`. |
| `WEB_UI_SSO_OIDC_ISSUER` | `SSO_OIDC_ISSUER` | Exact HTTPS `issuer` from the Logto discovery document, including its `/oidc` path. The backend fetches `<issuer>/.well-known/openid-configuration`. |
| `WEB_UI_SSO_OIDC_CLIENT_ID` | `SSO_OIDC_CLIENT_ID` | ID of the confidential Logto web application registered for the Web UI callback. |
| `WEB_UI_SSO_OIDC_CLIENT_SECRET` | `SSO_OIDC_CLIENT_SECRET` | Runtime secret for that application. The token endpoint must support `client_secret_post`. |
| `WEB_UI_SSO_OIDC_PROVIDER_NAME` | `SSO_OIDC_PROVIDER_NAME` | `Logto` for the sign-in button. Defaults to `OpenID Connect`. |
| `WEB_UI_SSO_OIDC_SCOPES` | `SSO_OIDC_SCOPES` | Use `openid profile email offline_access` plus only the gateway API scopes granted to the app. The default is `openid profile email`. Including `offline_access` requests consent for refresh tokens. |
| `WEB_UI_SSO_OIDC_RESOURCE` | `SSO_OIDC_RESOURCE` | Exact registered Logto API resource URI accepted as the ContextForge API token audience. Optional for providers that already issue a suitable access token without a resource indicator. |

Register `<WEB_UI_PUBLIC_ORIGIN>/auth/sso/callback` as the web application's
redirect URI. Use the effective public origin from the existing Compose service
when `WEB_UI_PUBLIC_ORIGIN` is unset. The Web UI needs a verified email in the
ID token and a resource-scoped access JWT accepted by the gateway. Before
enabling SSO, inspect the gateway's current provider inventory and reuse the
authoritative API-trusted provider for the Logto issuer. Verify the audience,
existing account binding and coverage of the selected API resource by the
issuer's signed identity mapping. ContextForge continues to determine API
permissions.

The existing logout drops the application session from Redis, clears browser
cookies and makes the gateway revocation request. It also makes the existing
best-effort server-side request to the discovered OIDC logout endpoint. Logto's
browser session may remain active because its browser logout uses navigation to
that endpoint.

## Verification on the existing VPS devbox

Run the upstream BFF suite first, then apply and validate the patch in the same
isolated source checkout.

```bash
set -eu
propria_root="$(pwd)"
image_dir="$propria_root/modules/Probata/probata/deploy/docker/contextforge-web-ui"
ui_checkout="$(mktemp -d)"
git clone --depth 1 --branch v0.3.2 \
  https://github.com/contextforge-org/contextforge-web-ui.git "$ui_checkout"
test "$(git -C "$ui_checkout" rev-parse HEAD)" = 48fa90958f18655ec4a18ecfa3398308f7f69a2d
npm --prefix "$ui_checkout/server" ci --no-audit --no-fund
npm --prefix "$ui_checkout/server" test
git -C "$ui_checkout" apply --check "$image_dir/oidc.patch"
git -C "$ui_checkout" apply "$image_dir/oidc.patch"
npm --prefix "$ui_checkout/server" test
npm --prefix "$ui_checkout/server" run typecheck
docker build --tag local/propria-contextforge-web-ui:0.3.2-oidc "$image_dir"
git apply --check "$image_dir/compose-integration.patch"
```

After applying the integration patch and deploying the existing Coolify app,
check `/healthz` and confirm the sign-in screen shows Logto on the existing
tailnet route. Sign in with the existing owner account and verify a real
gateway-backed admin read. Check that an ungranted account cannot perform that
read. Exercise a refresh after the initial access token nears expiry, then
sign out and verify `/auth/session` shows an anonymous session. Recheck the
existing MCP aliases, scopes and approvals after deployment.
