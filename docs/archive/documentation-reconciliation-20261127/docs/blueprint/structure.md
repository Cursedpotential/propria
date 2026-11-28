# Layer 2 — Structure

> November 14, 2026 blueprint snapshot. For governing documents, see the [specification index](index.md).

**Mode**: hybrid (reverse for existing + forward for consolidation delta)  
**Provenance**: `modules/Probata/probata/modules/engine/activities/`, `modules/Probata/probata/server/`, `modules/Probata/probata/modules/forks/inite-brain/src/`, `docs/agents/data_model.md`, `docs/agents/architecture.md`, `docs/planning/intermediate-intelligence-20261113/RECONCILIATION.md`

---

## ERD — SurrealDB Namespaces

```mermaid
erDiagram
    %% INTAKE NAMESPACE
    INTAKE_SOURCE_PACKAGE ||--o{ INTAKE_SOURCE_OCCURRENCE : contains
    INTAKE_SOURCE_PACKAGE ||--o{ INTAKE_OPERATION_RUN : processes
    INTAKE_SOURCE_OCCURRENCE ||--o{ INTAKE_REPRESENTATION : has
    INTAKE_REPRESENTATION ||--o{ INTAKE_CONTENT : contains
    INTAKE_REPRESENTATION ||--o{ INTAKE_ATOMIC_UNIT : decomposed_into
    INTAKE_ATOMIC_UNIT ||--o{ INTAKE_SUBJECT_ACCOUNT : owned_by
    INTAKE_OPERATION_RUN ||--o{ INTAKE_PROJECTION_SNAPSHOT : produces
    INTAKE_OPERATION_RUN ||--o{ INTAKE_EXPORT_EVENT : emits
    INTAKE_OPERATION_RUN ||--o{ INTAKE_ARCHIVE_SERIES : creates
    INTAKE_ARCHIVE_SERIES ||--o{ INTAKE_ARCHIVE_PART : has
    INTAKE_MACHINE_PROPOSAL ||--o{ INTAKE_IDENTITY_ASSERTION : proposes
    INTAKE_IDENTITY_ASSERTION ||--o{ INTAKE_REVIEW_DECISION : reviewed_by
    
    %% PROPRIA_PLATFORM NAMESPACE
    PLATFORM_CONTAINER ||--o{ PLATFORM_PACKAGE : contains
    PLATFORM_CONTAINER ||--o{ PLATFORM_OPERATION_RUN : processes
    PLATFORM_PACKAGE ||--o{ PLATFORM_SOURCE_OCCURRENCE : references
    PLATFORM_OPERATION_RUN ||--o{ PLATFORM_PROJECTION_SNAPSHOT : produces
    PLATFORM_SOURCE_OCCURRENCE ||--o{ PLATFORM_REPRESENTATION : has
    PLATFORM_REPRESENTATION ||--o{ PLATFORM_CONTENT : contains
    PLATFORM_REPRESENTATION ||--o{ PLATFORM_ATOMIC_UNIT : decomposed_into
    
    %% ANALYSIS NAMESPACE (CONSOLIDATED)
    ANALYSIS_ENTITY ||--o{ ANALYSIS_FACT : has
    ANALYSIS_ENTITY ||--o{ ANALYSIS_RELATION : from
    ANALYSIS_ENTITY ||--o{ ANALYSIS_RELATION : to
    ANALYSIS_FACT }|--o{ ANALYSIS_SUPERSEDES : supersedes
    ANALYSIS_RELATION ||--o{ ANALYSIS_EVENT_TIME : has
    ANALYSIS_HITL_FLAG ||--o{ ANALYSIS_ENTITY : flags
    ANALYSIS_HITL_FLAG ||--o{ ANALYSIS_FACT : flags
    ANALYSIS_HITL_FLAG ||--o{ ANALYSIS_RELATION : flags
    ANALYSIS_CONSOLIDATION_RECEIPT ||--o{ ANALYSIS_ENTITY : covers
    ANALYSIS_CONSOLIDATION_RECEIPT ||--o{ ANALYSIS_FACT : covers
    ANALYSIS_CONSOLIDATION_RECEIPT ||--o{ ANALYSIS_RELATION : covers
    
    %% BRAIN TENANT DBS
    BRAIN_KNOWLEDGE_ENTITY ||--o{ BRAIN_FACT : has
    BRAIN_KNOWLEDGE_ENTITY ||--o{ BRAIN_EDGE : from
    BRAIN_KNOWLEDGE_ENTITY ||--o{ BRAIN_EDGE : to
    BRAIN_FACT ||--o{ BRAIN_SUPERSEDES : supersedes
    BRAIN_EDGE ||--o{ BRAIN_EVENT_TIME : has
    BRAIN_INDEXER_RUN ||--o{ BRAIN_CANDIDATE : produces
    BRAIN_CANDIDATE ||--o{ BRAIN_MERGE_RESULT : merged_into
    BRAIN_MERGE_RESULT ||--o{ BRAIN_FACT : produces
    BRAIN_MERGE_RESULT ||--o{ BRAIN_EDGE : produces
    BRAIN_MERGE_RESULT ||--o{ BRAIN_ENTITY : produces
    
    %% POSTGRESQL (JOURNALING ONLY)
    PG_OPERATION_RUN ||--o{ PG_PROJECTION_SNAPSHOT : journals
    PG_OPERATION_RUN ||--o{ PG_AUDIT_LEDGER : journals
    PG_OPERATION_RUN ||--o{ PG_RECEIPT : journals
    PG_CASE_REGISTRY ||--o{ PG_MATTER : has
    PG_MATTER ||--o{ PG_COURT_CASE : has
    
    %% KEY ATTRIBUTES
    INTAKE_SOURCE_PACKAGE {
        string package_id PK
        string container_id FK
        string source_version
        string manifest_hash
        string status
        datetime created_at
    }
    INTAKE_SOURCE_OCCURRENCE {
        string occurrence_id PK
        string package_id FK
        string source_locator
        string content_hash
        string format_id
        datetime indexed_at
    }
    INTAKE_OPERATION_RUN {
        string run_id PK
        string package_id FK
        string status
        json stats
        datetime started_at
        datetime finished_at
    }
    ANALYSIS_ENTITY {
        string entity_key PK
        string name
        string type
        string canonical
        string external_id
        array candidate_ids
        datetime consolidated_at
    }
    ANALYSIS_FACT {
        string fact_key PK
        string entity_key FK
        string predicate
        string object
        float confidence
        array contributors
        array supersedes
        string event_time
        string recorder
        string leader_id
        array merged_ids
        datetime consolidated_at
    }
    ANALYSIS_RELATION {
        string relation_key PK
        string from_key FK
        string to_key FK
        string kind
        float confidence
        string event_time
        string end_time
        string leader_id
        array merged_ids
        datetime consolidated_at
    }
    ANALYSIS_HITL_FLAG {
        string flag_id PK
        string target_type
        string target_key
        string reason
        float threshold
        string status
        datetime flagged_at
    }
    BRAIN_KNOWLEDGE_ENTITY {
        string entity_key PK
        string name
        string type
        string canonical
        string external_id
        string known
        array candidate_ids
    }
    BRAIN_FACT {
        string fact_key PK
        string entity_key FK
        string predicate
        string object
        float confidence
        string event_time
        string end_time
        string expected_end
        string recorder
        array contributors
        array supersedes
    }
    BRAIN_MERGE_RESULT {
        string merge_id PK
        array entities
        array facts
        array relations
        array rejected
        datetime merged_at
    }
```

