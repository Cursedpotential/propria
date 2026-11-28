# PRP-004 — Engineering & agent operations

**Status:** continuation review candidate · 2026-11-27 · [index](00_START_HERE.md)

## 1. Continuity failure and required operating model

**OWNER.** Agents repeatedly restart partially completed assignments, ignore documents and handoffs, and produce nearly identical competing implementations. This must stop. The solution is a clear specification hierarchy, shared development knowledge and hard enforcement—not another pile of instructions or a new coordination platform.

**RECOVERED.** The repository already contains a Nov 17 progressive-disclosure restructure and cross-agent Engram requirements. Root and module-level `AGENTS.md` exist. Commits `54cb35241`, `2a22c71ba`, `e2e2fd068`, `dcd6e2c75` were identified in Engram receipts; confirm actual code before reusing. Build on these existing mechanisms. The Nov 24 owner directive establishes one working tree and main: no new branches or worktrees; useful work is committed with explicit paths; no abandoned changes. This supersedes any earlier branch-per-agent suggestion.

## 2. One specification hierarchy, progressively disclosed

**OWNER.** Agents receive enough high-level context to understand the whole project and applicable boundaries, then progressively load relevant details as their work enters a subsystem, directory, dependency or task. Avoid loading every specification into every context window.

| Level | Content | Retrieval policy |
|---|---|---|
| Global | Short constitution, continuation rules and critical invariants | Always loaded |
| Platform | Condensed architecture, component ownership and directory routing | Always accessible; concise baseline at startup |
| Subsystem | Purpose, scope/non-scope, owner, data contract and interfaces | Required when entering its scope |
| Module / dependency | Relevant local constraints, cross-component contracts and acceptance checks | Required when touching paths or shared interfaces |
| Assignment | Existing identity, owner, checkpoint, source baseline and next unfinished requirement | Loaded on claim/resume |
| Procedure / reference | Skills, detailed technical docs, historical decisions, research | On demand; historical material never governs automatically |

Directory scope alone is insufficient for cross-module dependencies. The governing requirements must follow actual changes: entering a path or touching a contract triggers relevant inherited and dependency-linked specifications. A parent constraint cannot disappear as detail is loaded. Do not front-load lengthy documents via unconditional imports when a short pointer plus required contextual retrieval suffices. Use existing manifests/routing if possible. Avoid a new standalone resolver or catalog unless a demonstrated gap requires it.

**TARGET.** Keep canonical normative definitions in shared specs, not separate duplicated Claude/Codex/Gemini files. Use native harness entry points (existing `AGENTS.md`, Claude and Gemini instruction/rule configurations, shared Agent Skills and existing context tooling) as thin delivery mechanisms. Inspect exact installed versions and loading semantics; do not assume all harnesses interpret imports, nested instructions, Skills or hooks the same way. Generate or validate compatible adapters from a single source. Gemini app/Drive customization may reference the shared library but is not equivalent to local coding-harness enforcement. Actual directory structure is `modules/`, not a newly invented `services/` tree. A compact root and selected subsystem summaries are more important than a fixed token number; measure context budgets and do not duplicate content for each harness.

## 3. Continuation duties (not a new blocking preflight gate)

**RECOVERED / TARGET.** Before material work:

1. Resolve the existing task and governing spec/revision. Search Engram and read full relevant conversations plus later corrections. Read existing documentation and active handoffs before editing.
2. Inspect current local canonical tree and GitHub main; identify relevant uncommitted/untracked work, actual modules and code paths, active agents and overlapping assignments. Coordinate through existing bridge/assignment mechanisms. Do not discard unfinished work or create a replacement assignment merely because a session changed.
3. Resume the earliest unfinished requirement or resolve a documented blocker. Establish ownership of the affected files/scope to avoid simultaneous conflicting edits on the one tree. Prefer minimal scoped, explicit-path changes.
4. Execute the approved workflow, using relevant skills and contracts. No one-off bypasses, parallel implementations, duplicate registry or hardcoded configuration workaround. If a required contract is contradictory or unavailable, surface the conflict rather than choosing silently.
5. Verify actual behavior against acceptance criteria, record changed paths/commit and evidence, update existing task checkpoint and publish material decisions/results to Engram using the existing convention. The next agent should be able to continue without reconstructing the whole assignment.

The Codex exemption from a blocking preflight is preserved (Nov 26 handoff; root AGENTS handoff convention). Reading and coordination remain duties before edits; do not install another mandatory human approval or prevent unrelated work while a review is pending. Use existing task/issue/handoff records and bridge rather than creating a new task management application. Exact atomic claim or scope-lock implementation is TBD-007. Shared instructions alone cannot prove compliance. Engineering mechanisms may automatically block unauthorized edits/merges, not add unrelated end-user approvals.

