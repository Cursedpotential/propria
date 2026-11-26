# Layer 1 — Architecture

> November 14, 2026 blueprint snapshot. For governing documents, see the [specification index](index.md).

**Mode**: hybrid (reverse for existing + forward for consolidation delta)  
**Provenance**: `AGENTS.md` (root + modules), `docs/HANDOFF-2026-11-11-orchestrator.md`, `docs/PROPRIA-PRODUCT-AND-ARCHITECTURE.md`, `docs/SYSTEM-BOUNDARIES.md`, owner rulings 2026-10-30 to 2026-11-13

---

## System Context

```mermaid
flowchart TB
    subgraph Workstation [Workstation (source only)]
        IDE[IDE / Git]
    end

    subgraph VPS [VPS Devbox (ovh-files / ovh-app tailnet)]
        subgraph Coolify [Coolify Apps]
            PlatformAPI[Platform API :8000]
            WorkbenchAPI[Workbench API]
            WorkbenchWeb[Workbench Web]
            IntakeAPI[Intake API]
            IntakeWeb[Intake Web]
            BrainAPI[Brain API]
            LiteLLM[LiteLLM Proxy :4110]
            Docstore[Docstore]
            n8n[n8n]
            Keycloak[Keycloak]
        end

        subgraph Stores [Data Stores]
            SurrealDB[(SurrealDB 4.0.1\nNamespaces: intake, analysis, brain, propria_platform)]
            PG[(PostgreSQL 18\nProcess journaling only)]
            DuckDB[(DuckDB 2.0\nELT / B2 connector)]
            B2[(B2 / salem-data\nObject storage)]
            Unity[(Unity Catalog\nCatalog / Index layer)]
        end

        Temporal[Temporal Server]
    end

    IDE -->|sync/copy| VPS
    PlatformAPI --> Temporal
    PlatformAPI --> SurrealDB
    PlatformAPI --> PG
    PlatformAPI --> LiteLLM
    WorkbenchAPI --> PlatformAPI
    WorkbenchWeb --> WorkbenchAPI
    IntakeAPI --> SurrealDB
    IntakeAPI --> Temporal
    IntakeWeb --> IntakeAPI
    BrainAPI --> SurrealDB
    BrainAPI --> LiteLLM
    LiteLLM -->|NVIDIA NIM / OpenRouter| NIM[NVIDIA NIM / OpenRouter]
    n8n --> PlatformAPI
    Keycloak -->|OIDC| PlatformAPI
    Keycloak -->|OIDC| WorkbenchWeb
    Keycloak -->|OIDC| IntakeWeb
    SurrealDB -.->|SurrealFS| B2
    PG -.->|Journaling| B2
    Unity -.->|Delta Lake| B2
```

**Provenance**: `docs/HANDOFF-2026-11-11-orchestrator.md` (hosts, Coolify apps, stores), `docs/PROPRIA-PRODUCT-AND-ARCHITECTURE.md` (product map), owner ruling 2026-11-13 (VPS-only execution)

---

## DFD Level 0 — Ingestion to Analysis

```mermaid
flowchart LR
    Source[Sources\nMessages, Documents, AI Chats, Location] -->|upload/export| Intake[Intake Workstation]
    Source -->|direct| PlatformAPI[Platform API]
    
    Intake -->|CocoIndex + SurrealDB| IntakeNS[(intake namespace)]
    PlatformAPI -->|Temporal Workflow| Proffer[Proffer Workflow]
    
    Proffer -->|SBV SMS| DuckDB[(DuckDB ELT)]
    Proffer -->|Parser Bundles| DuckDB
    Proffer -->|ChatGPT/Claude/Gemini| DuckDB
    Proffer -->|Entity Extraction| Brain[Brain Consolidation]
    
    DuckDB -->|Normalized Records| IntakeNS
    Proffer -->|Raw Extractions| IntakeNS
    Proffer -->|Intermediate Cards| PlatformNS[(propria_platform namespace)]
    
    IntakeNS -->|Gather| Brain
    PlatformNS -->|Gather| Brain
    BrainNS[(brain tenant DBs)] -->|Gather| Brain
    
    Brain -->|Merge + Conflict Resolution| AnalysisNS[(analysis namespace)]
    AnalysisNS -->|Unified Retrieval| Workbench[Workbench UI]
    AnalysisNS -->|Unified Retrieval| LegalDesk[Legal Workdesk]
    AnalysisNS -->|Unified Retrieval| FamilyCourt[Family Court Workbench]
    
    Workbench -->|HITL Review| Evidence[Evidence Promotion\nseparate owner step]
```

