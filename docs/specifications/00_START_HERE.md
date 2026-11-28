# Propria working specifications

**Working baseline — 2026-11-27.** This is the single shared specification entry point. The owner approved the structure and archive-first sequence. Explicitly approved owner decisions govern; TARGET and TBD clauses remain under review. This is not a final publication, schema apply, or claim of live implementation.

## Progressive discovery

Read only the applicable specification(s), then the owning module's AGENTS.md and exact task-specific contract. Do not preload all five documents or traverse archives during normal work. Expand dependencies only when touched. The original Intermediate Work Products and corrected graph contracts remain governing for processing/derived work until their specific replacement is reconciled.

| Area | Shared specification |
|---|---|
| Purpose, authority and invariants | [PRP-001 — Governance](PRP-001_Constitution_and_Governance.md) |
| Component ownership and workflow | [PRP-002 — Architecture](PRP-002_System_Architecture.md) |
| Databases, identity, data and storage | [PRP-003 — Data and storage](PRP-003_Data_Knowledge_and_Storage.md) |
| Development, agent coordination and context | [PRP-004 — Engineering and agent operations](PRP-004_Engineering_and_Agent_Operations.md) |
| Reconciliation, requirements and acceptance | [PRP-005 — Reconciliation and compliance](PRP-005_Reconciliation_and_Compliance.md) |

## Module routing

| Scope | Actual module entry point | Module documentation |
|---|---|---|
| Container Studio, Vault, Intake | [Consignatio](../../modules/Consignatio/AGENTS.md), [Intake](../../modules/Consignatio/Intake/AGENTS.md) | [Consignatio docs](../../modules/Consignatio/docs/), [Intake docs](../../modules/Consignatio/Intake/docs/) |
| Probata processing, Brain, Analysis, Workbench | [Probata](../../modules/Probata/probata/AGENTS.md) | [Probata docs index](../../modules/Probata/probata/docs/INDEX.md) |
| Geo | [Vestigia](../../modules/vestigia-geodata_processor/AGENTS.md), [Geo implementation](../../modules/vestigia-geodata_processor/vestigia/AGENTS.md) | [Geo docs](../../modules/vestigia-geodata_processor/vestigia/docs/) |
| Advocatio | [Legal-desktop](../../modules/Legal-desktop/AGENTS.md) | [Legal docs](../../modules/Legal-desktop/docs/) |
| Family Court | [Family Court](../../modules/family-court/AGENTS.md) | [Workbench docs](../../modules/family-court/workbench/docs/) |
| Domain MCP tools | [tool-runner](../../modules/tool-runner/AGENTS.md) | [Owning module](../../modules/tool-runner/) |

Each module owns its local specifications, contracts, schemas, migrations and runbooks. Follow narrower AGENTS.md files when entering their scope. No active path depends on a junction. See [archive navigation](../archive/index.md) only for history and audit.

## Current decision and assignment sources

- [Documentation ADR](../decisions/2026-11-27-documentation-structure-and-terminology.md) — accepted structure, standard terminology and progressive disclosure.
- [Holdings decision](../decisions/2026-11-27-holdings-storage-boundaries.md) — current external inventory/storage boundary.
- [Stele task TASK-11](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-11) — current consolidation, dependencies, implementation backlog and review status; [KNOW-14](https://app.stele-ai.dev/p/propria-bhian/nodes/KNOW-14) — PostgreSQL operational state vs Platform index.
- Engram project `Propria`, continuation `conv_GlYqCzeRluIh_rqQ2-qOW` — original decisions, history and handoffs.
- [Original Intermediate Work Products](../planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/START_HERE.md), [corrected graph design](../planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/README.md), [coverage](../planning/intermediate-intelligence-20261113/COVERAGE.md) — scope-specific governing sources retained pending detailed replacement.
- [Historical review checkpoint](../archive/documentation-reconciliation-20261127/review-checkpoint-r6/00_START_HERE.md) — audit-only evidence and source map.

When source or docs disagree, follow the latest applicable explicit owner decision. Record real conflicts and unresolved implementation gaps in Stele; do not silently redefine contracts. Final owner review remains required. No current Docstore publication, runtime change or data migration is implied.
