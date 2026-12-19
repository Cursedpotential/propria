**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# AGENTS.md — Propria Monorepo

One Git repository, modules under `modules/`. Read the selected module's own `AGENTS.md` before editing it.

## ⛔ THE GOAL: THE INTERMEDIATE WORK PRODUCTS

Cells, packages, detectors, parsers, the engine and the tables are plumbing. They exist to produce the **intermediate work products** in Matt's original handoff. Those are the centre of this project. Judge every task by one question: does it move a typed record, tied to its source words, toward them?

- **Typed objects from every conversation** (messages and AI chats): assertion, event candidate, observation, recollection, thought, question, evidence lead.
- **Six intermediate artifacts:** Conversation Analysis Packet, Event Reconciliation Record, Evidence Assessment Card, Issue Analysis Card, Investigation Gap Ticket, Change Impact Record.
- **Behaviour records, good and bad**, with contradictions and changed stories.
- **Eight living outputs they feed:** Evidence and Assertions; Chronology and Events; People and Witnesses; Parenting and Orders; Issues and Proof; Investigation and Discovery; Case Strategy; Litigation and Hearing Package.

Design: [Analysis graph specification](modules/Probata/probata/docs/specifications/analysis-graph.md). Exact schema and source-specific contracts are separate and discovered through the owning module.

## ⛔ HARD RULES — every task, every agent, until the owner says otherwise

Owner, 2026-11-29 18:21 EST: project-wide, for the duration of the project.

1. **Cross-reference Engram and Stele at every task.** Before starting and before each decision, search both for the owner's rulings and the existing assignment.
2. **Commit and keep everything updated.** Commit and push each finished piece. Update the Stele task, the handoff and Engram as the work moves.
3. **Follow the assignments; close tasks in order.** Finish each task from start to completion before taking the next. No half-done work.
4. **No temporary deployments.** No candidate, trial or parallel stacks.
5. **No extra guardrails in the application code** unless they are absolutely necessary. (This is about what we build. The hooks and rules that govern agent sessions are separate; owner 2026-12-02.)
6. **No extra complications.** Keep it as simple as possible.
7. **Check everything against everything before acting.** Owner, 2026-12-02 12:10: "EVERYTHING GETS CHECKED AGAINST EVERYTHING BEFORE, THATS HOW FUCKING SYSTEMS WORK". Applies to every agent.
8. **Log every file move and consolidation.** Owner, 2026-12-15. Before changing files, persist the operation ID, time, actor, exact source and intended destination, source version or digest, and size in a durable owner-readable ledger outside the affected folders. Record the verified destination identity and size, the observed source disposition and the receipt or failure. Record folder removals too. Preserve incomplete entries across interruption. Mark reconstructed history and unknowns explicitly. Keep private paths and evidence out of Git. A copy with the source still present is not a completed move.

## Progressive discovery

1. Start at [docs/specifications/00_START_HERE.md](docs/specifications/00_START_HERE.md), the single working specification index. Read only the relevant shared PRP(s).
2. Enter the owning module using its AGENTS.md and local documentation routes. Read narrower AGENTS.md, schemas, contracts and runbooks only when the task touches that scope or dependency.
3. For processing, extraction, graph, schema and derived-work changes, follow [Analysis graph design](modules/Probata/probata/docs/specifications/analysis-graph.md) and the relevant module contract. Unreconciled original contract obligations are tracked in Stele TASK-11/23 and recovered through targeted source audit.

Active specifications and contracts contain current requirements only. Historical decisions, research, old instructions and superseded designs are audit sources, not active guidance. Use exact module paths. Do not traverse archives, follow archive junctions or import historical handoffs into normal context. Recover unresolved clauses by targeted audit and update the correct current contract; do not adopt an entire mixed document.

**Owner directive:** make code match approved plans, not the plans match the code. Preserve each applicable intermediate-work contract, exact field meaning, typed relationship and source/version lineage. Resolve genuine conflicts through TASK-11; this does not authorize DDL or data moves.

## Engineering standards

Follow [shared engineering standards](docs/specifications/standards/engineering.md). Do not import superseded rule collections. Preserve source integrity, one definition per contract, explicit-path changes, authorized execution and real acceptance.

## Workflow & Collaboration

[Workflow rules](docs/agents-md-restructure/propria-workflow.md) — read the relevant sections for coordination, evidence, changes and handoffs.

## Dispatching Agents

[Dispatch rules](docs/agents-md-restructure/propria-dispatch.md) — read before delegation.

## Environment & Tooling

[Environment and tooling](docs/agents-md-restructure/propria-environment.md) — read when choosing tools, execution environments or deployment.

## Run on VPS Devbox — Not Owner's Workstation

**Owner directive, 2026-11-13: sync or copy the code to the existing VPS devbox and run it there.** Every module and every command, including dependency installation, formatters, lint, type checks, unit/integration tests, builds, application servers, workers, browser automation and data-processing jobs.

1. Edit and inspect source locally; use Git and transfer/orchestration tools locally.
2. Sync or copy the exact source being checked into an isolated task directory in the existing VPS devbox.
3. Enter that remote directory and run the module's commands **inside the devbox**.

Coolify production builds/deployments and live verification also run on the VPS.

## Coordinate through Stele and Engram

Identify Propria first. Recall current decisions, gaps and tasks in Stele project `propria-bhian`; recover original discussion and handoffs in Engram project `Propria`. Check for an existing assignment and claim authorized work before changes; update evidence and remaining work. Link dated Engram handoffs from Stele. Include existing assignments in the backlog without taking another agent's claim. If unavailable, disclose and leave a short handoff. No new blocking preflight gate.

