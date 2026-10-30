# Phase 0 — Read-only evidence/ownership preflight

**Must be completed before any migration code, database DDL, or new agent-chat launch.** No production writes.

## Existing environment evidence
- Local Windows root observed on Oct 27: `E:\\AI_Workspace\\Projects\\Propria`, `main`, HEAD `7acf28b6b41e1e2cfe98853c7a80742b27f47b29`, 12 modified tracked files; do not stage/discard or overwrite.
- GitHub `main` observed at `edb1b419e9c0bc28fba9883ece2b55c2b62e8467`; separately verify fresh heads, unmerged PRs and existing builds.
- Existing parent/release owner reported thread `01a13a49-2627-7e40-809e-7d71d43177b6`. Batch control dated Oct 21 says 5 active max but is stale — verify current occupancy before new dispatch.
- Root `AGENTS.md` context-first and module `modules/Probata/probata/modules/workbench/web/AGENTS.md` **forbids headless Chrome, Edge or Playwright on owner's Windows desktop**; VPS/CI only.
- Oct 19 Workbench handoff is historical/old architecture in parts; do not let old storage assertions veto current owner pivot or let new pivot destroy working code.

## One read-only command bundle (run by authorized code agent, not a production script)
```powershell
git -C E:\AI_Workspace\Projects\Propria status --short -uno
git -C E:\AI_Workspace\Projects\Propria rev-parse HEAD
git -C E:\AI_Workspace\Projects\Propria worktree list
git -C E:\AI_Workspace\Projects\Propria branch -vv
```
Further: read current root/module AGENTS, current owner/assignment/PR list, donor register count and each active lane's source SHA; inspect existing PG/Surreal/Temporal/CocoIndex/Dremio/DuckDB config read-only, suppress secrets in reports. Do not scan the owner's private evidence corpus by default.

## Backend B0 hard exit
A single integration/release owner confirms (1) exact heads/worktrees, (2) current active chats (≤5), (3) who owns each writer/schema/UI lane, (4) observed service versions and running status with redacted configuration, (5) source-preserving backup/restore locations, (6) baseline scoped code tests with **actual** commands/pass-fail/blockers. If any absent, mark B0 blocked and don't pretend validated.

## Frontend F0 hard exit
Existing Workbench React/Vite/Storybook lint, build, browser-free smoke against exact checked commit succeed or fail with receipts. No Windows browser. Capture chosen approved design and current SBV/RAGFlow/Timesketch ports; user state-return contract established against mocks.

## First vertical-slice test
With synthetic data only: folder + native B2 object identity + 2 JSON siblings + attachments + missing sidecar -> candidate unit -> explicit accepted manifest fixture -> Surreal intake node/link projection -> SurrealFS logical unit working filesystem -> open full SBV/RAGFlow/Timesketch module and navigate to version-pinned source. Verify simulated file removal does not remove accepted member; replay doesn't duplicate; context doesn't auto-promote evidence.

## Stop line
Do not remove `pg_duckdb`, create a second canonical catalog, copy original B2 contents to SurrealFS, enable new paid AI providers, send case payloads in public issues, destroy old Neo4j/Weaviate, merge/deploy production or initiate >5 agent chats as a result of this phase.