**Provenance**: `modules/Probata/probata/modules/engine/activities/elt_structured.go`, `modules/Probata/probata/modules/forks/inite-brain/src/documents/candidate-merge.ts`, `modules/Probata/probata/modules/forks/inite-brain/src/documents/candidate-store.service.ts`, `docs/agents/data_model.md`, `docs/planning/intermediate-intelligence-20261113/RECONCILIATION.md`

---

## Component Tree

```mermaid
flowchart TB
    subgraph Monorepo [Propria Monorepo]
        subgraph Probata [modules/Probata/probata]
            subgraph Engine [modules/engine]
                Parser[parser/ - Registry + Adapters]
                Chunk[chunk/ - Markdown + Chonkie]
                Normalize[normalize/ - Pipeline]
                StageGraph[stagegraph/ - 26 Proffer Stages]
                Proffer[proffer/ - Temporal Workflow]
                ProfferWorker[profferworker/ - Worker Wiring]
                Activities[activities/ - 80+ Activities]
                Postgres[postgres/ - Repositories]
                RuntimeAPI[runtimeapi/ - HTTP Surfaces]
                SurrealSink[surrealsink/ - SurrealDB Writer]
                ContextReview[contextreview/ - Review Overlays]
                SourceMeta[sourcemeta/ - Metadata Screen]
                Derive[derive/ - SMS Threads, XML Salvage]
                RepairPlan[repairplan/ - Repair Workflow Builder]
            end
            
            subgraph Server [server]
                API[api/ - FastAPI + MCP]
                Core[core/ - Settings, DB, Embedder, LLM]
                Contracts[contracts/ - NormalizedRecord]
                Evidence[evidence/ - Custody, Store, Workflows]
                Tools[tools/ - Parsers, Extractors, Gateway]
                Agents[agents/ - Agent Constructors]
                Analysis[analysis/ - Detection, Patterns, Court Language]
                Ingest[ingest/ - Framework-neutral]
                CaseMgmt[case_management/ - Views/Workflows]
                Observability[observability/ - Audit, Telemetry]
                Temporal[Temporal/ - Activities/Workflows]
                Timeline[Timeline/ - Timesketch Projection]
                Vendored[vendored/ - chatminer, semantica]
            end
            
            subgraph Workbench [modules/workbench]
                API[api/ - FastAPI]
                Web[web/ - React 19 + Vite + TanStack]
            end
            
            subgraph Forks [modules/forks]
                SBV[sbv/ - SMS Backup Viewer + Custody]
                Timesketch[timesketch/ - Timeline/Annotation]
                INITE[inite-brain/ - Agent Memory]
                Custom[custom/ - llm_probe, media_tools, pilot, tool-skills]
            end
            
            subgraph Workers [workers]
                KnowledgeReconciler[knowledge-reconciler/ - Cloudflare Workers]
            end
            
            Deploy[deploy/ - Coolify YAMLs, Service Port Registry]
            SQL[sql/ - Bootstrap + Grants + Surreal]
            Tests[tests/ - pytest suite]
            Scripts[scripts/ - Format/Validate/Ingest]
        end
        
        subgraph Consignatio [modules/Consignatio]
            Intake[Intake/ - CocoIndex + Tauri/React]
            ContainerStudio[ContainerStudio/ - Scan/Reassemble/Triage/Create/Move]
            CaseBible[casebible/ - Vault/Hashing/Ingest]
        end
        
        subgraph LegalDesktop [modules/Legal-desktop]
            API[api/ - Legal Workspace]
            Web[web/ - Next.js + React 19]
            SQL[sql/ - Legal OS Bootstrap]
        end
        
        subgraph FamilyCourt [modules/family-court/workbench]
            Tauri[Tauri + Node Sidecar]
        end
        
        subgraph Vestigia [modules/vestigia-geodata_processor]
            Processor[vestigia/ - Location/Timeline]
        end
        
        subgraph ToolRunner [modules/tool-runner]
            DomainMCP[Domain MCP + Docstore Ops]
        end
    end
```

