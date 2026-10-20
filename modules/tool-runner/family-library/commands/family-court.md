---
description: (family-court-toolkit) Route a Genesee family-court task to the toolkit
argument-hint: '[issue or goal]'
allowed-tools:
- Read
- Grep
- Glob
- Bash
disable-model-invocation: false
---
Start from the `family-court-toolkit` entry skill (safety gate first). Members live under `${CLAUDE_PLUGIN_ROOT}/skills/family-court-toolkit/references/`.


Start from the `family-court-toolkit` entry skill (safety gate first), then the members named below under `${CLAUDE_PLUGIN_ROOT}/skills/family-court-toolkit/references/`. Confirm jurisdiction, safety, currentness, and the requested outcome before reading the preserved baseline at `${CLAUDE_PLUGIN_ROOT}/content/toolkit/`. Use `$ARGUMENTS` as the task framing.

> _Amended: Claude Code · Fable 5.1 · 2026-09-07 — final-review fix._
