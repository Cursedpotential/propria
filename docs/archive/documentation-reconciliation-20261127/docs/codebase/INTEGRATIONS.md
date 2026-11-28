# External Integrations

> _Byline: Claude Code · Sonnet 5.5 · 2026-10-30. Evidence-backed from source and deploy YAML. Env var NAMES only; no values were read from any `.env` or secrets store._
> Store roles carry **AS IS** (code) vs **TARGET** (owner 2026-10-30) labels.

## 1) Integration Inventory

| System | Type | Purpose | Auth model | Criticality | Evidence |
|---|---|---|---|---|---|
| NVIDIA NIM (hosted) | HTTP API | Embeddings and summaries (Intake); LLM providers via env | API key env (`NVIDIA_API_KEY`) | high | `Intake/backend/src/casebible_index/nim.py`, `Intake/backend/.env.example`, `Probata/probata/example.env` |
| Ollama / OpenRouter / other providers | HTTP API | Model providers for Workbench classification, `probata_build_crew` | API keys by env name (`OLLAMA_API_KEY`, `OPENROUTER_API_KEY`) | med | `Probata/probata/example.env`, `probata_build_crew/.env.example`, `workbench/api/main.py` description |
| Cloudflare R2 / Backblaze B2 | Object store | Source originals and vault; Go S3 client, Python boto3, rclone mounts | R2/B2 keys by env name (`R2_ACCESS_KEY_ID`, ...) | high | `engine/go.mod` (aws-sdk-go-v2), `Probata/probata/example.env`, `Legal-desktop/.env.example` |
| Temporal server | Workflow engine | Ingestion orchestration; images `temporalio/auto-setup:1.29.7`, UI `2.53.3` | tailnet network | high | `Probata/probata/deploy/temporal/compose.temporal.yaml` |
| Tailscale / tsnet | Network | Tailnet-only listeners; Go `tsnet` front and listener | auth key file path, tailnet peer allowlist | high | `engine/tsnetlisten/listen.go`, `engine/cmd/tsnet-front`, `engine/servicepeer` |
| Authentik + Traefik | Identity / ingress | Human sign-in for Workbench, Advocatio, tool-runner | Authentik JWT / forwarded identity headers | high | `Legal-desktop/api/legal_workspace/api/auth.py`, `workbench/api/main.py` (Authentication block), `tool-runner/compose.yaml` |
| ContextForge (MCP gateway) | MCP federation | Evidence platform route for Advocatio; virtual server of 105 tools | machine bearer tokens | high | `Legal-desktop/compose.yaml` (`EVIDENCE_PLATFORM_BASE_URL`), `tool-runner/OPERATIONS.md` |
| Model gateway / Portkey | LLM gateway | Provider routing for chat/classification | gateway token (`CF_GATEWAY_TOKEN`) | med | `Legal-desktop/.env.example`, `workbench/api/main.py` |
| n8n | Workflow automation | Peripheral image/notification workflows; webhook paths `proffer/*` | n8n secrets | low | `Probata/probata/deploy/docker/n8n/`, `engine/AGENTS.md` |
| Coolify | Deploy platform | Builds/deploys from this repo (auto-deploy off per owner notes) | Coolify API | med | `Probata/probata/deploy/WATCH-PATHS.md`, `docs/monorepo-coolify-cutover-2026-09-26.json` |
| Docstore / ctl | Hosted doc service | Documentation index; helper in tool-runner | [TODO] | med | `modules/tool-runner/docstore_helper.py` (auth model [TODO]), `.github/workflows/docstore-helper-checks.yml` |
| CourtListener | HTTP API | Case-law lookup in Advocatio sources | [TODO] auth not read | low | `Legal-desktop/api/legal_workspace/services/sources.py` |
| Infisical | Secrets manager | Secret distribution for services | [TODO] | med | `Probata/probata/deploy/infisical.yaml` |

## 2) Data Stores

| Store | Role | Access layer | Key risk | Evidence |
|---|---|---|---|---|
| PostgreSQL 18 (`probata-db`, ovh-files) | AS IS canonical tables, `working.cdc_*` outbox spine, Vestigia `traceiq`, catalog DSN; TARGET journaling only | Go `engine/postgres` (pgx); Python psycopg in server/workbench | Still canonical today, contradicts TARGET | `sql/bootstrap/schema_snapshot_20260907.sql`, `Intake/backend/.env.example` (`INTAKE_CATALOG_DSN`) |
| SurrealDB | AS IS context graph, approved graph, Intake context, FL-MCP case store; TARGET actual + normalized data | Go `engine/surrealsink` over HTTP; Python `surrealdb` SDK | Two SDK pins and two server image versions | `engine/surrealsink/client.go`, `Intake/.../context/runtime.py`, `modules/family-court/workbench/docs/ARCHITECTURE.md` |
| Weaviate | AS IS chunk/object search; TARGET retired | Go REST client (`engine/weaviate`), Python client | Retirement not started in code | `engine/weaviate/store.go`, `Intake/.../weaviate_target.py` |
| DuckDB | AS IS `pg_duckdb` + in-process; TARGET separate server | `Intake/.../duckdb_api.py`, `/filesystem/duckdb` | `POST /filesystem/duckdb` takes caller SQL (bounded views) | `Intake/backend/src/casebible_index/api.py` |
| Neo4j | Sidelined, still deployed | `server/analysis/retained_graph.py` | Idle service cost | `deploy/data-neo4j.yaml` |
| Milvus (memsearch) | Agent memory vectors | deploy only | [TODO] not a product dependency | `deploy/memsearch-milvus.yaml` |
| SQLite (Advocatio) | Default store, in a bind mount | SQLAlchemy | PG path "has never run" per compose header | `Legal-desktop/compose.yaml` |
| Parquet/DuckDB output | Intake derived index | `parquet_store.py` | Local disk state | `Intake/backend/src/casebible_index/` |