**Provenance**: `docs/codebase/STRUCTURE.md`, `docs/agents/architecture.md`, `modules/Probata/probata/` (directory scan)

---

## Agent Topology

```mermaid
flowchart TB
    subgraph GoEngine [Go Engine - Temporal Activities]
        ParserActivity[Parse Activity\nFormat-specific]
        ChunkActivity[Chunk Activity\nChonkie]
        EntityExtractActivity[Entity Extraction\nLLM + Harvest Lanes]
        ReconcileActivity[Reconcile Entities\nDSU + Supersedes]
        CommitActivity[Commit to SurrealDB\nDeterministic IDs]
        ChunkingActivity[Chunking Activity\nSource-coordinate Maps]
    end
    
    subgraph PythonServer [Python Server - FastAPI + Temporal]
        APIRoutes[API Routes\n/server/api/]
        TemporalActivities[Temporal Activities\n/server/temporal/]
        ContextRetrieval[Context Retrieval\n/server/api/context_retrieval_routes.py]
        Detection[Detection\n/server/analysis/detection.py]
        CourtLanguage[Court Language\n/server/analysis/court_language.py]
    end
    
    subgraph BrainAgent [INITE Brain - Agent Memory (Single-User/Single-Use Service)]
        ExtractorService[ExtractorService\nLLM + Local NER + Harvest]
        ExtractorRunner[ExtractorRunner\nPipeline: Skip → LLM → Ground → Refine]
        ExtractorLlm[ExtractorLlm\nLiteLLM + JSON Schema]
        ExtractorLocal[ExtractorLocal\nspaCy/GLiNER]
        ExtractorRefine[ExtractorRefine\nPredicate Refinement]
        DecisionService[DecisionService\nJEV Client + Clef/Solar/Span]
        FactResolver[FactResolver\nCOMPETING / Supersede / Retract]
        ConflictResolver[ConflictResolver\nBitemporal Resolution]
        CandidateMerge[CandidateMerge\nAlias DSU + Supersedes Union]
        DocumentPipeline[Document Pipeline\nIndexer → Candidates → Commit]
    end
    
    subgraph LangGraphPlanner [LangGraph Planner - Bounded Selection]
        PlanContext[plan_context()\nRecipe Selection + Validation]
        ValidateNode[validate()\nRecipe Scope + Decision Refs]
        SelectNode[select()\nApply Pinned Decision]
        EmitNode[emit()\nBounded Handoff]
    end
    
    subgraph N8nVisual [n8n Visual Flow]
        WebhookNodes[Webhook Nodes\nIngestion Triggers]
        AgentNodes[Agent Nodes\nLangChain + Tools]
        WorkflowNodes[Workflow Nodes\nSub-workflows]
        MCPNodes[MCP Nodes\nExternal Connectors]
    end
    
    subgraph TemporalOrchestrator [Temporal Orchestrator]
        ProfferWorkflow[ProfferWorkflow\nSequencing + Gates + Signals]
        ClassificationPipeline[ClassificationBatchPipeline\nClassify → Judge → HITL → Persist]
        PackageProcess[PackageProcessWorkflow\nMember Extract → SBV → DuckDB]
        EntityExtraction[EntityExtractionActivities\nRules → Model → Reconcile → Commit]
        ConversationExtraction[ConversationActivities\nResolve → External → Surreal Send]
        RawPipeline[RawPipelineActivities\nReconcile Accounting + Byte Coverage]
    end
    
    %% Connections
    TemporalActivities --> ProfferWorkflow
    TemporalActivities --> EntityExtraction
    TemporalActivities --> ConversationExtraction
    TemporalActivities --> RawPipeline
    
    ProfferWorkflow --> ParserActivity
    ProfferWorkflow --> ChunkActivity
    ProfferWorkflow --> EntityExtractActivity
    ProfferWorkflow --> ReconcileActivity
    ProfferWorkflow --> CommitActivity
    
    EntityExtractActivity --> ExtractorService
    ExtractorService --> ExtractorRunner
    ExtractorRunner --> ExtractorLlm
    ExtractorRunner --> ExtractorLocal
    ExtractorRunner --> ExtractorRefine
    ExtractorRunner --> DecisionService
    
    CommitActivity --> BrainAgent
    BrainAgent --> CandidateMerge
    BrainAgent --> FactResolver
    BrainAgent --> ConflictResolver
    BrainAgent --> DocumentPipeline
    
    PlanContext --> ValidateNode
    ValidateNode --> SelectNode
    SelectNode --> EmitNode
    EmitNode --> TemporalActivities
    
    N8nVisual --> TemporalOrchestrator
    N8nVisual --> BrainAgent
```

