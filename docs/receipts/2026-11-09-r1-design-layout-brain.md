# R1: design against the SurrealDB layout, then against the Brain

> _Byline: Claude Code · Fable 5.2 · 2026-11-09. Chunk R1 of `docs/planning/unity-conversion-20261109/CHUNKS.md`. Read-only: no code, schema, data or setting was changed. This file is the only thing written._

## 0. Answer first

- **Not aligned yet.** The layout itself is sound. Five things in the design do not fit it or do not fit the Brain, and each needs a ruling from Matt (section 5).
- **The biggest one:** the plan puts parsed records and derived works in `propria.platform`, but the Brain can only write to its own system and tenant databases, and it keeps its own chunks, vectors, entities and facts there. Two homes for the same thing, and search would have to fan out.
- **The second:** the Brain masks every email address and phone number before it stores anything. There is no switch. That breaks the no-redaction rule and makes phone numbers useless as identifiers.
- **The third:** a domain pack cannot hold a parser. Packs carry vocabulary, extractor guidance and tests. The Go and Python parsers stay as code and feed the Brain; their rules and vocabularies are what move into packs.
- **What is already there and needs no building:** typed packs with validation, time and provenance on every fact, conflict handling, an HTTP API with scopes, an MCP endpoint, a candidate staging table, a job ledger, and a protocol for an outside worker to submit pre-parsed results.

## 0.1 What was read, and what was not

| Read | Not read |
|---|---|
| Root `AGENTS.md` Product ownership (re-read 18:40 after the storage rulings); `PLAN-v2.md`; `CHUNKS.md`; `DONORS.md`; `workspace-system/02`, `04`, `05`, `09`; `2026-11-09-surrealdb-layout.md`; `2026-11-09-engine-work-step-findings.md` | `EXECUTION-PLAN.md`; `workspace-system/01`, `03`, `06`-`08`; the B3 and F1 receipts (their facts came from the orchestrator) |
| Container Studio: `workspace.py` (schema setup, settings), `membership.py` (create, receipt, snapshot) | The other 40 Container Studio modules |
| Brain fork: `docs/data-model.md`, `document-pipeline.md`, `domain-packs.md` (manifest, namespacing, install, profiles, indexer descriptor), `api.md` (route tables), `source-plane.md` (connector contract only), `propria/*.md`, `pack-selection.json`, `pack-mapping.json` (head), migrations 0048, 0049, 0073, and the specific `src/` lines cited below | Most of `src/` (about 50 modules), `indexer-protocol.md` beyond its headings, `mcp-pack-tools.md`, `decision-plane.md`, `bitemporal-semantics.md`, `abac.md`, the admin UI, the SDK and client packages, each pack's JSON body |
| Go engine: `packageprocess/routes.go`, `detect.go`, `workflow.go` (function list), `superindex/sbv_context.go:120-180`, `profferworker/worker.go` registrations to line 377, every package's doc comment | The engine's internals. Section 4 is a **package-level** inventory, not a line-level one |
| SBV fork: `pkg/parseonly/parseonly.go` (record type, `New`), importer file list | Importer internals, `UPSTREAM.md` |

- Two helper agents were started for the Brain and engine reads. Both stopped at the usage limit and saved nothing. Everything below was read directly.
- Live state was not queried. Counts come from the 14:40 inventory.

## 1. Design against the layout

Confirmed layout: namespace `propria` with database `index` (search vectors and locators for all files, nothing else), database `platform` (containers, packages, membership, working data, derived works) and the Brain's own system and tenant databases; a separate `evidence` namespace; geo held in `analysis.geo`; Docstore and agent memory outside.

