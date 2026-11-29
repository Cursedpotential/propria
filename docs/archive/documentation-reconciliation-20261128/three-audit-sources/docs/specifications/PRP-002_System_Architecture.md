# PRP-002 — System architecture & component boundaries

**Status:** working specification baseline · 2026-11-27 owner-directed restructuring · [navigation](00_START_HERE.md). Approved owner decisions govern; proposed details remain TARGET/TBD. Final owner review remains open.

## 1. Architecture in one view

**Functional target:** external holdings → adopted platform index → selected source processing / Brain context extraction → reviewed Analysis records → future Evidence layer. Shared Reference data serves the applicable components. PostgreSQL journals application processing state; Temporal owns execution history. See PRP-003 §4.

**OWNER / RECOVERED — November 27 (R10 D01–D20, E15):** one Holdings container hosts the shared API/MCP, DuckDB/DuckLake external inventory, Tantivy lexical projection, embedded SurrealKV relationship projection and bounded indexing/reconciliation workers. Reuse existing ContextForge for its MCP exposure and existing PostgreSQL for DuckLake metadata and durable Holdings operational state. Temporal remains workflow execution authority. The platform targets one SurrealDB 4 instance for ingested full-text, vectors, graph, identity, membership and suitable relational data after verified consolidation. No duplicate ingested Tantivy index without demonstrated benefit. DuckLake replaces Unity/Delta after verified migration; do not revive SuperIndex. DuckDB remains the analytical engine and adapter, not a competing catalog. Verify existing ELT consumers before absorbing or replacing their service.

The diagram is a functional target, not a deployment diagram or proof of service topology. Component ownership must be reconciled with actual monorepo modules and active services. Do not equate logical responsibilities with one independently deployed service each.

## 2. Responsibility boundaries

| Component | Responsibility | Explicit non-scope | Status |
|---|---|---|---|
| Inventory | Enumerate physical source occurrences, locations and available attributes across providers | Does not establish package adoption or destroy structure | TARGET |
| Catalog (DuckLake) | External corpus inventory, source occurrences, content identity, locators, quality observations, duplicate/recovery candidates, migration receipts; transactional table history | Not the owner of logical package adoption, entity registry or evidence decisions | OWNER target; implementation TBD |
| Tantivy | Search projection over unique external content with stable IDs and source coordinates | Not a catalog, ingestion engine, vector store or evidence verifier | OWNER target |
| Embedded SurrealKV | Rebuildable external structural relationship projection and traversal within Holdings | Not a second inventory authority or standalone SurrealDB service | OWNER / RECOVERED target; schema TBD |
| SurrealDB | One standalone v4 target for adopted-source index, shared Reference knowledge, Brain context and Analysis data, graph/native full-text/vector indexes | No authoritative application processing-state journal, external inventory duplicate or implicit retirement of shared-agent memory | OWNER / RECOVERED; physical cutover unverified |
| PostgreSQL | Operational processing state, application checkpoints and receipts, DuckLake metadata and Holdings operational state | Not canonical case knowledge or identity registry; not a competing Temporal execution history | OWNER — KNOW-14; exact table allocation TASK-15 |
| Holdings | One replaceable container hosting discovery API/MCP, catalog access, indexing, lexical/graph projections and bounded workers; existing ContextForge exposure | No revived SuperIndex, no second per-app discovery engine or ingestion authority | OWNER / RECOVERED; D07–D09 |
| Container Studio | Candidate detection, structural inspection, container/package adoption, membership, approved placement and lifecycle coordination | Not an object store, database, parser or second search engine | OWNER / RECOVERED |
| Intake / retained source processing | Version-pinned readers/generations, package processing, native adapters and workspace interfaces; relevant RAGFlow processing/retrieval through the shared Platform API and workflow | No independent external organizer/catalog, placement authority, duplicate workflow or evidence admission gate | OWNER / RECOVERED; exact interfaces and live acceptance remain in owning tasks |
| Go engine / Temporal | One coordinated durable orchestration path; Go invokes/wraps appropriate Python operations, execution history, scheduling, retries and workflow transitions | Does not mint competing identities or bypass workflow via manual steps | RECOVERED |
| Processing / ELT | Source-specific parsing, extraction, normalization and typed derivation after selection/adoption | Does not alter originals, invent unrelated schemas or conflate evidence with context | RECOVERED |
| DuckDB | Catalog adapter, supported cross-source analytical reads, extraction/ELT, validation and reconciliation | Not another independently authoritative catalog | OWNER |
| Brain | AI-chat extraction, native pack routing, held candidates and native matching/reconciliation | Not the Analysis authority or forensic-analysis engine; no compulsory messaging stage; no separate canonical identity registry | RECOVERED |
| Analysis / intermediate intelligence | Publish reviewed typed knowledge and source-backed relationships; serve graph, claims, timelines and living work products | Does not turn an extraction into evidence or silently resolve native Brain conflicts; downstream forensic analysis functions remain to be designed | RECOVERED / TARGET |
| Workbench / SBV | Actual source discovery, preview, selection, workflow review and usable messages/records/results | No dummy completion, superficial donor integration, unnecessary screens or gates | RECOVERED |
| Proffer | Existing workflow/functionality to be reconciled with one Go/Temporal engine | No parallel engine ownership | RECOVERED; exact boundary TBD |
| SurrealDB, SurrealFS, PG, Drive, B2 | Persistence/access boundaries defined in PRP-003 | Not interchangeable authorities | OWNER / TARGET |

