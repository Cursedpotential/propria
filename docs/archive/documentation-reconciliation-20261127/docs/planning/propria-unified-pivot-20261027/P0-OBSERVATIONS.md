# Phase 0 observed evidence — 2026-10-27 (read-only, incomplete)

This is a bounded live observation and **not a deployment/implementation acceptance**. Only non-mutating local toolchain and GitHub checks were performed. All other checks remain open.

## Local Windows host Cursed-WS, source root E:\\AI_Workspace\\Projects\\Propria
- Branch: `main`; HEAD: `7acf28b6b41e1e2cfe98853c7a80742b27f47b29`.
- Tracked modified files: **12** (WorkBench handoffs/donor planning + one JEV evaluation script); existing changes left untouched.
- `python --version` → **3.13.15**
- `git --version` → **2.54.0.windows.1**
- `node --version` → **v26.7.0**
- `npm --version` → **11.19.0**
- `go version` → **go1.26.7 windows/amd64**
- `duckdb --version` (Windows Scoop shim) → **v1.5.5 (Variegata) d8cdaa33fd**. This is NOT the target standalone DuckDB 2.0.0 server. It is the local desktop binary only, not production DuckDB. It must not be upgraded in-place blindly.
- No Windows headless browser was launched.

## Repository connector
- GitHub default `main` at last checked `edb1b419e9c0bc28fba9883ece2b55c2b62e8467`, an older/different commit from local HEAD; freshness and ancestor/rebase still require release-owner review.
- New draft planning PR: https://github.com/Cursedpotential/propria/pull/24
- Parent integration tracker https://github.com/Cursedpotential/propria/issues/25 with bounded work items #26–#30. Issues/PRs verified created; no agents dispatched automatically.

## Blockers and checks not yet observed
- Connected Coolify infrastructure overview, application and service listing **all failed internally**. Do not claim current server/container/version or readiness; retry only through authorized existing admin tooling.
- Existing Workbench release parent's chat/slot occupancy **not independently confirmed**. Dated Oct 21 batch plan cannot establish 2026-10-27 free slots. No extra agents launched.
- No frontend/backend tests, 5-source fixture integration tests, end-to-end donor parity, Quack server health or SurrealFS restart tests run in this preflight.
- PG `pg_duckdb` extension dependency graph not queried. No extension removal, data mutation, B2 write, Surreal store change, or deployment performed.

## Immediate next work (PIVOT-00 owner)
Obtain current integration owner acknowledgment; verify active slot count and release/service state via authorized channels; inspect SQL/PG dependencies read-only and run scoped backend B0 and frontend F0 tests on isolated worktree/CI. Capture exact command/commit PASS/FAIL and do not overwrite local dirty worktree. Follow `PHASE-0.md` exit gate.
