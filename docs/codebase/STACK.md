# Technology Stack

> _Byline: Claude Code · Sonnet 5.5 · 2026-10-30. Produced by the acquire-codebase-knowledge workflow
> from source manifests; the raw scan output is kept outside the repo. Paths are repo-root relative._
> Labels: **AS IS** = what source/config does today. **TARGET** = owner direction of 2026-10-30 (not yet in code).

## 1) Runtime Summary

There is **no root manifest**: root tracked files are docs/governance only (`git ls-files` shows no root
`pyproject.toml`, `package.json` or `go.mod`). Each module carries its own.

| Module | Primary language(s) | Runtime / version | Package manager | Evidence |
|---|---|---|---|---|
| `modules/Probata/probata` server + tools | Python | `>=3.12,<4`; images `python:3.12-slim` / `python:3.13-slim` | uv + pip (`requirements*.txt`) | `modules/Probata/probata/pyproject.toml`, `modules/Probata/probata/Dockerfile` |
| `.../probata/modules/engine` | Go | `go 1.26.6`; image `golang:1.26-bookworm` | Go modules, downloaded at build time and pinned by `go.sum` (no `vendor/` since 2026-11-12) | `modules/Probata/probata/modules/engine/go.mod` |
| `.../probata/modules/workbench/api` | Python (FastAPI) | 3.12 in CI | pip | `.../workbench/api/requirements.txt`, `.github/workflows/probata-workbench.yml` |
| `.../probata/modules/workbench/web` | TypeScript, React 19.2.3 | Node 22 (CI) | npm | `.../workbench/web/package.json` |
| `modules/Consignatio/Intake/backend` | Python | `>=3.11`; image uv `python3.12-bookworm-slim` | uv (`uv.lock`), hatchling | `.../Intake/backend/pyproject.toml`, `.../backend/Dockerfile` |
| `modules/Consignatio/Intake` (desktop UI) | TypeScript 7.0.2, React 18.3.1, Rust (Tauri 2) | Vite 8.2.2 | npm / cargo | `.../Intake/package.json`, `.../Intake/src-tauri/Cargo.toml` |
| `modules/Legal-desktop` (Advocatio) | Python API + TypeScript web | Python `>=3.12,<4`; Next.js ^16.3.1, React 19.2.3 | setuptools; npm | `modules/Legal-desktop/pyproject.toml`, `.../web/package.json` |
| `modules/family-court/workbench` | TypeScript, Node sidecar (Fastify ^5.2.0), Rust (Tauri) | Vite ^8.2.2 | npm / cargo | `modules/family-court/workbench/package.json`, `.../src-tauri/Cargo.toml` |
| `modules/tool-runner` | Python (Starlette) + static JS | `python:3.12-slim` | pip | `modules/tool-runner/requirements.txt`, `.../Dockerfile` |
| `modules/vestigia-geodata_processor/vestigia` | Python ops scripts, SQL, TypeScript UI | Next.js 16.2.11, React 19.2.4 | npm (UI); no Python manifest | `.../vestigia/ui/package.json`, `.../vestigia/ops/*.py` |

Language mix from the scan of the Probata module (includes untracked local files, so approximate):
Python 2250, Go 991, TS/TSX 415 files (`codebase-scan.txt`, CODE METRICS).

## 2) Production Frameworks and Dependencies (high impact only)

