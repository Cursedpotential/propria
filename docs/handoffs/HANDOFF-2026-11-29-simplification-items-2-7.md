# HANDOFF 2026-11-29 — Simplification items 2-7 (codebase review 2026-11-29)

Source: `docs/planning/codebase-review-20261129/` (README, 01, 03). Orchestrator: Claude Code · Opus 5.5, Sonnet workers.
Second session (21:10–23:10 EST): owner rulings in Engram `conv_0vJmrj0toHs9M5QK5e0ic` (21:08–21:12) answered items 4, 6 and 7.

## DEAD
- Python Temporal worker `server.temporal.worker` (queue `evidence-pipeline`): removed from code and from the live proffer-worker container.
- Neo4j runtime code (retained_graph, graphiti_case_client, Neo4j wiring, `DestinationNeo4jGraph`).
- Standalone Workbench profile `deploy/workbench.trial.yaml` (Coolify app `workbench` was already stopped).
- `superindex` and `evidence-pipeline` as Temporal queue names.
- `nvidia/nemotron-3-embed-1b` as a default in runtime code; its LiteLLM routes (baked and DB) are deleted.
- `app/repo/spine_client.py` (Workbench HTTP loopback client) and the evidence-operator bearer loader.
- `nvidia/nemotron-3-super-120b-a12b` on NIM is end of life (HTTP 410 since 2026-10-03); its OpenRouter `:free` route is gone. Both were in the old AI-content chain.
- Portkey, Authentik, Keycloak (owner 2026-11-29 20:56: dead); Infisical "never set up right".

## PIVOTED
- proffer-worker image: no supervisord; the Go worker is the entrypoint and runs all 69 Python steps as child processes.
- Queue: one setting, `TEMPORAL_TASK_QUEUE` (live `proffer-desktop-v1`), now a Coolify project shared variable.
- Shared values: Coolify shared variables are the one home; `config/shared-variables.json` is their JSON form; `scripts/coolify_shared_vars.py export|import`.
- AI content: one LiteLLM alias (`AI_CONTENT_MODEL` = `ai-content`); fallbacks `ai-content` -> `nemotron-fast` -> `ai-content-free` live in LiteLLM `router_settings.fallbacks`.
- Workbench write routes call the Platform handlers in process (`app/repo/platform_ops.call`).

## RULINGS applied
- One engine, Go wraps Python (2026-11-16). Dead means removed now (2026-11-24). No hardcoding (2026-11-24).
- 2026-11-29 21:08–21:12: Coolify shared variables and secrets are the home for shared values; real model names and fallback order only in LiteLLM config; fix the ~20 loopback write routes in process; "If it might ever change, or if it's shared. If it's shared. It shouldn't be hard coded."; "It should be referenced. Always."; a JSON configuration that can be exported and reimported.

## UNCOMMITTED
- Not mine, left alone: two deleted handoffs (`HANDOFF-2026-11-29-holdings-integration-closeout.md`, `-private-extraction-closeout.md`, present in HEAD), `HANDOFF-2026-11-29-holdings-one-deployment.md`, `docs/planning/routing-auth-plan-20261129/README.md`, `deploy/filestash/README.md`, `docs/specifications/PRP-002_System_Architecture.md`, `deploy/docker/logto/propria-dcr.ts`, `.a2a-bridge/`.

## BLOCKED ON OWNER
1. Native ChatGPT export path: live UI and Intake routes call it, but its three Activities are unregistered on the Go worker. Register or delete?
2. **Coolify API token was printed into this session's transcript** (a Python header error on the devbox, 2026-11-29 ~22:55 EST). Rotate the Coolify CLI token for context `propria`.
3. The old platform-api container (deployed 01:45 UTC) hung at 03:39 UTC (event loop not reading its SurrealDB 8473 socket); the redeploy cleared it. Cause not investigated.

## Per item

| # | Item | State | Commit | Stele |
|---|---|---|---|---|
| 2 | Delete Python Temporal worker | Done, deployed, verified | `720fce8ac` | TASK-259 done |
| 3 | Remove Neo4j code | Done, deployed | `f3a35a5c3` | TASK-260 done |
| 4 | Workbench HTTP adapters | Done: profile + read fallbacks, then write routes in process | `7a91adb7e`, `a8d05fb3c` | TASK-261 done |
| 5 | One queue | Done | `5431e32dc` | TASK-262 done |
| 6 | Declare values once | Mechanism done (Coolify shared variables + JSON + script); bucket, queue, LiteLLM URL and aliases repointed | `de8de8afd`, `0c32a363e` | TASK-263 |
| 7 | Models from registry | Done: embedding + chat aliases | `860103b24`, `c451dbf42` | TASK-264 done |
| new 4 | Every shared literal to shared variables | Module 1 of N done: the three live deploy files | `fe1096a85` | TASK-263 / linked task |

