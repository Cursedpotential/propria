# Brain deep dive: where it lives, what it extracts, and what batch processing needs

> _Byline: Claude Code · Opus 5.5 · 2026-11-11. Read-only investigation. This is the only project file written (scratch files on the hosts are listed in section 8). No code, setting, database, deployment or Git state was changed._

**Tags used on every claim**

- **[code]**: read in the repository, with a path.
- **[live]**: observed on the running hosts on 2026-11-11, around 15:00 to 15:30 server time.
- **[config]**: a deploy or settings value.
- **[proposal]**: my suggestion. It is not the owner's and not built.

Paths are relative to `modules/Probata/probata/modules/forks/inite-brain/` ("the fork") unless they start with `modules/` or `docs/`.

---

## 0. Answer first

- **The Brain is not running.** [live]
  - `/brain/health` on the tool-runtime facade answers `503 {"detail":"Brain runtime is disabled"}`.
  - The container has `BRAIN_RUNTIME_ENABLED=false` and has been up since 2026-11-05 08:38 UTC.
  - Supervisor shows the `brain` program as RUNNING, but that is the idle placeholder. Its log says `Brain disabled (BRAIN_RUNTIME_ENABLED=false)`.
  - The container's "healthy" status does not cover the Brain.
- **Nothing has ever been processed.** [live]
  - Both Brain databases hold only `schema_migrations` (173 rows), `brain_temporal_meta` (1 row) and, in the system database, `leader_lease` (1 row).
  - `domain_pack` is empty: no pack is installed. No document, episode, entity, fact or edge exists.
- **The AI-chat domain exists only as a file.** [code] [live]
  - It is `packs/ai-chat.pack.json`, version 0.1.0, with 17 predicates, guidance text, no few-shot examples and one test fixture.
  - The copy baked into the running image is byte-identical to the repository copy (SHA-256 `991a588d…e27d`).
  - It was never installed and has never run against any text.
- **"It can only handle small chunks" has real, measurable causes.** The input limits are hard. The deeper problem is the processing mode: the Brain's background path deliberately leaves most narrative text unextracted. See section 3.
- **The current extraction spec does not produce the entities this case needs.** [code] [live]
  - Entity types are a fixed customer-relationship list: `customer, staff, asset, project, topic, location, other`.
  - A live `ASSERT` on `knowledge_entity.type` enforces that list. There is no person, event or document type.
  - Section 2.4 quotes the spec in full, and section 4.3 maps it against the owner's list.
- **The running image is not what `main` holds.** [live] [code]
  - The container reports `SOURCE_COMMIT=323387f67d4b553312dc881bc93d4b697249c174`. That is the build-context fix on branch `codex/brain-runtime-20261030` (named in `HANDOFF-2026-10-30-BRAIN-PROCESSING.md`). It is not a `main` build, although the container's `COOLIFY_BRANCH` reads `"main"`. Deploying from a branch other than `main` conflicts with the owner's 2026-11-04 rule.
  - The deployed launcher (`/opt/tools/brain_start.py`, SHA-256 `d5cdacf8…`) matches that commit and `ae2e6fe84` byte for byte. It lacks the "API role, workers paused" settings that `main` added in `247b819d3`. The `main` launcher's SHA-256 is `0693e3e5…`.
  - If someone flipped `BRAIN_RUNTIME_ENABLED=true` today, the old launcher would start the Brain with its worker loop on, on a host with about 1 GiB free and no container memory limit (`deploy/tool-runtime.yaml` sets none).

---

## 1. Where it lives

### 1.1 Code

| Piece | Path | Tag |
|---|---|---|
| Full upstream INITE Brain 2.5.1 (NestJS, TypeScript, AGPL-3.0), pinned to upstream `5ee96b159f31…` | `modules/Probata/probata/modules/forks/inite-brain/` (2,788 tracked files; `PROPRIA-UPSTREAM.json`) | [code] |
| Propria adaptation notes | `propria/RUNTIME.md`, `STORAGE.md`, `PROVIDER.md`, `TEMPORAL.md`, `PACK-ADAPTATIONS.md`, `pack-selection.json`, `pack-mapping.json` | [code] |
| Propria code added inside the fork | NVIDIA embedder, SurrealFS storage adapter (`src/evidence/storage/surrealfs-*.ts`), temporal history (migration `0173_temporal_content_history.surql`, `src/common/temporal-*.ts`), seven adapted pack JSONs in `packs/` | [code] |
| Launcher (checks settings, then starts node) | `modules/Probata/probata/deploy/docker/tool-runtime/brain_start.py` | [code] |
| Readiness check | `deploy/docker/tool-runtime/brain_health.py` (calls `http://127.0.0.1:8091/ready`) | [code] |
| HTTP proxy in the tools facade | `deploy/docker/tool-runtime/tools/brain_proxy.py`: `/brain/v1/*`, `/brain/mcp`, `/brain/health`, `/brain/ready` → loopback `:8091` | [code] |
| Image build | `deploy/docker/tool-runtime/Dockerfile:46-60`: Node 24 Bookworm build stage, `pnpm build`, production stage copies `dist` | [code] |
| Process manager | `deploy/docker/tool-runtime/supervisord.conf:22-28` (`[program:brain]`, user `brain`, `python /opt/tools/brain_start.py`) | [code] |
| Compose and settings | `modules/Probata/probata/deploy/tool-runtime.yaml:48-71` | [config] |
| Database user bootstrap | `modules/Probata/probata/scripts/brain_runtime_bootstrap.py` | [code] |
| Platform API wrapper (status, search, remember only) | `modules/Probata/probata/server/tools/brain.py` (`/v1/search`, `/v1/ingest/mention`; 120 s timeout at `:77`) | [code] |
| Three hand-ported helper functions (predates the full fork) | `modules/Consignatio/Intake/backend/src/casebible_index/investigation/brain.py` | [code] |

### 1.2 Deployment

| Fact | Value | Tag |
|---|---|---|
| Coolify app | `e1mshujml6bv8ldtoe8n7je0`, "probata-tool-runtime", on ovh-app (100.72.169.40) | [live] |
| Container | `tool-runtime-e1mshujml6bv8ldtoe8n7je0-20261105T081310`, image `probata-tool-runtime:latest`, started 2026-11-05 08:38:06 UTC, 0 restarts, about 53 MiB in use | [live] |
| Published ports | `100.72.169.40:8085` (serves an HTML page; not the Brain proxy) and `100.72.169.40:8090` (tools facade with the Brain proxy, 58 tools) | [live] |
| Brain process | node `/opt/brain/dist/main.js` on `127.0.0.1:8091`; never reached, because the launcher exits into idle when disabled | [code] [live] |
| Brain build in the image | `/opt/brain/dist` present (built 2026-11-05 08:19), `package.json` version 2.5.1, 173 compiled migrations, 13 pack JSONs, node v24.22.1 | [live] |
| Image provenance | `SOURCE_COMMIT=323387f67…` (branch `codex/brain-runtime-20261030`); `COOLIFY_BRANCH="main"`; launcher differs from `main`, see section 0 | [live] |

### 1.3 SurrealDB layout, live

- Server: `surrealdb-3.3.4` on surreal-case (port 8471 answered; the Brain is configured for `ws://100.91.190.107:8473/rpc`, the same container). [live]

**Namespace `analysis`**

