
### docs/codebase/STACK.md (2026-10-30)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 9-10 | 2026-10-30 | agent | "There is no root manifest: root tracked files are docs/governance only ... Each module carries its own." | structure | n |
| 2 | 14-23 | 2026-10-30 | agent | Per-module runtime table: Probata server Python `>=3.12,<4`; engine Go `go 1.26.6`, "no vendor/ since 2026-11-12"; Workbench web React 19.2.3 Node 22; Intake backend Python `>=3.11` uv; Intake UI TS 7.0.2, React 18.3.1, Tauri 2; Advocatio Python + Next.js ^16.3.1; FL-MCP Fastify ^5.2.0 + Tauri; tool-runner Starlette on python:3.12-slim; Vestigia Next.js 16.2.11 | stack, contract | y (Vestigia UI) |
| 3 | 32-48 | 2026-10-30 | agent | Key deps: Temporal Go SDK v1.48.0; pgx v5.7.6; modelcontextprotocol/go-sdk v1.8.0; tailscale.com v1.102.3; surrealdb py SDK `>=1.0.4,<2` (Probata) vs `==3.0.0b8` (Intake); `chonkie[semantic,code,table]==1.7.0` "Chunking (stays, owner 2026-10-30)"; cocoindex `>=1.0.14`; agno unpinned "bounded atomic-agent adapter only"; fastmcp `>=4,<5` / `3.2.4` | stack | y (Agno) |
| 4 | 50-58 | 2026-10-30 | owner (per doc "owner 2026-10-30") | Store roles TARGET: PostgreSQL 18 "Process and metadata journaling only"; SurrealDB "Actual and normalized data"; Weaviate "Being retired" (image 1.38.7); DuckDB "Separate server"; Neo4j "Sidelined" | store-roles | y (Weaviate, Neo4j) |
| 5 | 71-81 | 2026-10-30 | agent | Key commands per module (uv run pytest -q; go build/vet/test; npm run lint/smoke; Intake `npm run backend:test`; FL-MCP `npm test`); "no root command" | commands | n |
| 6 | 97-98 | 2026-10-30 | agent | "[ASK USER] Which of the 48 deploy/*.yaml files are live Coolify applications versus retired?" | open-decision | n |

### docs/codebase/STRUCTURE.md (2026-10-30)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 8-9 | 2026-10-30 | agent | One Git root `E:/AI_Workspace/Projects/Propria`, 17,106 tracked files; tracked root dirs `modules/` (16,331), `docs/` (530), `scripts/` (190), `design-contract/` (14), `session/` (4), `.github/` (4) | structure | n |
| 2 | 11-26 | 2026-10-30 | agent | Top-level map: governance files `AGENTS.md`, `SYSTEM-BOUNDARIES.md`, `SURFACE-DESIGN-CONTRACT.md`; module purposes; Geo Data = schema/loaders/docs, "old Vestigia app archived 2026-11-12"; tool-runner = OAuth browser runner for gateway tools; docs/planning (276), receipts (189), decisions (13), agents (8, generated) | module-routing | y (Vestigia app) |
| 3 | 28-41 | 2026-10-30 | agent | Probata inner map: `modules/engine` Go module `github.com/Cursedpotential/probata/engine`; `modules/workbench` (api FastAPI 51 routers, web); `modules/forks` (sbv, timesketch); `modules/custom` (llm_probe, llm_probe_ui, media-tools moved 2026-11-12); `server/`; `deploy/` 48 YAMLs; `sql/` schema snapshot `bootstrap/schema_snapshot_20260907.sql`, `surreal/*.surql` | structure | n |
| 3b | 45-55 | 2026-10-30 | agent | Entry points: Platform API `server.api.main:app` port 8000; Workbench API `main:app` port 8020; Intake API `casebible_index.api:app` port 8765; Advocatio API `legal_workspace.api.main:app` port 8010; tool-runner `helper_bootstrap:app` port 8790; Python Temporal worker `python -m server.temporal.worker`; Go commands `proffer-worker`, `parser-activity-runtime`, `tool-gateway`, `tsnet-front`, `cf-jobs-worker`, `context-graph`, `superindex-schedule` | ports, contract | y (superindex-schedule) |
| 4 | 59-66 | 2026-10-30 | agent | Module boundaries (belongs / must not be here): Go engine = orchestration/parsers/runtime HTTP/store sinks, not UI or Python chunk logic; Python server = chunking/extraction/platform API, not orchestration authority; Workbench = operator UI + staging API, no direct canonical writes in Dev; Intake = filesystem/catalog index, no evidence promotion or source mutation; Advocatio = legal drafting, "A second evidence store" forbidden; "Module-to-module: Over HTTP with service bearer tokens; no cross-module imports found" | boundaries, contract | n |

### docs/codebase/TESTING.md (2026-10-30)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3-4 | 2026-10-30 | agent | "No test, build or install was run for this document; nothing here claims a suite passes." | status | n |
| 2 | 20-28 | 2026-10-30 | agent | Commands (unit: `uv run pytest -q`; integration opt-in `uv run pytest -m integration`; `go test ./...`; Workbench API `python -m pytest -q -o addopts="" tests`; `npm run smoke`; Intake `npm run backend:test && npm run test`; FL-MCP `npm test`) | commands | n |
| 3 | 44-52 | 2026-10-30 | agent | Scope matrix: integration tests skipped by default, `ci_integration_gate.py` fails the job if all skip; "4 Workbench browser journeys skip without `SMOKE_BROWSER`; run on the ovh-files devbox, never CI"; Live acceptance separate gate (Coolify deploy + VPS headless check) | acceptance | n |
| 4 | 57 | 2026-10 | agent (cites owner policy) | "Owner policy (global `~/.claude/AGENTS.md`, 'Testing & Deployment Policy — LIVE ONLY') says no mocks or stubs standing in for a real dependency. Code contradicts it. [ASK USER] Is the live-only policy meant to govern the existing unit suites, or only new work?" | testing, live-only, open-decision | n |
| 5 | 58 | 2026-10-30 | agent | "FL-MCP sidecar tests use `CUSTODY_CASE_DB=mem://...`"; 2 STUB markers need `URGENT-TODO.md` entry | testing | n |
| 6 | 68-69 | 2026-10-30 | agent | "`probata-workbench.yml` states GitHub runs only root workflows since the 2026-09-26 import. So those checks are not run by GitHub." Go 1.25.7 vs go.mod 1.26.6 | ci | n |