| Dependency | Version | Role | Evidence |
|---|---|---|---|
| Temporal Go SDK | `go.temporal.io/sdk v1.48.0` | Workflow engine for ingestion orchestration | `engine/go.mod` |
| pgx | `v5.7.6` | PostgreSQL client in Go (AS IS canonical tables) | `engine/go.mod` |
| aws-sdk-go-v2 | `v1.44.0`, `s3 v1.108.0` | R2/B2 object access | `engine/go.mod` |
| modelcontextprotocol/go-sdk | `v1.8.0` | MCP in the tool gateway | `engine/go.mod` |
| tailscale.com | `v1.102.3` | `tsnet` listener / front | `engine/go.mod`, `engine/cmd/tsnet-front/main.go` |
| FastAPI | `fastapi[standard]` (Probata); `>=0.141,<0.142` (Advocatio); `>=0.116.0` (Intake) | HTTP hosts | the three `pyproject.toml` files |
| surrealdb (py SDK) | `>=1.0.4,<2` (Probata); `==3.0.0b8` (Intake) | SurrealDB client; the two pins differ | `probata/pyproject.toml`, `Intake/backend/pyproject.toml` |
| weaviate-client | unpinned (Probata) | AS IS vector search client | `probata/pyproject.toml` |
| psycopg / SQLAlchemy | `psycopg[binary]`, `sqlalchemy` (Probata); `>=2.0,<2.1` (Advocatio) | Postgres access | `probata/pyproject.toml`, `Legal-desktop/pyproject.toml` |
| Chonkie | `chonkie[semantic,code,table]==1.7.0` (CPU, no torch) | Chunking (stays, owner 2026-10-30) | `probata/pyproject.toml` |
| cocoindex | `>=1.0.14` | Intake incremental indexing | `Intake/backend/pyproject.toml` |
| duckdb | `>=1.4.0` (Intake); `==1.5.5` (tool-runner) | In-process analytics | `Intake/backend/pyproject.toml`, `tool-runner/requirements.txt` |
| temporalio (py) | `>=1.7,<2` (optional extra in Probata; base in Intake) | Python Activity workers | both `pyproject.toml` files |
| agno | unpinned; "bounded atomic-agent adapter only" | Retained library; AgentOS retired | `probata/pyproject.toml` (comments) |
| fastmcp | `>=4,<5` (Advocatio); `3.2.4` (tool-runner) | MCP servers/clients | `Legal-desktop/pyproject.toml`, `tool-runner/requirements.txt` |
| TanStack Router/Query | `@tanstack/react-router ^1.170.32` | Workbench and FL-MCP routing | `workbench/web/package.json`, `modules/family-court/workbench/package.json` |
| Next.js | `^16.3.1` (Advocatio), `16.2.11` (Vestigia UI) | Web UIs | `Legal-desktop/web/package.json`, `vestigia/ui/package.json` |

### Store roles: AS IS vs TARGET (owner 2026-10-30)

| Store | AS IS (source evidence) | TARGET |
|---|---|---|
| PostgreSQL 18 (`probata-postgres:18-duckdb`) | Canonical tables: 15 schemas, 297 `CREATE TABLE` in `modules/Probata/probata/sql/bootstrap/schema_snapshot_20260907.sql`; Go repositories in `engine/postgres` (175 files) | Process and metadata journaling only |
| SurrealDB (images `v3.1.4`, `v3.2.4`) | Context-graph and approved-graph sinks (`engine/surrealsink`); Intake graph (`Intake/backend/src/casebible_index/projections/surreal.py`); FL-MCP case store | Actual and normalized data |
| Weaviate (image `1.38.7`) | Written by Go (`engine/weaviate`) and Python (`server/context_chunks`, Intake `weaviate_target.py`) | Being retired |
| DuckDB | Inside the Postgres image (`pg_duckdb`, `deploy/data-pg.yaml`); in-process in Intake and tool-runner; not a separate server | Separate server |
| Neo4j (`dozerdb 5.26.27.0`) | Still deployed (`deploy/data-neo4j.yaml`); code in `server/analysis/retained_graph.py` | Sidelined |

## 3) Development Toolchain

