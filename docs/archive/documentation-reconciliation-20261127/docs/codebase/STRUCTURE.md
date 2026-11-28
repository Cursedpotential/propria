# Codebase Structure

> _Byline: Claude Code · Sonnet 5.5 · 2026-10-30. Counts are `git ls-files` (tracked) on 2026-10-30 unless stated._
> Not read, by constraint: `modules/Consignatio/_intake/`, Vestigia location-data folders, `to_be_deleted/`, `.review_hold/`, `_worktrees/`, `.env` files.

## 1) Top-Level Map

One Git root (`git rev-parse --show-toplevel` = `E:/AI_Workspace/Projects/Propria`), 17,106 tracked files.
Tracked root-level directories: `modules/` (16,331 files), `docs/` (530), `scripts/` (190), `design-contract/` (14), `session/` (4), `.github/` (4).

| Path | Purpose | Evidence |
|---|---|---|
| `AGENTS.md`, `SYSTEM-BOUNDARIES.md`, `SURFACE-DESIGN-CONTRACT.md` | Governance and routing (hand-owned) | `AGENTS.md` |
| `modules/Probata/probata/` (12,432 files) | Evidence/ingestion platform: Go engine, Python server, Workbench, SQL, deploy | `modules/Probata/probata/AGENTS.md` |
| `modules/Consignatio/Intake/` (1,573) | Intake: CocoIndex backend + Tauri/React client + xplorer fork | `modules/Consignatio/AGENTS.md` |
| `modules/Consignatio/casebible/` (478), `docs/` (260) | Case Bible catalog tooling (Python), module docs (the repair-tool-kit research moved to `modules/Probata/probata/docs/reference/repair/` on 2026-11-12) | `git ls-files modules/Consignatio` |
| `modules/Legal-desktop/` (1,005) | Advocatio legal workdesk: FastAPI `api/`, Next.js `web/`, `docs/` (716 files) | `modules/Legal-desktop/AGENTS.md` |
| `modules/vestigia-geodata_processor/` | Geo Data schema, loaders and docs (`vestigia/`: `db/`, `ops/`, `docs/`); old Vestigia app archived 2026-11-12 | `.../README.md` |
| `modules/family-court/workbench/` (118) | Family Court Workbench: Tauri shell + Node sidecar + React `src/` | `modules/family-court/workbench/docs/ARCHITECTURE.md` |
| `modules/tool-runner/` (253) | OAuth browser runner for gateway tools; `think-library/`, `family-library/` content | `modules/tool-runner/OPERATIONS.md` |
| `docs/` | `planning/` (276), `receipts/` (189), `decisions/` (13), `agents/` (8, generated), migration manifests | `docs/monorepo-migration-manifest.json` |
| `design-contract/` | Shared design tokens/adapters (vendored copies in FL-MCP and Advocatio) | `design-contract/package.json`, `modules/family-court/workbench/vendor/propria-design-contract/` |
| `scripts/` | Root tooling; `scripts/docstore` (45), `scripts/preserved` (28) | `git ls-files scripts` |
| `.github/workflows/` | 4 root workflows (only ones GitHub runs, see TESTING.md) | `.github/workflows/*.yml` |

Untracked or ignored at root (present on disk, not source): `_worktrees/`, `_db-snapshots/`, `to_be_deleted/`, `*.ssdb`, `*.patch`. Constraint: not inspected.

### Inside `modules/Probata/probata/`

| Path | Files | Purpose | Evidence |
|---|---|---|---|
| `modules/engine/` | 5,754 incl. vendor | Go module `github.com/Cursedpotential/probata/engine`; packages `proffer`, `profferworker`, `activities`, `runtimeapi`, `postgres` (175), `extraction` (112), `surrealsink`, `weaviate`, `humancontext`, `stagegraph`, `temporal` | `modules/engine/AGENTS.md` package map, `go.mod` |
| `modules/workbench/` | 862 | `api/` FastAPI (`app/runtime/*.py`, 51 router modules), `web/` React/Vite (405 files in `src/`) | `workbench/api/main.py`, `workbench/web/package.json` |
| `modules/forks/` | 1,158 | `sbv` and `timesketch` forks (go.mod `replace ../forks/sbv`) | `engine/go.mod` |
| `modules/custom/` | 144 | `llm_probe`, `llm_probe_ui`, `media-tools` (moved from root `twelvelabs-search/`, `video-sweep/` 2026-11-12) | root `AGENTS.md` routing table |
| `server/` | 967 | Python: `api/`, `agents/`, `analysis/`, `context_chunks/`, `temporal/`, `tools/` (93), `evidence/`, `vendored/` (650, third-party) | `server/AGENTS.md` |
| `deploy/` | 757 | 48 Coolify/compose YAMLs + `docker/<service>/Dockerfile` (31 dirs) | `deploy/*.yaml` |
| `sql/` | 109 | `bootstrap/schema_snapshot_20260907.sql` (source), `surreal/*.surql`, `_stale/` retired migrations | `sql/README.md` |
| `tests/` | 265 | 203 `test_*.py` | `pyproject.toml` `testpaths` |
| `docs/` | 1,961 | Planning, reviews, ADR-like records | `git ls-files` |
| `plugins/`, `scripts/`, `knowledge/`, `data/`, `workers/`, `evals/` | 71 / 274 / 12 / 34 / 5 / 4 | Docstore plugin, tooling, content | `git ls-files` |

