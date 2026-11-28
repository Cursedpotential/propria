# Layer 3 — Features

> November 14, 2026 blueprint snapshot. For governing documents, see the [specification index](index.md).

**Mode**: hybrid (reverse for existing + forward for consolidation delta)  
**Provenance**: `docs/PROPRIA-PRODUCT-AND-ARCHITECTURE.md`, `docs/planning/workbench-rebuild-20261018/REBUILD-PLAN.md`, `docs/planning/intermediate-intelligence-20261113/PIPELINE.md`, `docs/planning/intermediate-intelligence-20261113/GAPS.md`, `docs/planning/workbench-rebuild-20261018/DONOR-ADOPTION.csv`, `docs/HANDOFF-2026-11-11-orchestrator.md`

---

## Feature Hierarchy

```mermaid
mindmap
  root((Propria Platform))
    Ingestion
      Source_Catalog
        File_System_Index[File System Index]
        Export_Package_Recognition[Export Package Recognition]
        Format_Detection[Format Detection]
      Processing_Pipeline
        SBV_SMS[SBV SMS Parser]
        DuckDB_ELT[DuckDB ELT - Text Extraction]
        Parser_Runtime[Parser Runtime - ChatGPT, Claude, Gemini, Docs]
        Entity_Extraction[Entity Extraction - LLM + Harvest]
        Chunking[Chunking - Chonkie + Source Coordinates]
      Context_Entry
        Weaviate_Context[Weaviate Context Search]
        SurrealDB_Intake[SurrealDB Intake Namespace]
        Search_API[Unified Search API]
    Consolidation
      Brain_Consolidation[INITE Brain - Consolidation Engine]
        Candidate_Gather[Gather: Intake + Platform + Brain Tenants]
        Candidate_Merge[Merge - Alias DSU + Supersedes + MAX Conf]
        Conflict_Resolution[Resolve - Fact Resolver + Bitemporal]
        HITL_Flags[HITL Flags - Confidence/Conflict Thresholds]
        Analysis_Write[Write to analysis Namespace]
      Analysis_Namespace[SurrealDB analysis Namespace]
        Unified_Entities[Merged Entities]
        Unified_Facts[Resolved Facts]
        Unified_Relations[Deduped Relations]
        HITL_Flags[HITL Flags for Review]
    Review
      Workbench[Workbench UI - General + Advanced]
        Source_Package_Card[Source Package Card]
        Extraction_Results[Extraction Results View]
        Bulk_Review[Bulk Review + Corrections]
        HITL_Review[HITL Review Queue]
        Provenance_View[Provenance + Source Spans]
      Legal_Workdesk[Legal Workdesk]
        Claims[Claims + Evidence]
        Drafts[Drafts + Review + Release]
        Chronology[Chronology + Timeline]
      Family_Court[Family Court Workbench]
        Case_Summary[Case Summary + Search]
        Graph[Graph + Timeline]
        Factors[Factor Map]
    Evidence
      Promotion[Evidence Promotion - Owner Directed]
        Custody[H1/H2/H3 Hashing]
        Packaging[LegalSourcePackage]
        Export[Court-Ready Export]
    Retrieval
      Unified_Search[Unified Search - analysis Namespace]
        Vector_Search[SurrealDB HNSW]
        BM25_Search[Full Text]
        Hybrid[Hybrid + Rerank]
      Graph_Traversal[Graph Traversal]
      Temporal_Query[Temporal/As-Lived Query]
      As_Lived_Analysis[As-Lived vs Hindsight]
```

---

## User Flows

### Flow 1: Ingestion → Consolidation → Review (Primary) — Unified API