**Namespace responsibility (owner clarification, November 27; KNOW-14):** `propria/platform` is the internal adopted-source index; `reference/case` is the shared reference-data and document knowledge base; Brain is the context layer; `analysis/main` stores selected messages and reviewed typed knowledge; Geo remains separate within the Analysis layer for now, with eventual integration deferred. Evidence is a separate future layer whose detailed design is not yet approved. These logical scopes are not instructions to create namespaces or move live data. Platform may expose status from PostgreSQL/Temporal without owning it. Keep durable analytical processing provenance attached to derived records, distinct from mutable operational state.

Other modules and actual deployment boundaries are deliberately not invented here. Root `AGENTS.md` routes existing modules under `modules/` (Probata, Consignatio, vestigia, Legal-desktop, family-court, tool-runner; plus actual existing modules/forks). Inspect current tree and subsystem docs before publishing the complete component map.

## 3. Container Studio functional decomposition

**OWNER / RECOVERED.** Container Studio is a control and lifecycle capability, not a separate storage service. The components below describe functional responsibilities, not a proposed proliferation of microservices.

| Function | Contract |
|---|---|
| Candidate discovery | Use the shared search/catalog and existing detectors to find possible source structures. A user can also select any permitted file or directory from search and manually assign a package type. |
| Detection and sniffing | Identify format, filenames and structural patterns. Propose whole-package boundaries. Carry bounded sniffing/metadata and completeness signals forward; do not prematurely parse, split, index message bodies, rename, move or extract. |
| Structural integrity | Recognize dependent resources, referenced members, multipart exports and nested atomic boundaries; detect missing members. Suppress redundant candidates when a selected higher-level boundary includes them. A provisional Takeout prevents unrelated recursive detectors until explicitly reclassified. |
| Container identity | Create the one stable container identity; later workflow consumes it rather than minting a second identity. Recover exact existing `ctr_` algorithm and uniqueness contract. |
| Package adoption | Container exists first; approved package membership, type and source metadata are recorded within it. Support detector and manual selection. Preserve original paths and filenames. |
| Membership / lifecycle | Manage acceptance, association, revisions, status, structural completeness and the relationship to catalog registrations. SurrealDB is the intended persistence for logical container and membership data; exact live schema is unverified. |
| Placement coordination | Approval to add/adopt the package starts its placement; use the existing Go/Temporal route to create the necessary package structure and move originals to the registered destination. No model independently decides locations. |
| Workspace association | Make originals, associated files, extracted resources, derived works and structured data discoverable under the same container identity. |
| Repair / reconciliation | Permit investigation of incomplete, fragmented or wrongly associated packages. A future repair/add-to-package UI may be needed; it is not a prerequisite for the present structural consolidation. |

