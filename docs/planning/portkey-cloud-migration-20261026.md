# Portkey Cloud migration — prepared, NOT deployed (2026-10-26)

## Current verified state
- Coolify `portkey` application `z5787t1l7gl2zbrya8cxzapf` is running/healthy on `ovh-app`. It is the stateless OSS `portkeyai/gateway:1.15.2` service at tailnet `http://100.72.169.40:8787/v1`.
- `librechat` application `lli8dzbvgj4wdwrhx7x0foe0` is running/healthy on `ovh-files`; presently depends on the OSS service and a materialized `PORTKEY_CHAT_CONFIG` in Coolify.
- Cloud URL: `https://api.portkey.ai/v1`. The owner supplied a **workspace service key** separately from a **workspace user key**. Portkey supports service and user key subtypes; opaque keys must not be rejected merely because they do not begin with `pk-`. The keys are owner-supplied but **not live-authenticated**. Use the service key for server-to-server workloads; reserve the user key for personal/developer tools. Do not copy either value into Git or logs.
- The currently configured LibreChat Coolify branch `fix/librechat-model-routing-20261018` did not resolve as an existing remote GitHub ref during this investigation. A deploy cannot be presumed to rebuild from that source; release owner must correct the source branch as part of an independently verified release.

## Changes in this branch
- Existing OSS defaults are preserved; no running service is changed.
- LibreChat's tracked endpoint now uses `PORTKEY_BASE_URL` and `PORTKEY_API_KEY` injected from Coolify. Existing defaults remain `http://100.72.169.40:8787/v1` and dummy local gateway key `portkey`. Hosted discovery and inference send the service key in `x-portkey-api-key`; provider credential selection remains separate.
- Startup's bounded, isolated account model discovery keeps provider-key bearer auth only for OSS. When the URL is `api.portkey.ai`, it requires HTTPS plus a non-default cloud key, uses that cloud key to authenticate, and retains per-provider `x-portkey-config` selection and secret-free generated YAML.
- Existing saved `platform-chat` model, all four distinct Gemini account slots, other manual provider routes, MCP-to-ContextForge links and owner `glm-5.1` ban remain unchanged.
- The cloud-auth path is **offline-test verified only**. A probe established that `https://api.portkey.ai/v1/models` returns HTTP 401 without credentials, but no authenticated request succeeded or failed: no key-validity claim is supported. Account integration provisioning and privacy review have not occurred.

## Migration scope and prerequisites
1. **Account and credentials**. Verify the service key's workspace, permissions (including `completions.write`), expiry, limits and budget with an authenticated, non-production request. Keep its value in the existing Coolify/secret-manager deployment path; do not commit or print it. The separate user key is **not** a production app credential. Use unique keys per consumer if granular revocation is needed.
2. **Provider inventory**. Recreate/validate NVIDIA NIM, Ollama Cloud, Groq, Cerebras, Mistral, Jina and Voyage integrations; four independent Gemini credentials with separate rotation slots. `OPENAI_API_KEY` remains reserved. The OpenRouter key and the fourth Gemini key are pending owner rotation; do **not** import unverified/revoked credentials. Never reintroduce owner-banned `glm-5.1` or previously rejected GLM/Cloudflare choices.
3. **Task lanes**. Maintain tracked `chat.json`, `classify.json`, `embed.json`, `embed-general.json`, `rerank.json`, and Graphiti's separate structured generation route. For existing Graphiti vectors the index is 4096-dimensional: **no fallback** to an incompatible embedding dimension. Keep video-detection model routing separate from ordinary chat.
4. **Privacy/security**. Hosted Portkey is an additional processor of prompts/responses and, with inline config, of provider credentials. Verify the plan's data-handling and logging/redaction options before sending real custody-case evidence or private documents; use synthetic smoke-test prompts. Prefer securely stored Portkey integrations/vault references over shipping credential-filled configs for the final design, and prove parity before changing the existing config shape.
5. **Consumer inventory**:
   - LibreChat: this branch's endpoint/config and `PORTKEY_CHAT_CONFIG`.
   - Workbench: `deploy/workbench.yaml` already supports `PORTKEY_BASE_URL`, `PORTKEY_API_KEY`, `PORTKEY_CONFIG`; independently verify worker/backend consumers and loaded deployment values.
   - Intake: `modules/Consignatio/Intake/xplorer-copilot-buildkit/xplorer-copilot/docker-compose.intake-engine.yaml` and native Tauri `ai_portkey.rs` still target the OSS service; add cloud credentials with explicit opt-in and test the real request path.
   - Graphiti: the `graphiti-portkeyfix` nginx sidecar injects inline configs for embeddings and `/v1/responses`; its behavior and config/secret update mechanism must be independently migrated and dimension tested.
   - Any rerank, embed, MCP chain, portal/dashboard/probe consumers that still reference the OSS gateway; do not assume the code inventory is exhaustive.