```mermaid
sequenceDiagram
    participant User
    participant Intake as Intake Workstation
    participant UnifiedAPI as Unified API Layer
    participant Temporal as Temporal
    participant GoEngine as Go Engine
    participant Brain as Brain Consolidation
    participant Analysis as analysis Namespace
    participant Workbench as Workbench UI
    
    User->>Intake: Upload/Export Source Package
    Intake->>Intake: Catalog + Format Detection
    Intake->>UnifiedAPI: Submit Package (POST /api/packages)
    UnifiedAPI->>Temporal: Start ProfferWorkflow
    Temporal->>GoEngine: Parse (SBV/DuckDB/Parser)
    GoEngine->>GoEngine: Entity Extraction + Reconcile
    GoEngine->>GoEngine: Commit to intake + propria_platform
    UnifiedAPI->>Temporal: Trigger Consolidation
    Temporal->>Brain: consolidate_to_analysis(Matter, Case)
    Brain->>Brain: Gather + Merge + Resolve
    Brain->>Brain: Flag HITL Items
    Brain->>Analysis: Write Consolidated Records
    Analysis->>UnifiedAPI: Notify Context Ready (WebSocket)
    UnifiedAPI->>Workbench: Push Context Ready
    Workbench->>User: Show Context Cards + HITL Queue
    User->>Workbench: Review + Approve/Reject
    Workbench->>UnifiedAPI: Evidence Promotion Request
    UnifiedAPI->>Evidence: Owner-Directed Promotion
```

**Provenance**: `docs/planning/intermediate-intelligence-20261113/PIPELINE.md`, `docs/planning/workbench-rebuild-20261018/REBUILD-PLAN.md`, `docs/HANDOFF-2026-11-11-orchestrator.md`

---

### Flow 2: Human Messaging Ingestion (SBV) — Unified API

```mermaid
sequenceDiagram
    participant User
    participant Intake as Intake Workstation
    participant UnifiedAPI as Unified API Layer
    participant Temporal as Temporal
    participant GoEngine as Go Engine
    participant SBV as SBV Parser
    participant SurrealDB as SurrealDB (intake)
    
    User->>Intake: Upload SMS Backup XML
    Intake->>UnifiedAPI: Submit Package (POST /api/packages)
    UnifiedAPI->>Temporal: Start ProfferWorkflow
    Temporal->>GoEngine: Detect Format
    GoEngine->>SBV: Stream Parse SMS Backup
    SBV->>SBV: H1 Hash Raw Bytes
    SBV->>SBV: Parse Messages + Attachments
    SBV->>GoEngine: Raw Records + H1/H2/H3
    GoEngine->>GoEngine: Normalize + Chunk
    GoEngine->>SurrealDB: Write intake namespace
    SurrealDB->>UnifiedAPI: Notify Ready
    UnifiedAPI->>User: Push Context Ready (WebSocket)
    User->>User: Context Searchable
```

**Provenance**: `modules/Probata/probata/modules/forks/sbv/UPSTREAM.md`, `modules/Probata/probata/modules/engine/activities/elt_structured.go`, `docs/DONORS.md` (Messaging viewer surface)

---

### Flow 3: AI Chat Ingestion + Consolidation (Single-Use/Single-User) — Unified API

```mermaid
sequenceDiagram
    participant User
    participant Intake as Intake Workstation
    participant UnifiedAPI as Unified API Layer
    participant Temporal as Temporal
    participant GoEngine as Go Engine
    participant ParserRuntime as Parser Runtime
    participant Brain as Brain Consolidation (Single-Use)
    participant Analysis as analysis Namespace
    participant Workbench as Workbench UI
    
    User->>Intake: Upload ChatGPT/Claude/Gemini Export
    Intake->>UnifiedAPI: Submit Package (POST /api/packages)
    UnifiedAPI->>Temporal: Start ProfferWorkflow
    Temporal->>GoEngine: Detect Format
    GoEngine->>ParserRuntime: Parse Chat Export
    ParserRuntime->>GoEngine: Complete Conversations + Created Works
    GoEngine->>GoEngine: Entity Extraction (LLM + Harvest)
    GoEngine->>GoEngine: Reconcile Entities
    GoEngine->>GoEngine: Commit to intake + propria_platform
    UnifiedAPI->>Temporal: Trigger Consolidation (Single-Use)
    Temporal->>Brain: consolidate_to_analysis (Single-User)
    Brain->>Brain: Gather (intake + platform + brain tenants)
    Brain->>Brain: Merge (Alias DSU + Supersedes + MAX Conf)
    Brain->>Brain: Resolve (Fact Resolver + Bitemporal)
    Brain->>Brain: Flag HITL (Low Conf / Conflicts)
    Brain->>Analysis: Write Consolidated (Merged Entities + Facts + Relations)
    Analysis->>UnifiedAPI: Notify Context Ready (WebSocket)
    UnifiedAPI->>Workbench: Push Context Ready
    Workbench->>User: Source Package Card + Extraction Results + HITL Queue
    User->>Workbench: Review Created Works + Claims + Strategies
    User->>Workbench: Approve/Reject HITL Items
    Workbench->>UnifiedAPI: Evidence Promotion Request
    UnifiedAPI->>Evidence: Owner Promotion (Separate)
```

