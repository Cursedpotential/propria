# ContextForge Web UI on Hetzner

The [dedicated portal](https://contextforge-ui.int.mitechconsult.com/app/) runs IBM [v0.4.0](https://github.com/IBM/contextforge-web-ui/releases/tag/v0.4.0) from commit `30b88cfeb058dc4013e14b0f7a4c0ff9dd33003e`. Coolify runs the [gateway](../../../../../../compose.contextforge-hetzner.yaml) on Hetzner control and the [Web UI](../../hetzner/contextforge.yaml) on Hetzner ARM. The Web UI reaches the gateway over its private HTTPS origin and uses the existing authenticated Dragonfly service, logical database 14. The [private router](../../hetzner/proxy/propria-private-admin.yaml) serves the portal and redirects GET requests from the original admin entry points. Tailnet access remains required. Use `/admin/login?legacy=1` or `/admin/?legacy=1` on the gateway for the fallback. The historical OVH Dockerfile and compose-integration.patch target the old 0.3.2 deployment.

## Build and release

Run [build.sh](build.sh) on the target VPS with a source directory reserved for this IBM release. It checks out the pinned upstream source, verifies the tracked diff against both patches and builds with IBM's Dockerfile. The build runs the upstream OpenAPI generator, type check and UI and server builds. Retain the patches alongside the script. Run from a Linux checkout with LF line endings.

```sh
sh build.sh /mnt/HC_Volume_107813685/contextforge/builds/web-ui-040/upstream
```

Use the GitHub application in Coolify for releases. The portal uses the pinned local image for the deployment host's architecture. Set `CF_WEB_UI_DOCKER_NETWORK`, `CF_WEB_UI_PRIVATE_BIND`, `CF_WEB_UI_REDIS_HOST_OVERRIDE` and `CONTEXTFORGE_URL` in Coolify. The ARM origin binds on the Tailscale address. The host firewall accepts traffic to that origin from the control server before Docker rewrites the source address. Render the control router with `CF_WEB_UI_UPSTREAM` set to that origin. Keep the gateway and portal release pins separate. Store UI OIDC settings and the authenticated Dragonfly URL in the portal application. Synchronize the client secret after rotation. Disable automatic deployments and check the signed-in provider page after release. Keep session key prefixes unchanged to retain valid sign-ins.

## Authentication

[oidc.patch](oidc.patch) uses issuer discovery and advertised RS256 or ES384 signatures. The existing confidential Propria ContextForge Admin client has both exact callback URLs.

- `https://contextforge-ui.int.mitechconsult.com/auth/sso/callback`
- `https://contextforge.int.mitechconsult.com/auth/sso/callback/logto`

The Web UI requests openid, profile, email and offline_access with the dedicated Logto resource `https://contextforge.int.mitechconsult.com/v1`. The enabled Logto SSO record trusts this exact audience. Its issuer is `https://login.mitechconsult.com/oidc`. The protected Logto access-token customizer emits the admin identity for this audience only for the registered client and a prebound account whose current primary email matches its binding. The Web UI independently verifies the ID token, nonce and verified email. Preserve the existing separate named MCP resource and scope rules when updating that customizer. Roles and team access remain in the gateway. Automatic user creation and provider linking remain off. Keycloak and Authentik remain disabled and untrusted.

## Providers and testing

[portal.patch](portal.patch) adds sidebar entries and connects the existing IBM routes to the gateway. [Providers](https://contextforge-ui.int.mitechconsult.com/app/llm/providers) lists configured services and their default models. [Model testing](https://contextforge-ui.int.mitechconsult.com/app/llm/models?provider=LiteLLM) offers enabled chat models. Test model sends just the entered prompt using the signed-in user's existing permissions. The gateway handles provider credentials. Model use may be billed.

### Connect a provider

1. Open **LLM providers → Add provider**. Enter its name, provider type and API base address as seen from the gateway. Use **OpenAI compatible** for LiteLLM or NVIDIA. The base should end at the API version where applicable. Leave off the chat completions path.
2. Enter a key if needed. Choose **Additional settings** for the description, API version, temperature or token limit. Save the provider. Setting a default model alone does not register a model.
3. Choose **Check connection** for reachability. The gateway can report healthy for a server that still rejects the key or the model.
4. Choose **Add model → Discover models** and select one chat model, or enter its exact ID. **Register model** enables that registration. Discovery does not import a whole catalog. For enabled providers, **Test this model** opens that exact registration.
5. With the provider enabled, choose **Test … models**, select the registration, enter a prompt and choose **Test model**. Tests use the unique registration ID so providers can share a model name. A successful answer verifies the inference path. Charges may apply.

Choose **Edit** to change a provider or disable it. A blank replacement key preserves the stored key. Before changing a destination, confirm the new address should receive that credential or supply its replacement. The editor sends only changed settings. It leaves provider-specific configuration and plugin associations intact. Model registration and credential replacement are separate operations.

Both enabled provider cards route through the private LiteLLM service. The LiteLLM card groups verified free OpenRouter models. The Nvidia card uses verified NVIDIA inference routes. The selector follows each provider's configured default and uses actual model IDs. The four previous working aliases remain available to existing callers. The selector excludes aliases, disabled entries and specialist operations.

The **LiteLLM specialist routes** section lists the endpoints and model IDs available to authorized LiteLLM clients. See the [model gateway guide](../../litellm-model-gateway/README.md) for request formats and the scope of each key. These are service calls, outside the ContextForge chat tester.

If a prompt reports HTTP 502, the gateway has hidden the upstream error details. Verify the service address and model permissions. Public model listings can still work when a key cannot run inference. To change the key, use **Edit → Replacement API key → Save changes** and run another prompt. Keep provider keys out of prompts and issue reports.

## Release checks

Open the original Plugins bookmark, authenticate with Logto and confirm the active plugin names and private server list. Use a public question in Model testing and verify the returned text and usage. Check the ChatGPT Admin panel target and test the same route through Models. Verify the legacy fallback separately. Check that named MCP tools and Skills still resolve under their original audience.

## Operator files and backups

On Hetzner, the root of the gateway and portal bind mounts is `/mnt/HC_Volume_107813685/contextforge`. The gateway reads `plugins/config.yaml` and the Python modules in `plugins` at `/app/plugins/propria`. Use host-side edits, keep the container mount read-only and reload the gateway through Coolify after coordinated changes. The source-controlled gateway catalog is separate from that plugin configuration. The `data` directory maps to `/data`. Back up the actual external database separately.

The portal serves `dist` and `public` from the pinned local image. The retained control-server rollback still uses the mounted `portal/0.4.0-providers-5/dist` and `public` directories. Keep runtime secrets in Coolify. The [ARM offload handoff](../../../../../../docs/handoffs/HANDOFF-2026-12-21-hetzner-arm-offload.md) records the release and rollback coordinates.