## Cutover and rollback sequence
1. Verify the Portkey Cloud API key and provider integrations with **synthetic** requests: chat, per-provider account/model list, fallback, key rotation, structured output, 4096-d embeddings, Jina/Voyage rerank and nonchat/video routes.
2. For LibreChat only, update Coolify app `lli8dzbvgj4wdwrhx7x0foe0` to reviewed merged/ref build and store `PORTKEY_BASE_URL=https://api.portkey.ai/v1` with its actual cloud `PORTKEY_API_KEY` (never add values to Git). Preserve existing `PORTKEY_CHAT_CONFIG` only as a **temporary compatibility approach** after confirming cloud inline-key policies, or replace with reviewed workspace integration/config IDs.
3. Deploy through Coolify; validate running health, authenticated phone/desktop journeys, actual model selection, fallback behavior and ContextForge MCP availability. A `finished` deployment alone is not a user-level pass.
4. Switch Workbench, Intake, Graphiti and other verified consumers one at a time. For each, record both old and new endpoint, exact model/feature acceptance, and a fast environment-variable rollback.
5. Only after all live users have stopped depending on `http://100.72.169.40:8787`, retire the single OSS Portkey container through Coolify. No extra container is required for Portkey Cloud; do not create new proxies/sidecars to make the migration happen.
6. On failure, restore previous `PORTKEY_BASE_URL` and local auth/headers and redeploy that consumer; retain OSS Portkey until verified retirement.

## Local checks completed
- `node --test tests/test_librechat_runtime_model_catalog.cjs`: **16 passed**, including cloud-auth and missing-key fail-closed cases.
- `python -m pytest -q tests/test_librechat_platform_mcp_deploy_contract.py`: **3 passed**.
- These are offline tests using synthetic credentials and mock responses, not live cloud or production acceptance.

## 2026-10-27 verification update
- Portkey CLI `npx portkey status` on Cursed-WS reports **Portkey API key not set**; `npx portkey verify` stops before making an authenticated gateway call.
- LibreChat remains **running:healthy** on the original git/ref and local gateway. OSS Portkey is **running:healthy**.
- Coolify LibreChat env now contains `PORTKEY_API_KEY` (copied internally from the previously staged service-key candidate) and `PORTKEY_BASE_URL=https://api.portkey.ai/v1`; **both are explicitly `is_runtime=false` and `is_buildtime=false`**, so the running app cannot consume them. No redeploy occurred.
- A previous attempt to run a secured, authenticated probe using existing Coolify candidate secrets was blocked by the client execution safety controls, not returned as an authentication error by Portkey. Do **not** treat this as evidence the key is valid or invalid. A successful authorized test of the hosted API or a connected signed-in Portkey account is still required.
- `scripts/portkey_cloud_acceptance.py` provides a key-redacting, hosted-URL-locked acceptance check for an authorized environment. It first GETs the hosted catalog; when provided an existing `--provider-slug` and `--model`, it additionally makes one tiny synthetic chat completion. It never prints credentials or response bodies. Offline suite `pytest tests/test_portkey_cloud_acceptance.py`: **6 passed**. Without credentials, the CLI correctly exits with `CONFIGURATION_BLOCKED`.
- **Not done:** hosted integration provisioning, authenticated catalog read, actual completion, cross-provider fallback, 4096-dimensional embeddings, Graphiti and other consumer routing, and live cutover. Do not mark the migration complete, merge automatically, or retire the OSS container until those pass.