| # | Design element | Home in the layout | Verdict |
|---|---|---|---|
| 1 | Unity tables `files`, `containers`, `packages`, `package_files`, `moves`, `derived_works` (PLAN-v2 §4) | Unity, not SurrealDB | **Conflict, three parts.** (a) PLAN-v2 names catalog `propria`; the live one is `casevault`, schema `placement`. (b) No Delta table can be written: B2 answers 501 to the conditional write (root `AGENTS.md`, Status 17:55). (c) `containers.managed volume` and PLAN-v2 §1 "Volumes" still say one managed volume per container; the ruling is no managed storage, one `containers` volume, one folder per container. |
| 2 | Unity `package_files` (membership) | Unity | **Conflict.** The authority line says Container Studio governs membership, and the layout puts membership in `propria.platform`. PLAN-v2 §4 says "Membership is not copied into SurrealDB". Container Studio already keeps it in SurrealDB (`cs_membership_entry`, `cs_membership_revision`). A Unity `package_files` table can only be a published copy. |
| 3 | SurrealDB `chunk` (2048-d HNSW, locators) | `propria.index` | Aligned. "Pre-intake chunks carry no text" is still Claude's reading, not confirmed. |
| 4 | SurrealDB `image_vec` | `propria.index` | Aligned. |
| 5 | SurrealDB `derived` (parser output, extractions, text, full-text index) | `propria.platform` | **Conflict with the Brain** (section 2, row S1). The Brain writes parsed text to `source_chunk` and results to `knowledge_fact` in its tenant database. |
| 6 | SurrealDB `catalog_entry` | `propria.platform` | Aligned. |
| 7 | Container Studio `cs_*` (11 tables; live in `container_studio.workspace`, 175,775 rows) | `propria.platform` | Aligned by a setting: `CS_DB_NAMESPACE`, `CS_DB_DATABASE` (`propria_containerkit/workspace.py:130-131`). **None of those rows is a container.** Matt has created none; the 58 `cs_container` rows are detector output, which is called candidates, and are removed after an archive (CHUNKS "Sources card", 18:40-18:43). Nothing needs moving: the new database starts empty. The two membership tables are empty (layout receipt appendix). |
| 7a | Files and directories become packages; packages go into containers; a file never goes in alone (Matt, 18:52) | `propria.platform` | **Already built, never run live.** `propria_containerkit/membership_api.py`: list a directory (`:152`), create a container (`:171`), make and edit packages (`:277`), move a package (`:283`), read container → packages → files (`:305`), revision bundle (`:312`). Not wired into the Sources card. Do not rebuild it. Note `:271` still exposes `accept-packages`, a retired word. |
| 7b | **The catalog: every file known in one place** (the top of the Sources card and pre-intake search depend on it) | Unity | **No home yet.** Unity cannot write a Delta table on B2 (501 on the conditional write; root `AGENTS.md`, Status 17:55). The list of files is still PostgreSQL `si`. Decision D10. |
| 8 | What the engine reads and writes today: `intake.context` (`context_unit_catalog`, `context_package_member`, `context_record`, `context_generation`, `file` with a 1536-d index) | None | **Conflict.** `intake.context` is not in the layout. `package_process.py:214` resolves members from it. |
| 9 | SurrealFS (derived works as files) | Not named | **Gap.** Today it lives in `intake.context` under `/home`. It needs a database in the layout; `propria.platform` is the natural one. |
| 10 | Brain system and tenant databases | Inside `propria` | **Conflict today, fixed by settings.** Live they are `analysis.brain_system` and `analysis.brain_tenant_propria`. Three settings move them (`deploy/tool-runtime.yaml:53-55`), but `scripts/brain_runtime_bootstrap.py:46-70` hard-codes `analysis`. The tenant holds no packs, facts or documents (layout receipt appendix: every Brain table empty except migrations and a copy of geo), so a fresh start in `propria` is cheaper than a move. |
| 11 | Brain blob storage | Not named | **Conflict.** It writes through `/surrealfs-dav` on the Superindex service at :8765 into `intake/context` (`inite-brain/propria/STORAGE.md:3,17`). Neither that database nor that service survives the plan. |
| 12 | Geo | `analysis.geo`, held | Aligned. The second copy of the 9 geo tables inside `brain_tenant_propria` is the extra (layout receipt, overlap 1). |
| 13 | Evidence | `evidence` namespace, empty | Aligned. Note the name clash: the Brain's `evidence_asset`, `evidence_fragment` tables mean uploaded files, not flagged evidence. |
| 14 | Docstore, agent memory | Outside `propria` | Aligned. |
| 15 | Pre-intake search: KNN on `chunk` + filename match on Unity `files` | `propria.index` + Unity | **Blocked.** There is no Unity `files` table and none can be written yet (row 1b). File names are still in PostgreSQL `si`. |
| 16 | Platform search: hybrid over `derived`, `chunk`, `catalog_entry` | `propria.platform` + `propria.index` (+ the Brain tenant) | **Conflict with "no fan-out".** Three databases. A SurrealDB query runs in one database, so this is two or three queries merged in the API. Not verified against SurrealDB 3.3.4; check before building. |

### Workspace cards (`workspace-system/02`)

| Card | Data it needs | Home | Verdict |
|---|---|---|---|
| Sources | Top: all B2 files, browsable and searchable. Below: create a container, check its packages, preview files. The list of containers (CHUNKS "Sources card", reconciled 18:50) | Catalog (row 7b) + `propria.platform` (`cs_*`) | **Top half blocked** by the catalog having no home (D10). Bottom half: backend exists (row 7a), not wired. `DONORS.md:23` still describes selection as "catalog → container → package → dataset" with the dataset below the package; Matt, 15:15: the container is the full dataset. |
| Metadata, Provenance | Container, package and file facts; lineage | Unity + `propria.platform` | Aligned once row 1 is settled. |
| Messages | Normalized messages, threads, attachments | **Undecided**: a `propria.platform` table, or the Brain's `episode` table | Conflict, decision D2. |
| Context | AI conversations, created works, references | Same question as Messages | Conflict, decision D2. |
| Knowledge Processing | Chunks, proposed and completed runs | `propria.index.chunk` and the Brain's `source_chunk`, `indexer_run`, `candidate` | Two chunk stores, decision D1. |
| Chunk and vector inspection | Vectors | `propria.index` | Aligned. |
| Timeline | Dated events with source links | Brain facts (`validFrom`) and episodes (`occurredAt`) | Aligned if D1 picks the Brain. |
| Graph Relationships | Entities, edges | Brain tenant (`knowledge_entity`, `knowledge_edge`) | Aligned. |
| Claims & Knowledge | Facts, competing facts, candidates | Brain tenant (`knowledge_fact`, `candidate`) | Aligned. |
| Geo Data | Points, visits, paths | `analysis.geo` (held) | Aligned; reads from the holding spot until verified. |
| Activity & Workflow | Runs, steps, receipts | PostgreSQL journaling + Temporal; the Brain's `job_run`, `indexer_run` | Two run ledgers, decision D4. |
| Audio & Video | Media, transcripts | `propria.platform` | Donor still open. |
| Search | The two functions | Rows 15, 16 | Blocked and conflicting as above. |

### Stale statements found in the design docs

| Where | Says | Now |
|---|---|---|
| `PLAN-v2.md` §1 "Volumes", §4 `containers` | A managed volume per container | No managed storage; one external `containers` volume |
| `PLAN-v2.md` §4 | Unity catalog `propria` | `casevault.placement` |
| `workspace-system/04-search-and-data.md:55` | "Reuse Sources selection, Stage and Accept" | "accept" is retired |
| `workspace-system/09-container-derived-workspace.md:31` | Register in the "Propria source catalog" and SuperIndex | The catalog is Unity |
| `workspace-system/09-container-derived-workspace.md:23` | One shared volume, no volume per container | Agrees with today's ruling; PLAN-v2 is the one that is stale |
| `DONORS.md:24` | "Dataset = package or collection" | Matt, 15:15: the container is the full dataset |
| `DONORS.md` Knowledge row | Brain "Deployed; search timeouts" | The Brain process was turned off on 11-05 after it ran the server out of memory (memsearch journal 2026-11-05 03:10). Not checked live today. |

