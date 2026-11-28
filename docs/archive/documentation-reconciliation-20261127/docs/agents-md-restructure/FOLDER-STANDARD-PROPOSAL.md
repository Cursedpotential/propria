# Folder Structure Standard — Proposal

**Status: PROPOSAL. Nothing moved. Nothing created. Awaiting owner sign-off.**
Surveyed 2026-11-17 by Micah (Letta) across `E:\AI_Workspace`, `Projects\`, and all Propria modules.

## Why this exists

There is currently no shared shape. Every project and module invented its own, and the names drifted until tooling could no longer find things.

### Measured drift

| Fact | Count |
|---|---|
| Names used for one planning stage | **6** — `plans`, `planning`, `.planning`, `_plan`, `docs\plans`, `docs\planning` |
| Handoff directories across Propria | **7** — root, 3 modules, 2 worktrees, 1 private |
| Modules with no `docs/` at all | **3 of 6** — family-court, Probata, tool-runner |
| Handoff files the SessionStart hook cannot see | **18 of 122** in Probata (wrong filename shape) |
| Scratch conventions | 4 competing — `.claude\tmp`, `.remember\tmp`, `.tmp`, `tmp` |
| Memory conventions | 4 competing — `.memory`, `.memsearch`, `.remember`, `.memories` |
| Worktree conventions | 3 — `_worktrees\`, `Projects\_wt_dupfix\`, `Projects\_wt_workspaces\` |
| `to_be_deleted` locations | Root, 3 modules, 1 standalone project (6 total) |
| Root-level loose patches in Propria | 5 — `uncommitted-2026-08-31-*.patch/.sql` |

<!-- SECTION-2 -->