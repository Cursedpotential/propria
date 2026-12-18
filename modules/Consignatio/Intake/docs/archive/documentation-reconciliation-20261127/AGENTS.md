**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Intake — Application Contract

**Intake** is the multifaceted CocoIndex-based filesystem workstation. Read parent [AGENTS.md](../AGENTS.md) first.

## Current Owner Direction — 2026-10-28: Fresh Integrated Rebuild

Recreate context database, Intake, processing, UI and tools as fresh integrated Propria implementation. Reuse useful existing code and stopped workers work, not obsolete architecture.

- **Store roles:** PostgreSQL = process/metadata journaling only; SurrealDB = normalized data, graph, vectors, agent memory; DuckDB = separate server; Weaviate = retired; Neo4j = sidelined
- Preserve originals, source occurrences, versions, provenance, created work
- Synapse, INITE Brain, Taro, RAGFlow and SurrealFS integrations remain required
- Use existing infrastructure, one current working copy and one backup
- No placeholders or automatic evidence promotion

## Three-System Boundary (owner 2026-09-12)

- **CCC** = project-local CocoIndex Code indexes only
- **Intake** = CocoIndex-based filesystem workstation (SurrealDB normalized data/relationships, multimodal tools)
- **Docstore** = CocoIndex + SurrealDB for project documentation

Keep apps, tracking state, locks, configuration and target ownership isolated. Shared technology ≠ shared runtime.

## Organizing Workflow

Find → group → compare → decide → move, with selection-aware agent beside human.

- Index readable unique content before classification or evidence acceptance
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
- CocoIndex = pipeline; SurrealDB = normalized data, graph, vectors; Lance/Parquet = distinct lake outputs to B2
- Xplorer = immediate native file-manager implementation under `xplorer-copilot-buildkit/xplorer-copilot/`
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
- `docs/XPLORER-FIRST-2026-09-11.md` — file-manager work, native bootstrap
- `docs/UNIFIED-PROJECT.md` — structure, integration boundaries
- `docs/ATOMIC-UNITS.md`
- `backend/docs/UNIFIED-WORKBENCH-PLAN.md`
- `backend/docs/MASTER-TODO.md`
- `backend/docs/DOCUMENT-HANDLING-AND-DEDUPE.md`

Load only exact files needed, not whole plan collection. Run receipts are in `docs/`. Source and evidence data do not belong in notes.

---

_Byline: Restructured 2026-11-17. Original 6,580 bytes → ~1,800 bytes. Detailed claude-reflect learnings and historical notes moved to `docs/`._