| Tool | Purpose | Evidence |
|---|---|---|
| ruff 0.15.17 (line 120 Probata; line 100 Advocatio, Intake) | Python lint and format | `probata/pyproject.toml`, `Legal-desktop/pyproject.toml`, `Intake/backend/pyproject.toml` |
| mypy 2.1.0 | Python types (Probata dev extra) | `probata/pyproject.toml` |
| `go vet`, `go test` | Go checks | `modules/Probata/probata/.github/workflows/validate.yml` (nested; see TESTING.md) |
| ESLint ^9, TypeScript ^5, Vite 8.2.2, Storybook ^10.5.10, Tailwind ^4 | Workbench web | `workbench/web/package.json` |
| vitest 4.1.11 (Intake), ^5.0.0 (FL-MCP) | TypeScript unit tests | `Intake/package.json`, `modules/family-court/workbench/package.json` |
| `scripts/check_naming.py`, `scripts/validate.sh` | Retired-name gate, lint wrapper | `modules/Probata/probata/scripts/` |

## 4) Key Commands (per module; no root command; none were run for this document)

```bash
cd modules/Probata/probata && uv run pytest -q          # addopts skip the integration marker
cd modules/Probata/probata/modules/engine && go build ./... && go vet ./... && go test ./...
cd modules/Probata/probata/modules/workbench/web && npm run lint && npm run smoke
cd modules/Consignatio/Intake && npm run backend:test && npm run test
cd modules/family-court/workbench && npm test
```

Advocatio lint/test commands: [TODO] no script found; `pyproject.toml` sets `testpaths=["tests"]`, `pythonpath=["api"]`.

## 5) Environment and Config

- Templates (names only): `modules/Probata/probata/example.env`, `.../workbench/api/.env.example`,
  `modules/Consignatio/Intake/backend/.env.example`, `modules/Legal-desktop/.env.example`,
  `modules/family-court/workbench/.env.example`, `modules/vestigia-geodata_processor/vestigia/.env.example`,
  `modules/Probata/probata_build_crew/.env.example`.
- Selected variable names: `NVIDIA_API_KEY`, `EMBED_BASE_URL`, `R2_ENDPOINT_URL`, `NEO4J_URI` (Probata);
  `PLATFORM_API_URL`, `PLATFORM_API_BEARER_SECRET_FILE` (Workbench API); `INTAKE_WEAVIATE_URL`,
  `INTAKE_SURREAL_URL`, `INTAKE_CATALOG_DSN`, `PROFFER_PLACEMENT_SERVICE_TOKEN_FILE` (Intake);
  `AUTHENTIK_ISSUER`, `LEGAL_BFF_SIGNING_SECRET`, `LEGAL_WORKSPACE_BYPASS_AUTH`, `DATABASE_URL` (Advocatio);
  `TRACEIQ_DSN`, `TRACEIQ_DSN_KV` (Vestigia).
- Deployment: Docker images built by Coolify; 48 `deploy/*.yaml` files under `modules/Probata/probata/deploy/`;
  Advocatio `modules/Legal-desktop/compose.yaml` targets ovh-app; Intake `backend/deploy/superindex.compose.yml`
  targets ovh-files on the tailnet address only.
- `[ASK USER]` Which of the 48 `deploy/*.yaml` files are live Coolify applications versus retired?
  (`deploy/compose.yaml` still declares `agentos-api` and `graphiti-mcp`.)

## 6) Evidence

- `modules/Probata/probata/pyproject.toml`, `modules/Probata/probata/modules/engine/go.mod`, `modules/Probata/probata/modules/workbench/web/package.json`
- `modules/Consignatio/Intake/backend/pyproject.toml`, `modules/Consignatio/Intake/package.json`
- `modules/Legal-desktop/pyproject.toml`, `modules/Legal-desktop/web/package.json`, `modules/family-court/workbench/package.json`, `modules/tool-runner/requirements.txt`
- `modules/Probata/probata/deploy/data-pg.yaml`, `deploy/data-weaviate-native-v1.yaml`, `deploy/surreal-case.yaml`, `deploy/compose.data-surreal.yaml`, `deploy/data-neo4j.yaml`
- `.github/workflows/*.yml`
