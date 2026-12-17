# ContextForge administration sign-in

## DEAD
Keycloak and Authentik are disabled for gateway administration. The two stored provider records remain for audit.

## PIVOTED
The named MCP connections already used Logto. The private gateway portal now uses a dedicated confidential Logto application and the existing generic OIDC provider bootstrap. This supersedes the provider details in the [December 3 receipt](../receipts/2026-12-03-contextforge-admin-update.md).

## RULINGS
Use the current Logto identity for administration. Keep the existing admin account and its grants. See [TASK-294](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-294) and Engram `conv_2JFCh-nLegZPJvybT0w-a`.

## UNCOMMITTED
The gateway reads its protected environment on Hetzner through the [existing Compose service](../../modules/Probata/probata/deploy/hetzner/contextforge.yaml). OAuth credentials and user identifiers remain outside Git.

## BLOCKED ON OWNER
None for the built-in admin login.

## Configuration and receipt
The Logto app Propria ContextForge Admin registers the exact HTTPS callback at `contextforge.int.mitechconsult.com/auth/sso/callback/logto`. Use the issuer and endpoints in [Logto discovery](https://login.mitechconsult.com/oidc/.well-known/openid-configuration). ContextForge reads the client ID, secret, issuer, authorization, token, UserInfo and JWKS endpoints through the corresponding `SSO_GENERIC_*` settings. The provider ID is `logto`, the display name is Logto and the scopes are `openid profile email`.

The existing gateway service was recreated with generic SSO enabled, Keycloak bootstrap disabled and `SSO_AUTO_DISABLE_UNCONFIGURED_PROVIDERS=true`. Only configured providers remain active at startup. Automatic account creation, cross-provider linking and generic role sync are off. The verified owner email matched the active Logto primary email. Only that existing gateway account's provider binding changed. Its API-origin admin grant and the separate local fallback remained active. No new admin role or wider team access was granted.

The live providers API returned only Logto. After reload, the [private login](https://contextforge.int.mitechconsult.com/admin/login) displayed Continue with Logto and local email access. Logto redirected to the administration dashboard. The [virtual servers tab](https://contextforge.int.mitechconsult.com/admin/#catalog) displayed the ContextForge, Court Filing System and Propria SurrealDB entries before and after refresh. Named ContextForge and SurrealDB connections still returned three tools each, Skills discovery and retrieval, and Docstore still listed six tools.

## Resume
The separate Web UI hostname redirects to this built-in portal. The old staged Web UI patch targets v0.3.2. Reconcile it with the newer upstream and its separate API-token audience before a replacement. Browser session expiry, explicit logout and an ungranted-account denial were not exercised.