### Documentation consolidation review boundary (OWNER, latest instruction)

For each subsystem/specification step, search Engram for topic-specific discussions across a rolling 28-day minimum window (extend earlier for originating decisions), retrieve relevant complete conversations, and recover original owner statements and later corrections from Claude Code, Codex and OpenCode logs using the existing read-memories/DuckDB skill. Distinguish actual owner text from guardian/review projections, injected histories, tool results, agent summaries and duplicate messages. Record source IDs/timestamps, scope, evidence and limitations. Keep bulk processing on the VPS and bounded read-only inspection on the workstation. Check source/code/assignment evidence before editing. Engram records and historical decisions are not automatically authority without the later-correction check.

Before writing final specifications, present the overall reconciled direction, material conflicts, alternatives and recommended resolutions to the owner for explicit confirmation. This is a documentation decision boundary, not a mandatory agent startup gate or an additional application workflow approval. Research, draft reconciliation and unrelated work may continue before confirmation. No final/canonical publication on silence or assumed approval. Record the owner's actual disposition and resolve the affected candidate clauses before final authoring. **OWNER, November 27:** use `/hyperfocus` rules to present genuine conflicts and keep moving. Use the existing HITL/disposition register, with exact conflicting sources, concise decision context, meaningful lettered options, consequences and a recommendation; keep the decision pending until the owner explicitly answers. Continue independent research, code inspection and review-draft reconciliation while any material decision waits. Do not ask again about settled directions or introduce additional operational approval gates. The exact installed hyperfocus command was unavailable in this session; the recovered global instruction draft establishes structured communication, confirm-before-material-design-change, capability discovery, authority then recency, no approval by silence and continued verification. Use those verified rules; do not claim the skill itself ran. See PRP-005 §9 and §13.

## 4. Handoff and memory

A handoff is a continuation record, not a replacement plan. Reuse the existing assignment identity and topic. Include governing spec ID/revision, owner/current contributor, source baseline and exact paths, what is done, evidence, known blockers, unverified claims and next actionable step. State which other agents own adjacent work. Never mark incomplete work finished simply because it was handed off.

**RECOVERED.** Engram convention: `Propria | YYYY-MM-DD | topic`, tags `propria` plus relevant topics. Search project and full conversations before decisions; record owner statements verbatim with source context; agent summaries are separate labeled messages. Verify publication by readback and disclose failures. Avoid storing credentials or secrets. Use existing agent-to-agent bridge to coordinate active work; use Drive/Notebooks to preserve and discover development knowledge and references, not as a second competing task state. Keep project engineering knowledge distinct from runtime case intelligence.

## 5. Execution and repository policy

**RECOVERED.** One monorepo, one canonical working tree and main. Inspect local versus remote before modifications; commit scoped useful work rather than leave it abandoned. No new branches/worktrees under the Nov 24 directive. Do not overwrite another agent's edits or force reset to hide them. Existing branches/worktrees require deliberate reconciliation under current instructions, not automatic deletion.

The Nov 13 standing rule is remote VPS devbox execution for builds, dependency installs, lint/tests, application execution and processing; Windows is editing/inspection, Git and orchestration. A Nov 24 statement requesting direct real-file verification and no devbox tests occurred in a specific failing placement task; reconcile scope with the standing rule rather than universally move testing to Windows or assume a blanket permission to test production. Actual end-to-end evidence matters more than an arbitrary number of tests. If a required environment is unavailable, disclose the blocker and do not silently change execution environment.

## 6. Required engineering specification shape

Use a shared template or adapt existing one. Every subsystem needs stable identity and revision; purpose; scope and explicit non-scope; data ownership and persistence; dependencies; interfaces; invariants; lifecycle; failure/recovery behavior; permissions; acceptance criteria and migration/retirement plan. Reference global rules rather than duplicating them. Use machine-readable contract schemas for enforceable parts and human-readable Markdown for rationale and context.

Recommended reusable procedures (not authority): resume existing assignment; specification reconciliation; refactor; migration; verification; handoff; retirement; library curation. Reuse existing Skills where present; don't create a new collection of Skills before checking current library and harness support.

Source basis: current discussion; R1, R2, R8; E9, E10, E13; local Nov 17/24 transcript excerpts. Exact context resolution and hard-enforcement implementation remain TBD-007; see PRP-005.

## 7. Existing instruction delivery and operational controls

**OBSERVED:** the existing root imports `propria-hard-rules.md`, `propria-workflow.md`, `propria-dispatch.md`, `propria-environment.md` from `docs/agents-md-restructure/`. Keep these files as existing delivery points; do not install another competing instruction tree. The blueprint index routes owner rulings, original graph/work-product contracts, closest module AGENTS and dated receipts. The current `docs/canon/README.md` is a draft per the index, not a silently activated alternative.

