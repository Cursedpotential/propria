# Brain runtime in Propria

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (rewritten for the standalone ovh-files app; the earlier text described the Brain inside the tool-runtime image on ovh-app, namespace `analysis`, OpenRouter, and is in Git history; deployed state, packs and keys added after the live deploy the same day); ai_chat v0.2.0, entity types and the read_pii pilot key: Claude Code · Opus 5.5 · 2026-11-12_

## Where it runs

- **App:** a Coolify app on ovh-files of its own (owner 2026-11-11 13:11). It is defined by `deploy/brain.yaml` and built from `deploy/docker/brain/Dockerfile` on `main`, with base directory `/modules/Probata/probata`.
- **Address:** `http://100.91.190.107:8096`, tailnet only. It maps to port 8091 inside the container, where node listens on `0.0.0.0` (`BRAIN_LISTEN_HOST`).
- **Memory:** limited to 3 GiB, with swap held to the same limit. The V8 heap is capped at 2 GiB (`NODE_OPTIONS=--max-old-space-size=2048`).
- **The tool-runtime copy on ovh-app is off** (`BRAIN_RUNTIME_ENABLED=false`) so that only one Brain runs. Its facade route `/brain/*` therefore answers 503.
- **Callers:** they use the new address. `server/tools/brain.py` reads `BRAIN_BASE_URL` and defaults to the ovh-files address.

## Launcher

`deploy/docker/tool-runtime/brain_start.py` is shared by both images.

1. **Validate.** It checks every setting and refuses an unsafe one:
   - a reserved namespace;
   - the upstream system database or tenant prefix;
   - root credentials;
   - a non-LiteLLM model endpoint, or a route other than `default` or `brain-extract`;
   - local-disk blob storage.
2. **Read secrets.** It reads the mounted secret files in memory (`load_secret_files`):
   - `BRAIN_CREDENTIALS_FILE`: the bootstrap bundle. It supplies the database passwords and the forget HMAC. The two API keys are built from it as `sha256:` hashes for tenant `BRAIN_COMPANY_ID`.
   - `BRAIN_B2_CREDENTIALS_FILE`: the B2 bucket key.
   - `BRAIN_LITELLM_KEY_FILE`
   - `BRAIN_NVIDIA_KEY_FILE`
3. **Force the owner rules:**
   - `PII_REDACTION_ENABLED=0`
   - `CANDIDATE_RETENTION_DAYS=0`
   - `CHAT_ROUTE_NLI_ENABLED=false`
   - `CANDIDATE_HOLD_FOR_REVIEW=1` (B3, owner E4 2026-11-16): no commit path writes the graph. Candidates stay pending and held, with spans; only `POST /v1/documents/:id/review` (`brain:admin`, the owner key) commits what was approved, and direct `POST /v1/ingest/fact|mention|link` answer 409. Routes and fields: `docs/api.md` § Hold-for-review. A read-only inspection on 2026-11-21 by the Letta agent (not re-verified when landed on 2026-11-22) found the compiled hold/review code in the running image and the launcher setting the flag before it executes Node. `/ready` returned ready from the VPS devbox. `DOCUMENT_INGEST_ENABLED=0` was still configured, so this did not verify document ingestion or an AI-chat run.
   - API role with the job workers paused (`WORKER_LOOP_ENABLED=0`, `JOB_WORKER_POOL_SIZE=0`)
   - namespace auth level
4. **Drop root.** It switches to uid 1001 (`brain`) and execs node.

No secret value is held in Coolify env or in Git.

## Database