**Provenance**: `docs/DONORS.md` (AI chat surface), `modules/Probata/probata/modules/engine/activities/ai_context_package.go`, `modules/Probata/probata/modules/forks/inite-brain/src/ai/extractor-*.ts`, `docs/planning/intermediate-intelligence-20261113/PIPELINE.md`

---

### Flow 4: HITL Review + Evidence Promotion — Unified API

```mermaid
sequenceDiagram
    participant User
    participant Workbench as Workbench UI
    participant UnifiedAPI as Unified API Layer
    participant Brain as Brain Consolidation
    participant Analysis as analysis Namespace
    participant Evidence as Evidence Promotion
    
    Analysis->>UnifiedAPI: Notify HITL Items Ready
    UnifiedAPI->>Workbench: Push HITL Queue (WebSocket)
    Workbench->>User: Show HITL Review Queue
    User->>Workbench: Review Item (Entity/Fact/Relation)
    User->>Workbench: Approve / Correct / Reject
    Workbench->>UnifiedAPI: Submit HITL Decision (POST /api/hitl/decision)
    UnifiedAPI->>Brain: Submit HITL Decision (Signal)
    Brain->>Brain: Apply Decision (Approve/Correct/Reject)
    Brain->>Analysis: Update Consolidated Records
    Analysis->>UnifiedAPI: Notify Updated Context
    UnifiedAPI->>Workbench: Push Updated Context
    Workbench->>User: Show Updated Context
    User->>Workbench: Select Items for Evidence
    User->>Workbench: Initiate Evidence Promotion
    Workbench->>UnifiedAPI: Submit Promotion Request (POST /api/evidence/promote)
    UnifiedAPI->>Evidence: Submit Promotion Request
    Evidence->>Evidence: H1/H2/H3 Hashing
    Evidence->>Evidence: LegalSourcePackage Assembly
    Evidence->>Evidence: Court-Ready Export
    Evidence->>UnifiedAPI: Evidence Receipt
    UnifiedAPI->>User: Push Evidence Receipt
```

**Provenance**: `server/temporal/classification_workflow.py` (HITL pattern), `docs/HANDOFF-2026-11-11-orchestrator.md` (evidence promotion separate), `docs/agents/domain_rules.md` (evidence promotion separate owner step)

---

## Feature Status Matrix