**Provenance**: `docs/planning/intermediate-intelligence-20261113/PIPELINE.md`, `docs/HANDOFF-2026-11-11-orchestrator.md`, owner ruling 2026-10-30 to 2026-11-09 (store roles)

---

## DFD Level 1 — Go Pipeline + Brain Consolidation

```mermaid
flowchart TB
    subgraph GoEngine [Go Engine (modules/engine) - Temporal Activities]
        direction TB
        Acquire[Acquisition\nfile://, r2://, b2://] --> Detect[Detector\nformat-specific]
        Detect --> SBV[SBV SMS Parser\nStreaming]
        Detect --> DuckDBELT[DuckDB ELT\nText Extraction]
        Detect --> ParserRuntime[Parser Runtime\nChatGPT, Claude, Gemini, Docs]
        
        SBV -->|Raw Records| Normalize[Normalized Pipeline]
        DuckDBELT -->|Text Records| Normalize
        ParserRuntime -->|Parser Bundles| Normalize
        
        Normalize -->|Entities, Events, Works| EntityExtract[Entity Extraction Activities]
        EntityExtract -->|Proposals| Reconcile[Reconcile Entities]
        Reconcile -->|Merged| Commit[Commit to SurrealDB]
        
        Commit -->|Thread + Messages| ConvoExtract[Conversation Extraction]
        ConvoExtract -->|Upsert to SurrealDB| SurrealIntake[(intake namespace)]
        ConvoExtract -->|Extractions to SurrealDB| SurrealAnalysis[(analysis namespace)]
    end

    subgraph BrainConsolidation [INITE Brain Fork - Consolidation Engine]
        direction TB
        Gather[Gather Candidates\nintake + propria_platform + brain tenants] --> Merge[Merge Candidates\ncandidate-merge.ts]
        Merge -->|Alias DSU + Supersedes| Resolve[Resolve Conflicts\nfact-resolver.ts]
        Resolve -->|Bitemporal| Bitemporal[Bitemporal Resolution\nconflict-resolver.ts]
        Bitemporal -->|HITL Flags| WriteAnalysis[Write to analysis namespace]
    end

    subgraph HITL [Human-in-the-Loop Gates]
        direction TB
        ProfferHITL[Proffer HITL\nClassification Pipeline\nSignal-based] -->|Signal| BrainHITL[Brain Consolidation HITL\nMCP Tool Signal]
        BrainHITL -->|Approve/Reject| EvidencePromo[Evidence Promotion\nseparate owner step]
    end

    SurrealIntake --> Gather
    SurrealAnalysis --> Gather
    BrainTenants[(brain tenant DBs)] --> Gather
```

**Provenance**: `modules/Probata/probata/modules/engine/activities/` (entity_extraction.go, elt_structured.go, conversation_extraction.go), `modules/Probata/probata/modules/forks/inite-brain/src/ai/` (extractor-*.ts, candidate-merge.ts, fact-resolver.ts, conflict-resolver.ts), `docs/planning/intermediate-intelligence-20261113/PIPELINE.md`

---

## Service Topology (Live as of 2026-11-14)