**Provenance**: `modules/Probata/probata/modules/engine/proffer/`, `modules/Probata/probata/server/temporal/`, `modules/Probata/probata/modules/forks/inite-brain/src/ai/`, `modules/Probata/probata/server/analysis/intermediate/agent.py`, `docs/agents/architecture.md`

---

## Design Patterns

| Pattern | Location | Purpose |
|---------|----------|---------|
| **Activity-as-Unit** | `modules/engine/activities/` | Every unit of work assignable to Temporal Activity (owner 2026-09-02) |
| **Three Call Shapes** | All Activities | (a) direct in-process, (b) Temporal Activity, (c) n8n node executed as Activity |
| **Pass References, Not Payloads** | All Activities | Source bytes move by locator (`upload://`, `r2://`, sealed `file://`) |
| **Registry by Capability** | `server/tools/registry.py` | Parsers/extractors resolved by `capability`, not hardcoded function |
| **BundleWriter Streaming** | `engine/parser/parser.go:393` | Records streamed to caller-owned sink; no accumulation in Activity result |
| **Repository Pattern** | `engine/postgres/` | Repositories own SQL; Activities compose repositories |
| **Predicate Registry** | `server/ai/predicate-registry.service.ts` | Versioned, per-tenant predicate vocabulary with extraction profiles |
| **Extraction Profile** | `server/ai/extraction-profile.ts` | Single resolver for all env flags; per-tenant config |
| **Candidate Merge** | `forks/inite-brain/src/documents/candidate-merge.ts` | DSU alias folding + supersedes union + MAX confidence |
| **Fact Resolver** | `forks/inite-brain/src/ingest/fact-resolver.service.ts` | COMPETING / supersede / retract lifecycle |
| **Conflict Resolver** | `forks/inite-brain/src/ingest/conflict-resolver.ts` | Bitemporal resolution with valid-time / known-time |
| **LangGraph Bounded Planner** | `server/analysis/intermediate/agent.py` | Validate → Select → Emit; zero model calls, emits handoff |
| **Signal-based HITL** | `server/temporal/classification_workflow.py` | `submit_review_decisions` Signal with exact enum allowlists |
| **MCP Tool Registration** | `server/mcp/*.ts` | `server.registerTool()` with Zod schemas; gated by scopes |
| **SurrealDB Namespace Tenancy** | `forks/inite-brain/src/auth/tenant-scope.ts` | `SurrealService.withCompany(companyId, ...)` enforces `NS=brain, DB=co_<companyId>` |