- Root: purpose, owner invariants and pointers only. Module/dependency entry: applicable local AGENTS and governing contracts. Task: existing handoff and Engram, with actual scope/assignment. Detailed historic receipts on demand. Preserve source material and the owner-approved hard rules; verify each harness's actual loading and scope resolution before changing it.
- One tree, one writer per file, explicit-path staging; inspect local versus remote and current ownership. Pull before scoped commits under existing collaboration rules, without overwriting concurrent work. Do not use broad staging to clear unrelated changes. Read `COORDINATION.md` where applicable. Use the existing A2A bridge for coordination, not as authorization to bypass a blocked operation.
- Handoff filename `HANDOFF-YYYY-MM-DD-<topic>.md` in owning module `docs/handoffs/` or cross-module `docs/handoffs/`; carry DEAD, PIVOTED, RULINGS, UNCOMMITTED, BLOCKED ON OWNER, then objective, evidence and resume point. Record owner turns verbatim and agent replies verbatim in Engram; separate summary explicitly. Read back. A dated receipt is not an instruction override.
- Verify real service and real workflow, not mocks, synthetic fixtures or green builds as acceptance. Existing schema/fixture tests are narrower checks and remain useful but do not satisfy deployment acceptance. Remote execution and scoped test-data cleanup remain required. Existing rule to fix forward and one live service per capability does not grant authority to deploy or change real source data.
- One definition for shared settings (models, hosts, queues, storage, format IDs); no hardcoded fallback. Existing LiteLLM, tool-runner and access controls are not redesigned here. Current authentication migration belongs to Codex; historical Keycloak topology is not authoritative. Exact resulting auth contracts require that lane's readback.

[Workflow rules](https://github.com/Cursedpotential/propria/blob/66d20159aa7ba7ac9de101f26480323139b82cd1/docs/agents-md-restructure/propria-workflow.md) · [Dispatch rules](https://github.com/Cursedpotential/propria/blob/66d20159aa7ba7ac9de101f26480323139b82cd1/docs/agents-md-restructure/propria-dispatch.md) · [Environment rules](https://github.com/Cursedpotential/propria/blob/66d20159aa7ba7ac9de101f26480323139b82cd1/docs/agents-md-restructure/propria-environment.md) · [Root guide](https://github.com/Cursedpotential/propria/blob/66d20159aa7ba7ac9de101f26480323139b82cd1/AGENTS.md). CI/hook changes and installed harness behavior remain TBD-007; no enforcement mechanism was installed in this review pass.

## 8. Monorepo-wide source recovery and documentation change control

**OWNER, Nov 27:** check all documentation and planning directories across the monorepo, not only root `docs/`; graph, table and schema specifications require complete field/constraint-level reconciliation. Include module AGENTS, design contracts, schema/migration files, relevant code contracts and historical material, with scope and provenance. Do not bulk promote donor guidance, archived decisions, generated material or older snapshots. All material requirements must have a current destination or a justified historical disposition before archival.

Before each substantive scoped decision, refresh Engram for the latest correction and at least 2–4 weeks of history (current review uses Oct 30–Nov 27, expanding farther back for governing sources). Use RDC and the existing DuckDB `read-memories` skill for exact Codex/Claude/OpenCode source turns; distinguish relay/watcher/guardian/injected context from authored messages. Use Storage Read for bounded authorized metadata/location retrieval and Docstore to discover source candidates/flags, checking the original checked-out file and its revision. MemSearch is useful when operational; a failed recall/status is a documented coverage gap, not an excuse to fabricate or claim completeness. In this pass Docstore returned historical documents, some still marked active despite newer decisions; those flags are leads, not final authority. Do not conflate Docstore's Markdown-only search coverage with complete source/schema inventory.

Recheck local `main`, remote main and overlapping assignments before writing. The catalog lane's dated decision record (R10 local commit `8b482487c`) is incorporated as a source, not an instruction to redo its work. No final repository publication or archive moves before the owner confirms the reconciled direction and genuine material conflicts. Use existing root/module routing and actual schema contracts, not an additional context system. No new runtime approval gates.

**Downstream Docstore publication (OWNER, Nov 27):** the document consolidation and owner confirmation must be completed, Codex's server repairs must be verified, and Docstore must be redesigned before the approved set is pushed to it. Existing Docstore search can assist recovery but this assignment must not write to Docstore, promote a draft, launch a resync/reindex, change its flags, migrate its schemas or assume current server health. Preserve Git source/revision and owner authority as the basis for publication; historical material must be distinguishable and must not be presented as active guidance. Keep exact historical decisions and applied migration receipts retrievable. The redesigned Docstore's precise authority/indexing/routing, schema and cutover contract will be reconciled and reviewed at that later stage; do not establish it by copying an old design. See PRP-005 §12 for the observed duplicate/divergent schema roots.