| Feature Area | Component | Status | Provenance |
|--------------|-----------|--------|------------|
| **Ingestion** | | | |
| | File System Index (CocoIndex) | ✅ Implemented | `modules/Consignatio/Intake/backend/` |
| | Export Package Recognition | ✅ Implemented | `docs/DONORS.md` (Selection surface) |
| | SBV SMS Parser | ✅ Implemented | `modules/Probata/probata/modules/forks/sbv/` |
| | DuckDB ELT (Text Extraction) | ✅ Implemented | `modules/Probata/probata/modules/engine/activities/elt_structured.go` |
| | Parser Runtime (AI Chats) | ✅ Implemented | `modules/Probata/probata/server/tools/parsers/ai_chat/` |
| | Entity Extraction (LLM) | ✅ Implemented | `modules/Probata/probata/modules/engine/activities/entity_extraction.go` |
| | Entity Reconciliation | ✅ Implemented | `modules/Probata/probata/modules/engine/activities/entity_extraction.go` |
| | Chunking (Chonkie) | ✅ Implemented | `modules/Probata/probata/server/tools/chunking/` |
| **Consolidation** | | | |
| | Brain Candidate Gather | ✅ Implemented | `modules/Probata/probata/modules/forks/inite-brain/src/documents/candidate-store.service.ts` |
| | Candidate Merge (DSU + Supersedes) | ✅ Implemented | `modules/Probata/probata/modules/forks/inite-brain/src/documents/candidate-merge.ts` |
| | Fact Resolver (COMPETING) | ✅ Implemented | `modules/Probata/probata/modules/forks/inite-brain/src/ingest/fact-resolver.service.ts` |
| | Conflict Resolver (Bitemporal) | ✅ Implemented | `modules/Probata/probata/modules/forks/inite-brain/src/ingest/conflict-resolver.ts` |
| | Consolidation MCP Tool | 🔄 Forward | `docs/planning/intermediate-intelligence-20261113/PIPELINE.md` |
| | Analysis Namespace Write | 🔄 Forward | `docs/planning/intermediate-intelligence-20261113/PIPELINE.md` |
| | HITL Flagging | 🔄 Forward | `docs/planning/intermediate-intelligence-20261113/GAPS.md` (G04-G07) |
| **Review** | | | |
| | Workbench Source Package Card | ✅ Implemented | `docs/DONORS.md` (Selection surface) |
| | Extraction Results View | ✅ Implemented | `docs/receipts/2026-11-13-agent-chat.md` |
| | Bulk Review + Corrections | 🔄 In Progress | `docs/planning/workbench-rebuild-20261018/REBUILD-PLAN.md` |
| | HITL Review Queue | 🔄 Forward | `docs/planning/intermediate-intelligence-20261113/GAPS.md` |
| | Provenance + Source Spans | ✅ Implemented | `modules/Probata/probata/modules/engine/activities/entity_extraction.go` |
| | Legal Workdesk Claims/Drafts | ✅ Implemented | `modules/Legal-desktop/` |
| | Family Court Workbench | ✅ Implemented | `modules/family-court/workbench/` |
| **Evidence** | | | |
| | Custody Hashing (H1/H2/H3) | ✅ Implemented | `modules/Probata/probata/modules/engine/activities/hashing.go` |
| | LegalSourcePackage | ✅ Implemented | `modules/Legal-desktop/sql/0001_legal_os_bootstrap.sql` |
| | Evidence Promotion Workflow | 🔄 Separate Owner Step | `docs/agents/domain_rules.md` |
| **Retrieval** | | | |
| | SurrealDB HNSW Vector Search | ✅ Implemented | `docs/receipts/2026-11-09-b4-vectors-into-surrealdb.md` |
| | Unified Search (analysis ns) | 🔄 Forward | `docs/planning/intermediate-intelligence-20261113/PIPELINE.md` |
| | Graph Traversal | 🔄 Partial | `modules/Probata/probata/modules/engine/surrealsink/context_graph.go` |
| | Temporal/As-Lived Query | 🔄 Partial | `modules/Probata/probata/modules/forks/inite-brain/propria/TEMPORAL.md` |
| | As-Lived vs Hindsight Analysis | 🔄 Forward | `modules/Probata/probata/AGENTS.md` (horizon-delta agent) |

---

## Unified API Layer — Architectural Principle

**Owner Preference**: "My preference is a unified API. Across all the surfaces."