## 2. Design against the Brain

Paths are under `modules/Probata/probata/modules/forks/inite-brain/` unless they start with `modules/` or `docs/receipts`.

| # | The design needs | The Brain already has | Gap | Smallest change |
|---|---|---|---|---|
| S1 | One home for parsed records and derived works, in `propria.platform` | It opens only its namespace, system database and tenant databases (`src/db/surreal.service.ts:247-249`). Parsed text goes to `source_document` and `source_chunk` (`src/db/migrations/0048_source_document.surql:32-65`), results to `knowledge_entity`, `knowledge_fact`, `knowledge_edge` (`src/db/schema.surql:23,47`) | It cannot write to `propria.platform`. Two homes | **Decision D1.** Default: the Brain tenant database is the home for parsed records and knowledge; `propria.platform` keeps containers, membership and `catalog_entry`. A setting, no code |
| S2 | Domains and entity types | Packs with typed predicates (datatype, semantics, PII class, allowed values) (`docs/domain-packs.md:75-106`); 13 pack files in `packs/`, 7 selected for Propria | None installed live | Install the seven manifests (`POST /v1/admin/packs`, `docs/api.md:224`) |
| S3 | Schema and predicate validation | `validatePack`, `assembleSeed`, collision check at load (`src/ai/domain-packs/validate.ts`, `index.ts`; `docs/domain-packs.md:120-131`). Tables are SCHEMAFULL (`0048:32,58`, `0049:35,52`). Outside submissions are checked against the pack and re-grounded against the source text (`docs/api.md:76`) | What happens to an unknown predicate on a plain fact write was not read | None known |
| S4 | Every record carries container, package, source version and generation IDs | `source_document.meta` is a free object (`0048:48`), copied onto every fact's `source.meta`; capped at 16 short snake_case entries (`docs/document-pipeline.md:94-103`). `originUri` (`0048:34`). `sourceVersion` on an outside submission (`src/documents/dto/submit-candidates.dto.ts:158`). `knowledge_fact.source` and `episode.source` are free objects (`schema.surql:62`, `0073:47`) | No named fields; nothing checks they are present | A convention: `container_id`, `package_id`, `source_version`, `generation_id` in `meta`, set by the caller. Enforcing it is a small code check in the caller, not in the Brain |
| S5 | Time | Two clocks on every fact: `validFrom`/`validUntil` and `recordedAt`/`retractedAt` (`docs/data-model.md:11-27`). `occurredAt` on documents and episodes (`0048:47`, `0073:42`). Search takes `asOf`, `knownAt`, `atInstant` (`modules/Probata/probata/server/tools/brain.py:19-40`) | Database snapshot reads are off while SurrealKV is deferred (`HANDOFF-2026-10-30-BRAIN-PROCESSING.md`, "BRAIN_VERSIONED_READS_SINCE remains unset") | None for building |
| S6 | Provenance | `GET /v1/facts/:id/provenance` returns the verbatim source turns (`docs/api.md:104`); each fact keeps `source.indexers[]`, `source.evidence[]` (`docs/document-pipeline.md:79-83,170-177`) | None | None |
| S7 | Conflicts | Scored resolver; close calls get status `COMPETING`, both kept (`docs/data-model.md:49-58`). Retract keeps history (`docs/api.md:189`). Entity merge through `POST /v1/ingest/link` with `identity_of` (`docs/api.md:44`) | An optional nightly job auto-picks a winner between competing facts by model (`DREAMS_RESOLVE_ENABLED`, `docs/architecture.md:202`) | Leave that flag off so a person decides |
| S8 | Storage of files | A storage adapter interface with a SurrealFS one written for Propria (`propria/STORAGE.md:25-28`) | It points at `intake/context` through the Superindex service (section 1, row 11) | Repoint once SurrealFS has a home (a setting plus wherever the DAV bridge ends up) |
| S9 | Vectors | 2048-d `nvidia/nemotron-3-embed-1b` provider written for Propria (`propria/PROVIDER.md:5-11`) | The Brain embeds its own facts, episodes and chunks in its tenant database, separate from `propria.index.chunk` | Part of D1. Nothing is re-embedded either way: the Brain's vectors are of new parsed text |
| S10 | Search | `POST /v1/search` hybrid vector + BM25 with filters by entity type, predicate, time, confidence (`docs/api.md:97`; `server/tools/brain.py:19-40`); multi-hop; entity timeline; connections | No filter by `source.meta` (container or package) was seen in the search fields the wrapper passes. Not confirmed in the Brain's own search code | Check; if absent, a small filter in the fork's search where-builder |
| S11 | An ingestion entry point | `POST /v1/ingest/document` (normalized text, `kind`, `occurredAt`, `originUri`, `meta`, `contextRef`, `indexers`, `mode`) (`src/documents/dto/ingest-document.dto.ts:31-123`); `POST /v1/ingest/mention`, `/fact`, `/link` (`docs/api.md:42-44`); `POST /v1/documents/:id/candidates` for pre-parsed entities, facts, relations, scenes (`submit-candidates.dto.ts:100-158`); a connector interface whose `fetch` can return a whole conversation as turns (`docs/source-plane.md:831-846`) | Documents are capped at 512,000 characters (`docs/document-pipeline.md` flags; `src/documents/documents-ingest.controller.ts:80`). One 1.78 GB SMS file cannot be one document | Send one document per thread or conversation. That matches Container Studio's packages (one thread each) |
| S12 | Normalized messages for the Messages card | `episode`: verbatim turns with `conversationId`, `messageId`, `speaker`, `addressee`, `text`, `occurredAt` (`0073:32-47`); read through `GET /v1/episodes` (`docs/api.md:126`, behind `EPISODES_API_ENABLED`) | No attachments, no recipient list, no delivery or read state. `data-model.md:74` says raw message content is not persisted, which the episode table contradicts; which holds in this version was not settled | **Decision D2.** Default: messages stay in a platform table written by the existing parsers; the Brain gets the same text as documents for knowledge |
| S13 | **No redaction** | — | **Blocker.** Emails become `[EMAIL]` and phone numbers are masked before storing, with no switch: documents (`src/documents/document-store.service.ts:157`), episodes (`src/ingest/episode-store.service.ts:73`), fact objects (`src/ingest/mention-persist.service.ts:341`); the function is `src/ingest/ingest-utils.ts:61-97` | A fork patch: one setting that turns `redactPii` into a pass-through. Small code change in three call sites or in the one function |
| S14 | Step-by-step preview for the UI | Document header with its run ledger (`GET /v1/documents/:id`, `docs/api.md:74`); staged candidates with status and reason (`GET /v1/documents/:id/candidates`, `:75`); job list and a live stream (`GET /v1/admin/jobs`, `/stream`, `:264-267`); pack test run (`POST /v1/admin/packs/:packId/eval`, `:226`); an admin UI in the fork (not read) | **Candidates commit automatically.** Ingest stages them and commits in the same call (`src/documents/document-ingest.service.ts:150`); outside submissions also commit (`src/documents/external-candidates.service.ts:339`). There is no "hold for review" and no per-candidate approve or reject route in `docs/api.md` | A fork patch: a hold setting that skips the automatic commit, so `POST /v1/documents/:id/commit` (`docs/api.md:77`) becomes the approve step. Per-candidate approve, correct and reject routes are new code |
| S15 | An API that an agent and the UI both drive | HTTP `/v1/...` with scopes `brain:read`, `brain:write`, `brain:admin`, `indexer:write` (`docs/api.md:334-346`); an MCP endpoint per tenant (`ALL /mcp/:companyId`, `:315`; tool files in `src/mcp/`); client packages in `clients/` (`brain-sdk`, `brain-mcp`, `brain-agent`; not read) | The Platform API wraps three calls only: status, search, remember (`modules/Probata/probata/server/tools/brain.py:91-182`), fixed to a local address (`:17`) | Add wrappers for document ingest, document and candidate reads, commit, retract, pack install and test, job list. Same file, same pattern. No new service |
| S16 | Human in the loop | Retract a fact with a reason (`docs/api.md:189`); feedback votes (`:190`); manual commit (`:77`); competing facts kept for a person (`docs/data-model.md:57-58`) | Approve, correct and reject of a single candidate before it commits (S14) | The S14 patch |
| S17 | Temporal in charge | The Brain has its own job queue, worker loop, crons and leases (`src/jobs/`; `docs/api.md:260-285`). `WORKER_LOOP_ENABLED=0` stops its workers; `DOCUMENT_MULTI_INDEXER_ENABLED=0` (the default) keeps document ingest synchronous in the request (`docs/document-pipeline.md` flags; `docs/operations.md:356`) | Two orchestrators if both run | **Decision D4**, options below |
| S18 | Reading from zip members | Not found. The Brain takes text or bytes that a caller posts, or a connector fetches (`docs/source-plane.md:831-846`) | The Brain does not read B2 or zips itself | None in the Brain. The existing ranged zip readers stay in the caller (`Intake/backend/src/casebible_index/archive_members.py`, `ContainerStudio/src/propria_containerkit/reader.py`, engine `runtimeapi/zip_member_enumerator.go`; named by the orchestrator, not opened here) |
| S19 | Model calls through the LiteLLM proxy | The chat client takes `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_CHAT_MODEL` (`deploy/tool-runtime.yaml:60-62`); 18 separate model settings, three with paid defaults (`propria/PROVIDER.md:25-48`) | It is wired to OpenRouter today, not LiteLLM | Settings: point the base URL at LiteLLM, model `default`, set all 18 |
| S20 | It has to run | The Brain was stopped on 11-05 after exhausting the server's memory (memsearch journal 2026-11-05 03:10). `BRAIN_RUNTIME_ENABLED` defaults to false (`deploy/tool-runtime.yaml:49`) | Not running. Cause of the memory use not established here | Find the cause before turning it on (local NER and reranker models are loaded in-process; `JOB_WORKER_POOL_SIZE`, local model settings in `propria/PROVIDER.md:50`) |