Detection-stage boundary needs exact reconciliation: Nov 17 owner corrections explicitly distinguish light structural detection from later hashing/indexing after selection; Nov 21 byte-level sniffing and Nov 23 preview requirements require useful bounded inspection. Do not erase either requirement. Separate cheap candidate recognition and read-only preview/format metadata from post-adoption indexing, extraction and transformation. The independent external library reconciliation/indexing workflow may compute catalog hashes and bounded lexical representations without adopting packages. Container Studio detection itself must not trigger unsolicited ingestion, transformation, or message-body indexing. Scope of authorized external indexing by format, privacy, and package boundaries remains TBD-005.

## 4. End-to-end intended workflow

**RECOVERED.** User-facing progression: **Preview → Add to container (approved move) → Process → Review → Results**. Actual workflow may have source-specific review steps; keep the normal journey intuitive and short. Detailed investigation and richer metadata editing belong in dedicated workspaces, not redundant blocking steps in the processing flow.

1. Discover/search existing holdings across sources; present usable copies by default and permit specialized duplicate/damage discovery.
2. Inspect files, folders, proposed package contents, relevant metadata, date/participant/count information where supported; allow selection at a higher structural level. Select whole packages or create a manual one.
3. Create/resolve container, assign package type and membership, and adopt. One approval can include the container and applicable packages; do not insert redundant approvals. User approval of placement triggers the deterministic relocation in the durable workflow.
4. Create the required container/package directory and `.propria` metadata, perform the approved move, register and verify location. A mismatch at an existing destination is a discrepancy, not a silent overwrite. Preserve the package structure and filenames.
5. Queue selected/adopted material through the existing engine; processing does not start solely because a file was found or moved. A finished run leaves the queue automatically. Temporal must reflect actual transitions: failed activities cannot silently advance, and approved actions must not get lost between UI and workflow.
6. Select the appropriate processor or complementary processors by **package format and processing task**, not container type or extension alone. Use one shared format registry, consistent lowercase/type definitions where established, and carry identity, schema and provenance through every step. Different formats can coexist in one container. Use the existing executable format/alias registry as the leading reuse candidate, not the old `docs/canon/format-registry.yaml` draft as a parallel runtime authority. The fresh literal source comparison in PRP-005 §13.5 shows registry/Go parity for 30 entries, not full consumer or deployed parser completeness; preserve historical aliases and explicit needs-parser/deferred states. The owner’s November 28 direction retains Docling, NVIDIA Nemotron Parse, programmatic/native extraction, machine-learning methods and other useful processors according to their strengths. Benchmarks inform their roles rather than select one platform-wide winner. Exact routing, order, parallelism, result reconciliation and hosted/local choices remain open; see the [Intake processing contract](../../modules/Consignatio/Intake/docs/contracts/platform-interfaces.md#source-fidelity-and-complementary-processors).
7. Process and review as applicable. Source-specific routes may bypass irrelevant steps: selected human messaging uses native SBV-compatible parsing and selected-thread workflow, not mandatory Brain processing; AI chats follow their existing P1 metadata, P2 chunk-review and P3 candidate-review route. Do not add another approval or publish raw per-turn Analysis rows. Do not generalize a specific correction into a blanket bypass of required review.
8. Make usable results, source links, typed records and intermediate work products available. Formal evidence admission/promotion is distinct from context-first processing; do not resurrect the old custody/hash admission gate for context.

## 5. Shared search and catalog requirements

**RECOVERED.** Holdings implements one shared catalog-backed search interface for all platform callers. The historical Nov 16 design identifies filesystem, platform, analysis and evidence scopes. Scope semantics, available implementations and actual coverage must be verified rather than assumed. Search must be actionable: a user can select results, inspect their structure, assign package type and adopt them. Search should normally surface one good copy and exclude known unusable occurrences from primary Container Studio results while preserving specialized retrieval of duplicates and damaged files.

**OWNER.** Intake, search and catalog are unsatisfactory and must be specified before another implementation task. Unity retirement is now the owner direction: DuckLake replaces its catalog/table role; Tantivy is the external lexical projection; SurrealDB is the ingested search and graph layer. DuckDB is the catalog adapter; embedded SurrealKV serves external structural graph traversal from catalog-derived links. These engines sit inside the one Holdings runtime, not a new public search interface. Its associated MCP is served via existing ContextForge. No parallel orchestration or competing catalog is authorized. See PRP-003 and PRP-005 for transition gates.

## 6. Acceptance boundary

The intended workflow is not satisfied by isolated green endpoints or separate component demos. At minimum, an actual source must be found, previewed, adopted into a stable container, correctly moved as a structure, explicitly queued, processed by the appropriate route, and made usable with original-source references. See the acceptance matrix in PRP-005. R1–R6, E1–E8, E11, and local transcript anchors in [index](00_START_HERE.md).


## 7. Two search lanes and one discovery contract

| Lane | Query path | Result contract |
|---|---|---|
| External holdings | Holdings → DuckDB/DuckLake for metadata and hashes; Tantivy for content/phrase search; embedded SurrealKV for structural relationship traversal | Content or structural hit resolves to authoritative catalog occurrence(s), usable copy, historical locator, quality status and package context |
| Ingested knowledge | Holdings / Workbench → SurrealDB full-text, vector and graph queries as applicable | Typed record with container/package membership, exact source occurrence/version and source locator |
| Recovery | Holdings → DuckDB over DuckLake and retained historical observations | All relevant occurrences including bad, missing, alternate and uncertain copies, without claiming equivalence |

Search indexes are disposable/rebuildable projections, not authorities. Rank and deduplicate within each lane; do not directly compare incompatible lexical/vector scores. Enforce access constraints before returning content or locators. Use existing locator/identity contracts and test authorization, stale results and migration resolution. Existing code index consumers must also be preserved during Unity retirement; do not assign them an independent authoritative catalog.

## 8. Source-specific intelligence boundaries (reconciled continuation)

**RECOVERED** — November 26 Codex handoff, Engram `conv_hNvt1pdyuYHSAOUZdIZi3`, sequence 4; November 21 root directive and COVERAGE owner corrections. The boundaries below preserve source-specific distinctions; exact APIs and schema mappings remain subject to the governing originals.

| Route | Inputs and transition | Output / ownership | Explicit non-scope |
|---|---|---|---|
| AI conversation | Adopt original export; P1 metadata; Chonkie splits by subject; P2 approval of chunks; Brain-native relevance routing and extraction; P3 Keep, Modify to keep, Not now, Drop | Approved typed Analysis objects and links; preserve native pack ID/version, held candidates, exact anchors and review receipts | No per-message raw Analysis rows; no independently maintained Analysis domain field/list; psychological content falls under Personal history; no automatic promotion |
| Human messaging / SBV | Native parser and metadata/preview; owner selects whole conversation thread, not a whole backup by default | Intake retains processing data; only selected whole native thread crosses into Analysis, with raw and adjusted representations and exact source anchors | No mandatory Brain, per-message cryptographic digest, extra integrity gate or corpus-wide raw Analysis dump; lightweight record fingerprints may support the existing database dedup path (PRP-003 §14) |
| Messenger multipart | Original thread parts and media, native fields and precise source pin per part | Complete owner-selected thread and relevant records | Candidate schema and writer require separate verification; no DDL apply authorization |
| Identity and candidate matching | Reference alias/identifier registry first; native Brain matching and held conflict path for AI output | Owner-applied keep both / replace / append / add; exact native commit reference and grounded relation receipts; unmatched identifier remains unresolved | No second canonical registry or independent Analysis conflict algorithm; never infer handset ownership from number alone |
| Case intelligence | Typed source-grounded records, evidence-bearing relations, versioned observations and hypotheses, pinned knowledge snapshot | Six intermediate artifacts feeding eight living work products | Brain is extraction, not a replacement for multipass forensic analysis. Analysis functions remain design work; no assertion that all capability contracts are implemented |
| Evidence promotion | Explicitly selected context plus exact preserved source/version, independent verification and applicable custody/review | Verified evidence representation under existing evidence workflow | Neither indexing, extraction, review of relevance nor a P3 keep automatically makes evidence |

The first AI-chat approval governs the record-write boundary. Retained workflow/preview state is not blanket authorization to publish derived records. P3 candidate dispositions and Brain-native matching/conflict choices are different decisions; use the existing workflow, not an extra review screen. Reopen the original export/version at exact source span. Preserve all observed backup-side numbers as an array; a primary fallback is only for a missing native address, never an identity proof. SBV/Go owns routine SMS processing/summary/preview; retained DuckDB templates serve on-demand reads and fallback. Use exact existing format IDs, not new names.

### Observed module routing (not live service topology)

The root AGENTS at the inspected GitHub commit lists these actual module paths and responsibility summaries. These are routing anchors, not proof of all interfaces. Read scoped AGENTS before editing; the detailed boundaries remain TBD-008.

| Root module | Root-described ownership | Dependency/contract to reconcile |
|---|---|---|
| `modules/Probata/probata/` | Source processing, context and reviewed Analysis; Evidence design deferred | Go/Temporal/Proffer; Brain, SBV, Analysis, Workbench; exact source and evidence boundaries above |
| `modules/Consignatio/` | Vault, Studio adoption/placement and retained Intake processing/readers/workspace | [Source management](../../modules/Consignatio/docs/specifications/source-management.md), [Studio contract](../../modules/Consignatio/ContainerStudio/docs/contracts/adoption-and-placement.md), [Intake interfaces](../../modules/Consignatio/Intake/docs/contracts/platform-interfaces.md); Holdings discovery and locators |
| `modules/vestigia-geodata_processor/` | Location data and geo analysis | GPS timeline lane, source/time linkage; retain geo authority until migration separately verified |
| `modules/Legal-desktop/` | Advocatio, AI Legal Team | Consume governed case knowledge; exact API and review/export contracts TBD |
| `modules/family-court/` | FL-MCP workbench | Consume source-grounded legal/case outputs; exact interface TBD |
| `modules/tool-runner/` | Domain MCP tools | Shared configuration, authentication and scoped tool access; Logto lane separate |

[Root module routing](https://github.com/Cursedpotential/propria/blob/66d20159aa7ba7ac9de101f26480323139b82cd1/AGENTS.md) · [Original graph semantics](https://github.com/Cursedpotential/propria/blob/66d20159aa7ba7ac9de101f26480323139b82cd1/docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/Graph_Semantics.md) · [Coverage](https://github.com/Cursedpotential/propria/blob/66d20159aa7ba7ac9de101f26480323139b82cd1/docs/planning/intermediate-intelligence-20261113/COVERAGE.md). Existing `docs/blueprint/architecture.md`, `structure.md`, `features.md` are November 14 snapshots, not current authority. The historical Weaviate, broad Brain-consolidation and Keycloak diagrams must not override the current routes. The diagram set in this package is logical target only: [lifecycle](../blueprint/views.md#lifecycle), [authority](../blueprint/views.md#data-authority), [development/runtime boundary](../blueprint/views.md#developmentruntime-boundary). No new service, schema or endpoint is implied.

## 9. Module contracts and progressive discovery

Use the [specification index](00_START_HERE.md#module-routing) to find the actual owning module. Read its closest applicable AGENTS.md, then the local architecture, schema, interface or runbook relevant to your task. Do not import every module's documents. Historical component-specific observations and exact source anchors are preserved in [revision 6 §9](../archive/documentation-reconciliation-20261127/review-checkpoint-r6/PRP-002_System_Architecture.md) and the [reconciliation register](../archive/documentation-reconciliation-20261127/review-checkpoint-r6/PRP-005_Reconciliation_and_Compliance.md). Those observations are not a claim of deployed behavior. Each owner must verify current source, deployment and applicable tasks before refactor.
