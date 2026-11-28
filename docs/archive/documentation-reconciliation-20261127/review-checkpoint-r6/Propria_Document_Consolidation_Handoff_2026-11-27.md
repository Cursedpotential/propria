# Propria — documentation consolidation continuation

**Assignment:** Resume the existing project-wide documentation rework. This is a continuation, not a new architecture project. Date: November 27, 2026.

## 1. Scope and coordination

The other ChatGPT conversation owns the external catalog, search, storage-reconciliation and deployment work. Codex owns the previously delegated Logto/authentication migration. Your assignment is the overall Propria specification consolidation, definitions, boundaries, diagrams, and engineering governance. Do not start a competing catalog implementation, deploy infrastructure, retire Unity, change authentication, or modify source data. Record interface dependencies and coordinate through existing handoff mechanisms. Preserve the owner's decisions; distinguish current design from verified implementation.

## 2. Recover the existing checkpoint first

Read the attached `Propria_Docs_Updated_2026-11-27.zip` in order:

- `00_START_HERE.md` — master index, decision status vocabulary, source map, resume point.
- `PRP-001_Constitution_and_Governance.md` — purpose, hard invariants and authority.
- `PRP-002_System_Architecture.md` — system map, component ownership and workflow.
- `PRP-003_Data_Knowledge_and_Storage.md` — definitions, identity, atomic structure, persistence and storage policy.
- `PRP-004_Engineering_and_Agent_Operations.md` — progressive disclosure, harnesses and continuation.
- `PRP-005_Reconciliation_and_Compliance.md` — acceptance, enforcement, retirement and unresolved decisions.
- `Propria_Index_Recovery_2026-11-27.md` — historical inventory/reconciliation evidence, not current normative technology direction.
- `diagrams/architecture.svg`, `.png` and `.dot` — editable architecture baseline.

The unchanged original checkpoint is preserved in `Propria_Docs_Recovery_Original.zip`. Both packages are backups/review candidates, not yet the published authoritative repository specifications. Keep them distinct. If attachments are missing, recover the exact named PRP files and index report from the ChatGPT Library; the original November 25/26 revisions are there. The November 27 ZIP contains the newer catalog decisions.

## 3. Preserve the latest architecture decisions

- External/unprocessed corpus: DuckLake for persistent inventory and transactional catalog tables, DuckDB for bulk reconciliation and ELT, Tantivy for bulk lexical search. PostgreSQL retains DuckLake's internal catalog metadata; Parquet data belongs in a dedicated B2 prefix.
- Ingested knowledge: SurrealDB for normalized/derived information, appropriate application relational data, shared identity registry, graphs, full-text and vectors. Existing PostgreSQL authorities and infrastructure dependencies remain until their migrations are verified. PostgreSQL wire compatibility alone is not proof of DuckLake compatibility.
- Holdings is the existing shared discovery interface. Do not revive SuperIndex or create a second search service merely to integrate Tantivy and SurrealDB.
- Drive is the intended curated bulk storage and development library; B2 is selective operational/protected storage and currently holds the mixed corpus. R2 is legacy pending dependency reconciliation. The Google ecosystem is a development knowledge environment, not the application runtime.
- Preserve original source occurrences, content identity, version/locator history, atomic package boundaries, quality/recovery observations, and provenance. Deduplication must not break structure or erase source history. Library indexing is not ingestion. Container Studio owns adoption, container identity and membership; Intake coordinates placement; existing Go/Temporal owns durable orchestration. Context is not evidence until explicit promotion.
- SurrealFS is the logical workspace/filesystem-facing representation; the Drive integration remains a deferred design issue. No new per-container database or bucket requirement.
- Unity/Delta retirement is the target, not completed. The catalog conversation owns migration and validation. The 10,000-row SurrealKV pilot is superseded as the external inventory direction, not deleted. Do not treat it as the target.

## 4. Resume the actual unfinished documentation work

1. Use the source map in `00_START_HERE.md` and Engram checkpoint `conv_GlYqCzeRluIh_rqQ2-qOW`. Recover full relevant conversations and later owner corrections from November 11–27; expand older governing decisions when required. Read the existing `read-memories` skill if available. Use transcript searches and indexed retrieval rather than relying on summaries alone. Distinguish true owner messages from injected context and duplicate transcripts.
2. Inspect the canonical workstation working tree and GitHub main (`Cursedpotential/propria`). Use read-only status/diff/history and actual file contents. Inspect root and scoped `AGENTS.md`, `docs/blueprint`, `docs/agents-md-restructure`, `docs/DEAD-PIVOTED.md`, handoffs, receipts, the original intermediate-intelligence handoff and SurrealQL design referenced in the index. Identify current assignments before editing shared files. Do not create new branches/worktrees or sweep unrelated uncommitted changes. Use remote compute for substantial analysis.
3. Build a source-to-requirement disposition map: retained, superseded, reference, conflicting, pending. Reconcile requirements and terminology against owner corrections and actual code/service evidence. Do not silently redefine anything based on a donor implementation or an older document.
4. Extend the existing PRP set in place. Describe actual application/module boundaries, what each owns and does not own, identity and data authority, interfaces and dependency direction, workflow transitions, persistence and search, access and operational controls. Add clear, editable diagrams for the system context, component/data ownership, discovery-to-ingestion-to-evidence lifecycle, and development versus runtime boundaries. Distinguish logical from deployment topology. Preserve any applicable source-specific schemas and intermediate-work contracts.
5. Maintain one TBD register and decision-status vocabulary (OWNER, RECOVERED, TARGET, TBD, OBSERVED). Resolve confirmed decisions, keep real conflicts visible, document implementation gaps and acceptance evidence. Do not invent exact namespaces, schemas, service mappings or APIs without inspecting them.
6. Define a single coherent specification hierarchy and progressive disclosure for Claude, Codex, Gemini and ChatGPT. Reuse existing root/module instructions, skills, shared context and CI/enforcement rather than introducing another coordination system. Map obsolete instructions to archive/replacement; do not delete required history.
7. Produce a consolidated review-ready set, change/disposition report, diagrams, requirement-to-acceptance matrix, unresolved decisions and next implementation assignments. Reconcile with the current repository locations before publishing. Do not present an unverified candidate as deployed or authoritative. Preserve the working checkpoint and exact source references at each meaningful milestone.

## 5. Completion criteria

The result is one coordinated, concise active specification system—not a parallel documentation tree, generic system redesign, or collection of summaries. A new agent should understand the whole platform from the top-level map and retrieve precise local contracts on entry into a subsystem. Every major capability must have a clear owner, explicit non-scope, inputs/outputs, data authority, relevant dependencies and testable acceptance conditions. Every unresolved issue must have a specific blocker and next action. Continue the existing work autonomously within these limits and report concrete findings, not repeated planning or promises. Do not ask the owner to reconstruct lost context that is already available in the recovered files or source records.