```mermaid
flowchart LR
    subgraph Orchestration [Durable Orchestration]
        Temporal[Temporal 1.48\nGo SDK + temporalio Python]
        n8n[n8n 2.47\nVisual flow + agents]
    end

    subgraph Compute [Compute - Live Deployed]
        GoEngine[Go Engine\nmodules/engine\nprofferworker, parser, chunk]
        PyServer[Python Server\nserver/\nFastAPI + Temporal activities]
        WorkbenchAPI[Workbench API\nFastAPI]
        BrainAPI[Brain API\nINITE Fork\nNestJS 11 + TypeScript\nDeployed 2026-11-13\nCoolify: gqvp41flx6eri9ltcvdbu32o\n%% UNVERIFIED: Not deployed by THIS lane]
    end

    subgraph UnifiedAPI [Unified API Layer - Single Entry Point]
        LiteLLM[LiteLLM 1.110\nProxy + Admin API\nUnified Model Gateway]
        PlatformAPI[Platform API\nFastAPI\nUnified REST/GraphQL/MCP]
        WorkbenchAPI[Workbench API\nFastAPI\nUnified REST]
        BrainAPI[Brain API\nINITE Fork\nNestJS 11 + TypeScript\nDeployed 2026-11-13\nCoolify: gqvp41flx6eri9ltcvdbu32o\n%% UNVERIFIED: Not deployed by THIS lane]
    end

    subgraph Frontend [Frontend - Live]
        WorkbenchWeb[Workbench Web\nReact 19 + Vite + TanStack]
        IntakeWeb[Intake Web\nReact 18 + Vite + Tauri]
        LegalDesk[Legal Workdesk\nNext.js 16]
    end

    subgraph Models [Model Gateway - Live]
        NIM[NVIDIA NIM\nNemotron 3 Ultra / 3.5 Embed/Rerank]
        OpenRouter[OpenRouter\nClef, Solar Decide, Span-02, Decider]
    end

    subgraph Stores [Stores - Live]
        SurrealDB[(SurrealDB 4.0.1\nNamespaces: intake, analysis, brain, propria_platform)]
        PG[(PostgreSQL 18\nProcess journaling only)]
        DuckDB[(DuckDB 2.0\nELT / B2 connector)]
        B2[(B2 / salem-data)]
        Unity[(Unity Catalog\nDelta Lake)]
    end

    Temporal --> GoEngine
    Temporal --> PyServer
    n8n --> PyServer
    n8n --> BrainAPI
    
    %% Unified API Layer
    LiteLLM --> NIM
    LiteLLM --> OpenRouter
    GoEngine -->|Model calls| LiteLLM
    PyServer -->|Model calls| LiteLLM
    WorkbenchAPI -->|Model calls| LiteLLM
    BrainAPI -->|Model calls| LiteLLM
    
    %% All surfaces consume Unified API
    WorkbenchWeb -->|REST/GraphQL/MCP| PlatformAPI
    IntakeWeb -->|REST/GraphQL/MCP| PlatformAPI
    LegalDesk -->|REST/GraphQL/MCP| PlatformAPI
    WorkbenchWeb -->|MCP| BrainAPI
    WorkbenchAPI -->|MCP| BrainAPI
    
    PyServer -->|API| SurrealDB
    WorkbenchAPI -->|API| SurrealDB
    BrainAPI -->|MCP/REST| SurrealDB
    
    SurrealDB -.->|SurrealFS| B2
    PG -.-> B2
    Unity -.-> B2
```

**Provenance**: `docs/HANDOFF-2026-11-11-orchestrator.md`, `docs/planning/intermediate-intelligence-20261113/LIVE-READBACK-20261114.md` (Brain deployed 2026-11-13, not by this lane), `docs/agents/architecture.md`, `docs/agents/tech_stack.md`, Owner: "My preference is a unified API. Across all the surfaces."

**Provenance**: `docs/agents/architecture.md`, `docs/agents/tech_stack.md`, `docs/HANDOFF-2026-11-11-orchestrator.md`, `docs/agents/dependencies.md`

---

## Deployment View (Live as of 2026-11-14)

