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
| 7 | Container Studio `cs_*` (11 tables; live in `container_studio.workspace`, 175,775 rows) | `propria.platform` | Aligned by a setting: `CS_DB_NAMESPACE`, `CS_DB_DATABASE` (`propria_containerkit/workspace.py:130-131`). The rows are mostly the 60 demo containers (PLAN-v2 WP 5.2); move or purge is Matt's call. |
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
| Sources | Containers, packages, membership, file tree | Unity + `propria.platform` (`cs_*`) | Aligned; live per the orchestrator. |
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
