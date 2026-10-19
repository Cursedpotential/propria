---
tags: [propria, portkey, librechat, infrastructure, model-routing, portal]
status: source-repair-awaiting-live-verification
source_commit: 7d9727a46b3ece1f3dbee31991f3942f636eb042
repair_branch: fix/librechat-model-routing-20261018
contains_secrets: false
---

# Portkey and LibreChat: missing model choices and portal interface

> _Byline: ChatGPT · GPT-6 Astra · 2026-10-18. Investigation prompted by the
> owner's October 17 report; source implementation by ChatGPT · GPT-6.1-Sol.
> This is a dated investigation and repair record, not a new platform policy._

## Outcome and validation boundary

The checked-in LibreChat configuration deliberately exposes one synthetic
`platform-chat` selection. Every request sends one materialized Portkey
fallback tree whose leaves force particular models. This explains why the
owner cannot choose individual models even though the historical key-import
record lists multiple providers and four Gemini credentials.

The source repair adds separate provider/account selections while retaining
the existing automatic route for saved conversations. Its runtime inventory
comes from the credentials actually present in `PORTKEY_CHAT_CONFIG` and
provider model-list responses. Credentials stored elsewhere require a live
inventory; their existence cannot be inferred from this header.

**Production completion is blocked.** The connected Desktop Commander reports
`Cursed-WS` offline. The connected Propria catalog advertises infrastructure
and memory tools whose calls return `Tool not found`. No live provider
credential, running container configuration, model completion, authenticated
LibreChat model selector, or deployment was verified or changed in this
session. This does not establish that the underlying services are down.

## Confirmed source findings

| Finding | Evidence | Consequence |
|---|---|---|
| One synthetic model | `deploy/docker/librechat/librechat.yaml`: `models.default: ["platform-chat"]`, `fetch: false` | LibreChat has no individual model catalog to display. |
| Fixed automatic routing | The same endpoint always sends `${PORTKEY_CHAT_CONFIG}`; `deploy/docker/gateway/portkey/configs/chat.json` specifies `override_params.model` on each leaf | Adding names to the dropdown alone would not give the user control of the model. |
| Provider keys were historically imported | `deploy/docker/gateway/portkey/README.md`, July 19 provider-key sweep and Coolify durability sections | The prior import is documented, but that dated record is not proof of current validity, balance, or model entitlement. |
| Stored keys do not configure the gateway by themselves | Same README: consumers substitute secrets into headers; `deploy/portkey.yaml` declares a stateless container with no provider-key environment mapping or volume | A key in the Coolify environment store is not automatically a usable route or a selectable LibreChat model. |
| Four Gemini credential slots exist in routing source | Four native `google` leaves using `$GEMINI_API_KEY` through `$GEMINI_API_KEY_4` | Preserve account separation; do not silently select only one key. |
| Claude devbox listener remains a reserved implementation | `deploy/devbox.yaml`, comment headed `RESERVED, NOT BUILT` | Installing Claude Code in the devbox did not create a model proxy. |
| OpenCode is deployed as its own web/session service | `deploy/opencode-server.yaml` | Its presence does not establish an OpenAI-compatible models/chat-completions adapter. |

### Credential groups represented in the committed automatic route

The source tree contains **10 provider/account groups and 40 configured
provider-account/model combinations**. These counts are source inventory,
not live availability or 40 independently tested models.

| Group | Credential slots | Configured model choices in the source |
|---|---:|---:|
| NVIDIA NIM | 1 | 25 |
| Ollama Cloud | 1 | 7 |
| Gemini | 4 | 1 per credential |
| Groq | 1 | 1 |
| Cerebras | 1 | 1 |
| OpenRouter | 1 | 1 |
| Mistral | 1 | 1 |

The historical README additionally records an OpenAI key held in reserve,
outside `chat.json`. A LibreChat generator cannot recover that key from a
header that does not contain it. Also, the NVIDIA source list includes a
video-detector ID and historical model IDs. Neither source membership nor a
provider's listing is a successful chat-completion receipt.

## Version-specific implementation constraints

