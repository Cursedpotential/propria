# AGENTS.md Restructure — Summary

## Before (Bloated Front-Loaded Wall)

| File | Size | Loaded By | Problem |
|------|------|-----------|---------|
| `~/.claude/AGENTS.md` | 49,289 bytes | Every Claude Code session, every project | Propria-specific, detector, custody, Engram rules loaded globally |
| `Propria/AGENTS.md` | 59,285 bytes | Every Propria session | ALL module build/test commands, deployment, historical migrations |
| `Probata/probata/AGENTS.md` | 34,598 bytes | Every Probata session | Engine details, SBV, geo lane, deployment gotchas |
| `Consignatio/AGENTS.md` | ~10,635 bytes | Every Consignatio session | Duplicated detector rules from global |

**Total: ~153,807 bytes = ~38,000 tokens loaded before any work**

## After (Progressive Disclosure)

| File | Size | Loaded When | Content |
|------|------|-------------|---------|
| `~/.claude/AGENTS.md` | **3,073 bytes** | Every Claude Code session | Core behavior only: verify, read first, no silent rules, made-up list, confirm before design, git auth, subagents, desktop boundary, live testing, queued feedback |
| `~/.config/opencode/AGENTS.md` | **1,827 bytes** | Every OpenCode session | Same core behavior (shared) |
| `~/.codex/AGENTS.md` | **1,924 bytes** | Every Codex session | Same core behavior (shared) |
| `Propria/AGENTS.md` | **5,281 bytes** | Entering Propria | Project goal, required reading, hard rules import, workflow import, dispatch import, environment import, Engram rules, dead/pivoted registry, module routing |
| `Propria/docs/agents-md-restructure/propria-hard-rules.md` | **5,194 bytes** | Imported by Propria root | DETECTORS ONLY DETECT, FOLDERS NEVER DECIDE, NO REDACTION, NO ARCHIVES, VERIFIED MOVES, NEVER IGNORE UNCOMMITTED, CHECK CODE, NO EXTRA GATES, DISK HEADS-UP |
| `Propria/docs/agents-md-restructure/propria-workflow.md` | **2,845 bytes** | Imported by Propria root | Receipts/logs, bug fixes, design choices, transcripts, subagent summaries, review gates, search before claiming, module facts, data transfers, contradiction sweeps |
| `Propria/docs/agents-md-restructure/propria-dispatch.md` | **2,051 bytes** | Imported by Propria root | Lane establishment, right agent for question, brief requirements |
| `Propria/docs/agents-md-restructure/propria-environment.md` | **3,945 bytes** | Imported by Propria root | Live testing policy, VPS/devbox, environment gotchas, Coolify, databases, model calls, common errors |
| `Propria/docs/DEAD-PIVOTED.md` | **2,930 bytes** | Linked from Propria root | Superindex→dead, walk-process→dead, Agno→retired, AgentOS→retired, Weaviate→retired, Neo4j→dead, old evidence-pipeline→superseded |
| `Probata/probata/AGENTS.md` | **4,707 bytes** | Entering Probata | Module identity, context-first intake, six steps, ATOMICITY, stack, build/test, SurrealDB query, further reading |
| `Consignatio/AGENTS.md` | **3,901 bytes** | Entering Consignatio | Module identity, detectors rule, three-system boundary, safety, application, execution, receipts/logs, build/test |

## Size Reduction

| Level | Before | After | Reduction |
|-------|--------|-------|-----------|
| Global | 49,289 bytes | 3,073 bytes | **94%** |
| Propria Root | 59,285 bytes | 5,281 bytes | **91%** |
| Probata | 34,598 bytes | 4,707 bytes | **86%** |
| Consignatio | 10,635 bytes | 3,901 bytes | **63%** |
| **Total loaded at startup** | **153,807 bytes** | **~15,000 bytes** | **~90%** |

## Codex 32 KiB Budget Check

Combined AGENTS.md from git root to cwd:

| Path | Files | Size |
|------|-------|------|
| `Propria/` | root AGENTS.md | 5,281 bytes |
| `Propria/modules/Probata/` | module AGENTS.md | 4,707 bytes |
| `Propria/modules/Probata/probata/` | sub-module AGENTS.md | (same file) |
| **Total** | | **~10,000 bytes** ✅ |

## Harness Loading Verification

| Harness | Global File | Project Discovery | Nested Discovery | Memory |
|---------|-------------|-------------------|------------------|--------|
| **Claude Code** | `~/.claude/AGENTS.md` via `~/.claude/rules/global-agents-md.md` | `AGENTS.md` in cwd + ancestors | Loaded when Read/Write/Edit touches subdir | `~/.claude/projects/<project>/memory/MEMORY.md` (200 lines / 25KB) |
| **OpenCode** | `~/.config/opencode/AGENTS.md` | `AGENTS.md` from workspace to home/root | Loaded when exploring subdirs | None native |
| **Codex** | `~/.codex/AGENTS.md` | `AGENTS.md` from git root to cwd | Never auto-loads below cwd | `~/.codex/memories_v2/` (optional) |

## AGENT_MEMORY.md Handling

**None of the three harnesses read AGENT_MEMORY.md natively.**

- Added explicit instruction in each global AGENTS.md: "When present in a directory, read `AGENT_MEMORY.md` for additional context."
- For critical memory content, import it (`@AGENT_MEMORY.md`) or move it into the appropriate tier's AGENTS.md
- Claude Code's native memory (`~/.claude/projects/<project>/memory/`) is separate and should be used for session-to-session persistence

## Files Archived

Original bloated files preserved in `Propria/docs/archive/agents-md-20261117/`:
- `propria-root-original.md` (59,285 bytes)
- `probata-original.md` (34,598 bytes)
- `consignatio-original.md` (10,635 bytes)
- `global-agents-backup.md` (new global, 3,073 bytes)

## Next Steps

1. **Test loading** in each harness to verify sizes and discovery
2. **Populate folder-level AGENTS.md** for engine, detectors, workbench, Intake (already exist in many cases — verify they're lean)
3. **Move remaining detailed content** from original files to appropriate `docs/` locations
4. **Update module references** to point to new split files
5. **Commit the restructure** to git

---

_Restructured 2026-11-17 by Micah. Total reduction: ~90% of front-loaded instruction wall eliminated._
