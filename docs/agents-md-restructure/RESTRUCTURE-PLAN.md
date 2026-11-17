# AGENTS.md Progressive Disclosure Restructure Plan

## Harness Loading Rules Summary

| Harness | Global File | Project Discovery | Nested Discovery | Max Size | Memory Support |
|---------|-------------|-------------------|------------------|----------|----------------|
| **Claude Code** | `~/.claude/AGENTS.md` (via `~/.claude/rules/global-agents-md.md` import) | `AGENTS.md` in cwd + ancestors | Loaded when Read/Write/Edit touches file in subdir | 4 MiB per file | `~/.claude/projects/<project>/memory/MEMORY.md` (200 lines / 25KB at startup, topic files on demand) |
| **OpenCode** | `~/.config/opencode/AGENTS.md` | `AGENTS.md` from workspace to home/root | Loaded when exploring subdirs | No documented limit | No native memory system; uses AGENTS.md only |
| **Codex CLI** | `~/.codex/AGENTS.md` (or `AGENTS.override.md`) | `AGENTS.md` from git root to cwd | Never auto-loads below cwd; model told to look | 32 KiB default (`project_doc_max_bytes`) | `~/.codex/memories_v2/` (optional, off by default) |

## Critical Constraints

1. **Codex 32 KiB limit**: Combined project AGENTS.md files must fit in 32 KiB or get truncated
2. **Claude Code 4 MiB limit**: Per-file limit, but loading is expensive
3. **OpenCode no memory**: AGENTS.md is the only instruction channel
4. **AGENT_MEMORY.md is NOT read by any harness** — it's a convention only; content must be in AGENTS.md or explicitly imported

## Current State (Bloated)

| File | Size | Loaded By | Problem |
|------|------|-----------|---------|
| `~/.claude/AGENTS.md` | 49 KB | All Claude Code sessions | Contains Propria-specific, detector, custody, Engram rules — loaded globally |
| `Propria/AGENTS.md` | 59 KB | Propria sessions | Contains ALL module build/test commands, deployment, historical migrations |
| `Probata/probata/AGENTS.md` | 35 KB | Probata sessions | Contains engine details, SBV, geo lane, deployment gotchas |
| `Consignatio/AGENTS.md` | ~8 KB | Consignatio sessions | Duplicates detector rules from global |

**Total global+project: ~151 KB = ~38,000 tokens loaded before any work**

## Target State (Progressive Disclosure)

### Tier 1: Global (`~/.claude/AGENTS.md` + `~/.codex/AGENTS.md` + `~/.config/opencode/AGENTS.md`)
**Target: ~2 KB (500 tokens)**
**Loaded: Every session, every project**

Core behavior only:
- Verify before claiming (no proxy signals)
- Read files FIRST before acting
- Use Engram for recall
- No silent generalized rules (situation → tool → reason)
- End-of-turn list of made-up items
- Nothing runs on owner's desktop (VPS only)
- Git standing authorization (commit/merge/push in owner repos)
- Confirm before design/architecture/destructive changes
- Subagent authorization
- Cross-project memory: `~/.claude/projects/<project>/memory/MEMORY.md` (Claude only)

### Tier 2: Project Root (`Propria/AGENTS.md`)
**Target: ~3 KB (750 tokens)**
**Loaded: When entering Propria directory**

Project identity + required reading:
- Project goal (intermediate work products — 8 lines)
- "Read blueprint before starting" + links
- "Run on VPS devbox, not workstation"
- "Check Engram first" + filing convention
- Module routing table (which module owns what)
- Link to `docs/OWNER-RULES.md` for detailed rules
- Link to `docs/blueprint/` for architecture

### Tier 3: Module (`Probata/probata/AGENTS.md`, `Consignatio/AGENTS.md`, etc.)
**Target: ~2 KB each (500 tokens)**
**Loaded: When entering module directory**

Module identity + boundaries:
- What this module is (2 lines)
- Key architectural boundaries (ATOMICITY, Temporal Activity rules)
- Build/test commands (table, no prose)
- Link to root AGENTS.md
- Link to module docs/

### Tier 4: Folder (`.../engine/AGENTS.md`, `.../detectors/AGENTS.md`, `.../workbench/AGENTS.md`)
**Target: ~1 KB each (250 tokens)**
**Loaded: When editing files in that folder**

Folder-specific rules only:
- Engine: Go build tags, SBV fork notes
- Detectors: DETECTORS ONLY DETECT rule, package/container boundary
- Workbench: UI conventions, donor rules
- Intake: filesystem organizer boundaries

### Tier 5: Feature/Package (`.../sms/AGENTS.md`, `.../facebook/AGENTS.md`)
**Target: ~500 bytes each (125 tokens)**
**Loaded: When editing feature code**

Feature-specific rules:
- SMS: XML format notes, attachment handling
- Facebook: export structure, media folders
- AI chats: chunking rules, neural vs simple

## AGENT_MEMORY.md Handling

**None of the three harnesses read AGENT_MEMORY.md natively.**

Options:
1. **Import from AGENTS.md**: `@AGENT_MEMORY.md` in Claude Code AGENTS.md (works)
2. **Symlink/rename to AGENTS.md**: Would conflict with existing files
3. **Explicit instruction in AGENTS.md**: "Read AGENT_MEMORY.md when present"
4. **Convert to `.claude/rules/` path-scoped rules**: Only Claude Code supports this

**Recommendation**: Keep AGENT_MEMORY.md as a convention for human/agent use, but:
- Add explicit instruction in root AGENTS.md: "Read AGENT_MEMORY.md when present for additional context"
- For critical memory content, either import it (`@AGENT_MEMORY.md`) or move it into the appropriate tier's AGENTS.md
- Claude Code's native memory (`~/.claude/projects/<project>/memory/`) is separate and should be used for session-to-session persistence

## Migration Steps

1. **Audit and categorize** every rule in the 4 big files
2. **Create new small root files** with links to deeper levels
3. **Move detailed content** to appropriate deeper levels (create new files)
4. **Create missing folder-level AGENTS.md** files for engine, detectors, workbench, Intake
5. **Archive historical content** to `docs/archive/agents-md/`
6. **Test loading** in each harness to verify sizes and discovery

## Size Budget Check (Codex 32 KiB limit)

Combined AGENTS.md from git root to cwd must fit in 32 KiB:

| Path | Files | Estimated Size |
|------|-------|----------------|
| `Propria/` | root AGENTS.md | 3 KB |
| `Propria/modules/Probata/` | module AGENTS.md | 2 KB |
| `Propria/modules/Probata/probata/` | sub-module AGENTS.md | 2 KB |
| `Propria/modules/Probata/probata/modules/engine/` | folder AGENTS.md | 1 KB |
| **Total** | | **8 KB** ✅ |

## Dead/Pivoted Registry

Create `Propria/docs/DEAD-PIVOTED.md` (or `registry/`) with:
- Superindex → killed, replaced by Holdings/Unity
- Walk process/as-live walks → killed, Tri-temporal system
- Agno → retired
- AgentOS → retired
- Weaviate → retired for platform
- Neo4j → dead
- Old evidence-pipeline tables → superseded by context-first

Link from root AGENTS.md: "Check DEAD-PIVOTED.md before using any legacy system name"