```mermaid
flowchart TB
    subgraph Workstation [Workstation]
        IDE[IDE + Git]
    end

    subgraph VPS [ovh-files (100.91.190.107) + ovh-app (100.72.169.40)]
        subgraph Coolify [Coolify Apps - Live]
            PlatformAPI[rz41wqhpjfh1rj796ixvjhfs\nPlatform API]
            WorkbenchAPI[Workbench API]
            WorkbenchWeb[Workbench Web]
            IntakeAPI[Intake API]
            IntakeWeb[Intake Web]
            LiteLLM[rikoni2ph5wcyv4zfedj0yve\nLiteLLM Proxy]
            Docstore[Docstore]
            n8n[n8n]
            Keycloak[Keycloak]
            BrainAPI[gqvp41flx6eri9ltcvdbu32o\nBrain API\nDeployed 2026-11-13\n%% UNVERIFIED: Not deployed by THIS lane]
        end

        subgraph Data [Data Layer - Live]
            SurrealDB[(SurrealDB 4.0.1\nNamespaces: intake, analysis, brain, propria_platform)]
            PG[(PostgreSQL 18\n:5432)]
            DuckDB[(DuckDB 2.0\n:8090)]
            Temporal[Temporal Server]
        end
    end

    subgraph External [External]
        B2[(B2 / salem-data)]
        NIM[NVIDIA NIM API]
        OpenRouter[OpenRouter API]
        KeycloakExt[Keycloak SSO]
    end

    IDE -->|sync/copy| VPS
    PlatformAPI -->|tailnet| Data
    WorkbenchAPI -->|tailnet| Data
    BrainAPI -->|tailnet| Data
    LiteLLM -->|HTTPS| NIM
    LiteLLM -->|HTTPS| OpenRouter
    Keycloak -->|OIDC| KeycloakExt
    SurrealDB -.->|SurrealFS| B2
    PG -.->|backups| B2
    Temporal -.->|persistence| SurrealDB
```

**Provenance**: `docs/HANDOFF-2026-11-11-orchestrator.md` (Coolify app IDs, hosts), `docs/planning/intermediate-intelligence-20261113/LIVE-READBACK-20261114.md` (Brain deployed 2026-11-13, not by this lane), `docs/agents/dependencies.md`

---

## Open Questions (Aligned with LIVE-READBACK-20261114.md)

| # | Question | Provenance | Status |
|---|----------|------------|--------|
| A1 | Exact SurrealDB namespace permissions for `analysis` write from Brain MCP tool | `docs/planning/intermediate-intelligence-20261113/INTEGRATION-DELTA.md` | Forward |
| A2 | HITL Signal schema for Brain consolidation (reuse `ClassificationBatchPipeline`?) | `server/temporal/classification_workflow.py` | Forward |
| A3 | Unity Catalog table shape for `casevault.index.files` (Delta Lake) | Owner ruling 2026-11-08/09 | Forward |
| A4 | Keycloak migration timeline (Authentik → Keycloak click-tests) | `docs/HANDOFF-2026-11-11-orchestrator.md` | Forward |
| A5 | SurrealDB tenant mapping for Brain `co_<companyId>` → single `analysis` namespace | `modules/Probata/probata/modules/forks/inite-brain/propria/STORAGE.md` | Forward |
| A6 | Exact `consolidate_to_analysis` MCP tool input/output schema | `docs/planning/intermediate-intelligence-20261113/PIPELINE.md` (forward) | Forward |
| A7 | DuckDB 2.0 Quack server deployment (standalone vs embedded) | Owner ruling 2026-11-09 | Forward |
| A8 | n8n 3.0 migration impact (breaking changes: queue mode, binary data, Code node timeout) | n8n 3.0 beta released 2026-11-03 | Forward |
| A9 | Brain deployment model: single-use/single-user, modify existing vs kill/redeploy | Owner: "It's only going to be used once by one user" | **Operational Decision Needed** |
| A10 | Chonkie chunk/source-coordinate bridge (G18) | `docs/planning/intermediate-intelligence-20261113/GAPS.md` | Forward |
| A11 | Runtime recipe binding for decision-model/NER/LangExtract | `docs/planning/intermediate-intelligence-20261113/IMPLEMENTATION.md` | Forward |
| A12 | Brain native handoff: install external pack in correct tenant | `docs/planning/intermediate-intelligence-20261113/IMPLEMENTATION.md` | Forward |
| A13 | Evidence promotion is separate owner step, not in pipeline | `docs/planning/intermediate-intelligence-20261113/LIVE-READBACK-20261114.md` | Confirmed |

---

**Traceability**: Every diagram element above traces to a specific file in the monorepo or a documented owner ruling. Items marked `%% UNVERIFIED` in Mermaid source indicate gaps listed above. `docs/planning/intermediate-intelligence-20261113/LIVE-READBACK-20261114.md` supersedes earlier statements about Brain deployment and evidence promotion in pipeline.