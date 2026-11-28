# Repair research: the former repair-tool-kit (casekit)

> _Byline: Claude Code · Opus 5.5 · 2026-11-12. Folded in from `modules/Consignatio/repair-tool-kit/` on Matt's ruling ("Fold into Probata repair", 11:05 EST)._

This folder holds the research and plans from the 2026-09 repair toolkit, `casekit`. Repair now lives in Probata:
- `modules/engine/repairplan/`: the repair proposer and its registry;
- `server/tools/repair/`.

These documents are the evidence and design history behind that work, and the place to look before building new repair tools.

| File | What it holds |
|---|---|
| `FINDINGS.md` | Real tool runs on Matt's files (2026-09-11), including the seven-reader PDF comparison. It is the evidence base. |
| `GOTCHAS.md` | Tool and format pitfalls found while planning |
| `TOOL-CATALOG.md`, `STACK.md` | Candidate repair tools and the planned stack |
| `BUILD_GUIDE.md`, `PHASES.md`, `KICKOFF.md`, `SPLIT.md`, `INTEGRATION.md`, `RULES.md`, `PROMPTS.md` | The build plan, phases, how it would integrate, and the agent prompts |
| `README.md`, `BUILD-KIT-README.md`, `DIAGRAMS.html` | The original casekit overview and diagrams. Their paths and build commands are history. |
| `docs/` | Phase-0 reports and the runtime-boundary note |
| `reference/` | The buildkit v3 source plan |

**Code:** the Phase-0 Go skeleton (`cmd/`, `internal/`, `engines/`, `scripts/`, `go.mod`) never got past an empty CLI. It sits in quarantine at the repo root, `to_be_deleted/2026-11-12-repair-tool-kit-code/`, which is gitignored, and Git history keeps it. Old wording in these files (kit, casekit, `runtime-codex`, the Consignatio path) is left as written.