**Owner directive, 2026-11-13: every agent checks and updates the shared Engram records so chats can coordinate.** At session start and before a design, scope or implementation decision, search Engram for the relevant current owner decisions, corrections, ongoing work and handoffs.

- Use `search(project="Propria", query="<task/module/topic>", limit=10)` and read the full relevant conversations.
- Filing convention: `Propria | YYYY-MM-DD | <topic>` for conversation title, `propria` plus module/topic tags.
- **Engram records verbatim, not summaries** (owner, 2026-11-16 19:46). Every owner message saved exactly as sent. Agent replies saved verbatim. Summary only as separate labelled message.
- Readback check: after saving, `get_conversation` and confirm owner text is byte-for-byte.

Governing convention: Engram `conv_YpcMrCPvDxf07nbSPrHiy`, including its 2026-10-17 clarification.

## Dead / Pivoted Systems

Check `docs/DEAD-PIVOTED.md` before using any legacy system name. Do not resurrect:
- **Superindex** → killed; Holdings is the replacement interface, with DuckLake/Tantivy/embedded SurrealKV target (Unity retirement only after verified migration)
- **Walk process / as-live walks** → killed, Tri-temporal system
- **Agno** → retired
- **AgentOS** → retired
- **Weaviate** → retired for platform
- **Neo4j** → dead

## Module Routing

| Module | Path | Owns |
|--------|------|------|
| Probata | `modules/Probata/probata/` | Source processing, context and reviewed Analysis; Evidence design deferred |
| Consignatio | `modules/Consignatio/` | Vault, Studio adoption/placement, retained Intake processing, native readers and workspace interfaces |
| Vestigia | `modules/vestigia-geodata_processor/` | Location data, geo analysis |
| Legal-desktop | `modules/Legal-desktop/` | Advocatio, AI Legal Team |
| Family-court | `modules/family-court/` | FL-MCP workbench |
| tool-runner | `modules/tool-runner/` | Domain MCP tools |

## Primary skill: Unified Thinking (`modules/think`)

Reasoning and execution for this module go through the **Unified Thinking** skill — `modules/think/skills/think/SKILL.md` (`unified-thinking`). Sequential orchestration + ReAct loop; thinking structures are instruments for the task — never substitutes for deliverables; minimal progressive loading; delta reads. Structures: chain, sequential, tree, forest, dag, network, cognitive_orchestration (`react` removed from the active dropdown; legacy `react` runs still load with `react_enabled` forced on). Thinking modes and techniques are typed multi-selects; execution controls are `react_enabled` (default on), `sequential_orchestration` (default on, dual-role), `depth` (adaptive/micro/focused/full) and `manual_lock`. CodeOnly operations (`think.orchestrate`, `think.ultrathink`, `think.multi_perspective`, `think.constructive_dissent`, `think.aux_assist` with the ten `task_kind`s, `think.commands_list`) plus selective slash commands (`/think`, `/sequential`, `/graph`, `/second-order`, `/counterfactual`, `/hypothesis`, `/experiment`, `/compare`, `/resume`, `/history`, `/menu`) and the searchable CommandMenu live behind `think_code_search` / `think_code_execute` — never top-level MCP tools. Auxiliary inference resolves only from `THINK_AUX_API_BASE`, `THINK_AUX_API_KEY`, `THINK_AUX_MODEL` and `THINK_AUX_FALLBACK_MODEL`; nothing is hardcoded.

## Build / Test Quick Reference

See module AGENTS.md for commands. All run on VPS devbox.

## References

- [README.md](README.md)
- [Shared governance](docs/specifications/PRP-001_Constitution_and_Governance.md) — current authority; use Stele/Engram for original rulings.
- [Specification index](docs/specifications/00_START_HERE.md) — shared requirements and actual module paths
- Use the owning module's current AGENTS.md and exact local contract. Do not auto-load old agent packets.
- [docs/DONORS.md](docs/DONORS.md) — donor decisions (mandatory before UI work)
- [Architecture](docs/specifications/PRP-002_System_Architecture.md) — current component and cell/package boundaries.

## Handoffs — One Place, One Name

Full convention: [docs/handoffs/HANDOFF-CONVENTION.md](docs/handoffs/HANDOFF-CONVENTION.md)

- **File:** `<module>/docs/handoffs/HANDOFF-YYYY-MM-DD-<topic>.md`, or `docs/handoffs/` for cross-module work. The `HANDOFF-` prefix is required — `~/.claude/hooks/sessionstart_compact_handoff.py` globs `HANDOFF-*.md` in cwd and `cwd/docs`, so any other name is dark to the next session.
- **Index:** Engram, title `Propria | YYYY-MM-DD | <topic>`, tags `propria`, `handoff`, `session-end`. Verbatim owner messages and verbatim replies; summary only as a separate labelled message.
- **Facts go to their home first, in the same turn:** dead or renamed systems to `docs/DEAD-PIVOTED.md`; Matt's rulings and design decisions to an ADR or the specification they change; open and blocked work to the Stele task; his words to Engram. A handoff only says where the task stands, the next step, and links to what changed (owner 2026-12-02; full rule in the convention).
- Written in the same turn it is asked for. Chat-only reporting is not a handoff.
- Same obligation in Claude Code, Codex and OpenCode — see each harness's global `AGENTS.md`. No preflight gate by owner decision.

## AGENT_MEMORY.md

Directory memory notes are supplementary or historical. Read only the relevant portion when necessary and verify against current specifications and owner decisions; never load old notes as independent authority.

---

_Byline: 2026-11-27 — working specification routing and progressive discovery update; original 2026-11-17 guide preserved in the archive snapshot. Full cross-harness rewrite and verification remain TASK-28._
