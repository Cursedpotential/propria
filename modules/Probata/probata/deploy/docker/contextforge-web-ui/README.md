# ContextForge Web UI on Hetzner

The [dedicated portal](https://contextforge-ui.int.mitechconsult.com/app/) runs IBM [v0.4.0](https://github.com/IBM/contextforge-web-ui/releases/tag/v0.4.0) from commit `30b88cfeb058dc4013e14b0f7a4c0ff9dd33003e`. Coolify runs the [gateway](../../../../../compose.contextforge-hetzner.yaml). The [Hetzner Compose file](../../hetzner/contextforge.yaml) runs only the Web UI and a private Redis session store in the current deployment. The [private router](../../hetzner/proxy/propria-private-admin.yaml) sends GET requests for the original admin entry points to the Web UI. Tailnet access remains required. Use `/admin/login?legacy=1` or `/admin/?legacy=1` on the gateway for an explicit fallback. The historical OVH Dockerfile and compose-integration.patch target the old 0.3.2 deployment.

## Build and release

Run [build.sh](build.sh) on the target VPS with a source directory reserved for this IBM release. It checks out the pinned upstream source, verifies the tracked diff against both patches and builds with IBM's Dockerfile. The build runs the upstream OpenAPI generator, type check and UI and server builds. Retain the patches alongside the script. Run from a Linux checkout with LF line endings.

```sh
sh build.sh /mnt/HC_Volume_107813685/contextforge/builds/web-ui-040/upstream
cd /mnt/HC_Volume_107813685/contextforge
docker compose --env-file contextforge.env config --quiet
docker compose --env-file contextforge.env up -d web_ui
```

The deployment directory contains the reviewed Compose definition as `compose.yaml`. Its `.env` symlink points to the protected `contextforge.env`. Compose projects only the issuer, client ID and secret into the UI from the existing generic SSO settings. Do not print expanded Compose configuration. The Redis service has no published ports and no persistent sessions across Redis recreation. The Web UI itself publishes no host port. The ChatGPT workspace gets the dedicated URI via `CF_ADMIN_URL`.

Set `APP_DOMAIN` to the gateway HTTPS origin and `WEB_UI_PUBLIC_ORIGIN` to the portal HTTPS origin in that shared environment file. Omit trailing slashes. Render the router from this directory before installation. Review the output and install the rendered file in the private proxy's dynamic configuration directory. The checked-in YAML contains placeholders.

```sh
python3 render_router.py ../../hetzner/proxy/propria-private-admin.yaml /mnt/HC_Volume_107813685/contextforge/contextforge.env
```

The gateway has moved to Coolify. Its shared network alias is `contextforge`. Target `web_ui` explicitly as shown above. An unqualified Compose up would also start the previous gateway definition. Stopping the entire project would remove the portal and sessions.

## Authentication

[oidc.patch](oidc.patch) uses issuer discovery and advertised RS256 or ES384 signatures. The existing confidential Propria ContextForge Admin client has both exact callback URLs.

- `https://contextforge-ui.int.mitechconsult.com/auth/sso/callback`
- `https://contextforge.int.mitechconsult.com/auth/sso/callback/logto`

The Web UI requests openid, profile, email and offline_access with the dedicated Logto resource `https://contextforge.int.mitechconsult.com/v1`. The enabled Logto SSO record trusts this exact audience. Its issuer is `https://login.mitechconsult.com/oidc`. The protected Logto access-token customizer emits the admin identity for this audience only for the registered client and a prebound account whose current primary email matches its binding. The Web UI independently verifies the ID token, nonce and verified email. Preserve the existing separate named MCP resource and scope rules when updating that customizer. Roles and team access remain in the gateway. Automatic user creation and provider linking remain off. Keycloak and Authentik remain disabled and untrusted.

## Providers and testing

[portal.patch](portal.patch) adds sidebar entries and connects the existing IBM routes to the gateway. [Providers](https://contextforge-ui.int.mitechconsult.com/app/llm/providers) lists configured services and their default models. [Model testing](https://contextforge-ui.int.mitechconsult.com/app/llm/models?provider=LiteLLM) offers enabled chat models. Test model sends just the entered prompt using the signed-in user's existing permissions. The gateway handles provider credentials. Model use may be billed.

LiteLLM is an OpenAI-compatible provider at `http://litellm:4000/v1` on the shared private network. ContextForge holds a dedicated virtual key restricted to five model aliases. Four are enabled. The disabled oss-coder alias returned HTTP 410 upstream. Retest it through LiteLLM before re-enabling it in ContextForge. Existing direct NVIDIA registrations remain independent. Provider and key changes use the existing administration APIs. The two portal screens provide discovery and testing.

## Release checks

Open the original Plugins bookmark, authenticate with Logto and confirm the active plugin names and private server list. Use a public question in Model testing and verify the returned text and usage. Check the ChatGPT Admin panel target and test the same route through Models. Verify the legacy fallback separately. Check that named MCP tools and Skills still resolve under their original audience.