### Temporal and the Brain's own jobs (S17)

- **A (default). Temporal drives, the Brain answers.** Each step is one Temporal Activity that makes one HTTP call: ingest a document, read its candidates, wait for a person (a Temporal signal, as `packageprocess/workflow.go:133` and `proffer/workflow.go:999-1114` already do), commit. Keep the Brain's worker loop off for document work; leave only its housekeeping crons. Retries, waits and history live in Temporal alone.
- **B. The Brain drives its own queue**, Temporal only starts and watches. Fewer calls, but two run ledgers, two retry policies, and the human wait has no durable home.
- **C. Both, split by stage.** Temporal for parse and submit, the Brain's async mode for extraction. Fastest for large batches, hardest to follow.

## 3. The custom domain packs

**The list.** Seven manifests are in the fork, selected in `inite-brain/propria/pack-selection.json` and described in `inite-brain/propria/PACK-ADAPTATIONS.md:5-13`:

| Pack | Version | Predicates | What was adapted | Source of the choice |
|---|---|---:|---|---|
| `chat_memory` | 0.1.1 | 159 | Six donor predicates kept; source, identity, account, time, channel, message, delivery, request and conversation families added from the retained graph vocabulary | Handoff 10-30, "Owner direction" |
| `file_memory` | 0.4.1 | 5 | Donor extraction kept; context push and provenance guidance added | same |
| `legal` | 0.4.1 | 5 | Donor extraction kept; statements are attributed candidates, not verified law | same |
| `mail_memory` | 0.1.1 | 5 | Donor extraction kept; recipient roles and version provenance added | same |
| `relationship` | 0.2.1 | 118 | Donor predicates kept; identity, account, event, interaction, commitment, parent-child, child-impact and influence vocabulary added | same |
| `web_memory` | 0.3.1 | 5 | Donor extraction kept; source and version attribution added | same |
| `ai_chat` | 0.1.0 | 17 | **New, custom.** Role-separated AI context vocabulary; whole conversations, topic chunks, created-work lineage | same |