**Provenance**: Source files listed above; owner ruling 2026-09-02 (atomicity), 2026-10-08 (context-first)

---

## Open Questions

| # | Question | Provenance |
|---|----------|------------|
| S1 | Exact SurrealDB table/record schema for `analysis` namespace (final DDL) | `docs/planning/intermediate-intelligence-20261113/INTEGRATION-DELTA.md` |
| S2 | Go Activity signature for Brain consolidation (input/output types) | Forward - needs design |
| S3 | Exact `consolidate_to_analysis` MCP tool Zod schema | `docs/planning/intermediate-intelligence-20261113/PIPELINE.md` (forward) |
| S4 | Brain tenant DB → `analysis` namespace mapping (multi-tenant → single) | `modules/Probata/probata/modules/forks/inite-brain/propria/STORAGE.md` |
| S5 | LangGraph planner → Go Activity handoff contract (Pydantic models) | `server/analysis/intermediate/agent.py` + `modules/engine/activities/` |
| S6 | HITL Signal schema for Brain consolidation (extend `ReviewGateSubmission`?) | `server/temporal/classification_workflow.py` |
| S7 | SurrealDB permissions for `analysis` namespace writes from Brain | `docs/planning/intermediate-intelligence-20261113/INTEGRATION-DELTA.md` |
| S8 | Decision model routing table (task → model ID in LiteLLM) | `forks/inite-brain/src/ai/decisions/decision.service.ts` + LiteLLM admin |