- Databases: `brain_system`, `brain_tenant_propria`, `geo`.
- Namespace users:
  - `brain_deployer`: `ROLES OWNER`, token 1h.
  - `brain_caller`: `ROLES EDITOR`, token 1h.

**Brain databases**

| Database | Tables | Non-empty tables | Tag |
|---|---|---|---|
| `analysis.brain_system` | 92 | `schema_migrations` 173, `brain_temporal_meta` 1, `leader_lease` 1 | [live] |
| `analysis.brain_tenant_propria` | 92 | `schema_migrations` 173, `brain_temporal_meta` 1 (coverage since 2026-10-30 18:58:31 UTC) | [live] |

- **Drift since the 2026-11-09 layout receipt:** the tenant had 101 tables, including a 9-table copy of the geo data (80,296 rows). Today it has 92 tables, and the geo copy is gone. [live]
- **Tenancy:**
  - The tenant name is the prefix plus the company ID: `brain_tenant_` + `propria`.
  - The system database holds platform settings, the tenant registry and the pack registry.
  - Every tenant gets the same 92-table schema (a template per tenant).
  - `tenant_registry` is empty today. [live] [code `src/db/surreal.service.ts:247-249`]

**What the 92 tables are**

I grouped them from the live table list. The groups are my labels; the names are live.