**What Matt said, and what is only recorded about him.**

| Date | Source | Words |
|---|---|---|
| 10-26 | Engram `conv_1NThjqJ8u8oYTRn1Dok2F` seq 7 (recorded as "Owner correction", not verbatim) | "Mature Propria implementations should be ADAPTED INTO newly designed unified Propria applications, including INITE Brain… Transplant underlying schemas, structures, algorithms, and data-model guts." Seq 8, the assistant's ruling: Brain supplies "typed domain packs, schema and candidate/predicate validation, conflicts/temporal governance". |
| 10-26 | Engram `conv_uGD3kNjqf7FP3y-FbGbBe` seq 1 | "…alongside INITE Brain's domain packs/governance and Taro's harness/investigation." |
| 10-30 | Engram `conv_vzAuzfkBnPvVdpp7dG7i4` seq 43, Matt verbatim | "Brain is. Specifically for processing data. And utilizing the service. For agents. And using the platform. The other memory system. It's different." |
| 10-30 | `HANDOFF-2026-10-30-BRAIN-OFFICIAL-MEMORY-AB.md:7` (a handoff's summary of his direction, not a quote) | "Preserve the six selected donor packs (chat, file, legal, mail, relationship, web), adapted using retained vocabulary and parsers, plus the custom AI-chat pack." |
| 10-30 | Chat "Propria project-knowledge and SurrealDB agent-memory digest plan" (transcript search snippet only) | Listed as open questions there: "which namespace hosts the custom Domain Pack" and "Whether the custom pack replaces or complements the 2026-10-26 plan". **Not decided in what was found.** |
| 11-04 | Chat "I wanna brainstorm a bit…" (snippet), Matt verbatim | "want to separate it entity graphs knowledge graphs different domains stuff like that" |
| 11-04 | Same chat, the assistant | "domain packs (legal is one of six) — that's your 'separate domains / entity graphs' ask, already built." The "six" is the assistant counting the donor's packs. |
| 11-04 | memsearch journal 20:09 | Matt on adapting the Brain: "This can be easily adapted I think". |
| 11-09 | Orchestrator relay, 14:56 | "…we need to make sure the custom logic makes it in. Likely mostly as custom domain packs, or by modifying the existing Brain packs." |

**Not found:** a list of domains in Matt's own words (for example geo, timeline, documents, media as their own packs). The only concrete list is the seven above. Nothing was found for packs covering geo, call logs, audio and video, images, or court documents.

**How they map onto the Brain's mechanism.**

- A pack is one JSON manifest: id, version, predicates, optional extractor guidance and few-shot examples, test fixtures, an indexer descriptor, seed documents, MCP tools (`inite-brain/docs/domain-packs.md:75-106`).
- Every pack predicate is stored as `<pack>__<predicate>`; a clash between packs or with the core set fails the load (`domain-packs.md:108-123`).
- The seven are **not installed**. The live tenant's `domain_pack` table is empty (layout receipt appendix). Install is `POST /v1/admin/packs` with the full manifest (`inite-brain/docs/api.md:224`; handoff `HANDOFF-2026-10-30-BRAIN-PROCESSING.md:146-150`). The JSON files do not replace the donor's built-in TypeScript packs by themselves (`PACK-ADAPTATIONS.md:17`).
- **Separate graphs.** All packs installed in one tenant share one graph; they are told apart only by the predicate prefix. A physically separate entity graph is a separate tenant database (`data-model.md:60-67`). Whether Matt's "separate… different domains" means a prefix or a database is decision D3.
- A pack's indexer can be `virtual` (rides the one shared extraction call), `dedicated` (its own extraction run and model) or `external` (an outside worker submits results) (`domain-packs.md:247-285`). `external` is the seam for the existing parsers (section 4).

## 4. The Go engine against the Brain: where each piece of custom logic goes

Matt, 14:56: the Brain takes over the engine's job, and the custom logic has to make it in, "likely mostly as custom domain packs, or by modifying the existing Brain packs."

**Finding that shapes the table:** a pack holds vocabulary, extractor guidance, examples and tests. It cannot hold a parser or a file reader (`inite-brain/docs/domain-packs.md:75-106`; "A connector is platform code: a pack may only name it", `inite-brain/docs/source-plane.md:859-861`). Format parsing stays as code. What moves into packs is the meaning: predicates, rules, roles, examples.

Homes: **(a)** the Brain already does it; **(b)** a new pack; **(c)** a change to an existing pack; **(d)** stays as code, run as a Temporal Activity that feeds the Brain.

Depth: one line per engine package, from its doc comment and the worker's registration list (`profferworker/worker.go:230-377`; the list was cut there). Internals were not read. Paths are under `modules/Probata/probata/modules/engine/` unless fuller.

### Parsers and readers

| Custom logic | What it does | Home | Why |
|---|---|---|---|
| `packageprocess/routes.go:89-121` | The one table that routes a file to a parser by detected format | (d) | Routing bytes to code. Without it the Brain gets nothing |
| `packageprocess/detect.go:60-128` | Decides format from leading bytes, never the name; refuses the SBV route for non-human sources | (d) | Same |
| SBV fork `pkg/parseonly/parseonly.go:168-205`; `internal/sms_xml_importer.go`, `messaging_html_importers.go`, `messaging_txt_importers.go`, `messaging_csv_importer.go`, `google_voice_html_importer.go`, `google_chat_importer.go`, `facebook_json_importer.go`, `chatgpt_json_importer.go`, `email_importers.go`, `ndjson_importer.go` | Lossless message parsing: sender, recipients with roles, time, content, attachments, raw record bytes | (d), feeding `chat_memory` and `mail_memory` | Parsing. Only SMS XML has a streaming Activity today; the others are marked "needs a parser" (`routes.go:105-120`) |
| `superindex/sbv_context.go:131-176` | The SBV extract Activity: opens the pinned original, streams it, publishes records | (d), re-pointed | Today it publishes to `intake.context` through the Intake backend; it would post to the Brain instead |
| DuckDB templates `csv`, `ndjson`, `chatgpt_json_array`, `claude_ai_export_json`, `imessage_text`, `facebook_messenger_json`, `facebook_messenger_html`, `generic_html_document`, `plain_text_document` (`routes.go:91-99`; `cmd/duckdb-elt-templates/`, `dedicatedelt/`; Python `Intake/backend/src/casebible_index/investigation/duckdb_context.py`) | Structured extract of AI chats and tabular exports | (d), feeding `ai_chat`, `chat_memory`, `file_memory` | Parsing |
| `humancontext/`, `aicontextsource/`, `sourcepreview/`, `xmlsourceframes/`, `sourceformat/`, `sourceintegrity/`, `sourceidentity/` | Human-message bundles; AI context bundles; bounded raw previews; XML element spans; format identification; byte coverage; upload identity | (d) | Reading and measuring source bytes. `sourcepreview` is an existing "preview a step" for raw sources |
| `parser/`, `normalize/`, `toolgateway/`, `atomictool/`; Python `modules/Probata/probata/server/tools/` (`parsers/`, `extractors/`, `chunking/`, `repair/`, `ingest/`) | The boundary to the Python parser and extractor tools named in `DONORS.md` "Parsing" | (d) | Their text output is what gets posted to the Brain |
| `chunk/`, `activities/` (51 files), `embedding/` | Deterministic chunking; embedding for pre-intake search | (a) for parsed text (the Brain chunks and embeds what it stores, `inite-brain/docs/document-pipeline.md:44-46`); (d) for `propria.index` | Vectors over raw files are not the Brain's job |
| `cfjobs/`, `objectstores/`, `acquisition/`, `placement/`, `placementio/`, `sourceplacementconfig/`, `unitcontainers/`; `superindex` `ContainerWorkflow`, `ContainerPlacementWorkflow`, `ContainerAcceptWorkflow`, `ContainerAcceptV2Workflow`, `IntakeUnitWorkflow` (`worker.go:285-292`) | Bulk reads, object stores, placement and moves, the old container workflows | (d), outside the Brain | Container Studio's engine (PLAN-v2 WP 4.1). Container Studio's own membership API (section 1, row 7a) already covers create, package and reassign |

### Proffer (the engine's Temporal workflow; broken since `fct` was dropped, not being repointed)

| Workflow or Activity (`profferworker/worker.go` line) | What it does | Home |
|---|---|---|
| `ProfferWorkflow` (`:244`), with preview, repair and handler-selection decisions as signals (`proffer/workflow.go:999-1114`) | The single import workflow: preview, a person's decision, parse, commit | (d) for the pattern: its signal waits are the existing human-in-the-loop mechanism to reuse (decision D4). Its evidence-style stages are not reused |
| `PackageProcessWorkflow`, `MemberExtractWorkflow` (`packageprocess/workflow.go:72,235`; step signal `:133`) | Process one package, member by member | (d): this is the workflow that would call the Brain |
| `DocumentContextResumeWorkflow` (`:245`), `AIContentResumeWorkflow` (`:256`), `ContextGraphWorkflow` (`:258`), `BatchWorkflow` (`:261`), `NativeChatGPTExportWorkflow` (`:286`), `SynapseContextWorkflow` (`:284`) | Context import for documents and AI chats; batch runs; ChatGPT export; Synapse extraction | (a) for store-and-extract once the parsers post to the Brain; the parsing step stays (d) |
| `ConversationChunksBackfillWorkflow`, `…RemovalWorkflow` (`:276-277`) | Chunk AI conversations | (a): the Brain chunks stored documents |
| `MessageDedupeWorkflow` (`:280`) | Remove same-device duplicate messages | (d); the Brain dedupes whole documents by hash only (`0048:55`) |
| `CallLogBackfillWorkflow` (`:270`) | Call-log records | **No clear home.** No call-log parser route (`routes.go:105`) and no pack for calls |
| `SourceIntegrityWorkflow` (`:273`), `sourcepreview.Workflow` (`:230`), `PreviewAdmissionRepairWorkflow` (`:239`), `RepairPlanWorkflow` (`:297`) | Byte coverage; raw preview; repair | (d): before the Brain |
| `ContactsImportWorkflow` (`:329`) | Import contacts | (d) for the import; (a) entity merge by `identity_of` (`inite-brain/docs/api.md:44`) |
| `approvedgraphprojectionflow`, `approvedaigraphprojectionflow`, `approvedgraphqueryflow`, `approvedwalkflow` (`approved_graph.go:108-114`, `approved_ai_graph.go:38-39`) | Project reviewed candidates into a graph; query it; compare as-lived with hindsight | (a) for candidate → commit → graph. `approvedwalkflow` is **not carried over as a workflow, because the Brain already covers it**. Matt, 2026-11-09 19:03-19:05: as-lived against hindsight exists only as a query, and that kind of logic is already written into the Brain, which is why the Brain is being used. The Brain is bitemporal (its own `AGENTS.md`: "a bitemporal, per-tenant knowledge-graph memory service"), so the comparison is a query over its two clocks (search with `knownAt`), run later at the analysis stage; nothing is built for it now. This is also the standing rule in `modules/Probata/probata/AGENTS.md` ("The horizon-delta analysis agent — downstream, and NOT an intake input"): intake owes it the dates on each record and nothing more. |
| `nativeextraction.Workflow` (`native_extraction.go:85`), `stage_ai_candidate_bundle` (`:267`), `extraction` flows (`extraction.go:29`) | Extraction runs and staged candidate bundles | (a): the Brain's indexer runs and `candidate` table |
| `superindex.CycleWorkflow` (`:281`), `PrepareUnitWorkspaceWorkflow` (`:283`) | The Superindex indexing cycle | (d): feeds `propria.index`, not the Brain |
| `SelectParser`, `ExecuteParser`, `RunFlow` (`:304-319`), handler selection (`:313-316`) | n8n transport and parser choice | (d) |
| Toolkit and AI work-product workflows (`:335-377`) | Legal toolkit library and created-work placement | (d): not parsing of case data |

### Rules and vocabularies (what packs can carry)

| Custom logic | What it does | Home | Note |
|---|---|---|---|
| Graph vocabulary: 37 families, 432 predicates (`docs/planning/workbench-rebuild-20261018/references/graph-vocabulary.md`; counts from `CHOSEN-BRAIN-AUDIT.md:54`, file not opened) | The project's own predicate names | (c), partly done: 314 predicates are in the seven packs, 287 mapped from families (`inite-brain/propria/PACK-ADAPTATIONS.md:15`) | **Roughly 118 predicates and the families not chosen have no pack.** Which ones was not listed here |
| `extraction/` (`entities`, `events`, `model`, `flow`, `service`) | Entity and event extraction rules | (a) for the mechanics; (c) the rules become guidance and examples in `chat_memory`, `relationship`, `legal` | Rules not read; whoever ports them diffs them against each pack's `extractionProfile` |
| `disclosure/` | "The ONE disclosure-tier rule": contemporaneous, hindsight, discovered | **The Brain's second clock** | Matt, 19:07: when a thing became known and when it was discovered are the same thing. The Brain already stores when a fact was true and when it became known, so no separate tier field or pack is needed; contemporaneous, hindsight and discovered are read off those two clocks by a query. |
| `firstparty/`, `contextthread/` | First-party import planning; what a first-party thread is | (c) `chat_memory` guidance for the meaning; (d) for the import plan | First, second and third party (ADR-0101) has to reach the pack's speaker and role guidance |
| `contacts/`, `caseidentity/` | Who is who, with the owner's edits | (a) in part (entity resolution, merges); (d) for the edits | **Collides with redaction (S13):** identity by phone number cannot work while numbers are masked |
| `nativereview/`, `contextreview/`, `collectionreview/`, `proposal/` | Review enrolment, append-only review records, frozen pre-commit proposals | (a) in shape, but the Brain commits automatically (S14) | Needs the hold patch to keep review before commit |
| `discovery/`, `discoveryflow/`, `investigation/`; Python `investigation/synapse.py`, `taro.py`, `brain.py` | Optional analysis; Synapse; Taro; three hand-ported Brain functions | Synapse and Taro are separate donors, (d). `Intake/backend/src/casebible_index/investigation/brain.py:19-89` becomes redundant once the real Brain runs | — |
| `fidelity/` | A digest proving a derived result matches its source | **No clear home** | Nearest is the Brain's re-grounding of candidates against source text |
| `stagegraph/`, `temporal/`, `runtimeapi/` (51 files), `postgres/` (83 files) | Stage graph, n8n transport, HTTP surface, PostgreSQL journaling | (d) | Orchestration and journaling |

### The seam (how the code feeds the Brain)

- **A (default). Outside worker, pushed by Temporal.** A Temporal Activity runs the existing parser on one package, posts each thread or conversation with `POST /v1/ingest/document` (IDs in `meta`), and, where the parser already knows the facts exactly (sender, recipients, times, attachments), submits them with `POST /v1/documents/:id/candidates` under a pack whose indexer is `external` (`inite-brain/docs/domain-packs.md:279-285`, `docs/api.md:76,87-91`). The Brain's extractor adds the rest. Nothing changes inside the Brain except the two patches (redaction, hold).
- **B. A Propria connector inside the fork.** New TypeScript implementing the Brain's connector interface (`inite-brain/docs/source-plane.md:831-846`). The Brain then pulls. It is new code in a second language, the source plane is off by default (`inite-brain/docs/operations.md:139`), and the Brain's scheduler would drive the work instead of Temporal.
- **C. Text only.** Post parsed text and let the Brain's extractor do everything. Least code, but what the parsers recover exactly is re-guessed by a model.

## 5. Conflicts and decisions for Matt

| # | Decision | Options | Default |
|---|---|---|---|
| D1 | Where parsed records and derived knowledge live | A: the Brain's tenant database; `propria.platform` keeps containers, membership and catalog entries. B: `propria.platform.derived`, with the Brain changed to write there (large code change). C: both, with a copy step | **A** |
| D2 | Where normalized messages live (Messages and Context cards) | A: a platform table written by the existing parsers; the Brain gets the same text for knowledge. B: the Brain's `episode` table, extended for attachments and recipients | **A** |
| D3 | What "separate… different domains" means | A: one tenant, packs separated by prefix, one connected graph. B: a tenant database per domain, no links across | **A** |
| D4 | Who orchestrates | **Settled, not a decision: Temporal wraps everything.** Matt, 2026-11-09 19:11: every step is restartable, tracked and traced under Temporal. This was already the standing rule (`modules/Probata/probata/AGENTS.md`, "ATOMICITY — every unit must be assignable to a Temporal Activity", 2026-09-02; root `AGENTS.md`: the engine orchestrates ingestion through Temporal Activities) and his 14:57 "incorporate Temporal". **The Brain's workers are wrapped in Temporal, not turned off (Matt, 19:12).** Turning them off was this receipt's default A and was never his decision. The Brain's job system can be wrapped as it stands (`inite-brain/docs/api.md:260-285`): a Temporal Activity starts a Brain job over HTTP, waits on its `job_run` row (`GET /v1/admin/jobs/:runId`, or the live stream `GET /v1/admin/jobs/stream`) and cancels through `POST /v1/admin/jobs/:runId/cancel`. Not yet read: the worker code in `src/jobs/`, whether every kick returns a run id (the dreams kick does not), how the Brain's own retries and its cron schedule behave once Temporal is the one starting work. | **Temporal wraps the Brain's workers (settled). Order (Matt, 19:21): not a blocker; the steps are built first and wrapped in Temporal afterwards.** |
| D5 | The engine-to-Brain seam | A: outside worker pushed by Temporal. B: connector in the fork. C: text only | **A** |
| D6 | Redaction | Add one setting to the fork that turns the masking off | **Yes**; the no-redaction rule requires it |
| D7 | Review before commit | A: a hold setting so nothing commits until approved. B: commit, then correct with retract | **A** |
| D8 | Brain databases | Start fresh inside `propria`, or move the ones in `analysis` | **Start fresh**; they hold nothing |
| D9 | SurrealFS and the Brain's files | Which database | `propria.platform` |
| D10 | The catalog's home | **Already answered by a test this receipt missed.** Delta tables work on B2 with one writer per table: `deltalake` 0.22.3 with unsafe rename wrote a table, appended to it and read it back, and Unity 0.7.0 registered it as an external Delta table (`docs/receipts/2026-11-09-unity-b2-managed-storage.md`, 2026-11-09 14:40). Newer `deltalake` releases fail with B2's 501. So the catalog tables can be Delta on B2 as Matt decided at 10:52, written by one pinned writer. Not yet repeated on the real Unity deployment (the test registered on the old trial install, same version). | **Delta on B2, one writer, `deltalake` 0.22.3** |
| D11 | Rules with no home: fidelity digest, call logs, about 118 unmapped predicates. Not on this list: the disclosure tier (the Brain's second clock; Matt, 19:07) and as-lived against hindsight (a later Brain query; Matt, 19:03-19:05) | A: a small custom pack for the vocabulary parts, the rest stays code. B: leave all as code for now | **A** |
| D12 | Packs for geo, call logs, media, court documents | Nothing found saying these were discussed as packs | Matt names the list |

## 6. What must be true before building starts

- [ ] Matt has ruled on D1, D2, D4, D5, D6, D7 and D10.
- [ ] `PLAN-v2.md` §1 and §4 are corrected: no managed volumes, catalog `casevault.placement`, where membership lives, where `derived` lives.
- [ ] `workspace-system/04` line 55, `09` line 31, `DONORS.md` lines 23-24 and its Knowledge row are corrected.
- [ ] The catalog has a home and a file-name lookup works against it (the top of the Sources card).
- [ ] Container Studio's membership API has run live once on a test container and is wired into the Sources card; its settings point at `propria.platform`.
- [ ] The Brain's three database settings point into `propria`; `brain_runtime_bootstrap.py` no longer hard-codes `analysis`.
- [ ] The redaction switch exists and a stored phone number reads back unmasked.
- [ ] The hold-before-commit switch exists, or Matt chose D7 B.
- [ ] The Brain starts and stays within memory; the cause of the 11-05 stop is known.
- [ ] All 18 model settings point at the LiteLLM proxy; no paid default is left.
- [ ] The seven packs are installed and read back with versions and checksums; each pack's own test run passes.
- [ ] The Brain's file storage points at a home that exists in the layout.
- [ ] Search by container or package is confirmed in the Brain, or the filter is added.
- [ ] Whether one query can span `propria.index` and `propria.platform` on SurrealDB 3.3.4 is tested.
- [ ] `package_process.py:171-178` and `:394-403` no longer refuse containers that were not moved (`docs/receipts/2026-11-09-engine-work-step-findings.md`).
- [ ] The Platform API wraps the Brain calls the UI needs (S15).
- [ ] One test container goes through end to end and is purged.

None of these was checked live in R1.

## 7. Things in this receipt that are mine, not Matt's

- Every "Default" in sections 2, 4 and 5, including D10 A.
- The four ID keys in `meta` (S4).
- A small custom pack for the unmapped vocabulary (D11). The disclosure tier needs none: it is the Brain's second clock.
- Reading "separate… different domains" as prefix against database (D3).
- SurrealFS in `propria.platform` (D9); "start fresh" for the Brain databases (D8).
- The (a) to (d) placement of each engine package and workflow; it rests on package comments and registration names, not on the code inside.