```mermaid
flowchart TB
    subgraph Surfaces [All Surfaces]
        Workbench[Workbench UI]
        Intake[Intake Web]
        LegalDesk[Legal Workdesk]
        FamilyCourt[Family Court Workbench]
        AgentChat[Agent Chat]
    end

    UnifiedAPI[Unified API Layer\nSingle Entry Point]

    subgraph Backend [Backend Services]
        PlatformAPI[Platform API\nFastAPI]
        WorkbenchAPI[Workbench API\nFastAPI]
        BrainAPI[Brain API\nINITE Fork]
        LiteLLM[LiteLLM Proxy]
    end

    subgraph Stores [Data Stores]
        SurrealDB[(SurrealDB\nintake | analysis | brain | propria_platform)]
        PG[(PostgreSQL 18)]
        B2[(B2 / salem-data)]
    end

    Surfaces --> UnifiedAPI
    UnifiedAPI --> PlatformAPI
    UnifiedAPI --> WorkbenchAPI
    UnifiedAPI --> BrainAPI
    UnifiedAPI --> LiteLLM

    PlatformAPI --> SurrealDB
    WorkbenchAPI --> SurrealDB
    BrainAPI --> SurrealDB
    BrainAPI --> LiteLLM
    PlatformAPI --> LiteLLM

    SurrealDB -.-> B2
```

### Unified API Contract

| Aspect | Specification |
|--------|---------------|
| **Protocol** | REST + GraphQL + MCP + WebSocket |
| **Authentication** | Keycloak OIDC + Virtual Keys (LiteLLM) |
| **Rate Limiting** | Per-virtual-key, per-team, per-model (LiteLLM) |
| **Observability** | OpenTelemetry traces → Jaeger/Grafana |
| **Versioning** | URL versioning (`/api/v1/`) + semantic versioning |
| **Error Format** | RFC 7807 Problem Details |
| **Pagination** | Cursor-based (`after`, `first`) |
| **Filtering** | RQL-inspired query parameters |
| **Real-time** | WebSocket for HITL, progress, notifications |

### API Surface by Surface

| Surface | Primary Endpoints | Real-time |
|---------|-------------------|-----------|
| **Workbench** | `/api/v1/packages`, `/api/v1/context`, `/api/v1/hitl`, `/api/v1/evidence` | WebSocket: context updates, HITL queue, progress |
| **Intake** | `/api/v1/packages`, `/api/v1/search`, `/api/v1/catalog` | WebSocket: indexing progress, catalog updates |
| **Legal Workdesk** | `/api/v1/claims`, `/api/v1/drafts`, `/api/v1/chronology` | WebSocket: draft collaboration, review updates |
| **Family Court** | `/api/v1/cases`, `/api/v1/factors`, `/api/v1/timeline` | WebSocket: case updates, timeline sync |
| **Agent Chat** | `/api/v1/chat`, `/api/v1/tools`, `/api/v1/mcp` | WebSocket: streaming responses, tool calls |

**Provenance**: Owner: "My preference is a unified API. Across all the surfaces."

---

## Wireframes (ASCII)

### Workbench — Source Package Card (General Surface)

```
┌─────────────────────────────────────────────────────────────────┐
│  ▸ chatgpt_export_2025-12-20_hash.zip        [Known Original]   │
│  ─────────────────────────────────────────────────────────────  │
│  ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ 23 Conversations│  │ 159 Created   │  │  47 Attachments│     │
│  │  ▸ View        │  │  ▸ View       │  │  ▸ View        │     │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
│  ─────────────────────────────────────────────────────────────  │
│  [Extract]  [Review]  [Send to Surreal]  [Hindsight]  [Evidence]│
└─────────────────────────────────────────────────────────────────┘
```

**Provenance**: `docs/DONORS.md` (Selection surface), `docs/planning/workbench-rebuild-20261018/REBUILD-PLAN.md` (General surface donor: Evidence Operations Desk)

---

### Workbench — Extraction Results View (Review Surface)

