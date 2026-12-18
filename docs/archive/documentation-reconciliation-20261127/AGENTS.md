**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# AGENTS.md — Propria Monorepo

One Git repository, modules under `modules/`. Read the selected module's own `AGENTS.md` before editing it.

## ⛔ THE GOAL: THE INTERMEDIATE WORK PRODUCTS

Containers, packages, detectors, parsers, the engine and the tables are plumbing. They exist to produce the **intermediate work products** in Matt's original handoff. Those are the centre of this project. Judge every task by one question: does it move a typed record, tied to its source words, toward them?

- **Typed objects from every conversation** (messages and AI chats): assertion, event candidate, observation, recollection, thought, question, evidence lead.
- **Six intermediate artifacts:** Conversation Analysis Packet, Event Reconciliation Record, Evidence Assessment Card, Issue Analysis Card, Investigation Gap Ticket, Change Impact Record.
- **Behaviour records, good and bad**, with contradictions and changed stories.
- **Eight living outputs they feed:** Evidence and Assertions; Chronology and Events; People and Witnesses; Parenting and Orders; Issues and Proof; Investigation and Discovery; Case Strategy; Litigation and Hearing Package.

Specification: `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/` (start with `START_HERE.md`), mapped in `COVERAGE.md`.

## Required Reading Before Beginning Work

1. **Specification index**: [docs/blueprint/index.md](docs/blueprint/index.md) for current document routing and dated design references.
2. **Intermediate Intelligence Handoff** (source material): [docs/planning/intermediate-intelligence-20261113/](docs/planning/intermediate-intelligence-20261113/)
3. **SurrealQL graph plan**: [SurrealDB Analysis Graph Design](docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/README.md), including the corrected design and readiness checks it links to.

**Matt, 2026-11-21:** The [original Intermediate Work Products handoff](docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/START_HERE.md) and the SurrealQL graph plan govern all Propria processing, extractions, workflows, tools, derived works, and tables, not only AI chats and Brain. **Make the code match the plans, not the plans match the code.** Adapt existing inputs and outputs to the planned types, field meanings, and relationships. “Every step maintains continuity.” Preserve typed identity and provenance from source/version through each transformation and derived record. Surface unresolved conflicts rather than silently substituting the old shape; this instruction does not authorize applying DDL or moving data.

## Hard Rules (imported)

@docs/agents-md-restructure/propria-hard-rules.md

## Workflow & Collaboration (imported)

@docs/agents-md-restructure/propria-workflow.md

## Dispatching Agents (imported)

@docs/agents-md-restructure/propria-dispatch.md

## Environment & Tooling (imported)

@docs/agents-md-restructure/propria-environment.md

## Run on VPS Devbox — Not Owner's Workstation

**Owner directive, 2026-11-13: sync or copy the code to the existing VPS devbox and run it there.** Every module and every command, including dependency installation, formatters, lint, type checks, unit/integration tests, builds, application servers, workers, browser automation and data-processing jobs.

1. Edit and inspect source locally; use Git and transfer/orchestration tools locally.
2. Sync or copy the exact source being checked into an isolated task directory in the existing VPS devbox.
3. Enter that remote directory and run the module's commands **inside the devbox**.

Coolify production builds/deployments and live verification also run on the VPS.

## Check Engram First

**Owner directive, 2026-11-13: every agent checks and updates the shared Engram records so chats can coordinate.** At session start and before a design, scope or implementation decision, search Engram for the relevant current owner decisions, corrections, ongoing work and handoffs.

- Use `search(project="Propria", query="<task/module/topic>", limit=10)` and read the full relevant conversations.
- Filing convention: `Propria | YYYY-MM-DD | <topic>` for conversation title, `propria` plus module/topic tags.
- **Engram records verbatim, not summaries** (owner, 2026-11-16 19:46). Every owner message saved exactly as sent. Agent replies saved verbatim. Summary only as separate labelled message.
- Readback check: after saving, `get_conversation` and confirm owner text is byte-for-byte.

Governing convention: Engram `conv_YpcMrCPvDxf07nbSPrHiy`, including its 2026-10-17 clarification.

## Dead / Pivoted Systems

Check `docs/DEAD-PIVOTED.md` before using any legacy system name. Do not resurrect:
- **Superindex** → killed, replaced by Holdings/Unity
- **Walk process / as-live walks** → killed, Tri-temporal system
- **Agno** → retired
- **AgentOS** → retired
- **Weaviate** → retired for platform
- **Neo4j** → dead

## Module Routing

| Module | Path | Owns |
|--------|------|------|
| Probata | `modules/Probata/probata/` | Source processing, evidence records |
| Consignatio | `modules/Consignatio/` | Vault, Intake filesystem organizer |
| Vestigia | `modules/vestigia-geodata_processor/` | Location data, geo analysis |
| Legal-desktop | `modules/Legal-desktop/` | Advocatio, AI Legal Team |
| Family-court | `modules/family-court/` | FL-MCP workbench |
| tool-runner | `modules/tool-runner/` | Domain MCP tools |

## Build / Test Quick Reference

See module AGENTS.md for commands. All run on VPS devbox.

## References

- [README.md](README.md)
- [docs/OWNER-RULES.md](docs/OWNER-RULES.md) — full owner rules archive
- [Specification index](docs/blueprint/index.md) — governing documents, module guidance, and historical references
- [docs/agents/](docs/agents/) — module-specific agent docs
- [docs/DONORS.md](docs/DONORS.md) — donor decisions (mandatory before UI work)
- [ADR-0101](docs/decisions/2026-10-30-adr-0101-containers-packages-conversations.md) — container/package definitions

## Handoffs — One Place, One Name

Full convention: [docs/handoffs/HANDOFF-CONVENTION.md](docs/handoffs/HANDOFF-CONVENTION.md)

- **File:** `<module>/docs/handoffs/HANDOFF-YYYY-MM-DD-<topic>.md`, or `docs/handoffs/` for cross-module work. The `HANDOFF-` prefix is required — `~/.claude/hooks/sessionstart_compact_handoff.py` globs `HANDOFF-*.md` in cwd and `cwd/docs`, so any other name is dark to the next session.
- **Index:** Engram, title `Propria | YYYY-MM-DD | <topic>`, tags `propria`, `handoff`, `session-end`. Verbatim owner messages and verbatim replies; summary only as a separate labelled message.
- **Must carry:** DEAD, PIVOTED, RULINGS, UNCOMMITTED, BLOCKED ON OWNER — then objective, evidenced state, references, blockers, resumption plan. A handoff missing DEAD, PIVOTED or RULINGS is how Superindex got resurrected and the 05:24 ruling was violated within the hour.
- Written in the same turn it is asked for. Chat-only reporting is not a handoff.
- Same obligation in Claude Code, Codex and OpenCode — see each harness's global `AGENTS.md`. No preflight gate by owner decision.

## AGENT_MEMORY.md

When present in a directory, read `AGENT_MEMORY.md` for additional context. It is not auto-loaded by any harness; treat it as supplementary notes.

---

_Byline: Restructured 2026-11-17. Original 59,285 bytes → ~2,800 bytes. Detailed content moved to imported files and module-level AGENTS.md._