### Evidence (second session)
- LiteLLM: `render_compose.py apply` + service redeploy; container config sha `ce22d5f7…`; `/router/settings` shows the `ai-content` fallbacks; `ai-content`, `nemotron-fast`, `ai-content-free` each answered. Dead DB route `22f4c4fb…` deleted; `db_models.json` re-synced (also records brain-extract order drift already live).
- AI content live: inside proffer-worker, the deployed `ProviderRouter(default_profiles())` made one call; request model, `actual_provider.model_id` and reported model were all `ai-content` at `http://100.72.169.40:4110/v1`. Not a full workflow run.
- Workbench in process: POST `/api/flags` (marked test flag) 200 and GET listed it; platform access log had zero `/v1/` lines for those calls while a control GET `/v1/flags` logged one; test row deleted (1 row, 0 left). `/api/health/deps` pg ok.
- Shared variables: `{{project.X}}` verified to resolve in container env (proffer-starter first, then worker and platform-api: `CS_SOURCE_BUCKET=salem-data`, `LITELLM_BASE_URL`, `TEMPORAL_TASK_QUEUE`, `AI_CONTENT_MODEL=ai-content`). Devbox round trip: export unchanged, import 0 changes.
- Devbox tests: AI content/context/segment/document 170 passed / 3 failed (same as base); workbench api 1088 / 22 failed (same 22); Platform route tests 141 / 2 (same); deploy contract tests 257 / 9 (same); `go test ./profferworker` ok.

### Item 4 remaining (non-test, non-doc files with literals, devbox count 2026-11-29)
- `salem-data`: Consignatio/casebible 115, Probata 57, ContainerStudio 8 (incl. `DEFAULT_BUCKET` literal default), family-court/console 5, Intake 3, Legal-desktop/api 1, scripts 1.
- Tailnet IPs: Probata 167, root scripts 37, casebible 35, vestigia 9, family-court 3, tool-runner 3, Legal-desktop 1, Intake 1, ContainerStudio 1, deploy 1.
- NVIDIA endpoint: Probata 46, scripts 7, Intake 6, family-court 1. Model names `nemotron-*`: Probata 58, scripts 6, Intake 4, others 2.
- Left in the three deploy files on purpose: root ids (`"salem-data"` key in CS_SCAN_ROOTS_JSON/CS_SUPERINDEX_PREFIXES_JSON), PROPRIA_GEO_SURREAL_URL (no `/rpc`), TOOLKIT_VALIDATION_CASE_MCP_URL (one user), REFERENCE_STARTER_ADDR (bind address), the worker's docker alias `temporal-server:7233`.
- Duplicated definitions seen (not env values): Workbench `app/types/case_management.py` copies `server/contracts/case_management.py`; `server/core/model_catalog.py` is a static model snapshot (only `scripts/update_available_models.py` reads it); `runs.get_run` repeats the Platform 404 logic; LiteLLM gateway uuid/tailnet URL literals in `render_compose.py` and `sync_from_live.py`.
- Still looping back over HTTP: `app/runtime/knowledge_review.py` (`/v1/knowledge-reconcile`) and `app/service/run_events.py` (SSE `/v1/runs/{id}/events`).
- Optional `glm-5.3` paid cloud branch in `ai_content_provider.py` kept (unused live).

## Resumption plan
Continue item 4 module by module (ContainerStudio + Intake bucket code next, then Probata server, then casebible), one commit per module after devbox tests, deploy and live env check. Devbox dirs to delete after review: `/home/kasm-user/work/simplify-20261129/*` (~0.6 GB) and `/home/kasm-user/work/shared-vars-20261129` (~620 MB).

## Late additions (23:30–23:50 EST)
- NVIDIA key: one Coolify project secret `NVIDIA_API_KEY` (from `~/.secrets/NVIDIABuild-Autogen-05.txt`, sha prefix 409d04c052; old copies were 59bcb10730). Referenced by docstore `NVIDIA_API_KEY`, platform-api `NVIDIA_API_KEY` + `EMBED_API_KEY`, tool-runtime `BRAIN_NVIDIA_API_KEY`, LiteLLM `NVIDIA_NIM_API_KEY`. Docstore redeployed with the new key; a docstore-search ran its NIM query embedding without 422. Governed refresh run `eae4c5af…` (PRP-002 target) was still running at handoff; PRP-002 "one of each thing" not yet found. Still old-key host files: `/data/probata/secrets/intake-engine/nvidia-api-key` (proffer-worker), `/data/probata/secrets/brain-runtime/nvidia-api-key` (brain). memsearch copy left alone (owner rule). Docstore reranker answers NIM 410 (model EOL).
- LiteLLM single-call checks (via LiteLLM on the VPS): NIM `nvidia/nemotron-3-ultra-550b-a55b` 1.2 s, `nvidia/nemotron-3.5-lightning-30b-a3b` 0.2 s, `stepfun-ai/step-5-preview` 0.8 s, `nvidia/nemotron-3.5-super-vl-120b-a12b` 0.8 s; `z-ai/glm-5.3-flash` timed out (180 s); OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free` 0.7 s, `baidu/ernie-5.5-flash-preview:free` 1.1 s. `ai-content` fallbacks now step-5-preview -> nemotron-fast -> ai-content-free.
- n8n dead (owner 22:31): Coolify service `casebible-n8n` (ddjgrmys36d9n8xwcwj0mml2, exited); `N8N_PROFFER_*` and `N8N_FLOW_BINDINGS_FILE` in proffer-worker/proffer-starter env and compose; worker n8n flow bindings in Go. No shared variables created for n8n.
- proffer-worker item-4 build failed on a contract test pinning the literal bucket; fixed in 29a718cba and redeployed (wyw1o4rw…).