```
┌─────────────────────────────────────────────────────────────────┐
│  Extraction Results: chatgpt_export_2025-12-20_hash.zip         │
│  ─────────────────────────────────────────────────────────────  │
│  ┌──────────────────┬──────────────────┬──────────────────────┐  │
│  │ Created Works    │  Entities        │  Claims              │  │
│  │ ──────────────── │  ─────────────── │  ──────────────────  │  │
│  │ ▸ Legal Letter   │  ▸ Person: J.D.  │  ▸ Custody Violation │  │
│  │   (v3, verified) │    (87% conf)    │    (needs review)    │  │
│  │ ▸ Timeline Notes │  ▸ Court Order   │  ▸ Alienation        │  │
│  │   (v1, draft)    │    #2024-045678  │    (87% conf)        │  │
│  │ ▸ Email Draft    │  ▸ Residence     │  ▸ Coercive Control  │  │
│  │   (v2, verified) │    (72% conf)    │    (65% conf)        │  │
│  └──────────────────┴──────────────────┴──────────────────────┘  │
│  ─────────────────────────────────────────────────────────────  │
│  [Approve All]  [Review HITL]  [Send to Surreal]  [Evidence]    │
└─────────────────────────────────────────────────────────────────┘
```

**Provenance**: `docs/DONORS.md` (Review surface), `docs/planning/workbench-rebuild-20261018/REBUILD-PLAN.md` (Review = steps 5-6)

---

### HITL Review Queue

```
┌─────────────────────────────────────────────────────────────────┐
│  HITL Review Queue                          [3 Items]           │
│  ─────────────────────────────────────────────────────────────  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ ⚠ Entity: "Court Order #2024-045678"                       │  │
│  │    Two extractions disagree on date: 2024-04-15 vs 2024-04-16│  │
│  │    Confidence: 72% vs 68%                                    │  │
│  │    [Approve First] [Approve Second] [Correct] [Reject]      │  │
│  └────────────────────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ ⚠ Fact: "Child resides at 123 Main St"                     │  │
│  │    Extraction confidence 65% (below 70% threshold)          │  │
│  │    Source span: "kid lives at 123 main..." (verbatim)       │  │
│  │    [Approve] [Correct Address] [Reject]                     │  │
│  └────────────────────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ ⚠ Relation: "Mother —alienates→ Father"                    │  │
│  │    Conflict: Two extractions, opposite direction            │  │
│  │    [Approve Mother→Father] [Approve Father→Mother] [Reject] │  │
│  └────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

**Provenance**: `server/temporal/classification_workflow.py` (HITL pattern), `docs/planning/intermediate-intelligence-20261113/GAPS.md` (G04-G07)

---

### Legal Workdesk — Claims + Evidence

```
┌─────────────────────────────────────────────────────────────────┐
│  Claims Workspace                                    [Matter]   │
│  ─────────────────────────────────────────────────────────────  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ Claim: Mother violated parenting time order                │  │
│  │ Status: NEEDS_REVIEW    Support: 3 facts, 1 contradiction  │  │
│  │ ──────────────────────────────────────────────────────────  │  │
│  │ Supporting Facts:                                          │  │
│  │   ✓ 2024-03-15: Mother denied Father's scheduled weekend  │  │
│  │   ✓ 2024-04-22: Mother denied Father's holiday time        │  │
│  │   ⚠ 2024-05-10: Mother claims Father "didn't ask" (conflict)│  │
│  │ ──────────────────────────────────────────────────────────  │  │
│  │ Evidence:                                                  │  │
│  │   [Exhibit A] Text messages 2024-03-14/15                 │  │
│  │   [Exhibit B] Email exchange 2024-04-20/22                │  │
│  │   [Exhibit C] Court order #2024-045678                    │  │
│  │ ──────────────────────────────────────────────────────────  │  │
│  │ [Add Fact] [Link Evidence] [Resolve Conflict] [Draft Arg]  │  │
│  └────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

**Provenance**: `modules/Legal-desktop/`, `docs/DONORS.md` (Legal Workdesk surface)

---

### Family Court Workbench — Factor Map