| Group | Tables |
|---|---|
| Knowledge graph | `knowledge_entity`, `knowledge_fact`, `knowledge_edge` (relation table), `knowledge_predicate`, `knowledge_artifact` (Brain's generated profiles and digests, `GET /v1/artifacts/:type/:entityId`), `entity_external_ref`, `entity_merge_log`, `merge_lock`, `forgotten_entity`, `fact_usage`, `projection`, `derived_representation` |
| Document pipeline | `source_document`, `source_chunk`, `candidate`, `indexer_run`, `processing_run`, `ingest_dead_letter`, `extraction_pattern` |
| Raw conversation layer | `episode`, `episode_segment`, `episode_subscription`, `conversation_digest`, `scene_dirty_conversation` |
| Agent-memory lanes (not case data) | `memory_episode`, `memory_episode_member`, `memory_decision`, `memory_file`, `memory_outcome`, `memory_outcome_stat`, `memory_support`, `semantic_belief`, `strategy_memory` (the agent's own lessons, migration `0092`), `procedural_memory`, `tool_observation`, `answer_cache`, `retrieval_feedback` |
| Clusters and statistics | `community_node`, `community_member`, `community_build_state`, `stats_community_total`, `stats_entity_total`, `stats_fact_by_status` |
| Domain packs and registry | `domain_pack`, `registry_pack`, `registry_pack_meta`, `publisher_profile` |
| Source connectors | `source_agent`, `source_connection`, `source_item`, `source_oauth_client`, `source_oauth_grant`, `source_oauth_state`, `source_registry`, `source_trust`, `source_trust_history` |
| Uploaded files (Brain's word "evidence"; unrelated to the owner's evidence) | `evidence_asset`, `evidence_fragment`, `evidence_access`, `evidence_grant`, `evidence_blob_gc` |
| Governance, access and audit | `access_policy`, `policy_binding`, `policy_decision`, `policy_meta`, `api_key`, `revoked_subject`, `scope_epoch`, `lens_suppression`, `external_identity`, `external_principal`, `audit_event`, `operator_action`, `platform_setting`, `tenant_registry` |
| Jobs and operations | `job_run`, `leader_lease`, `throttle_bucket`, `changefeed_state`, `debug_trace`, `mri_snapshot`, `admin_baseline`, `calibration_table`, `focus_calibration`, `focus_signal_sample`, `collapse_pattern`, `corroborate_checked`, `dream_emit`, `embedding_space_state` |
| History and schema | `brain_temporal_meta`, `brain_temporal_version`, `schema_migrations` |

**Database-level definitions, live**

- **15 functions**: `fn::resolve_fact`, `fn::resolve_facts`, `fn::cascade_retract`, `fn::mark_derived_stale`, `fn::merge_identity`, `fn::intervals_overlap`, `fn::origin_key_of`, `fn::source_key_of`, `fn::source_authority_of`, `fn::source_trust_for`, `fn::source_trust_scoped`, `fn::policy_row_denied`, `fn::reap_zombies`, `fn::same_value`, `fn::value_words`.
- **7 analyzers**, for example `content` (`CLASS`, `LOWERCASE, ASCII, SNOWBALL(ENGLISH)`) and `prefix` (`EDGENGRAM(2,15)`).
- **4 relation tables**: `knowledge_edge`, `community_member`, `memory_episode_member`, `memory_support`.
- **0 vector indexes.** This is by design: HNSW indexes are created per tenant once the embedding width is known (`src/admin/hnsw-maintenance.service.ts:391,416`, `DEFINE INDEX … HNSW DIMENSION n DIST COSINE EFC 200 M 16 CONCURRENTLY`). [live] [code]

---

## 2. Domain packs

### 2.1 How a domain is defined and registered

- **A pack is one JSON manifest.** [code `src/ai/domain-packs/manifest.ts`, `docs/domain-packs.md`] It holds:
  - `id` and `version`.
  - `predicates[]`: each has a local ID, datatype (`string|number|date|datetime|enum|json`, from `src/ai/predicate-registry-internals/types.ts:24`), semantics (`append_only|single_active|bitemporal`), PII class and status.
  - An optional `extractionProfile` (guidance and few-shot examples).
  - `evalFixtures`, `sources`, `memoryModel`.
  - An optional `indexer` descriptor (`virtual|dedicated|external`).
  - Seed documents and pack MCP tools.
- **Predicates are stored as `<pack>__<local>`**, for example `ai_chat__asserts`. A name clash with another pack or with the core set fails the load. [code `validate.ts`]
- **Install route:** `POST /v1/admin/packs` with the whole manifest, recorded in `domain_pack`. `POST /v1/admin/packs/:packId/eval` runs the pack's fixtures. [code `docs/api.md:223-227`]
- **A pack without an `indexer` block is `virtual`.** [code `src/indexers/indexer-router.service.ts:58`, `manifest.ts:92`]
  - A virtual pack adds its predicate cards and guidance to the one shared extraction call.
  - It cannot receive pre-parsed facts through `POST /v1/documents/:id/candidates`, which requires `mode: 'external'` (`docs/document-pipeline.md:246`).
  - **None of the seven Propria packs declares an `indexer` block**, so all seven are virtual. [code]

### 2.2 Packs that exist today

**Available in the fork** [code]: thirteen JSON packs in `packs/`, the TypeScript sources in `src/ai/domain-packs/`, and one TypeScript-only `code_memory` pack, which is the only built-in.

**Selected for Propria** [code `propria/pack-selection.json`, with `automaticImport: false`]

| Pack | Version | Predicates | Few-shot | Fixtures | Installed live |
|---|---|---:|---|---:|---|
| `chat_memory` | 0.1.1 | 159 | yes | 3 | no |
| `relationship` | 0.2.1 | 118 | yes | 4 | no |
| `legal` | 0.4.1 | 5 | yes | 5 | no |
| `file_memory` | 0.4.1 | 5 | yes | 3 | no |
| `mail_memory` | 0.1.1 | 5 | yes | 3 | no |
| `web_memory` | 0.3.1 | 5 | yes | 3 | no |
| `ai_chat` | 0.1.0 | 17 | **no** | 1 | no |

- Live, `domain_pack` has 0 rows in both databases. [live]
- With no packs installed, the extractor would run on the core predicate set alone (`src/ai/predicate-registry-internals/core-seed.ts`). [code]

### 2.3 The AI-chat domain: the complete spec

The file is `packs/ai-chat.pack.json`. [code]

**Predicates (17)**

- All 17 have `datatype: "json"`, `semantics: "append_only"` and `piiClass: "sensitive"`:
  - `asserts`, `reports`, `quotes`, `attributes_to`
  - `supported_by`, `conflicted_by`, `qualified_by`
  - `contains`, `derived_from`, `located_at`
  - `belongs_to_thread`, `turn_in_episode`, `addresses_topic`, `responds_to_turn`, `continues_topic`, `changes_topic`
  - `transformed_by`
- Each predicate has the same description:

> "Attributed context relation <name>. Preserve original user/assistant/system/tool role, explicit source and object coordinates. User assertions are not verified facts; assistant/tool content is generated context. Complete conversation, topic and created-work projections retain native source lineage."

**Extraction guidance** (`ai-chat.pack.json:178`, verbatim)

> "Consume existing ChatConversation, ChatMessage and ChatChunk parser outputs. Keep complete conversations with original turn order and roles; topic chunks are derived projections retaining message_indexes and locators. Never promote assistant/tool/system material to a human assertion; user assertions remain attributed and unverified. Created works require an actual retained artifact/source reference; a promise to create something is not a completed work. Preserve quoted and disputed accounts and source identity. Do not persist thinking as a fact or expose it through extraction. Propria context adapter: retain source-attributed statements, disagreements, qualifiers and original role. Extract only source-supported candidates; do not invent actors, times, confidence, case IDs or source coordinates. Sensitive/disputed relations are ctx_relationship_assertion records with supporting/conflicting accounts, review state and lineage, never bare accusatory person edges. Context intake is not evidence admission. AI conversations and derivatives remain context permanently."

**Other parts of the manifest**

- Sources: one `external`, conversation-shaped source, `propria_ai_context`.
- `memoryModel`: text only.
- One fixture: `"user: I report that the meeting was postponed."` expects a fact with predicate `asserts` whose object includes "meeting".

**Mapping record** [code `propria/pack-mapping.json`]

- The 17 predicates map to graph families "Account and proposition graph" and "Source and lineage graph", with the projection `context_only_role_preserved` and `requiresAssertionEnvelope: true`.
- The AI-chat input contract (`adapterContracts.aiChat`) is `server/contracts/records.py:ChatConversation,ChatMessage,ChatChunk`. It names these fields: `conversation_id`, `title`, `created_at`, `file_path`, `message_index`, `role`, `content`, `timestamp`, `attachments`, `attrs`, `chunk_index`, `content_hash`, `message_indexes`, `chunker_id`, `token_count`, `char_start`, `char_end`.
- Its rules: keep the whole conversation; never coerce a role to user; leave thinking out; a created work needs a real reference.

**What the spec states but nothing enforces** [code]

- **Roles and turns.** The guidance says to consume parser outputs with roles, but a document posted to the Brain carries one text and one `occurredAt`.
  - Speaker and addressee reach the extractor only through internal metadata that the mention route sets for a single turn (`src/documents/indexer-run.service.ts` `extractionContext`; `commit-writer.service.ts:283-330`).
  - A posted document's turns are cut from its chunks and stored as the conversation `document:<id>`, without the source's roles or per-turn dates.
- **Record shapes.** `ctx_relationship_assertion` and the "assertion envelope" are named in the guidance and the mapping, but no Brain table, migration or code implements them.
- **Datatype.** I found no handling for `datatype: json` in the ingest path. The extractor emits a plain `valueSpan` string for every predicate (`src/ai/extractor-internals/prompts.ts:587-735`).

### 2.4 The generic extraction spec every pack rides on (quoted for the owner's ruling)

The prompt header is `src/ai/extractor-internals/prompts.ts:12-108`. This is the closed-vocabulary profile, the default when `EXTRACTOR_DIALOGUE_PROFILE` is off (`src/ai/extraction-profile.ts:211-214`). [code]

**Output contract**

- `clauses[]`: verbatim sub-spans of the input, one assertion each.
- `entities[]`: `name` (verbatim), `type`, `canonical`, `known`.
  - `type` is a **closed enum**: `customer, staff, asset, project, topic, location, other` (`src/ai/extractor-internals/types.ts:158-166`).
  - The same list is enforced live by `DEFINE FIELD type ON knowledge_entity TYPE string ASSERT $value INSIDE ['customer','staff','asset','project','topic','location','other']`. [live]
- `facts[]`: `entityIndex`, `clauseIndex`, `predicate`, `valueSpan`, `confidence`, `eventTime`, `endTime`, `expectedEnd`, `supersedes`, `cardinality`.
  - `valueSpan` must be a character-for-character substring of the input. The server drops any fact whose span it cannot find ("A dropped fact is worse than a missing fact", `prompts.ts:68`).
- `edges[]`: `fromEntityIndex`, `toEntityIndex`, `kind` (open snake_case: `works_at`, `lives_at`, `owns`, `knows`, …), `clauseIndex`, `confidence`, `eventTime`, `endTime`.
- Dates are `YYYY-MM-DD`, read against the turn date.

**Rules** (`prompts.ts:72-105`; not quoted here because the original contains a barred word)

- The model selects the single most specific predicate from the installed cards. It may coin a new snake_case noun predicate only when no card fits.
- Greetings, thanks and small talk produce no facts.
- Pronouns with no resolvable antecedent are skipped.
- The JSON schema is strict (`response_format: json_schema, strict: true`, `src/ai/extractor-llm.service.ts:162-166`).
- The pack guidance is appended after the cards and is advisory ("It NEVER overrides the VERBATIM RULE or the strict output schema", `prompts.ts:553-558`).

---

## 3. Processing model

### 3.1 How content enters

| Route | What it does | Size cap | Sync or background | Tag |
|---|---|---|---|---|
| `POST /v1/ingest/mention` | One free-text turn → extract → facts, entities, edges. Speaker and addressee come from `contextRef`, `userId` and anchors | 16,000 characters (`src/ingest/dto/ingest-mention.dto.ts:43`; `src/common/input-limits.ts:18`) | Synchronous in the request (`src/ingest/mention-ingest.service.ts:40-160`) | [code] |
| `POST /v1/ingest/document` | Stores normalized text, chunks it, stores turns, extracts, stages candidates, then commits | 512,000 characters; 413 above (`src/documents/dto/ingest-document.dto.ts:24,46`) | Background unless `mode: 'sync'` (`src/documents/document-ingest.service.ts:103`) | [code] |
| `POST /v1/documents/:id/candidates` | An outside worker submits pre-parsed entities and facts; the server re-grounds them against the stored text | Pack must be `external` | Commit follows | [code] |
| `POST /v1/ingest/fact`, `/v1/ingest/link` | One structured fact, or an identity link | Fact object 2,000 characters | Synchronous | [code] |
| Connectors (`src/source-plane/`) | The Brain pulls from Gmail, Slack, files and others | — | Off by default (`docs/operations.md:139`) | [code] |

- **There is no bulk route.** Each document or mention is one HTTP request. [code `docs/api.md`]
- **The Propria wrapper exposes only `brain.status`, `brain.search` and `brain.remember`.** That last one is the mention route. [code `server/tools/brain.py:101-182`]

### 3.2 What "live" processing is today

**Current state** [live] [code]

- The Brain is off, so nothing processes.
- The 2026-10-30 design (`HANDOFF-2026-10-30-BRAIN-PROCESSING.md`) is "chats call the Brain on demand": one `brain.remember` call per turn, through the mention route.

**`main`'s launcher** [code `brain_start.py:87-90`]

- It forces `PROCESS_ROLE=api`, `WORKER_LOOP_ENABLED=0`, `JOB_WORKER_POOL_SIZE=0` and `JOBS_QUEUE_MODE=enqueue`, so no worker process exists.
- A document posted **without** `mode: 'sync'` still takes the background branch (`document-ingest.service.ts:103`; both services are always provided, `documents.module.ts:76-77`).
- Its `extract_documents` job is queued and **never consumed**: the job-claim service that enables the background branch is always available, because `JobsModule` is global and exports it (`src/jobs/jobs.module.ts:32-49`). The document is stored but never understood.

**The deployed launcher** [live]

- It lacks those settings, so enabling it starts the worker loop in the same 7.6 GiB host.
- Owner context from R1: the Brain was turned off on 2026-11-05 after it exhausted the server's memory. The kernel journal for 2026-11-03 to 11-06 showed no OOM line, so the cause is still not established. [live]

**Even with workers on, the background path does not extract everything.** [code `src/documents/read-depth.ts:1-63`, `extraction-batch.service.ts:30-50,596-640`]

- Every waiting text is first triaged by one cheap model question.
- It is read in full only if the triage flags it as one of these: a change, a correction, an instruction, a self-identification, salience ≥ 2, or naming an entity already in use.
- Otherwise it gets a single pass, or it stays raw: "events, opinions, stories, logistics, kept as raw turns until something asks for it".
- The nightly idle pass reads 64 deferred documents per tenant (`EXTRACTION_IDLE_BUDGET_DOCS`).
- **For recollections of events, this default is the wrong one.** Most of the owner's AI chats would stay unextracted.

**The synchronous path has no triage.** [code `src/documents/indexer-dispatch.service.ts:43-60`, `indexer-run.service.ts:85-120`]

- `mode: 'sync'` runs the general extraction over every chunk, with the default number of passes, inside the HTTP request, then commits.

### 3.3 The actual limits ("only small chunks")

| Limit | Value | Where | Tag |
|---|---|---|---|
| Facade proxy request body | 1 MiB (413 above) | `deploy/docker/tool-runtime/tools/brain_proxy.py:15` | [code] |
| Facade proxy read timeout | 300 s | `brain_proxy.py:31` | [code] |
| Platform API wrapper timeout | 120 s | `server/tools/brain.py:77` | [code] |
| Mention text | 16,000 characters, truncated or rejected | `input-limits.ts:18`; `ingest-mention.dto.ts:43` | [code] |
| Document text | 512,000 characters; "Connectors with more split into multiple documents" | `ingest-document.dto.ts:24,40-46` | [code] |
| Chunk size | target 12,000 characters, overlap 400, hard maximum 16,000 | `src/documents/chunker.ts:35-46`; `docs/document-pipeline.md:306-307` | [code] |
| Output per extraction call | `min(max(1500, chars/2), 16000)` tokens | `src/ai/extractor-llm.service.ts:208` | [code] |
| Model calls per chunk | 3 self-consistency passes (`EXTRACTOR_SC_PASSES`, default 3), unioned | `extractor-llm.service.ts:69-72` | [code] |
| Parallel model calls | 8 (`OPENAI_CONCURRENCY`) | `extractor-llm.service.ts:57-59` | [code] |
| Background group | 12,000 characters or 16 documents per call; 20 s gathering window; 10-minute pass budget; 5 retries | `extraction-batch.service.ts:597-640,722-724` | [code] |
| Search query | 8,000 characters | `input-limits.ts:20` | [code] |
| Host memory | ovh-app 7.6 GiB total, about 1 GiB available, load 17.2 at 15:04 | `free -g`, `uptime` | [live] |

**Worked example** [proposal]

- A 200,000-character AI conversation is about 17 chunks.
- That makes about 51 model calls with strict JSON output, inside one synchronous request.
- It would exceed the 300 s proxy timeout unless the free endpoint answers each call in about 6 s with 8 in parallel.
- **Batch therefore needs a caller that talks to the Brain on loopback, or a longer timeout, and one document per conversation part.**

### 3.4 Which model, through which route

**Chat and extraction** [config] [code]

- Settings: `OPENAI_BASE_URL=https://openrouter.ai/api/v1` and `OPENAI_CHAT_MODEL=nvidia/nemotron-3-ultra-550b-a55b:free`.
- The launcher **refuses** any other base URL (`brain_start.py:55-56`), allows only the two free Nemotron models (`:58`), and forces the chosen model into the 17 other model settings (`:64-71`).
- **This is OpenRouter direct, not LiteLLM**, contrary to the owner's 2026-10-31 rule that model calls go through the LiteLLM proxy (root `AGENTS.md`, "Model calls").

**The OpenRouter key** [live]

- It is 73 characters long. It is not a free-tier account (`is_free_tier: false`), and $0.575 has been used.
- This was read from `GET /api/v1/key`. No model call was made.

**Embeddings** [config] [code `propria/PROVIDER.md`]

- NVIDIA `nvidia/nemotron-3-embed-1b`, 2048 dimensions, called directly (`EMBEDDER_PROVIDER=nvidia`).
- The owner ruled on 2026-11-10 that embeddings are being redone with an unchosen model. The Brain embeds its own facts, episodes and chunks, so its embedder choice is part of that ruling.

**Not verified:** no extraction call has ever succeeded through either route. Whether the LiteLLM `default` route honours `response_format: json_schema, strict: true` is untested. [live]

### 3.5 What a batch path reuses, and what it needs built

| Reuse as is | Needs building or a setting change |
|---|---|
| `POST /v1/ingest/document` with `mode: 'sync'` (no triage; every chunk extracted) | A feeder Activity that renders one conversation into document text, with per-turn role and date written into the text, because the API has no per-turn fields |
| Content-hash deduplication: a re-post is a no-op (`docs/document-pipeline.md:38-41`) | The feeder must keep each document ≤ 512,000 characters and split longer conversations |
| `indexer_run` ledger, unique on (document, pack, pack version) (`document-pipeline.md:143-144`) | Loopback or longer-timeout transport (section 3.3) |
| Candidate staging, `fn::resolve_fact`, provenance read-back (`GET /v1/facts/:id/provenance`) | A per-row `brain_processed_at` stamp on the conversation row (owner ruling, see section 7) |
| Bitemporal clocks (`validFrom`/`validUntil`, `recordedAt`/`retractedAt`) | The redaction switch (section 4.4) |
| `GET /v1/admin/jobs` and run status for Temporal to watch | Entity-type and pack changes (section 4.3), if the owner rules for them |

---

## 4. Extraction outputs

### 4.1 What the Brain writes, and the graph shapes

All in the tenant database. [live schema] [code]

| Table | Shape | Key links |
|---|---|---|
| `source_document` | One per posted document: `contentHash`, `kind`, `occurredAt`, `originUri`, `meta` (free object, ≤ 16 snake_case caller keys), `status`, `piiRedacted` | — |
| `source_chunk` | Chunks of the stored text | → document |
| `episode` | Raw turns: `conversationId`, `messageId`, `speaker`, `addressee`, `text`, `occurredAt`, full-text indexed | A posted document's turns use the conversation ID `document:<id>` |
| `candidate` | Staged hypotheses: `kind ∈ {entity, fact, relation, scene, state_delta}`, `status ∈ {pending, committed, merged, duplicate, rejected, expired}`, `payload` | `docId: record<source_document>` (record link) |
| `knowledge_entity` | `canonicalName`, `aliases`, `type` (the closed enum), `embedding` | — |
| `knowledge_fact` | `predicate`, `object` (string), `confidence`, `validFrom`/`validUntil`, `recordedAt`/`retractedAt`, `status ∈ {active, competing, retracted, superseded, compacted, corroborating}`, `source` (free object: recorder, originKey, episodeIds, indexers, evidence) | **Record links**: `entityId: record<knowledge_entity>`, `derivedFrom: array<record<knowledge_fact>>`, `supersededBy`, `corroborates: record<knowledge_fact>` |
| `knowledge_edge` | `kind`, `weight`, `validFrom`/`validUntil`, `invalidatedAt`, `source` | **Relation edge** (`TYPE RELATION IN knowledge_entity OUT knowledge_entity`): entity to entity only |
| `brain_temporal_version` | Write log for 11 content families (migration 0173) | — |

- **Facts are attributes of one entity**, attached by a record link.
- **Edges link two entities** and nothing else. There is no edge from a fact to an episode, a document or another fact.
- **Fact-to-fact links are the record fields** `derivedFrom`, `supersededBy` and `corroborates`.
- **Provenance to the source turn** sits inside the free `source` object (`source.episodeIds`, `source.indexers[]`, `source.evidence[]`), read back by `GET /v1/facts/:id/provenance`.

### 4.2 Fit with the container model and with `claim_candidate`

**Container model** [live] [code]

- Container and package documents live in `container_studio.workspace`.
- Live counts: `container` 0, `package` 0, `cs_container` 58, `cs_package` 1,312, `cs_membership_entry` 0.
- The Brain has no field for a container or package. The only carriers are `source_document.meta` and `originUri`, which flow onto every fact's `source.meta` (`docs/document-pipeline.md:94-120`).
- Linking is therefore a convention the caller writes, for example `meta: {container_id, package_id, conversation_id, source_version, generation_id}`. [proposal]
- The Brain cannot search by those keys: `SearchDto` filters on entity types, predicates, entity IDs, clocks, user and confidence, and has no source or meta filter (`src/search/dto/search.dto.ts:30-209`). [code]

**`claim_candidate`** (ADR-0052 Q6, D-054, ADR-0062)

- It is a PostgreSQL design (`working.claim_candidate`), present in the current bootstrap snapshot `modules/Probata/probata/sql/bootstrap/schema_snapshot_20260907.sql` and in `sql/bootstrap/workbench_extractions_20261002.sql`, as well as in retired migrations under `sql/_stale/`. It has no SurrealDB counterpart. Whether the PostgreSQL table exists live was not checked. [code]
- **Ways the Brain matches "claims accumulate, never rewritten":**
  - All `ai_chat` predicates are `append_only`: many facts coexist, and none is superseded at ingest (`src/ingest/conflict-resolver.ts:25-30`).
  - Write history is kept in `brain_temporal_version`.
- **Ways it does not match:**
  - Identical facts from one document are merged (maximum confidence wins, `document-pipeline.md:170-181`).
  - A fact's `status` field is updated in place (corroborating, retracted).
  - The nightly sweeper **deletes** decided `candidate` rows after `CANDIDATE_RETENTION_DAYS` (default 30; must be a positive integer, so it cannot be turned off with 0) (`src/documents/candidate-sweeper.service.ts:23,88`; `src/common/env-validation.ts:253`).
  - So `candidate` is not a home for accumulating claims. `knowledge_fact` with `append_only` predicates is the closest one.
- **Naming:** the Brain's own `knowledge_artifact` table and `/v1/artifacts` route use the word the owner reserves for created works. They are Brain-generated profiles and digests, not created works. Upstream names were kept, so there is a vocabulary clash. [code]

### 4.3 The owner's extraction list against what the Brain does today

Owner list: legal documents (drafts and filings among created works), events, relations, timelines, strategy, "and so on". "Today" means in code; nothing is installed or run live.

| Wanted | Status | Evidence |
|---|---|---|
| **Legal documents: drafts and filings as created works** | **Missing** | `legal` pack has 5 contract predicates (`governed_by`, `party_to`, `obligation`, `effective_from`, `terminates_on`). Nothing types a draft, filing, motion or court document. `ai_chat` has lineage predicates (`derived_from`, `transformed_by`, `contains`) and the rule "Created works require an actual retained artifact/source reference", but no created-work entity type or table. The entity enum has no document type |
| **Events** | **Partial** | No event entity type (enum, live `ASSERT`). Events can only be facts with `eventTime`/`validFrom` on some entity. `relationship` has event-shaped predicates (`occurred_during`, `possibly_same_event_as`, `participated_in_reportedly`, `resulted_in_reportedly`, `followed_by`, `preceded_by`, `escalated_into`). `chat_memory` has `occurred_during_reportedly`, `before`, `after`, `overlaps`. The background path leaves "events … stories" raw (`read-depth.ts:18-19`) |
| **Actors (people)** | **Partial** | No person type. People would be filed as `customer`, `staff` or `other`. Entity resolution and merges exist (`fn::merge_identity`, `POST /v1/ingest/link`). Emails and phone numbers are masked before storage, so identity by number fails (section 4.4) |
| **Relations** | **Partial** | `knowledge_edge` is an entity-to-entity relation table with open `kind` and valid time. `relationship` (118 predicates: `parent_of`, `relationship_between`, `restricted_contact`, `communicated_through_child`, `accuses`, `threatens_reportedly`, …) and `chat_memory` (159) supply vocabulary. Those predicates are facts on one entity with a string object, not edges to a second record |
| **Timelines** | **Partial (read surface only)** | `GET /v1/entities/:id/timeline` sweeps one entity's facts by recorded time, each with `validFrom` (`docs/api.md:102`). Search takes `asOf` and `knownAt` (`search.dto.ts:58-68`). No cross-entity case timeline and no timeline pack |
| **Strategy** | **Missing** | No case-strategy predicate in any selected pack. `strategy_memory` (migration 0092) is the agent's own lessons table, not case strategy. Closest are `relationship.hypothesis`, `hypothesis_confirmed`, `open_thread` and `chat_memory.decided`, `took_on` |
| **Assertions and recollections attributed to the speaker** | **Extracts (vocabulary), unproven** | `ai_chat__asserts`, `reports`, `quotes`, `attributes_to`; `relationship.alleges`, `denies`, `account_of`. The attribution of role (user versus assistant) is not carried by the document API (section 2.3) |
| **Dates** | **Extracts (shape)** | `eventTime`, `endTime`, `expectedEnd` per fact and edge, resolved against the turn date. A posted document has one `occurredAt`, so "turn date" means the document date unless the text carries per-turn dates |
| **Corroboration and contradiction** | **Partial** | Origin-keyed corroboration: the same (entity, predicate, normalized object) from **different** documents becomes `CORROBORATED` (`document-pipeline.md:190-202`). `supported_by` and `conflicted_by` exist as predicates, but with a string object |
| **"And so on": topics, threads, quotes** | **Extracts (vocabulary)** | `ai_chat`: `addresses_topic`, `continues_topic`, `changes_topic`, `quotes`. `chat_memory`: `replies_to`, `belongs_to_thread`, `quoted_from` |

### 4.4 Redaction still blocks identity work

- `redactPiiWithReport` replaces three things, with no setting to turn it off [code `src/ingest/ingest-utils.ts:61-97`]:
  - every email address with `[EMAIL]`;
  - every 9 to 16-digit phone-shaped run with `[PHONE]`;
  - every bare run of 9 or more digits with `[NUM]`, which includes epoch timestamps and account IDs.
- It is applied to documents, episodes and fact objects (R1 receipt, S13).
- It breaks the owner's no-redaction rule and identity by phone number. Unchanged since 2026-11-09.

### 4.5 Recollection leads matched against the message corpus

The owner, 10:21: AI chats hold his recollection of events, and extraction should produce leads (event, date, actors, relations, strategy context) to corroborate against the messages.

**What the Brain already has for this** [code]

- **Shared memory.** If AI chats (`ai_chat`) and messages (`chat_memory`, `relationship`) are posted to the **same tenant**, both produce `knowledge_fact` rows on shared entities.
- **Origin-keyed corroboration.** When a message document yields the same entity, predicate and normalized object as a recollection, the later fact is `CORROBORATED` and `corroborates` links it by record. This only fires on an exact normalized match of the same predicate. A recollection under `ai_chat__reports` and a message fact under `chat_memory__asserts` never match, because the predicates differ.
- **Search.** `POST /v1/search` (hybrid vector and BM25 over facts, filterable by `predicates`, `entityIds`, `asOf`, `knownAt`) can find candidate supporting facts. `GET /v1/episodes` and the `episode_text_idx` full-text index can find raw message turns. Neither writes a link back.
- **Provenance.** A recollection fact's `source.episodeIds` points to its AI-chat turns. A message fact's `source.episodeIds` points to the message turns.

**What is missing** [code]

- No record type for a "lead" with a match status.
- No edge from a fact to a corroborating message or episode: `knowledge_edge` is entity to entity only.
- No search filter for "messages only" or "AI chats only" (section 4.2).

**A graph shape that would carry it** [proposal; not built, for the owner to rule on]

```text
recollection fact (knowledge_fact, predicate ai_chat__*, source.episodeIds → AI-chat turn)
   └─ lead_match (new relation table)  IN knowledge_fact  OUT episode | knowledge_fact
        fields: match_kind (supports | conflicts | possibly_same_event),
                method (search query, scores), created_at, review_state = context
```

- Option A: a new migration in the fork, written by a small Brain route.
- Option B: the same relation table outside the Brain, in `propria.platform`, holding Brain record IDs as strings.
- Either way the lead and its matches stay context until the owner promotes something. No evidence lane exists. (Owner ruling relayed 2026-11-11.)

---

## 5. Settings, the namespace move, and SurrealDB version use

### 5.1 Settings today

**Container environment** [config] [live]

| Setting | Value |
|---|---|
| `BRAIN_SURREALDB_NAMESPACE` / `SURREALDB_NAMESPACE` | `analysis` |
| `…SYSTEM_DATABASE` | `brain_system` |
| `…TENANT_PREFIX` | `brain_tenant_` |
| `SURREALDB_URL` | `ws://100.91.190.107:8473/rpc` |
| `SURREALDB_USERNAME` | `brain_deployer` |
| `SURREALDB_SCOPED_USER` | `brain_caller` |
| `BRAIN_RUNTIME_PROFILE` | `propria-hosted-v1` |
| `BRAIN_SCHEMA_BOOTSTRAP_ENABLED` | `true` |
| `BRAIN_VERSIONED_READS_SINCE` | empty |
| `EVIDENCE_STORAGE_SCHEME` | `surrealfs` |
| `EVIDENCE_SURREALFS_DAV_URL` | `http://100.91.190.107:8765/surrealfs-dav` (answers 401 without credentials, so it is up) |
| `BRAIN_RUNTIME_ENABLED` | `false` |

- The compose file maps `BRAIN_*` to the Brain's names at `deploy/tool-runtime.yaml:48-71`.

**Code readers** [code]

- `src/db/surreal.service.ts:247-250`: namespace (default `brain`), system database (default `system`), tenant prefix (default `co_`), and `SURREALDB_AUTH_LEVEL` (the launcher forces `namespace`).
- Also `src/live/live-subscription.manager.ts:175,277,508` and `src/common/platform-settings.ts:44-47,174-184`.
- Migrations contain no namespace names. The only namespace-level statement is `0005_pii_permissions.surql:62`: `DEFINE USER IF NOT EXISTS brain_caller ON NAMESPACE`.

### 5.2 What moving the Brain databases touches

The brief says the `probata` namespace. The owner's 2026-11-09 layout ruling (root `AGENTS.md`, "SurrealDB layout") puts the Brain's system and tenant databases **inside `propria`**. Live today:

- `probata` holds only `docs`, the Docstore. Root `AGENTS.md` keeps it outside the platform namespace.
- `propria` holds `index` and `platform`.
- Neither has namespace users. [live]

**Touch points, for whichever namespace is chosen** [code] [config]

1. `deploy/docker/tool-runtime/brain_start.py:44-45`: hard check `if env["SURREALDB_NAMESPACE"] != "analysis": raise`. A code change, plus `test_brain_runtime.py` beside it.
2. `scripts/brain_runtime_bootstrap.py:46-70`: hard-codes `analysis` when it defines the namespace and the two users and verifies the login.
3. The Coolify environment on app `e1mshujml6bv8ldtoe8n7je0`: `BRAIN_SURREALDB_NAMESPACE`, and optionally `…SYSTEM_DATABASE` and `…TENANT_PREFIX`. A redeploy is needed: Coolify renders values at deploy time.
4. **Namespace users:**
   - `brain_deployer` (namespace OWNER) and `brain_caller` (namespace EDITOR) must be created in the target namespace.
   - **In `probata` they would hold owner and editor rights over `probata.docs`, the Docstore.**
   - In `propria` they would hold the same rights over `index` and `platform`.
   - The alternative is database-level users. That needs a Brain change, because the launcher forces `SURREALDB_AUTH_LEVEL=namespace`.
5. Migrations re-run against the new databases (173 files, plus the temporal coverage start resets). There is no data to carry: both databases are empty apart from migrations. The R1 receipt and this check agree.
6. `propria/RUNTIME.md` and `propria/STORAGE.md` describe `analysis`, so documents drift.
7. **The top-level-module rename** touches:
   - the fork path `modules/Probata/probata/modules/forks/inite-brain/`;
   - the `Dockerfile:50-60` `COPY modules/forks/inite-brain/...` lines, whose build context is the Probata module;
   - the Coolify base directory and watch paths of the tool-runtime app;
   - `server/tools/brain.py`;
   - the tool registry IDs `brain.status|search|remember`.
8. **Separate, not part of the move:** the SurrealFS DAV endpoint (`:8765`, Superindex service, slated for rebuild) is a hard boot requirement (`brain_start.py:74-80`).

### 5.3 SurrealDB version use (live 3.3.4; v4 upgrade pending)

Version-sensitive constructs found [code `src/db/migrations/*.surql`, `src/**/*.ts`]:

| Construct | Where | Count |
|---|---|---|
| `CHANGEFEED 4w2d INCLUDE ORIGINAL` | live on `knowledge_fact`, `knowledge_entity`, `knowledge_edge`, `knowledge_artifact` | 22 migration files, 41 hits |
| `SHOW CHANGES FOR TABLE … SINCE … LIMIT …` | `src/audit/changefeed-drain.service.ts:223`; code notes "SurrealDB 3.x returns the SHOW CHANGES versionstamp as a u64 BigInt" | 1 file |
| `LIVE SELECT` | realtime fact feed, `src/admin/config-catalog/07-retrieval-dialogue-jobs.ts:399` | — |
| `FULLTEXT ANALYZER … BM25(1.2,0.75) HIGHLIGHTS` | 3.x full-text syntax | 9 files |
| `DEFINE INDEX … HNSW … CONCURRENTLY` | built at run time | — |
| `DEFINE EVENT` | 11 files, 37 hits; the live events on `knowledge_fact` are `brain_temporal_capture`, `brain_temporal_erase`, `fact_staleness`, `knowledge_artifact_invalidate` | — |
| `TYPE RELATION IN … OUT …` | 6 files | — |
| Typed record links, `none \| T` types, closures (`\|$rule: object\| …`), method calls (`.map`), `<regex>` casts, `type::record` | live function bodies | — |
| `VERSION $system` reads | `src/common/temporal-store.ts:90`; refused unless `BRAIN_VERSIONED_READS_SINCE` is set and a SurrealKV engine is confirmed (`temporal-read.ts:20-21`). Off today | — |

- **Not used:** `COMPUTED`, `REFERENCE`, `<future>`, `DEFINE SEQUENCE`, `DEFINE BUCKET`, `DEFINE API`, `DEFINE CONFIG`, `MTREE`.
- **Client:** JavaScript SDK `surrealdb ^2.1.1` (`package.json:113`). Upstream tests against `surrealdb/surrealdb:v3.2.4` (`docker-compose.yml:3`).
- **v4 compatibility of all of the above is untested.** The changefeed and `SHOW CHANGES` paths, `LIVE SELECT` and the SDK major version are the first things to check on a v4 copy. [proposal]

---

## 6. Health, right now

| Check | Result | Tag |
|---|---|---|
| tool-runtime container | Up 6 days, "healthy", 0 restarts, 53 MiB | [live] |
| Supervisor `brain` | RUNNING, but only the disabled-idle loop | [live] |
| `GET http://100.72.169.40:8090/brain/health` | `503 {"detail":"Brain runtime is disabled"}` | [live] |
| `GET http://100.72.169.40:8090/health` | 200, `tool_count: 58`, includes `brain.remember`, `brain.search`, `brain.status` (these would fail: the Brain is off) | [live] |
| Brain log since start | One line: `Brain disabled (BRAIN_RUNTIME_ENABLED=false)` | [live] |
| Database | Migrations applied 2026-10-30 18:58 UTC; no writes since | [live] |
| Deployed launcher against `main` | Different (section 0) | [live] |
| Host | ovh-app 7.6 GiB, about 1 GiB available, load 17.19, 9.46, 5.08 | [live] |

---

## 7. Verdict: what batch processing of AI chats, timelines and claims through the AI-chat domain requires

Rulings relayed by the orchestrator on 2026-11-11 and applied here:

- Everything is context until the owner promotes it; no evidence lane exists.
- Batch state is a per-row `brain_processed_at` stamp on conversation rows, not a high-water position or changefeed cursor.

**Five smallest pieces** [proposal]

| # | Job | Done when |
|---|---|---|
| 1 | **Fork and launcher changes, no deploy.** In the fork: a setting that turns `redactPii` into a pass-through (`src/ingest/ingest-utils.ts:61-97`), and the entity types if O2 says so (a new migration plus `types.ts:158-166`). In the launcher: the namespace check (`brain_start.py:44-45`) and the model-route checks (`:55-71`), set to the owner's choices. In settings: `CANDIDATE_RETENTION_DAYS` raised so no candidate row is deleted, and `CHAT_ROUTE_NLI_ENABLED=false` unless chat routing is wanted (on by default in code; it loads a local model in-process, `src/admin/intent-classifier.service.ts:124`) | The fork's own test suites and `test_brain_runtime.py` pass; the diff is committed to `main` |
| 2 | **Deploy from `main` and boot under a memory limit.** Add a container memory limit to `deploy/tool-runtime.yaml`, create the namespace users (section 5.2), then enable the Brain | `/brain/ready` returns `ready: true`; memory at idle and during one extraction is recorded and stays under the limit; a posted test document with a phone number reads back unmasked; test data purged |
| 3 | **Install and test the packs.** `POST /v1/admin/packs` for `ai_chat` (plus `chat_memory`, `relationship` and `legal` if messages go to the same tenant), then `POST /v1/admin/packs/ai_chat/eval` | `domain_pack` rows read back with versions and checksums; the `ai_chat` fixture passes; one strict-JSON extraction call succeeds on the chosen model route |
| 4 | **Batch workflow in Temporal: select-batch, render, Brain extract, stamp.** Select conversation rows with no `brain_processed_at`, then extract through one of two routes (owner choice, O7, details below). Call over loopback, or raise the proxy limits: the proxy body cap is 1 MiB in bytes, which non-ASCII text reaches before 512,000 characters. Stamp `brain_processed_at`, the Brain document or episode IDs and the pack version on the row | One real AI conversation: its facts read back through `GET /v1/facts/:id/provenance` to its own turns; **no assistant turn is attributed to the owner**; the row is stamped; a re-run is skipped and a re-post deduplicates; 10 conversations of mixed size run, with model calls, wall time, failures and dropped-fact counts recorded and a per-run size cap set from those numbers; test rows purged |
| 5 | **Recollection-to-messages matching**, after the owner rules on the shape (section 4.5). Cheaper variant first, full variant only if wanted (details below) | For one known recollection, the matching message is found and linked, with match kind and scores; everything labelled context |

**Piece 4, the two extract routes**

- **(a) Document route.**
  - One `POST /v1/ingest/document` with `mode: 'sync'` per conversation, or per part of at most 512,000 characters.
  - A turn header is written into the text for each message (`[#n · YYYY-MM-DD · role]`), and thinking is left out.
  - `meta {container_id, package_id, conversation_id, source_version, generation_id}` is attached.
  - Role and per-turn date reach the model only as text.
- **(b) Mention route.**
  - One `POST /v1/ingest/mention` per message, at most 16,000 characters each.
  - It carries the real `conversationId`, `messageId`, speaker and timestamp.
  - Turns are deduplicated by (`conversationId`, `messageId`), the live index `episode_msg_uq`, so retries are safe.
  - It means many more requests.

**Piece 5, the two variants**

- **Cheaper variant.** For each recollection fact, search the existing message index (the platform's message records and vectors) and store the match against the message record.
- **Full variant.** Post the message corpus into the same Brain tenant, so corroboration and `POST /v1/search` work over message facts. That means model extraction over every message: at 12,000-character chunks and 3 calls each, the single 1.78 GB SMS file named in R1 alone comes to roughly 150,000 chunks and 450,000 model calls.

### 7.1 Fit with Temporal

Owner, 10:29: "every process we do will be wrapped with temporal in the end." The proposed workflow is select-batch → chunk/parse/load → Brain extract → stamp.

**The extract step can be an Activity, through `POST /v1/ingest/document` with `mode: 'sync'`.** [code]

- **Shape.** One blocking HTTP call; the response carries the document ID, chunk count, runs and commit counts (`document-ingest.service.ts:128-158`).
- **Timeout.** Wall time grows with the number of chunks: 3 model calls per chunk, 8 at a time.
  - The Activity's start-to-close timeout must cover the largest part.
  - The facade proxy cuts reads at 300 s (`brain_proxy.py:31`), so the Activity should call `127.0.0.1:8091` from inside the tool-runtime container, or the proxy limit must rise.
  - The call emits no progress, so the Activity heartbeats from its own timer while it waits.
- **Cancellation.** Model calls take the request's abort signal (`getAbortSignal()`, `extractor-llm.service.ts:181`), and the proxy closes upstream on client disconnect (`brain_proxy.py:55-66`). A cancelled Activity that drops its connection should stop the extraction. Not tested.
- **Retry safety.**
  - The same text deduplicates by content hash.
  - Each indexer run is recorded once per (document, pack, pack version), and re-runs skip (`docs/document-pipeline.md:38-41,143-144`).
  - Same-document facts refresh rather than corroborate (`:200`).
  - A retry after a mid-request failure finds the document with status `failed` (`document-ingest.service.ts:159-164`). Whether its partly finished runs are redone or skipped on retry was not read. **Test this before relying on retries.**
- **Stamp step.** `brain_processed_at` is written only after the extract Activity returns success with a document ID, so a crash between the two steps re-posts and deduplicates. [proposal]

**What fights a Temporal wrapper** [code]

1. **One call does four things.** Store, chunk, extract and commit happen in one request. That is against the one-job-per-step atomicity rule in `modules/Probata/probata/AGENTS.md`. Splitting it needs a fork change, for example a route that stores and chunks only, then an extract-and-commit route per document.
2. **The Brain has its own orchestrator:** a job queue, a worker loop, leases, retries, crons and a nightly sweeper (`src/jobs/`, `documents/candidate-sweeper.service.ts`).
   - Background mode (no `mode: 'sync'`) hands the work to that queue, which then has its own retry policy and run history beside Temporal's.
   - With `main`'s API-role launcher, that queue is never drained.
   - Temporal-wrapped batch processing should therefore always send `mode: 'sync'`.
   - The Brain's housekeeping crons (candidate sweeper, staleness, dreams) still run outside Temporal unless each is turned off or exposed as a route Temporal calls. R1 records the owner's 11-09 ruling that the Brain's workers are wrapped, not turned off. The admin job routes `GET /v1/admin/jobs/:runId`, `POST …/cancel` and `/stream` are the seam for that.
3. **Concurrency is limited inside the Brain process** (`OPENAI_CONCURRENCY` = 8, one per process). Temporal's Activity concurrency for the extract step should be set at or below what that semaphore and the model provider's rate allow, or calls queue inside the Brain and run into the Activity timeout.
4. **The mention route is retry-unsafe without IDs.** `POST /v1/ingest/mention` deduplicates raw turns only by (`conversationId`, `messageId`) (`episode_msg_uq`, live index). A retry without a message ID can capture the turn twice. Use the document route for batch.

**Owner decisions needed** (defaults are mine)

**Status 2026-11-11 (Claude Code · Opus 5.5, from the owner's rulings in `CHAT-CONTEXT.md`):**
- O1 — decided: a clean namespace of its own, `brain` (owner 11:07); neither `propria` nor `probata`. Old `analysis.brain_*` dropped once `brain` is up.
- O2 — done (b): `person`, `organization`, `event`, `document`, `account` added (migration 0174, commit `3a9e23c18`).
- O3 — (a) extend `ai_chat` to extract every personal recollection and event (owner 11:07/11:09); the v0.2 draft goes to the owner before install.
- O4 — done (a): LiteLLM `default` route in the launcher (commit `3a9e23c18`); the strict-JSON probe is part of Step 9 verification.
- O5 — open; recollection-to-message matching is out of the first MVP.
- O6 — superseded by the stage model (owner 13:47): candidates commit as context; owner approval promotes context → analysis (a separate, filtered copy) → evidence.
- O7 — document route for the first batch (recommended default, owner did not override); measured in the pilot.

| # | Decision | Options | My default |
|---|---|---|---|
| O1 | Namespace for the Brain | (a) `propria`, per the 11-09 layout; (b) `probata`, per the queued refactor, which puts namespace OWNER users beside the Docstore | (a), unless the refactor note supersedes the layout ruling |
| O2 | Entity types | (a) keep `customer, staff, asset, project, topic, location, other`; (b) add types via a new fork migration and a prompt change, for example `person`, `event`, `document`, `organization`, `account` | (b) |
| O3 | Does the AI-chat spec extract "the facts and entities we want"? | Sections 2.3, 2.4 and 4.3: strong on attribution and topics; partial on events, relations and timelines; missing legal drafts and filings and strategy. Options: (a) extend `ai_chat` (predicates for events, drafts, filings, strategy, plus few-shot examples); (b) add one case pack beside it | (a) |
| O4 | Model route | (a) LiteLLM `default` (owner's 10-31 rule), launcher change needed; (b) keep OpenRouter free Nemotron as built | (a), after a strict-JSON probe |
| O5 | Lead-match shape | (a) relation table inside the Brain (fork migration); (b) table in `propria.platform` holding Brain IDs | (a) |
| O6 | Review before commit | R1 D7 is still open: candidates commit in the same call today | Unchanged from R1 |
| O7 | Extract route for AI chats | (a) document route: fewer, larger calls; role and turn date only as text; (b) mention route: true speaker and time per message, retry-safe with message IDs, many more calls | (b) for attribution, if throughput allows; measured in piece 4 |

**Not required for this batch:**

- the Brain's own worker loop (sync mode is enough);
- connectors;
- dreams;
- the external-indexer protocol, unless the parsers are to submit exact facts. That would need an `indexer: {mode: 'external'}` block, which no pack has.

---

## 8. Deviations and observations during this dive

- Writes on the hosts, outside the one deliverable, all my own scratch:
  - ovh-files: an empty folder `~/brain_probe` (user `ubuntu`). I removed it with `rmdir` at the end.
  - ovh-files: `/tmp/brain_sq.sh` (254 bytes, owner `ubuntu`), left by the failed copy. It holds a query helper with no secret in it. Left in place for the owner.
  - ovh-app: `/tmp/b.out`, the body of the health probe. I removed it at the end.
- **ovh-files `/tmp` is a 12 GiB tmpfs that is 100% full.** An upload there failed, and probes were piped over stdin instead. Not investigated further.
- ovh-app ran at load 17 with about 1 GiB available. A batch feeder or the Brain's extraction should not assume spare memory there.
- Secrets were never printed. One earlier listing showed every secret as a fixed-length placeholder. The only real length measured is the OpenRouter key (73).
- The R1 receipt (`docs/receipts/2026-11-09-r1-design-layout-brain.md`) still says the tenant has 101 tables with a geo copy. That is stale as of today; I did not edit it, since this task is read-only.

## 9. What in this file is mine, not the owner's

- Every [proposal]: the five pieces, the turn-header rendering, the `meta` key names, the `lead_match` table and its fields, the loopback transport, and raising `CANDIDATE_RETENTION_DAYS`.
- The defaults in the decisions table (O1 to O6), including the suggested entity types.
- The table grouping in section 1.3 (the table names are live; the group labels are mine).
- The worked throughput example in section 3.3. It is arithmetic from code defaults, not a measurement.
- Reading "AI-chat domain" as the `ai_chat` pack. `chat_memory` is the other conversation pack; it is about message threads rather than AI chats.