The investigated Portkey image is `portkeyai/gateway:1.15.2`. Its public source
tag resolves to `ca7712947ec8c0887803990b746740d36011c697`.
The pinned LibreChat image index
`sha256:c5db3331b845e1f289f8d04c0c77936c4bbe372f76730a804abc1c37e44d23a9`
selects linux/amd64 manifest
`sha256:a950bb5fe847ae3b00797bf02d0b26bcd4c12f27240ebad6fa9eedafefc59d52`.
Its public image metadata records LibreChat v0.8.7, build commit
`9e74cc0e57b395926122bd4062c1fcedc48ed465`. This metadata was inspected without
running a duplicate local application stack.

1. **This Portkey deployment has no aggregate model catalog.** Its
   [`modelsHandler`](https://github.com/Portkey-AI/gateway/blob/ca7712947ec8c0887803990b746740d36011c697/src/handlers/modelsHandler.ts)
   falls through to provider proxying when a provider is supplied or the
   external control-plane URL is absent.
2. **Native Google listing needs explicit handling.** Its
   [provider adapter](https://github.com/Portkey-AI/gateway/blob/ca7712947ec8c0887803990b746740d36011c697/src/providers/google/api.ts)
   constructs native generation URLs, but generic `/v1/models` proxying does
   not add the native model-list path and authentication. Google's official
   [OpenAI compatibility documentation](https://ai.google.dev/gemini-api/docs/openai)
   documents `/v1beta/openai/models` with bearer authentication.
3. **The pinned LibreChat build has one header configuration for requests and
   model discovery.** Its
   [endpoint schema](https://github.com/danny-avila/LibreChat/blob/9e74cc0e57b395926122bd4062c1fcedc48ed465/packages/data-provider/src/config.ts)
   has no separate model-fetch header or URL setting. Inventing one would
   not repair this image.
4. **The actual bearer matters for generic GET proxying.** Portkey's
   [header construction](https://github.com/Portkey-AI/gateway/blob/ca7712947ec8c0887803990b746740d36011c697/src/handlers/handlerUtils.ts)
   merges incoming proxy headers after provider-generated headers. Sending
   the existing dummy `Bearer portkey` on model discovery can replace the
   intended provider bearer.
5. **Google catalog IDs can contain a resource prefix.** Google's official
   [cookbook at immutable commit b948e6b](https://github.com/google-gemini/cookbook/blob/b948e6bc97b4d1b60b55b3da8c398a91e22b0f5b/quickstarts/Get_started_OpenAI_Compatibility.ipynb),
   cell 10, captures `client.models.list()` IDs such as
   `models/gemini-2.0-flash`. The native Portkey adapter adds `/models/`
   itself. Discovery therefore strips one leading `models/` only for native
   Google routes and deduplicates bare/prefixed equivalents. Other providers'
   namespaces and the original automatic tree remain unchanged. This dated
   primary sample establishes a possible response shape, not today's model
   availability.

## Bounded source repair

The implementation stays inside the existing LibreChat image boundary:

- Parse the existing materialized automatic-route configuration at startup.
- Group repeated leaves by provider, custom host, and credential, retaining
  separate Gemini accounts.
- Discover model IDs through Portkey with each account's own credential.
  Google discovery temporarily uses its documented compatibility endpoint;
  manual chat retains the native Google route.
- Publish a manual endpoint for each usable group, with the user's selected
  model passed through unchanged. Manual routes have no forced model or
  cross-provider fallback tree.
- Keep materialized provider headers and keys in the child process's
  environment. Generated YAML contains environment references only.
- Bound discovery time and concurrency. A failed discovery uses only the
  corresponding pre-existing configured IDs and labels that list as
  configured rather than successfully discovered. Diagnostics contain no
  credential values, request headers, or raw provider error bodies.
- Treat manual catalogs as additive: omit invalid individual leaves with a
  constant diagnostic and continue valid siblings. If materialization cannot
  be parsed or safely traversed, retain the original configuration without
  manual routes. A malformed optional account must not create a new whole-UI
  outage; the original automatic header is never rewritten or pruned.
- Preserve the existing automatic endpoint and existing owner prohibition on
  `glm-5.1`; this repair creates no new provider-priority or spend policy.

Source and tests are in `deploy/docker/librechat/` and the module's `tests/`.
Model listings remain provider advertisements until a generation test proves
the selected model, account, streaming behavior, and tool-call capabilities.
New manual endpoint names use nonsecret account ordinals in traversal order.
Reordering or splitting that routing tree later can change those names and
affect conversations saved against them; the original automatic endpoint name
is preserved. Credentials absent from the materialized tree still require a
separate live inventory.

### Local verification completed on October 18

The integrated repair branch passed **14 targeted Node tests** and **all three
existing LibreChat deployment contract checks**. Independent review compared
the implementation with the exact pinned upstream source and confirmed the
availability correction and account isolation. Both runtime units also passed
Node syntax checks; the scoped changes passed Git whitespace checks.

The targeted suite covers automatic-endpoint/MCP preservation, unforced manual
routing, real-account bearer selection, four separate Gemini catalogs, Google
resource-prefix normalization, custom-host isolation, configured fallback IDs,
secret-free YAML/diagnostics, existing model exclusions, malformed leaves and
trees, bounded discovery, response limits, backend startup, unchanged original
materialized environment, temporary-file cleanup, exit status and shutdown.
Synthetic materialization of the actual tracked chat tree produces ten manual
account entries plus the existing automatic entry.

Command from the repository root:

```sh
NODE_PATH=/tmp/librechat-catalog-jsyaml/node_modules \
node --test --test-isolation=none \
modules/Probata/probata/tests/test_librechat_runtime_model_catalog.cjs
```

The local check used `js-yaml@4.2.0` installed only under `/tmp`; the runtime
continues to use the pinned LibreChat image's existing production dependency.
The three unchanged Python contract functions in
`tests/test_librechat_platform_mcp_deploy_contract.py` were executed with
`uv run --no-project --offline python` and `runpy`, because this scratch Python
environment lacks pytest. No repository dependency or duplicate application
stack was installed. These checks used synthetic credentials and mocked model
list responses, with no live model-generation charges or availability claim.

## Portal diagnosis

The historical September 26 public portal snapshot links Portkey to
`https://portkey.int.mitechconsult.com` without a path. The current tracked
Tailnet listing in `deploy/portal/tailnet/services.yaml` instead links to
`https://portkey.tilapia-skilift.ts.net/public/`.

At the pinned Portkey source:

- `/` returns the status banner `AI Gateway says hey!`.
- `/public/` and `/public/logs` serve the bundled request tester/log console
  only when not headless and not in production environment mode.
- That console accepts individual provider/key details in the browser. It
  is not a durable, server-managed inventory of imported accounts and models.
- `deploy/portkey.yaml` declares only the stateless gateway. No separate
  persistent provider-management dashboard is declared there.

The current tracked **public** portal listing omits Portkey under the dated
public/tailnet access policy. The old public snapshot is not a deployment
source. Do not patch a receipt and claim the live launcher is fixed.

On October 18, unauthenticated GET checks of the documented public Portkey
root, Portkey `/public/`, and LibreChat root each returned **302 to
`auth.int.mitechconsult.com`**. This proves those public paths reach the
authentication gate; it does not prove the destination behind sign-in.

If the live launcher still points to the gateway root, update that actual
launcher source to `/public/` after verifying the intended destination.
Preserve the existing authentication boundary. Do not enable debugging,
change production mode, or open a new public route merely to expose a UI.
The owner's requested durable provider/account management screen remains
unimplemented in the inspected deployment declaration.

## Live completion sequence

1. Restore authorized deployment/host access. At this check, Desktop
   Commander device `Cursed-WS` was offline and the connected Propria
   infrastructure/memory tool names were rejected as absent.
2. Read the actual LibreChat and Portkey application records and relevant
   runtime environment values in memory without printing secrets. Compare
   credential names, presence, and route membership; independently account
   for keys held in reserve and any newly imported providers.
3. Reconcile the source repair with the current main branch, confirm the
   LibreChat module base directory/build context and watch paths, and deploy
   **only the existing LibreChat application** through Coolify. Its existing
   `PORTKEY_CHAT_CONFIG` is the initial credential source; no key rotation is
   part of this repair.
4. Read the generated catalog diagnostics. Verify all four Gemini account
   entries separately, NVIDIA, and each other configured provider. Record
   discovery failure, expired credentials, model retirement, and quota
   failures distinctly.
5. In the authenticated LibreChat UI, select two different models and prove
   the requested model reaches its matching route. Exercise streaming and
   one supported tool-call round trip with synthetic input. Confirm the
   automatic option still works and preserves its prior fallback behavior.
6. Inspect the current portal destination and running `/public/` behavior.
   Correct an actual root-path link if present; record separately whether a
   durable model-management screen exists or still needs implementation.
7. Complete and verify Claude/OpenCode adapters using their approved host
   seams before advertising them as live model providers. CLI/SDK installation
   is not evidence of an adapter.
8. Append the live result to this record and update shared memsearch and
   governed Docstore through their working tools, reading back each result.

No shared-memory write succeeded in this session. The repository record is
the durable handoff while those tool names are unavailable.

## Propria access recheck after explicit connector selection

> _Byline: ChatGPT · GPT-6 Astra. Checked 2026-10-19 11:57:51 UTC._

The owner explicitly selected the Propria connector to resume this repair.
Fresh infrastructure overview, application listing, Docstore capabilities,
Docstore health and memsearch calls still returned `Tool not found` with
`INVALID_ARGUMENT`. The runner-link tool succeeded and returned
`https://mcp.mitechconsult.com/runner/`. Desktop Commander reported
`Cursed-WS` offline, last seen three hours earlier.

Read-only GitHub verification found PR #19 still open, draft and unmerged,
with the original implementation head `195b127e842c8972cbf56349f032cd004fe8dbd6`
and no conflicting changes to main. Its CodeRabbit success status represents
a skipped draft review; there were no Actions runs, check runs or submitted
reviews. The earlier local verification remains the code-validation evidence.

The [Coolify federation contract](https://github.com/Cursedpotential/propria-plugins/blob/f283dc78ed53a1be60ffc4e96beacf2edd33a714/plugins/coolify-write/skills/coolify-write/references/MCP-PATH.md)
explicitly documents the failing hyphenated names. It also distinguishes
gateway tool-list refresh from virtual-server `associated_tools` membership.
Therefore the names should not be changed speculatively. A stale client catalog,
missing/inactive association, stale gateway tool record or external dispatcher
mapping is a candidate cause; the actual failing layer remains unverified.

Once administrative access works, inspect the MCP URL actually attached to
ChatGPT Propria, compare a fresh `tools/list` with the failing names and working
runner name, inspect the corresponding active records and associations, then
repair only the mismatch proved by that comparison. Use the documented
dedicated refresh operation if needed, preserving stored authentication and
existing associations. No registry, authentication, model configuration or live
deployment was changed during this recheck.

## Source references

- `deploy/docker/librechat/librechat.yaml`
- `deploy/librechat.yaml`
- `deploy/docker/gateway/portkey/configs/chat.json`
- `deploy/docker/gateway/portkey/README.md`
- `deploy/portkey.yaml`
- `deploy/devbox.yaml`
- `deploy/opencode-server.yaml`
- `deploy/portal/{public,tailnet}/services.yaml`
- Monorepo: `modules/Consignatio/docs/receipts/portal/2026-09-26-handmade-homepage/public/services.yaml`
- Monorepo: `modules/Consignatio/docs/receipts/portal/propria-public-portal.yaml`
- [Pinned Portkey HTTP entrypoint](https://github.com/Portkey-AI/gateway/blob/ca7712947ec8c0887803990b746740d36011c697/src/index.ts)
- [Pinned Portkey optional tester/log UI](https://github.com/Portkey-AI/gateway/blob/ca7712947ec8c0887803990b746740d36011c697/src/start-server.ts)
- [Pinned LibreChat model fetching](https://github.com/danny-avila/LibreChat/blob/9e74cc0e57b395926122bd4062c1fcedc48ed465/packages/api/src/endpoints/models.ts)