```
┌─────────────────────────────────────────────────────────────────┐
│  Best Interest Factors (MCL 722.23)              [Case]         │
│  ─────────────────────────────────────────────────────────────  │
│  ┌────┬─────────────────────────────┬────────┬────────────────┐  │
│  │ (a)│ Love, affection, emotional  │ STRONG │ 3 facts, 0 gaps │  │
│  │ (b)│ Capacity to provide         │ MODERATE│ 2 facts, 1 gap │  │
│  │ (c)│ Stability                   │ STRONG │ 4 facts, 0 gaps │  │
│  │ (d)│ Family unit permanence      │ STRONG │ 2 facts, 0 gaps │  │
│  │ (e)│ Moral fitness               │ NEEDS  │ 1 fact, 2 gaps  │  │
│  │ (f)│ Home/school/community       │ STRONG │ 3 facts, 0 gaps │  │
│  │ (g)│ Child preference            │ UNKNOWN│ 0 facts, 1 gap  │  │
│  │ (h)│ Domestic violence           │ NONE   │ 0 facts, 0 gaps │  │
│  │ (i)│ Willingness to facilitate   │ WEAK   │ 1 fact, 2 gaps  │  │
│  │ (j)│ Substance abuse             │ NONE   │ 0 facts, 0 gaps │  │
│  │ (k)│ Other                       │ —      │ —               │  │
│  │ (l)│ Overall                     │ —      │ —               │  │
│  └────┴─────────────────────────────┴────────┴────────────────┘  │
│  [Add Fact] [Link Source] [Run Analysis] [Export Report]         │
└─────────────────────────────────────────────────────────────────┘
```

**Provenance**: `modules/family-court/workbench/`, `docs/DONORS.md` (Family Court Workbench surface)

---

## Gap Closure Priorities (from GAPS.md)

| ID | Gap | Closure | Acceptance Test | Phase |
|----|-----|---------|-----------------|-------|
| G01 | Whole adopted ZIP → all decoded conversations | Add whole-package enumeration | One ZIP = one package, all conversations retain native pointers | B2 |
| G02 | PackageProcessWorkflow → tangible work stage | Adapt atomic work stage | Two draft alternatives reopen byte-identically | B2 |
| G03 | Intermediate contracts vs old envelope | Import/adapt under one temporal envelope | All 31 variants validate; legacy envelope not installed | B1 |
| G04 | LangExtract only entity/event pages | Typed adapter + recipes | Claims, uncertainty, recollections preserve attribution | B3 |
| G05 | Router evals separate scripts | Reuse versioned recipes in runtime | Runtime extraction names exact recipe/model/prompt refs | B3 |
| G06 | Brain pack descriptions → typed persistence | Map vocab to native candidates | Compatible batch reaches candidate boundary w/o extraction call | B3 |
| G07 | Brain grounding not exact-offset | Preserve exact SourceSpan | Repeated text/emojis never bind wrong occurrence | B3 |
| G18 | Chonkie source-coordinate bridge | Neural chunking task-specific | Chunk receipt with exact source coordinates | B3 |

**Provenance**: `docs/planning/intermediate-intelligence-20261113/GAPS.md`

---

## Open Questions

| # | Question | Provenance |
|---|----------|------------|
| F1 | Exact Workbench HITL queue UI (reuse ClassificationBatchPipeline Signal?) | `server/temporal/classification_workflow.py` |
| F2 | Exact `consolidate_to_analysis` MCP tool Zod schema | `docs/planning/intermediate-intelligence-20261113/PIPELINE.md` (forward) |
| F3 | Workbench card rendering for merged entities (source spans) | `docs/planning/workbench-rebuild-20261018/REBUILD-PLAN.md` |
| F4 | Legal Workdesk claim-evidence linking UI | `modules/Legal-desktop/` |
| F5 | As-lived query API surface (knownAt/atInstant parameters) | `modules/Probata/probata/modules/forks/inite-brain/propria/TEMPORAL.md` |
| F6 | Evidence promotion UI (H1/H2/H3 visualization) | `docs/agents/domain_rules.md` |

---

**Traceability**: Every wireframe element and flow step traces to a specific donor surface, existing implementation, or forward gap. Items marked `%% UNVERIFIED` in Mermaid source indicate gaps listed above.