## 3) Secrets and Credentials Handling

- Sources: env var names in `*.env.example`; mounted token files (`PROFFER_PLACEMENT_SERVICE_TOKEN_FILE`, `PLATFORM_API_BEARER_SECRET_FILE`, `PROBATA_RECORDS_TOKEN_FILE`, `ANALYSIS_SURREAL_USER_FILE`); Windows Generic Credential for Intake Surreal (`Intake/backend/.env.example` comment, `windows_credentials.py`).
- Hardcoding check: `git grep` for key patterns (`nvapi-`, `AKIA...`, `sk-...`, PEM headers) matched only 3 test/fixture files (`engine/sourceformat/detect_test.go`, a timesketch test, a semantica test); contents not opened. No tracked `.env`, `.pem` or `id_rsa` file. [TODO] review the 3 hits.
- Tailnet IP literals (`100.91.190.107`, `100.72.169.40`) appear in 212 tracked non-doc files (compose defaults, scripts); config, not secrets.
- Rotation: unknown [TODO]. `LEGAL_WORKSPACE_BYPASS_AUTH` exists (default `false` in `config.py` and `compose.yaml`).

## 4) Reliability and Failure Behavior

- Retries: Temporal `RetryPolicy` in 51 engine files and `StartToCloseTimeout` in 48; Intake NIM client retries on transient status with `NIM_MAX_RETRIES` (`nim.py`).
- Timeouts: placement relay 15 s (`shared_placement.py`); Weaviate human-source GET bounded to 4 MiB (`engine/weaviate/context_human_source.go`).
- Fallbacks: fail-closed (503 with "no local source was moved"); no silent local fallback (`shared_placement.py`). Dev mode rejects canonical writes (`workbench/api/main.py`, `Intake .../shared_placement.py`).
- Circuit breakers: none found [TODO].

## 5) Observability for Integrations

- Logging: slog (Go), `logging` (Python). Langfuse exporter is an optional extra (`probata/pyproject.toml`, `server/observability/langfuse.py`). Workbench exposes in-process counters at `/metrics` (`workbench/api/app/runtime/metrics.py`).
- Gaps: no Prometheus/Grafana/OTel stack in `deploy/` (grep of filenames); per-integration latency/error metrics not found [TODO].

## 6) Inbound Auth Summary (service-to-service)

| Surface | Auth | Evidence |
|---|---|---|
| Go runtimeapi `/reference-import/*`, `/discovery/*` | Tailnet peer allowlist + bearer (`tailnetServiceAuth`, `profferServiceAuth`, `overlayAuth`); some routes use `h.auth` | `engine/runtimeapi/internal_service_auth.go`, `*_api.go` |
| Workbench API | Authentik headers + trusted-proxy CIDRs; `/health` public | `workbench/api/main.py` |
| Advocatio API | Authentik JWT validation, BFF signature, tailnet owner access | `Legal-desktop/api/legal_workspace/api/auth.py` |
| Intake `/context/*` (`/datasets/*` RETIRED 2026-10-30, ADR-0101) | Service bearer (`require_context_service`) | `Intake/.../context/api.py` (`datasets/api.py` removed) |
| Intake `/placement/*` | Inbound service bearer required (`require_service_token`, owner decision 2026-10-30, same credential as `/context`); also tailnet-only publish `100.91.190.107:8765`; outbound call carries the bearer | `Intake/.../shared_placement.py`, `backend/deploy/superindex.compose.yml` |
| Intake `/context/synapse/*`, `/context/duckdb/*` | Take a `Header` parameter; check not traced [TODO] | `investigation/synapse_api.py`, `duckdb_api.py` |

## 7) Evidence

- `modules/Consignatio/Intake/backend/.env.example`, `.../nim.py`, `.../shared_placement.py`, `backend/deploy/superindex.compose.yml`
- `modules/Probata/probata/example.env`, `modules/engine/go.mod`, `engine/runtimeapi/internal_service_auth.go`, `deploy/temporal/compose.temporal.yaml`
- `modules/Legal-desktop/.env.example`, `compose.yaml`, `api/legal_workspace/api/auth.py`
- `modules/tool-runner/compose.yaml`, `OPERATIONS.md`
