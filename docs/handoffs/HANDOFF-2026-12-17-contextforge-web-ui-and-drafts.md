# ContextForge Web UI and editable court forms

Session: 01a1e504-2443-74e2-bf4c-3c57a81257b0

Engram `conv_6u8aSpHAkRiUCSg7kHQGg` · Stele TASK-291, TASK-294, TASK-300 · 2026-12-17

## DEAD

No systems retired in this release. Keycloak and Authentik remain disabled for sign-in and API trust. Their records were preserved.

## PIVOTED

Default admin navigation now opens the dedicated IBM Web UI. The built-in login remains an explicit fallback. Hosted form filling now saves an editable revision before any PDF is requested.

## RULINGS

The owner requested the new admin portal, Logto, existing plugins, provider testing and editable forms. See the [deployment guide](../../modules/Probata/probata/deploy/docker/contextforge-web-ui/README.md) and [form workflow](../tooling/court-filing-system/README.md).

## UNCOMMITTED

No outstanding source changes for this delivery. Deployment secrets, provider registrations, Logto configuration and the two private verification revisions live outside Git. Other sessions share the checkout. The published changes are on origin/main.

## BLOCKED ON OWNER

None for the tested workflows.

## Administration

Propria `21e30559d` deploys IBM Web UI v0.4.0 with the existing OIDC integration, provider inventory, chat tests and legacy bookmark handling. Gateway version 1.1.2. The [portal](https://contextforge-ui.int.mitechconsult.com/app/) requires tailnet access. Verified Logto sign-in with the existing owner account, the original /admin/login#plugins bookmark, the Enabled filter, and the legacy login response with ?legacy=1. The final environment-based Compose and rendered proxy routes matched the deployed definitions.

The [Plugins page](https://contextforge-ui.int.mitechconsult.com/app/plugins) showed 45 entries, 10 enabled. Enforced plugins were MemoryNoiseFilter, CachedToolResultPlugin, JSONRepairPlugin, OutputLengthGuardPlugin, RetryWithBackoffPlugin and ToonEncoder. Audit plugins were SecretsDetection, EncodedExfilDetector, CircuitBreaker and Watchdog. The custom filter source matched the deployment. Plugin modes were left in place.

The [providers page](https://contextforge-ui.int.mitechconsult.com/app/llm/providers) showed existing NVIDIA and newly connected LiteLLM. The gateway answered a public Michigan capital question with Lansing through nemotron-fast, default, ai-content and ai-content-free. The fifth alias oss-coder returned an upstream 410 and was disabled in ContextForge. NVIDIA's 28 registrations were counted, without testing each. Provider credentials remain managed via the gateway API.

The ChatGPT workspace release in propria-plugins `109eeb2` linked to the portal and listed 32 enabled models. Both the workspace and the [portal model test](https://contextforge-ui.int.mitechconsult.com/app/llm/models?provider=LiteLLM) returned Lansing and 33 tokens on the live route.

## Editable forms

Propria `4dd31932a` deployed the editor (ui-1.3.3). The [Court Filing System 1.3.2](https://chatgpt.com/plugins/plugins_6b2185db18b08191bd67c3fcb76cb9d3) connection was refreshed in ChatGPT. Used PC 556 with public court information only. Saved a revision, cleared the address, checked that packaging was unavailable with unsaved changes, saved again and reopened the previous address. Both revisions referenced the same official PDF hash. A different peer received 403. No PDF was requested, signed, served or filed.

## Coolify cutover

The gateway moved to Coolify while the two UI services stayed up. Confirmed the shared alias contextforge and the existing signed-in browser session. The old bookmark reopened Plugins with 45 entries and the same ten enabled names. The SSO screen showed Logto enabled. A fresh nemotron-fast request answered “Lansing is the capital of Michigan.” with 39 tokens. This check reused the existing session. The full sign-in test preceded cutover.

## Resumption

Retest oss-coder at LiteLLM before enabling it. The [remaining packet workflow](HANDOFF-2026-12-17-court-filing-system-library.md#remaining-differences) includes multi-document scanning, validation, ordering, packaging and private case storage. A full PDF export from a saved revision remains unverified.