## 2) Entry Points

| Process | Entry | Selected by |
|---|---|---|
| Platform API (Python) | `server.api.main:app`, port 8000 | `modules/Probata/probata/Dockerfile` CMD |
| Python Temporal worker | `python -m server.temporal.worker` | `deploy/docker/temporal-worker/Dockerfile` |
| Workbench API | `main:app`, port 8020 | `modules/Probata/probata/modules/workbench/Dockerfile` |
| Go workers/services (14 `main.go`) | `engine/cmd/{proffer-worker,parser-activity-runtime,tool-gateway,tsnet-front,cf-jobs-worker,context-graph,superindex-schedule,...}`, `engine/temporal/cmd/{worker,starter}` | per-service Dockerfile/compose in `deploy/docker/*` |
| Intake API | `casebible_index.api:app`, port 8765; worker `python -m casebible_index.temporal_worker`; CLI `casebible-corpus` | `Intake/backend/Dockerfile`, `pyproject.toml` `[project.scripts]` |
| Advocatio API | `legal_workspace.api.main:app`, port 8010 | `Legal-desktop/deploy/Dockerfile.api` |
| tool-runner | `helper_bootstrap:app`, port 8790 | `modules/tool-runner/Dockerfile` |
| FL-MCP | Tauri spawns `sidecar/server.mjs` | `modules/family-court/workbench/docs/ARCHITECTURE.md` |
| Geo Data | `ops/*.py` loaders (SurrealDB); UI is the Workbench Geo Data card | `modules/vestigia-geodata_processor/README.md` |

## 3) Module Boundaries

| Boundary | Belongs here | Must not be here | Evidence |
|---|---|---|---|
| Go engine (`engine/`) | Orchestration (Temporal workflows/Activities), parsers, runtime HTTP surfaces, store sinks | UI; Python chunk logic (runs on the Python worker queue) | `engine/proffer/context_chunks.go` header |
| Python `server/` | Chunking, extraction Activities, platform API, analysis | Orchestration authority (Go owns it) | `server/temporal/chunk_activities.py` referenced from Go |
| Workbench | Operator UI + staging API over the platform | Direct canonical writes in Dev (guard) | `workbench/api/main.py` `development_write_guard` |
| Intake | Filesystem/catalog index, derived search | Evidence promotion; source mutation (placement forwarded to shared engine) | `Intake/backend/src/casebible_index/shared_placement.py` |
| Advocatio | Legal drafting, authority, private strategy | A second evidence store | `Legal-desktop/api/legal_workspace/api/main.py` (app description) |
| Module-to-module | Over HTTP with service bearer tokens; no cross-module imports found | Shared runtime or credentials | `shared_placement.py`, `Legal-desktop/compose.yaml` |

## 4) Naming and Organization Rules

- Python: `snake_case.py`; tests `test_<topic>.py`. Go: `snake_case.go`, `_test.go` alongside source; one package per directory. TypeScript: kebab-case files (`sources-screen.tsx`), tests `*.test.mjs` / `*.test.tsx`.
- Organization: Go engine is package-per-capability; Python server is domain folders; Workbench API is one router file per feature under `app/runtime/`.
- Dated filenames are common for SQL and receipts (`schema_snapshot_20260907.sql`, `docs/receipts/*`); Probata enforces retired-name checks via `scripts/check_naming.py`.
- Path aliases: [TODO] not mapped; `workbench/web/tsconfig.json` was not read.

## 5) Evidence

- `git ls-files` counts (this session); `modules/Probata/probata/modules/engine/AGENTS.md` (package map)
- `modules/Probata/probata/Dockerfile`, `modules/Probata/probata/deploy/docker/*/Dockerfile`, `modules/Legal-desktop/deploy/Dockerfile.api`, `modules/tool-runner/Dockerfile`
- `modules/Consignatio/Intake/backend/pyproject.toml`, `modules/family-court/workbench/docs/ARCHITECTURE.md`
- `docs/monorepo-migration-manifest.json`