- **Location:** namespace `brain` on surreal-analysis (`ws://100.91.190.107:8479/rpc`, SurrealDB 4.0.1; moved from surreal-case 3.3.4 in the 2026-11-13 cutover, which also left 8471-8473 answering on the same server).
- **System database:** `brain_system`.
- **Tenant databases:** `brain_tenant_<companyId>`. The ingest tenant is `context` (owner 2026-11-11 13:47-13:51), so its database is `brain_tenant_context`.
- **Namespace users:** `brain_deployer` (OWNER) and `brain_caller` (EDITOR). They are created by `scripts/brain_runtime_bootstrap.py brain`, which authenticates as surreal-case's `propria_admin`.
- **Credential bundle:** `/data/probata/secrets/brain-runtime/credentials.json` (0600). The agent key alone is also in `agent-key` beside it, for callers. Since 2026-11-12 the bundle also holds `agent_key_pii`, the pilot agent key minted through `POST /v1/keys` (see API keys).
- **Migrations:** the upstream migrations apply at boot (`BRAIN_SCHEMA_BOOTSTRAP_ENABLED=true`).
- **Domain packs:** `pack-selection.json` selects the two AI-chat domain packs (`ai_personal_history`, which includes psychological and emotional processing, and `ai_legal_strategy`). Each is a dedicated pack routed by the Brain's own relevance router; the plan and the live install/uninstall list are in `docs/planning/build-plan-20261124/BRAIN-PACKS-BY-DOMAIN.md` at the Propria root. The packs installed before 2026-11-25 (`ai_chat` and six adapted upstream packs) are history: install results in `docs/receipts/2026-11-11-brain-deploy.md` and `docs/receipts/2026-11-12-brain-ai-chat-pack-v02.md`. The source-connection surface answers 404 (off), so no declared source connects.
- **Old databases:** `analysis.brain_system` and `analysis.brain_tenant_propria` were removed on 2026-11-11, at the owner's request. Their exports are in `b2:salem-data/db_backups/surrealdb/brain-old-drop-20261111/`. The users `brain_deployer` and `brain_caller` still exist on ns `analysis`.
- **API keys:** the bundle `agent_key` has `brain:read` and `brain:write` only (a static `BRAIN_API_KEYS` entry from `BUNDLE_KEYS` in `brain_start.py`). Without `brain:read_pii` it cannot read stored text (`includeText` answers 403) or facts on predicates whose `requiresScope` is `brain:read_pii` (such as `dob`: 404). `piiClass: sensitive` alone gates no fact read, so `ai_chat` facts are visible to it. The pilot key `agent_key_pii` (minted 2026-11-12, owner ruling 13:37; prefix `brain_b6bb25`, id `303e95a1-6ceb-4996-95fb-3a52d24cc3c1`) has `brain:read`, `brain:write` and `brain:read_pii`, and reads the `dob` fact the plain agent key cannot. The `admin_key` reads everything.

## Models and storage

- **Chat and extraction:** LiteLLM `http://100.72.169.40:4110/v1`, route `brain-extract`. It is a LiteLLM database route, tracked in `deploy/litellm-model-gateway/db_models.json`. It serves `nvidia/nemotron-3-ultra-550b-a55b` (since 2026-11-12, owner 23:32) with a 16,000-token output limit, and it drops the Brain's own lower `max_completion_tokens` so the model has room to reason. Pack evals scored 17/22 on Ultra, 17/22 on Super-VL and 10/22 on the earlier nemotron-3.5-lightning; Ultra was the faster of the two. See `docs/receipts/2026-11-12-brain-purge-and-extract-model.md`. Every per-feature model setting is forced to the same route. Model calls time out after 5 minutes, with 2 retries (`OPENAI_TIMEOUT_MS=300000`, `OPENAI_MAX_RETRIES=2` in `deploy/brain.yaml`). The upstream 30 s default cut off every extraction pass on 2026-11-11.
- **Embeddings:** NVIDIA `nvidia/nemotron-3-embed-1b`, direct (see `PROVIDER.md`).
- **Stored files:** B2 `salem-data`, key `propria-containers/.brain/<companyId>/<sha256>` (`EVIDENCE_STORAGE_SCHEME=s3`, see `STORAGE.md`). The upstream name for this store is "evidence", but what it holds is context.
