# Propria reconciliation and donor routes — 30 October 2026

**The fresh Intake-to-Probata workflow is not verified live.** This is the source-backed reconciliation and continuation route, not a claim that all donors are audited or deployed. Preserve the implementation already recovered and finish its missing connections.

Byline: Codex, Documentation Writer, 2026-10-30. Consolidates coordinating-agent inspections, retained audit files, and current service readbacks. The coordinating agent owns Docstore publication, indexing, and memory readback receipts.

## Contents

- [Current delivery state](#current-delivery-state)
- [Owner decisions and unresolved boundaries](#owner-decisions-and-unresolved-boundaries)
- [One application: implementation route](#one-application-implementation-route)
- [All registered worktrees](#all-registered-worktrees)
- [Source-inspected donors](#source-inspected-donors)
- [Remaining donor coverage](#remaining-donor-coverage)
- [Agents and verification](#agents-and-verification)
- [Required next delivery](#required-next-delivery)
- [Inventory appendix](#inventory-appendix)

## Current delivery state

| Component | Verified checkpoint | What it establishes |
|---|---|---|
| Main | `410a3915fd613751ee7a7113b8b015a9e81d66d8` | Contains fresh context/API `a41de3f3a`, native import/reopening `aba98beab`, and original byte-range streaming `3c1e8e01e`. These are existing source implementations. |
| Workbench | Coolify `xjbuo6drbwjfby75lalk8bk7`, `6818b9dc3a626cdc4af57bd1ee6b984d7373c36f`, branch `codex/workspace-dashboard-20261029` | The new shell is deployed. Latest HTTPS `/workspace` returned 200; `/api/proffer/workspace/units` returned `{"detail":"Not Found"}`. The fresh unit API is not exposed there. |
| Superindex | Coolify `f12skzwshwp85b1k4lbgm0pp`, `76ae74eaa09c1785ad0f472ef6c23c01d58c3f3c`, branch `codex/pivot-surrealfs-runtime-20261028` | Production uses a retained runtime branch. Compare its complete dependency/configuration chain with main before changing it. |
| Older Surreal admin portal | Existing service `jxh28zhi8i1o94wcznpvhjbn`, image `surrealdb/surrealist:latest`; direct HTTP HTML title `Surrealist` | The portal remains the older application. It is not proof of Studio delivery. |
| Studio | Studio 1.11.0 package was installed in Kasm, but launch failed/exited and the owner rejected that desktop target | This was the wrong deployment scope, not successful delivery. The requested target is the existing server/Docker portal. Official FAQ says a self-host alternative is under development; no official Studio Docker image was established. Preserve the package pending owner-directed disposition; no portal replacement occurred. |
| Docstore | Earlier search HTTP 500; latest health and search succeeded without service repair | The earlier failure is real historical evidence, but does not describe the latest successful calls. This reconciliation was not yet found/published at that check. |
| End-to-end package | No verified new package → canonical B2 placement → categorized unit list → hosted Surreal derivatives → selected workspace readback | This is the missing user-facing delivery. Passing source tests do not establish it. |

The supposedly completed work is not all live because implementation, runtime branches, API exposure, and selected-unit wiring have not converged. A blind main redeploy would not resolve the missing upstream unit-list contract or retention behavior.

## Owner decisions and unresolved boundaries

- Preserve originals, sidecars, versions, package membership, provenance, and uncommitted work. Resume useful existing work; never reset, clean, stash, broadly stage, or replace entire old branches by assumption.
- A unit container is a **logical package boundary**, not a Docker container. Reuse the existing applications, workers, database servers, dev box, and checkout. No duplicate donor applications or new containers.
- Keep the original-file catalog active. It locates existing material and supports canonical placement; it is not the normalized application record model.
- Canonical originals belong in the B2 Case Vault. Verify all members, destination versions, and placement receipts. Extracting files and leaving them beside the old source is not successful placement.
- Intended derived works live directly in hosted SurrealDB and are accessible through SurrealFS as the same payload. Do not introduce an embedded production database or a second canonical derivative copy.
- Do not reintroduce Neo4j or Weaviate into the new route. Existing adapter logic and graph semantics can be adapted without restoring those stores.
- The owner initially required a fresh processing slate with references/settings retained, then tentatively reopened wording allowing PostgreSQL canonical application records and retention of processed outputs. **The affected record classes and retention boundary remain unresolved.** Catalog and accepted package membership must be distinguished from old normalized/processed outputs. This document authorizes no purge or retention migration.
- Agent-memory product redesign remains deferred. Saving this reconciliation to existing memory systems is documentation continuity, not a new memory integration project.
- Donors contribute functional internals to one cohesive application. No fabricated source results or placeholders. Minimal focused checks plus real deployed behavior are the acceptance method.

## One application: implementation route

| Stage | Reuse | Integration to finish |
|---|---|---|
| Discover one package | Active catalog, retained Xplorer/OpenList/native discovery | Select the complete package and provider version; retain category metadata and original references. |
| Mark as a unit | Existing placement and `unitcontainers` contracts | Persist complete membership, semantic domain, version identity, and status. |
| Canonical placement | Existing `OrdinarySourcePlacementWorkflow` | Resolve → copy each member → verify each member → finalize. Verify the actual Case Vault prefix and reopen the destination. |
| Categorized list | Existing placement service and Workbench unit boundary | Complete upstream list/persistence/filter contract, then bind new workspace selection to it. |
| Processing | Existing Go/Temporal context workflow and native parsers | Reconcile old retention activities with hosted Surreal normalized/derived output. Keep generation and source locators. |
| Database and filesystem view | Existing context store and SurrealFS modules | One canonical payload in hosted Surreal, exposed through SurrealFS; address concurrent publisher coordination. |
| Read source and results | Exact-version range streaming, SBV/native viewers, retained RAGFlow components | Selected unit drives metadata, provenance, native content, and derived chunks. |
| Investigate | Brain helpers, Taro navigation, useful Synapse internals | Bounded source/generation-scoped tools, existing Temporal Activities, attributed assertions. |
| Graph and timeline | Existing vocabulary, graph adapter semantics, Timesketch; Studio/Evidence.dev options | Actual renderer/API integration with source return, uncertainty, and existing selection. |

The uncertain donor name beginning with “AD” has not been reliably identified. Do not invent its identity or claim it creates units. Existing placement code can be reconciled while that identification remains open.

## All registered worktrees

The checkpoint contains **17 registered checkouts** and **18 additional retained directories**. Inventory is complete for that snapshot; semantic reconciliation is not. Full paths and dirty/commit details are in [WORKTREES.json](WORKTREES.json), [WORKTREE-PATCH-STATUS.json](WORKTREE-PATCH-STATUS.json), and [UNREGISTERED-DIRECTORIES.json](UNREGISTERED-DIRECTORIES.json). Paths below are relative to `E:/AI_Workspace/Projects/Propria`.

| Checkout | HEAD | Disposition |
|---|---|---|
| Main | `410a3915f` | Current recovered baseline; preserve dirty code/docs. |
| `.claude/worktrees/superindex-repair-7d4c2c` | `617959a07` | Clean ancestor already incorporated. |
| `_worktrees/consolidate-20261026` | `65bbdf75b` | Clean ancestor already incorporated. |
| `_worktrees/engram-memsearch-sync-20261028` | `6b5e93623` | Memory tooling lane; preserve, exclude from app refactor. |
| `_worktrees/homepage-services-20261029` | `23ee49904` | Portal lane; reconcile relevant routing only. |
| `_worktrees/intake-probata-integration-20261026` | `ee88374fd` | Retained native/workflow integration; compare endpoints. |
| `_worktrees/intake-superindex-boundary-20261027` | `a679c69aa` | Retained boundary changes; compare production runtime. |
| `_worktrees/pivot-h04-takeover-20261027` | `e66f83600` | Accepted placement reader and revision-bound original reopening. |
| `_worktrees/pivot-surrealfs-runtime-20261028` | `76ae74eaa` | Runtime, SDK/lock, API and configuration chain; current Superindex pin. |
| `_worktrees/propria-surrealfs-unit-projection-20261027` | `25fcda7c5` | Two dirty tracked files. Bridge already matches recovered main; preserve originals and reconcile tests/history. |
| `_worktrees/surreal-upgrade-20261028` | `c3e039465` | Retained hosted server upgrade/config work, separate from app migration. |
| `_worktrees/wb-activity-results-20261026` | `a8294d5c3` | Clean ancestor already incorporated. |
| `_worktrees/wb-contact-mapping-20261025` | `b079907e3` | Contact changes and retained artifacts; inspect useful deltas. |
| `_worktrees/wb-native-metadata-release-20261026` | `3844a968b` | Native metadata/release work; do not restart old harness work. |
| `_worktrees/wb-sbv-messaging-20261026` | `68e829f6d` | Brain/Taro, graph adapter, licenses, selected-version reader, SBV. |
| `_worktrees/wb-unit-workspace-20261028` | `e8f31f132` | Selected-unit composition, upload/preparation, reopen, SurrealFS caller, SBV. |
| `_worktrees/wb-workflow-contracts-continuation-20261023` | `dd18a59e8` | Native contracts and verification artifacts; reconcile useful source. |

The 18 unregistered directories include caches, transfers, tooling, and three Git pointers. Their presence is not deletion authority. Unique Git patch counts do not detect every manual recovery and are not a merge plan.

Retained changes that must not be rebuilt:

- `68e829f6d4c7a7c5c533d0120eeb7662586bcf12` is independently verified locally and on GitHub. Main already has recovered Brain/Taro files. The old graph adapter must not restore Neo4j storage.
- `4203a5fd1` and `64326b4f6` preserve selected-original-version and SBV bubble fixes. Keep the stronger reader when composing the new workspace.
- `e8f31f132`, `64e9a7e69`, `1a9e574a3`, `4bc702756`, `76b7a1a6a`, `75a4e2e70`, `4825ec1d2` cover workspace composition, SurrealFS linkage, preparation, upload scope, saved reopen, version selection, and cards.
- Runtime commits `381523204`, `8cf586d22`, `b27111c32`, `884a20809`, `a8115ea41` include SDK/lock, configuration, API mounting, preparation registration, and selection. Compare this complete chain before regenerating main dependencies.
- `modules/Probata/probata/modules/engine/unitcontainers/` exists. The SQL at `modules/Consignatio/casebible/tools/source_placement_unit_containers.sql` is a retained **draft: do not apply**; binding, JSON slice, and pin defects remain. Rejected adapters are preserved in the existing `to_be_deleted` path.
- `modules/Probata/probata/modules/workbench/api/app/runtime/workspace_units.py` exists, but upstream list integration and production API exposure are incomplete.

## Source-inspected donors

These are partial source audits. No row below means every feature, example, cookbook, plugin, or add-on has been reconciled.

### INITE Brain

Retained [pin 5ee96b159f31d3830187c4e784bc5acbe763ba17](https://github.com/inite-ai/inite-brain-service/tree/5ee96b159f31d3830187c4e784bc5acbe763ba17). Audit observed newer release `v2.6.0` and upstream `8fc353d6`; this is not automatic upgrade approval.

Local path: `modules/Consignatio/Intake/backend/src/casebible_index/investigation/brain.py`.

- **Reuse:** existing `select_fact_centric`, directly translated from donor global-budget fact selection, with retained license.
- **Adapt:** `visible_at`; local `validTo`, `known_at`, and `valid_at` are not a proven mapping to donor `validUntil`/`asOf`. Reconcile with the normalized fact producer.
- **Qualify:** `competing_assertions` groups already flagged records; it is not a contradiction detector or the complete governance engine.
- **Inspect further:** domain packs, source plane, bitemporal facts, scenes/beliefs, provenance, verification, UI, SDK/MCP, external indexer work identity/leases/candidate privileges/revalidation, and newer identity/retry/security behavior.
- **Do not import now:** separate Brain service/store or autonomous memory product.
- **Missing:** hosted data binding, source-generation API/UI connection, complete time/provenance contract, real runtime readback.

Primary references: [fact selection](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/search/internals/fact-centric.ts#L27), [temporal builder](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/search/internals/where-builder.ts#L72), [indexer protocol](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/docs/indexer-protocol.md).

### Taro

Retained [pin 5dbe31de0419aae2692bc4a447fde9b7b45a607c](https://github.com/j-d0g/taro/tree/5dbe31de0419aae2692bc4a447fde9b7b45a607c). Audit observed upstream `ec3c1ea818f1bf6d7de2e98bb206ec4f71a6a63f`.

Local path: `modules/Consignatio/Intake/backend/src/casebible_index/investigation/taro.py`, through normalized ContextStore and exact source/generation.

- **Reuse/adapt:** existing scoped inspection; donor reciprocal-rank fusion, stateless file-like tools, and event presentation are further candidates.
- **Map:** `ls`, `cat`, `grep`, `find`, and `tree` from demo/ecommerce records to Propria units, normalized records, membership, and locators.
- **Exclude:** root/localhost defaults, unauthenticated routes, mock fallback, automatic judge/memory writes, and process-memory checkpoint fallback.
- **Coverage limit:** inspected source has nine actual tools while demo prose claims thirteen. Local bounded inspection is not the full retrieval/agent/judge harness.
- **Contract issue:** local `inspect_generation` reduces records while `explicit_assertions` expects native assertion source spans. Preserve those fields before chaining them.
- **Missing:** tool/API registration, hosted authorization and reads, selected-unit UI, complete source metadata.

Primary reference: [file tools](https://github.com/j-d0g/taro/blob/5dbe31de0419aae2692bc4a447fde9b7b45a607c/taro-api/src/tools/fs_tools.py).

### SurrealFS

Retained [pin 0b031af1d26248117a9776d37e0702f33fb61684](https://github.com/surrealdb/surrealfs/tree/0b031af1d26248117a9776d37e0702f33fb61684). Audit observed upstream `1fce4753b55aee057adb2c44c72058269aeeb5f1`.

Local paths under `modules/Consignatio/Intake/backend/src/casebible_index/projections/`: `surrealfs_runtime.py`, `surrealfs_service.py`, `surrealfs_units.py`, `placement_unit_bridge.py`.

- **Reuse:** `SurrealFs` accepts a caller-owned authenticated `AsyncSurreal` connection. Hosted operation is supported; embedded production is unnecessary.
- **Storage:** file schema supports direct bytes/text, content type/hash, parent/path, symlink, timestamps, embedding, and indexes. Expose the canonical derived payload through this API rather than retaining a second copy.
- **Preserve originals:** B2 originals remain exact external references. Pointer manifests are not proof of normalized content persistence.
- **Concurrency gap:** current workspace lock is host/shared-volume based. Multiple servers require shared/database-scoped publication coordination.
- **Dependency gap:** retained donor needs Python 3.12+ and SDK `3.0.0b8`; main manifest/lock were inconsistent. Compare retained `381523204` before changing dependencies. The earlier lakehouse venv lacked SurrealFS and used SDK 2.0.0; that is not a production-container inventory.
- **UI:** donor React 19/Mantine/`@surrealdb/ui` browser is not a drop-in replacement for existing workspace chrome.
- **Add-ons still to review:** Raw JSON, PydanticAI, Hermes, MCP, Claude/plugin and browser examples. Memory plugins remain deferred.
- **Missing:** real derivative writer, same-payload filesystem readback, runtime installation/version proof, authorization/generation and multi-writer behavior.

Primary references: [requirements](https://github.com/surrealdb/surrealfs/blob/0b031af1d26248117a9776d37e0702f33fb61684/pyproject.toml), [file schema](https://github.com/surrealdb/surrealfs/blob/0b031af1d26248117a9776d37e0702f33fb61684/surrealfs/schema/file.surql). Current production context connection in `context/runtime.py` rejects non-server endpoint schemes and missing configuration; `mem://` was a test.

### Synapse

Retained [jawciu/synapse e0be1ca519c48cb294e6f62a4c11b69244d1c280](https://github.com/jawciu/synapse/tree/e0be1ca519c48cb294e6f62a4c11b69244d1c280).

The actual donor is a journaling/reflection application. `reflect/agent.py` stores reflections, extracts patterns, updates/queries graph data, generates insights and follow-ups. `graph_store.py` provides reflection/pattern/theme/entity upserts, semantic deduplication, and embedding/upsert work.

Reuse useful bounded extraction and source-supported graph mechanics inside existing Temporal Activities. Adapt the therapy/demo ontology and user scope to unit, source/version, generation, assertion, and source spans. Exclude therapy assumptions, default paid-model routing, automatic factual promotion, `MemorySaver`, and a standalone service. Real export fidelity, retries/idempotence, hosted writes, UI, and full examples/extensions remain unproved.

### RAGFlow and native viewers

Retained [infiniflow/ragflow bcbfc676f32168aa16ee9f25231231d31d70b69c](https://github.com/infiniflow/ragflow/tree/bcbfc676f32168aa16ee9f25231231d31d70b69c), Apache-2.0. Exact retained file hashes and adaptations are in `modules/Probata/probata/modules/workbench/web/src/platform-ui/donors/ragflow/UPSTREAM.json`.

Actual reused source includes text/Markdown previews, file decoding, dataflow chunk card, and chunker composition. Local adaptations use caller-owned Blob reads, literal text, existing tokens, exact package items, full locators/receipts, selected-chunk callbacks, and existing cursor paging. They do not import a dataset service, vector store, parser authority, or separate framework.

Continue by binding these components and existing SBV/native readers to actual selected units. The full donor feature set, examples, cookbooks, add-ons, and newer backend rewrite are not audited. A wholesale RAGFlow backend replacement is not an accepted decision.

### Placement and Temporal

`modules/Probata/probata/modules/engine/placement/workflow.go` already registers `OrdinarySourcePlacementWorkflow` with separately retried resolve/copy/verify/finalize Activities on the existing worker. Reuse it instead of another mover.

`modules/Probata/probata/modules/engine/proffer/context_first.go` already has prepare/extract/candidate/embed/publish/verify stages. Its finishing path still invokes `retain_ai_context_package_activity` and `catalog_ai_context_package_activity`; reconcile their older B2/PostgreSQL behavior with the intended derived storage. Existing workflow registration is not proof of the new storage contract.

### Graphs, Studio, Evidence.dev, and Timesketch

Preserve **37 graph families, 462 family entries, and 432 unique predicates** in the existing [vocabulary](https://github.com/Cursedpotential/propria/blob/main/docs/planning/workbench-rebuild-20261018/references/graph-vocabulary.md), [coverage](https://github.com/Cursedpotential/propria/blob/main/docs/planning/workbench-rebuild-20261018/GRAPH-FAMILY-COVERAGE.csv), and [lifecycle requirements](https://github.com/Cursedpotential/propria/blob/main/docs/planning/workbench-rebuild-20261018/EXTRACTION-GRAPH-AND-LIFECYCLE.md). Disputed links remain attributed/source-linked assertions. The retained projection adapter supports only six candidate families.

`GRAPH-ROUTING-AND-HINDSIGHT.md` has historical Neo4j/Weaviate routing. Preserve provenance, extraction-versus-curation, uncertainty, and source selection while reconciling storage with hosted Surreal. Do not invent another ontology.

Studio is the current product name; the [old repository](https://github.com/surrealdb/surrealist) identifies it as the successor. Existing portal, Kasm installation, hosted connection, and embedding are separate states. No graph embed is verified. Evidence.dev remains an option. Storybook is a component-development surface, not the graph engine. Preserve Timesketch's previously selected primary timeline role while checking its existing reader/projector/importer against the hosted Surreal path.

## Remaining donor coverage

See [SURREAL-TOOLS-AND-SKILLS-20261030.md](SURREAL-TOOLS-AND-SKILLS-20261030.md) for the parent's new candidate/skill review. The owner added [surreal-codegen](https://github.com/siteforge-io/surreal-codegen), [surrealdb-client-generator](https://github.com/sebastianwessel/surrealdb-client-generator), and the [LangChain loader link](https://python.langchain.com/docs/integrations/document_loaders/surrealdb). The first README describes a Rust TypeScript query generator, currently SCHEMAFULL; the second describes Zod/client generation with a running-server mode and a schema-file mode that creates a temporary Docker database. Compare them with SurrealKit rather than adopting overlapping generators. Do not run the temporary-container quickstart. **The supplied LangChain URL returned HTTP 404; current loader availability and implementation are not verified.**

Installed Surreal skills include official docs, CLI, JS/Python, SurrealQL/functions/performance, vector, SurrealFS, SurrealKit, sync, Surrealism, and agent-memory documentation. Skill installation is not software installation. The inspected SurrealFS and sync skills contain old snapshots; current pinned source and hosted owner decisions override stale embedded examples. Agent-memory design remains deferred.

| Capability | Retained donors and route | Audit remaining |
|---|---|---|
| Discovery/units | Catalog, B2, OpenList, Xplorer, existing placement | Complete-package selection, category/membership, canonical destination, uncertain “AD” identity. |
| Native reading | SBV, Messenger/Instagram candidates, AI/messaging parsers, chatminer, Docling, Unstructured, MarkItDown, html2text, BeautifulSoup/lxml | Native formats, attachments, source spans, exact original reopen and parser integration. |
| Extraction/chunks | Chonkie, Semantica, LangExtract, Retab, Extend, xberg; chunklet comparison | Actual existing tool registrations, cookbook/examples and demonstrated gaps before alternatives. |
| Tables/navigation | Existing TanStack/Glide, resizable panels, shadcn-compatible donors, Sanity/Directus references | Functional filters/selection/editors, no framework or store replacement by default. |
| Retrieval | CocoIndex, hosted Surreal indexes, Brain/Taro, RAGFlow inspection | Generation/source scope, original locators, query/index contracts. |
| Analytics/data tools | Dremio, DuckDB/Quack, Surqlize, surrealdb_extra | Actual retained implementation and interfaces. Preserve prior Dremio Spaces/folders/VDS; no invented Hive/Polaris prerequisite. |
| Visuals | Studio, Evidence.dev, Timesketch, Vestigia, chart/calendar candidates | Actual reusable renderer, source return, chronology, graph semantics and embedding. |
| Execution/models | Temporal, ContextForge, LiteLLM, existing authorized free routes | Current tool/auth/runtime registration. Historical Portkey row is not current gateway proof. |
| Remaining UI references | Animation/media/layout/calendar/example libraries | Retain every reference; adopt only for an actual feature gap, no fabricated live data. |

Exact repository identity remains unresolved for `morluto`, `Psst.js`, `Oculus II`, `goin18`, and `naufal`. Full features, cookbooks, sample apps, plugins/add-ons, dependencies, licensing, and code overlap remain required per donor. A prior target does not establish adoption.

## Agents and verification

Existing path was verified: Cursed-WS → Remote Desktop Commander → `C:/Users/matts/.codex/devbox-nim.ps1` → `ovh-files-ts` → existing Kasm. Codex 0.160.0 and OpenCode 1.18.34 were observed. No new environment, container, credential, or worktree was created.

- Initial read-only Kasm sessions failed shell isolation. Retried report-only tasks used the existing launcher option and real free OpenRouter routes.
- Super completed ten shell commands. Its report falsely claimed the inventory, unit-container files, and SQL draft were absent. Parent disproved those claims at the exact Kasm paths and matching main HEAD. Do not recreate those files. CLI counters: 252,746 input including 199,456 cached, 11,566 output; these are not billing/account balance.
- Ultra exceeded ten requested reads, reached 33 commands, and had no accepted final report. Parent stopped only its observed task-owned processes and preserved the relay.
- Native reviewers provided partial findings, but pending/absent state is not evidence of running workers.
- Next free tasks must have exact files/excerpts, narrow ownership, hard read/output limits, and independent checking of missing-path claims. Avoid unnecessary concurrency.

See [FREE-AGENT-REVIEW.md](FREE-AGENT-REVIEW.md). These audit tasks produced no new verified coding result. Historical test receipts belong to separate checkpoints and must not be summed or represented as current live acceptance.

## Required next delivery

1. Selectively reconcile retained source and complete runtime/dependency chains; preserve dirty originals.
2. Complete categorized unit persistence/list API using existing placement code. Correct the SQL draft and resolve catalog/membership versus normalized/derived storage classes before migration.
3. Place one complete real package in canonical B2 and verify destination versions, membership, receipt, and reopening.
4. Persist its derived content into hosted Surreal and read the same payload through SurrealFS; reconcile old retention activities and publisher coordination.
5. Expose the actual unit API and bind metadata, provenance, native content, and derivatives in the deployed new workspace.
6. Add scoped Brain/Taro/Synapse, graph/timeline, and visualization capabilities feature by feature; preserve the full donor inventory.
7. Resolve the requested server/Docker Studio portal route against actual upstream distribution. The rejected Kasm desktop attempt is not a substitute. Keep portal availability, hosted connection, and embedding checks separate.
8. Publish this handoff through normal Docstore sync/index, read back exact content, and verify memory-provider receipts. Local file existence is not publication.

Completing every UI reference audit is not a prerequisite for the first real package journey. Keeping the broader inventory visible and avoiding unsupported integration claims is required.

## Inventory appendix

The appendix preserves the **152-entry baseline** before the three new Surreal candidates. These are aliases, grouped references, infrastructure, and candidates, not 152 distinct apps or a claim that every historical donor has been recovered. Original source URLs, source-record references, dispositions, and queue labels remain in [INVENTORY.json](INVENTORY.json), now expanded by the coordinator to 155 entries. Assignment labels are historical and do not prove agents are running.

| ID | Donor / retained reference | Retained target; full audit pending |
|---|---|---|
| legacy-001 | speedyk-005/chunklet-py | R1 only if measured chunking gap; no competing chunker by default |
| legacy-002 | KaifAhmad1/RAGHub | No added graph store or code-index dependency for case intake |
| legacy-003 | vitali87/code-graph-rag | No added graph store or code-index dependency for case intake |
| legacy-004 | morluto | Identify exact repository before fit/license review |
| legacy-005 | kuzudb/kuzu | No added graph store or code-index dependency for case intake |
| legacy-006 | xberg-io/xberg | R4 document/image/table extraction, bounded Temporal tool |
| legacy-007 | Weavit UI | R1 context retrieval inspection; R5 list/filter patterns; no new backend |
| legacy-008 | MrPeker/turbopuffer-gui | R1 context retrieval inspection; R5 list/filter patterns; no new backend |
| legacy-009 | facebook-messenger-json-viewer topic | R4 Messenger native archive viewing; use existing parser/backend; omit deletion tools |
| legacy-010 | serogee/FB-Messages-Archive-Explorer | R4 Messenger native archive viewing; use existing parser/backend; omit deletion tools |
| legacy-011 | AminaEmenena/data-extractor | R1 Gemini native decoder coverage and full-work fidelity against existing parser |
| legacy-012 | cifuentesedw/instagram_json_parser | R4 Instagram native viewer/parser and attachment fidelity |
| legacy-013 | shadcn/ui Charts | R1/R2/R4 drawers, sidebar, forms, tabs, status and typed bulk edits; preserve tokens and grids |
| legacy-014 | Origin UI → COSS | R1/R2/R4 drawers, sidebar, forms, tabs, status and typed bulk edits; preserve tokens and grids |
| legacy-015 | ReUI | R1/R2/R4 drawers, sidebar, forms, tabs, status and typed bulk edits; preserve tokens and grids |
| legacy-016 | Shadcnblocks | R1/R2/R4 drawers, sidebar, forms, tabs, status and typed bulk edits; preserve tokens and grids |
| legacy-017 | shadcn.io | R1/R2/R4 drawers, sidebar, forms, tabs, status and typed bulk edits; preserve tokens and grids |
| legacy-018 | 21st.dev | R1/R2/R4 drawers, sidebar, forms, tabs, status and typed bulk edits; preserve tokens and grids |
| legacy-019 | Cult UI | Optional source-linked query assistance after core review works |
| legacy-020 | Magic UI | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-021 | Aceternity UI | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-022 | Tailark | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-023 | Velora UI | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-024 | Skiper UI | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-025 | MynaUI | R1/R2/R4 drawers, sidebar, forms, tabs, status and typed bulk edits; preserve tokens and grids |
| legacy-026 | FusionCharts Suite | R5 relationship visualization or R6 coverage chart only if required; prefer existing integration, verify license |
| legacy-027 | D3.js | R5 bounded relationship renderer only if no usable existing graph component; retain source-linked API and accessible relationship list |
| legacy-028 | Chart.js | R5 relationship visualization or R6 coverage chart only if required; prefer existing integration, verify license |
| legacy-029 | Taucharts | R5 relationship visualization or R6 coverage chart only if required; prefer existing integration, verify license |
| legacy-030 | Two.js | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-031 | Psst.js | Identify exact repository before fit/license review |
| legacy-032 | Raphael.js | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-033 | Anime.js | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-034 | Recharts | R5 relationship visualization or R6 coverage chart only if required; prefer existing integration, verify license |
| legacy-035 | Trading Vue.js | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-036 | Highcharts | R5 relationship visualization or R6 coverage chart only if required; prefer existing integration, verify license |
| legacy-037 | Chartkick | R5 relationship visualization or R6 coverage chart only if required; prefer existing integration, verify license |
| legacy-038 | Pixi.js | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-039 | Three.js | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-040 | Zdog | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-041 | ApexCharts | R5 relationship visualization or R6 coverage chart only if required; prefer existing integration, verify license |
| legacy-042 | CanvasJS | Choose only against a named missing capability |
| legacy-043 | Container-Aware Plotly Chart | R5 relationship visualization or R6 coverage chart only if required; prefer existing integration, verify license |
| legacy-044 | Alpine.js and Tailwind Radial Chart | No decorative/3D/financial runtime added without a demonstrated task need |
| legacy-045 | Oculus II | Identify exact repository before fit/license review |
| legacy-046 | TimelineJS | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-047 | amCharts 5: SerpentineChart and CurveColumnSeries (owner 23:33 EDT) | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-048 | amcharts.js | R4/R5 or later surface; no blanket install |
| legacy-049 | apexcharts.js | R4/R5 or later surface; no blanket install |
| legacy-050 | chart.js | R4/R5 or later surface; no blanket install |
| legacy-051 | d3.js | R5 bounded relationship renderer only if no usable existing graph component; retain source-linked API and accessible relationship list |
| legacy-052 | alpine.js | R4/R5 or later surface; no blanket install |
| legacy-053 | tippy.js | R4/R5 or later surface; no blanket install |
| legacy-054 | swiper.js | R4/R5 or later surface; no blanket install |
| legacy-055 | fancybox.js | R4/R5 or later surface; no blanket install |
| legacy-056 | lightgallery.js | R4/R5 or later surface; no blanket install |
| legacy-057 | dragula.js | R4/R5 or later surface; no blanket install |
| legacy-058 | hammer.js | R4/R5 or later surface; no blanket install |
| legacy-059 | flip.js | R4/R5 or later surface; no blanket install |
| legacy-060 | lenis.js | R4/R5 or later surface; no blanket install |
| legacy-061 | anime.js | R4/R5 or later surface; no blanket install |
| legacy-062 | motion.js | R4/R5 or later surface; no blanket install |
| legacy-063 | lottie.js | R4/R5 or later surface; no blanket install |
| legacy-064 | polymorph.js | R4/R5 or later surface; no blanket install |
| legacy-065 | splitting.js | R4/R5 or later surface; no blanket install |
| legacy-066 | vfx.js | R4/R5 or later surface; no blanket install |
| legacy-067 | tsparticles.js | R4/R5 or later surface; no blanket install |
| legacy-068 | gsap.js | R4/R5 or later surface; no blanket install |
| legacy-069 | customease | R4/R5 or later surface; no blanket install |
| legacy-070 | draggable | R4/R5 or later surface; no blanket install |
| legacy-071 | drawSVGPlugin | R4/R5 or later surface; no blanket install |
| legacy-072 | observer | R4/R5 or later surface; no blanket install |
| legacy-073 | scrambleTextPlugin | R4/R5 or later surface; no blanket install |
| legacy-074 | scrollTrigger | R4/R5 or later surface; no blanket install |
| legacy-075 | splitText | R4/R5 or later surface; no blanket install |
| legacy-076 | tweenMax | R4/R5 or later surface; no blanket install |
| legacy-077 | date-fns.js | R4/R5 or later surface; no blanket install |
| legacy-078 | faker.js | Acceptance tests only; never fabricate canonical/source records |
| legacy-079 | rgba.js | R4/R5 or later surface; no blanket install |
| legacy-080 | leaflet.js | R4/R5 or later surface; no blanket install |
| legacy-081 | howler.js | R4/R5 or later surface; no blanket install |
| legacy-082 | model-viewer.js | R4/R5 or later surface; no blanket install |
| legacy-083 | three.js | R4/R5 or later surface; no blanket install |
| legacy-084 | three.js games | R4/R5 or later surface; no blanket install |
| legacy-085 | p5.js | R4/R5 or later surface; no blanket install |
| legacy-086 | zim.js | R4/R5 or later surface; no blanket install |
| legacy-087 | TodoMVC React example | R2 only where ordering improves work; keyboard alternative mandatory; recheck maintenance |
| legacy-088 | react-beautiful-dnd | Preserve owner reference; source list marks retired/archived; choose maintained compatible alternative after primary verification |
| legacy-089 | Pragmatic drag and drop | R2 only where ordering improves work; keyboard alternative mandatory; recheck maintenance |
| legacy-090 | @dnd-kit | R2 only where ordering improves work; keyboard alternative mandatory; recheck maintenance |
| legacy-091 | FullCalendar.js | Later ordinary calendar capability; independent from Modernize template and later temporal analysis |
| legacy-092 | Calendar.js (review) | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-093 | TOAST UI Calendar | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-094 | jsCalendar | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-095 | Event Calendar (vkurko) | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-096 | Caleandar | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-097 | Evo Calendar | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-098 | CalenStyle | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-099 | dhtmlxScheduler | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-100 | calendar-javascript-lib | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-101 | jquery-calendar-bs4 | No as-lived dependency here; select one compatible existing engine if ordinary date navigation needs it |
| legacy-102 | SBV / Cursedpotential/sbv-forensic | R4 SMS native viewer; attachments and original record navigation |
| legacy-103 | Glide Data Grid | R1/R2 collection and bulk-edit grid |
| legacy-104 | TanStack Table / Router / Query | R1/R2 selection, routing, caching and paged lists |
| legacy-105 | react-resizable-panels | R4 content-first desktop split panes |
| legacy-106 | RAGFlow | R1/R4 source, chunks, result inspection; no RAG runtime replacement |
| legacy-107 | Surrealist | R5 scoped record/graph viewing; ordinary product API remains governed |
| legacy-108 | react-calendar-timeline | Supporting chronological component reference only; Timesketch fork is primary P1 timeline application; no replacement or as-lived dependency |
| legacy-109 | vis-timeline | Supporting chronological component reference only; Timesketch fork is primary P1 timeline application; no replacement or as-lived dependency |
| legacy-110 | Timesketch | P1 R1/R4 automatically populated context timeline; existing membership/projector/importer; dense chronology; VIP account conflicts and relative times; source-linked bulk curation, Hindsight and Surreal selection |
| legacy-111 | Xplorer / xplorer-copilot | R2 folder/package navigation; browser-first release |
| legacy-112 | Sanity | R2 typed property and bulk correction patterns |
| legacy-113 | Directus | R2 field editing, scope and revision patterns |
| legacy-114 | TwelveLabs | R4 video inspection/extraction through Go/Temporal; no publishing here |
| legacy-115 | Docling | R4 documents/tables/OCR where supported |
| legacy-116 | Unstructured | R4 source-type extraction gaps |
| legacy-117 | html2text | R1/R4 readable derivatives with original spans retained |
| legacy-118 | MarkItDown | R4 readable document derivatives |
| legacy-119 | BeautifulSoup | R1/R4 HTML structure; no HTML flattening before provenance capture |
| legacy-120 | lxml | R1/R4 XML/HTML format adapters |
| legacy-121 | chatminer / existing AI and messaging parsers | R1 AI extraction and R4 source adapters; no human normalization of AI |
| legacy-122 | goin18 | R1/R4 documents.py and chunking.py POST /preview: non-persisting offset-bearing chunks; adapt existing preview boundary |
| legacy-123 | naufal | R1 Activity ingest progress strip; no source-code copy without a suitable verified license |
| legacy-124 | Modernize admin template (AdminMart) | No Bootstrap framework migration for this rebuild |
| legacy-125 | Semantica | R1/R4 preserve registered semantica entity/event pattern extractor and add retained-AI source adapter |
| legacy-126 | Google LangExtract | R1/R4 preserve registered langextract source-grounded entity/event extractor and add retained-AI source adapter |
| legacy-127 | regl-scatterplot | U09 synchronized visual embedding map, table/point and lasso selection, navigation and source return |
| jawciu/synapse | jawciu/synapse | adopt valuable internals as unified Propria modules; no automatic standalone donor service |
| inite-ai/inite-brain-service | inite-ai/inite-brain-service | adopt valuable internals as unified Propria modules; no automatic standalone donor service |
| j-d0g/taro | j-d0g/taro | adopt valuable internals as unified Propria modules; no automatic standalone donor service |
| surrealdb/surrealfs | surrealdb/surrealfs | adopt valuable internals as unified Propria modules; no automatic standalone donor service |
| later-SBV | SBV | Needs source reconciliation |
| later-Retab/Extend | Retab/Extend | Needs source reconciliation |
| later-document/media/geodata readers | document/media/geodata readers | Needs source reconciliation |
| later-Dremio | Dremio | Needs source reconciliation |
| later-standalone DuckDB/Quack | standalone DuckDB/Quack | Needs source reconciliation |
| later-CocoIndex | CocoIndex | Needs source reconciliation |
| later-B2/OpenList | B2/OpenList | Needs source reconciliation |
| later-Portkey | Portkey | Needs source reconciliation |
| reconciled-Surqlize | Surqlize | Capability and existing-code reconciliation |
| reconciled-surrealdb_extra | surrealdb_extra | Capability and existing-code reconciliation |
| reconciled-Vestigia | Vestigia | Capability and existing-code reconciliation |
| reconciled-Evidence.dev | Evidence.dev | Capability and existing-code reconciliation |
| reconciled-Chonkie | Chonkie | Capability and existing-code reconciliation |
| reconciled-Retab | Retab | Capability and existing-code reconciliation |
| reconciled-Extend | Extend | Capability and existing-code reconciliation |
| reconciled-OpenList | OpenList | Capability and existing-code reconciliation |
| reconciled-Backblaze B2 | Backblaze B2 | Capability and existing-code reconciliation |
| reconciled-SurrealDB Studio | SurrealDB Studio | Capability and existing-code reconciliation |
| reconciled-LiteLLM | LiteLLM | Capability and existing-code reconciliation |
| reconciled-ContextForge | ContextForge | Capability and existing-code reconciliation |
| reconciled-Temporal | Temporal | Capability and existing-code reconciliation |

Baseline appendix rows: **152**. Partial source inspections are described above; all other entries retain their prior targets without a claim of new inspection or adoption.
