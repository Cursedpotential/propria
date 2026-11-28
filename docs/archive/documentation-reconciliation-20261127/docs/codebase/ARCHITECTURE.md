# Architecture

> _Byline: Claude Code · Sonnet 5.5 · 2026-10-30. Every row is traced to source paths read in this session.
> **AS IS** = code today. **TARGET** = owner store-role direction of 2026-10-30; target statements are not claims about code._

## 1) Architectural Style

- Primary style: **module-per-product monorepo; workflow-orchestrated, service-oriented pipeline** (Go + Temporal orchestrator, Python Activity workers, HTTP services per module). Not layered MVC.
- Why: `modules/Probata/probata/modules/engine` registers Temporal workflows and 71 `RegisterActivity` calls; `engine/proffer/context_chunks.go` states Go schedules Activities that run on the Python worker queue (`server/temporal/chunk_activities.py`). Each module has its own manifest, image and port (STRUCTURE.md).
- Constraints: (1) context-first ingestion, no admission/custody gate (root `AGENTS.md`, owner 2026-10-08); (2) one case identity with independent Dev/Live flags (`engine/runtimeapi/operating_mode.go`, `workbench/api/main.py` `development_write_guard`); (3) services run on VPSs over the tailnet, not on the desktop (compose headers).

## 2) System Flow

AS IS, AI-chat and message context path:

```text
Workbench web --> Workbench API (8020) --> platform Go runtimeapi (/reference-import/*) --> Temporal start
   --> Go ProfferWorkflow (context_first.go): register source -> decode -> prepare -> extract -> embed -> publish -> verify
   --> Python worker Activities (server/temporal/*): chunk (Chonkie) -> publish chunks
   --> sinks: Weaviate (chunks), PostgreSQL (messages/working.*), SurrealDB (context/approved graph)
```

1. Entry: operator UI or Intake client calls an HTTP surface (`engine/runtimeapi/*.go`, ~89 `HandleFunc`/`Handle` routes, e.g. `POST /reference-import/context/sources`).
2. Orchestration: Go workflow (`engine/proffer/context_first.go` names the Activities `ai_context_decode_activity` ... `ai_context_verify_publication_activity`).
3. Processing: Python Activities chunk/embed (`server/context_chunks/`, `server/temporal/chunk_activities.py`); Go parsers/adapters for formats (`engine/parser`, `engine/adapters`).
4. Persistence: AS IS multi-store (table below). `POST /reference-import/conversations/send-to-surreal` (`runtimeapi/conversation_extraction_api.go`) is the explicit Surreal hand-off.
5. Intake path (separate): Intake backend indexes catalog/filesystem to Parquet/DuckDB/Weaviate (`Intake/backend/src/casebible_index/indexer.py`, `weaviate_target.py`) and writes fresh context to SurrealDB (`context/store.py`, docstring: "independent of legacy PG tables").
6. Advocatio path: Next.js BFF --> `legal-api` (8010, SQLite-in-bind-mount by default) --> evidence platform via ContextForge and `PROBATA_RECORDS_BASE_URL` (`Legal-desktop/compose.yaml`).

## 3) Layer/Module Responsibilities

| Module | Owns | Must not own | Evidence |
|---|---|---|---|
| `engine/proffer`, `profferworker` | Workflow sequencing, worker wiring | Python chunk logic | `engine/AGENTS.md` package map |
| `engine/runtimeapi` | HTTP surfaces + auth wrappers | Business storage | `runtimeapi/internal_service_auth.go` |
| `engine/postgres` (175 files) | AS IS PG repositories | n/a (TARGET shrinks to journaling) | `engine/go.mod` pgx |
| `engine/surrealsink`, `engine/weaviate` | Store sinks | Orchestration | package docs |
| `server/context_chunks` | Chonkie chunk plans | Orchestration | `server/context_chunks/config.py` |
| `workbench/api` | Operator staging API, proxy to platform | Direct canonical writes in Dev | `workbench/api/main.py` |
| `Intake/backend` | Corpus index, search, placement relay | Local rename/move (forwarded to engine) | `shared_placement.py` docstring |
| `Legal-desktop` | Drafting, authority, private strategy | Evidence store | `api/legal_workspace/api/main.py` |
| `tool-runner` | OAuth browser runner for gateway MCP tools | Tool logic | `tool-runner/app.py` docstring |
| `FL-MCP` | Tauri shell + Node sidecar to SurrealDB case store and `claude` subprocess | Local file DB (rejects `rocksdb://`) | `modules/family-court/workbench/docs/ARCHITECTURE.md` |
| `vestigia` | Location-data ELT in PostgreSQL (`traceiq`), Next.js UI | n/a | `vestigia/AGENTS.md`, `db/migrations/0001..0009` |

