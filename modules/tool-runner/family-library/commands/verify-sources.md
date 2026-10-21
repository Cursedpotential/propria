---
description: (family-court-toolkit) Verify currentness and traceability of cited sources
argument-hint: '[source IDs or topic]'
allowed-tools:
- Read
- Grep
- Glob
- Bash
disable-model-invocation: false
---
Start from the `family-court-toolkit` entry skill (safety gate first). Members live under `${CLAUDE_PLUGIN_ROOT}/skills/family-court-toolkit/references/`.


Use the `family-court-toolkit` entry skill (safety gate first), then the members named below under `${CLAUDE_PLUGIN_ROOT}/skills/family-court-toolkit/references/` (toolkit assets: member `toolkit-gen1` + `content/toolkit/`). Read the ledger/audit limits and, if appropriate, run only bundled read-only verification scripts through `${CLAUDE_PLUGIN_ROOT}`. Report blocked/unreadable text as unverified rather than inferring a rule.

> _Amended: Claude Code · Fable 5.1 · 2026-09-07 — final-review fix._
