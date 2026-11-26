# Propria application blueprint, November 14, 2026

> Historical snapshot. For current document routing, see the [specification index](../blueprint/index.md).

**Mode**: hybrid (reverse for existing system + forward for consolidation delta)

**Generated**: 2026-11-14

**Source**: Propria monorepo at `E:/AI_Workspace/Projects/Propria` + Engram/CNF handoffs + owner rulings 2026-10-30 to 2026-11-13

---

## One-Paragraph Summary

Propria is a family-court case platform that ingests heterogeneous sources (messages, documents, AI chats, location data) into searchable context, enables human review with HITL gates, and consolidates extractions into a unified `analysis` namespace in SurrealDB for downstream retrieval and evidence promotion. The monorepo hosts five modules under `modules/`: **Probata** (Go/Temporal engine + Workbench), **Consignatio/Intake** (Tauri/React filesystem workstation), **Legal-desktop** (Advocatio legal workdesk), **Family Court Workbench** (Tauri desktop), and **Container Studio** (container/package management). A Brain fork (INITE) provides the consolidation engine — merging extractions from `intake` and `propria_platform` namespaces into the `analysis` namespace using deterministic merge logic (alias folding, supersedes union, MAX confidence) and decision-model routing (Clef, Solar Decide, Span-02). All heavy processing runs on VPS devbox (ovh-files/ovh-app tailnet); workstation is source-only.

---

## Navigation

| Layer | Document | Focus |
|-------|----------|-------|
| **1 — Architecture** | [`architecture.md`](../blueprint/architecture.md) | System context, DFDs, service topology, deployment |
| **2 — Structure** | [`structure.md`](../blueprint/structure.md) | ERD, component tree, agent topology, patterns |
| **3 — Features** | [`features.md`](../blueprint/features.md) | User flows, feature hierarchy, wireframes |

---

## Stack Snapshot

| Layer | Technology |
|-------|------------|
| **Orchestration** | Temporal 1.48 (Go SDK), n8n (visual flow) |
| **Compute** | Go 1.26.6 (engine), Python 3.12/3.11 (server/workers), Node 22/26 (UI), Rust (Tauri) |
| **Stores** | SurrealDB 4.0.1 (intake, analysis, brain), PostgreSQL 18 (process journaling), DuckDB (ELT) |
| **Search/Vector** | SurrealDB HNSW (vectors), Unity Catalog (catalog/index layer) |
| **Models** | LiteLLM proxy → NVIDIA NIM (Nemotron 3 Ultra), OpenRouter (Clef, Solar Decide, Span-02, Morph Reflex), Voyage/Jina (embeddings) |
| **Object Storage** | B2 (`salem-data` bucket) via S3 API |
| **Auth/Proxy** | Keycloak (replacing Authentik), ContextForge (MCP gateway) |
| **Deployment** | Coolify on ovh-app/ovh-files (tailnet), Docker Compose |

---

## Key Architectural Decisions (Owner Rulings 2026-10-30 to 2026-11-13)

| Decision | Ruling |
|----------|--------|
| **Store roles** | SurrealDB = data/vectors/graph/evidence; PostgreSQL = process journaling only; Weaviate retired; Neo4j dead |
| **Context-first ingestion** | All sources enter context searchable BEFORE review; no hash/custody/approval gates for context |
| **Single case identity** | Dev/Live share matter/court-case IDs; Dev writes blocked at API (409) |
| **Brain consolidation** | INITE Brain fork merges `intake` + `propria_platform` → `analysis` namespace |
| **Decision models** | Clef (tension), Solar Decide (relevance), Span-02 (strategy), Morph Reflex (deception) via LiteLLM |
| **VPS-only execution** | All processing on ovh-files/ovh-app; workstation is source-only |
| **Evidence promotion** | Separate owner-directed step; AI chats remain context, never evidence |

---

## Provenance

| Source | Type | Date |
|--------|------|------|
| `AGENTS.md` (root + modules) | Repository contracts | 2026-11-13 |
| `docs/PROPRIA-PRODUCT-AND-ARCHITECTURE.md` | Product definition | 2026-10-11 |
| `docs/HANDOFF-2026-11-11-orchestrator.md` | Operational handoff | 2026-11-11 |
| `docs/planning/intermediate-intelligence-20261113/` | Consolidation plan | 2026-11-13 |
| Engram `conv_bhltK4MQD4UVQZ4d5TMb7` | Owner decisions Nov 8-9 | 2026-11-08/09 |
| CNF `.cnf/memories/project_memory.json` | Session recall | 2026-10-04 to 2026-11-05 |
| `docs/planning/workbench-rebuild-20261018/` | Workbench rebuild plan | 2026-10-18 |