### Store roles: AS IS vs TARGET

| Store | AS IS | TARGET (owner 2026-10-30) | Evidence |
|---|---|---|---|
| PostgreSQL | Canonical tables (15 schemas, 297 tables); `working.cdc_*` outbox spine; Vestigia `traceiq` DB | Process and metadata journaling only | `sql/bootstrap/schema_snapshot_20260907.sql`, `vestigia/AGENTS.md` |
| SurrealDB | Context graph, approved graph, Intake context, FL-MCP store | Actual and normalized data | `engine/surrealsink/*.go`, `Intake/.../context/store.py` |
| Weaviate | Chunk/object search target (Go + Python writers) | Retired | `engine/weaviate/store.go`, `server/context_chunks/` |
| DuckDB | `pg_duckdb` in Postgres image; in-process in Intake/tool-runner | Separate server | `deploy/data-pg.yaml`, `Intake/.../duckdb_api.py` |
| Neo4j | Deployed; retained graph code | Sidelined | `deploy/data-neo4j.yaml`, `server/analysis/retained_graph.py` |
| Chonkie | CPU chunkers pinned 1.7.0 | Stays | `probata/pyproject.toml` |

Evidence promotion is a separate, owner-directed process (root `AGENTS.md`); older evidence code stays intact and is not invoked by context ingestion.

## 4) Reused Patterns

| Pattern | Where found | Why it exists |
|---|---|---|
| Docstring contract "Inputs / Outputs / Effects / Choose when" | Go `surrealsink`, `weaviate`; Python `shared_placement.py`, `portable_ai.py` | Owner rule 2026-10-02 (docs generated from docstrings; root `AGENTS.md`) |
| Fail-closed auth wrappers (`tailnetServiceAuth`, `overlayAuth`, `profferServiceAuth`) | `engine/runtimeapi/internal_service_auth.go` and `*_api.go` | Tailnet peer + bearer token checks |
| Bearer token from mounted file (`*_TOKEN_FILE`) | `shared_placement.py`, `context/api.py` | Keep secrets out of env/URL |
| Temporal workflow versioning change IDs | `proffer/context_first.go` (`proffer-context-first-source-v1`) | Safe workflow evolution |
| Router-per-feature | `workbench/api/app/runtime/*.py` (51 routers), `Legal-desktop/.../*_routes.py` | Feature isolation |
| Adapter/registry for parsers | `engine/parser`, `engine/adapters` | One adapter chosen by declared coverage |

## 5) Known Architectural Risks

- Multi-store dual-write: AS IS data lands in Postgres, Weaviate and Surreal; migration to TARGET roles is undone work (see CONCERNS.md).
- Two stage models coexist: the 26-stage legacy graph (`engine/stagegraph`, custody/hash oriented in `engine/AGENTS.md`) and the context-first workflow (`proffer/context_first.go`). [ASK USER] Which is authoritative for new sources?
- Two SurrealDB SDK pins (`>=1.0.4,<2` vs `==3.0.0b8`) and two server images (`v3.1.4`, `v3.2.4`).

## 6) Evidence

- `modules/Probata/probata/modules/engine/proffer/context_first.go`, `proffer/context_chunks.go`, `runtimeapi/*.go`, `surrealsink/`, `weaviate/store.go`
- `modules/Probata/probata/server/context_chunks/`, `server/temporal/`, `modules/workbench/api/main.py`
- `modules/Consignatio/Intake/backend/src/casebible_index/{api.py,shared_placement.py,context/store.py}`
- `modules/Legal-desktop/compose.yaml`, `modules/family-court/workbench/docs/ARCHITECTURE.md`, `modules/vestigia-geodata_processor/vestigia/AGENTS.md`
