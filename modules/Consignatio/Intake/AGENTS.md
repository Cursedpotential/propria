# Intake — Application Contract

## Progressive discovery

Start with the [root guide](../../../AGENTS.md) and [shared specification index](../../../docs/specifications/00_START_HERE.md). Read PRP-002 and PRP-003 only when relevant to the task. Read the [parent Consignatio guide](../AGENTS.md), then [local architecture](docs/ARCHITECTURE.md) and only relevant backend/interface docs. Descend into narrower AGENTS.md files and exact executable contracts when touching those paths. Do not load unrelated module trees, legacy designs or archive snapshots as instructions. Current approved owner decisions and scoped contracts govern; historical names or plans below are not independent authority.


**Intake** is the multifaceted CocoIndex-based filesystem workstation. Read parent [AGENTS.md](../AGENTS.md) first.

## Current Owner Direction — 2026-10-28: Fresh Integrated Rebuild

Recreate context database, Intake, processing, UI and tools as fresh integrated Propria implementation. Reuse useful existing code and stopped workers work, not obsolete architecture.

- **Store roles:** PostgreSQL = operational processing state, checkpoints and receipts; Temporal = workflow history; SurrealDB Platform = adopted-source index; Reference, Brain and Analysis own scoped knowledge. Holdings is the external discovery interface. DuckDB is the ELT/query engine. Weaviate and Neo4j are retired for platform. See PRP-003 §4.
- Preserve originals, source occurrences, versions, provenance, created work
- Preserve applicable existing donor capabilities and the approved SurrealFS direction; reconcile exact integrations against current scope before work
- Use existing infrastructure, one current working copy and one backup
- No placeholders or automatic evidence promotion

## Three-System Boundary (owner 2026-09-12)

- **CCC** = project-local CocoIndex Code indexes only
- **Intake** = CocoIndex-based filesystem workstation (SurrealDB normalized data/relationships, multimodal tools)
- **Docstore** = CocoIndex + SurrealDB for project documentation

Keep apps, tracking state, locks, configuration and target ownership isolated. Shared technology ≠ shared runtime.

## Organizing Workflow

Find → group → compare → decide → move, with selection-aware agent beside human.

- Use shared Holdings discovery for external catalog/index operations; bounded detector/preview is not adopted ingestion or unsolicited message-body indexing
- Retain metadata/status for unknown, unsupported, broken, empty, unhydrated entries without incidental hydration
- Exact copies may share content processing, but preserve every occurrence and provenance
- Different formats, independent exports/devices, corroborating copies stay distinguishable
- Downstream exclusion does not require removal from organizing index
- Deduplication never grants deletion authority

## Architecture

- One React application + one Tauri host; backend stays in `backend/`
- `src/app/` composes features; `src/features/` owns UI workflows; `src/domain/` holds framework-free identities/rules
- External effects stay in adapters
- Never directly connect renderer to privileged database credentials
- Source, machine proposal, human annotation remain separate
- Review status is not legal acceptance or authorization to move/delete source files
- Reuse actual processing internals; current Holdings and SurrealDB storage responsibilities are defined in PRP-003, not inferred from historical lake outputs
- Xplorer is retired; retain donor functionality only where approved in the current application
- Filesystem CocoIndex app + Surreal filesystem graph separate from downstream evidence indexing/analysis
- Indexes assist ordinary browsing/organization; not approval prerequisites

## Execution

- Run frontend commands here, not at Vault root
- Keep tests scoped to this application's source; do not recurse into sibling build-kit/vendor projects
- Do not use `ccc` as this application's launch/index command
- Keep instance identifiers, ports, state and worker limits explicit and isolated
- Read `docs/DEVELOPMENT.md` before changing module boundaries
- Never let a frontend demo stand as a claim that the backend really executed

## Reading Map

- `docs/DEVELOPMENT.md` — commands, module boundaries, "Filesystem index and graph"
- `docs/XPLORER-FIRST-2026-09-11.md` — historical source only; do not revive Xplorer
- `docs/UNIFIED-PROJECT.md` — structure, integration boundaries
- `docs/ATOMIC-UNITS.md`
- `backend/docs/UNIFIED-WORKBENCH-PLAN.md`
- `backend/docs/MASTER-TODO.md`
- `backend/docs/DOCUMENT-HANDLING-AND-DEDUPE.md`

Load only exact files needed, not whole plan collection. Run receipts are in `docs/`. Source and evidence data do not belong in notes.

---

_Byline: Restructured 2026-11-17. Original 6,580 bytes → ~1,800 bytes. Detailed claude-reflect learnings and historical notes moved to `docs/`._
