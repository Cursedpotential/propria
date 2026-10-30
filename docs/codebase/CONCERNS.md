# Codebase Concerns

> _Byline: Claude Code · Sonnet 5.5 · 2026-10-30. Evidence-backed from tracked source; nothing was executed.
> **AS IS** vs **TARGET** labels follow the owner store-role direction of 2026-10-30._

## 1) Top Risks (Prioritized)

| Severity | Concern | Evidence | Impact | Suggested action |
|---|---|---|---|---|
| high | AS IS stores contradict TARGET: Postgres holds canonical tables, Weaviate and Neo4j still deployed, DuckDB is embedded not a server | `sql/bootstrap/schema_snapshot_20260907.sql` (297 tables), `engine/postgres` (175 files), `engine/weaviate/store.go`, `deploy/data-pg.yaml`, `deploy/data-neo4j.yaml` | New work may build on stores slated for retirement | `[ASK USER]` per-store migration order; mark deprecated writers in code |
| high | Context chunker default conflicts with owner 2026-10-21 rule (neural not the general default) | `server/context_chunks/config.py:32` `DEFAULT_CHUNKER = "neural_distilbert"`; `engine/humancontext/chunks.go:50` rejects any chunk whose `Chunker != "neural_distilbert"`; `Intake/.../config.py:109` `chunker_name=""` means that default; `server/context_chunks/service.py:85` default arg | Message-export path silently uses neural chunking | `[ASK USER]` whether the rule covers message exports. AI-chat path is compliant: `portable_ai.py` requires an explicit chunker and a reason for `neural_*` |
| high | Go engine tests and Probata Python tests/lint/naming gate are not run by GitHub: they live in a nested workflow GitHub ignores | `modules/Probata/probata/.github/workflows/validate.yml` vs the header of `.github/workflows/probata-workbench.yml` | Regressions in the largest module are unguarded | Move jobs to root `.github/workflows/` (owner decision) |
| med | Intake `/placement/*` now requires the service bearer (2026-10-30); other Intake search routes (`/search`, `/filesystem/duckdb`, `/messages/search`) also lack dependencies | `Intake/.../shared_placement.py`, `api.py` routes; container binds `0.0.0.0:8765`, compose publishes `100.91.190.107:8765` | Any tailnet peer can read search | Placement closed; decide whether search routes also take the bearer. Auth of `synapse_api.py`/`duckdb_api.py` (take a `Header`) is not traced [TODO] |
| med | `working.cdc_dead_letter` and helpers (`cdc_claim_batch`, `cdc_ack`, `cdc_dead_letter_event`) exist in SQL with no Go/Python/TS caller | `sql/bootstrap/schema_snapshot_20260907.sql` (37 hits); `git grep` outside `sql/` found none | Dead-letter path is unexercised; table is empty | RETIRED by owner decision 2026-10-30; the SQL objects still exist in the schema snapshot and the live database until a schema change drops them |
| med | Tests use fakes widely despite the owner's live-only policy | `httptest` in 83 Go test files; mocks in 97 of 203 Probata test files | Green suites are weak evidence | `[ASK USER]` scope of the policy |
| med | Binary and archives tracked in Git: `engine/tool-gateway.exe` (~63 MB), 2 evidence `.zip` in `docs/planning/.../evidence/`, 2 `node_modules` files | `git ls-files` | Repo bloat; unclear whether archives hold sensitive data (not opened) | `[ASK USER]` quarantine under `to_be_deleted/` |
| med | Advocatio defaults to SQLite; PG path "has never run" | `Legal-desktop/compose.yaml` header | Production data store differs from the intended PG18 | Track as increment |
| low | Advocatio route inventory is large (134 route decorators): `main.py` 59, `claim_routes.py` 17, `work_document_routes.py` 7, `factor_routes.py` 6, `office_routes.py` 6, `document_routes.py` 5, `evidence_catalog_routes.py` 5, `office_template_routes.py` 5, `calendar_routes.py` 4, others 1-3 | `Legal-desktop/api/legal_workspace/api/*.py` | Per-route auth coverage unverified | [TODO] enumerate paths and map to `LegalWorkspaceAuthMiddleware` exemptions |

## 2) Technical Debt

| Debt item | Why it exists | Where | Risk if ignored | Suggested fix |
|---|---|---|---|---|
| Stale compose declares retired services | AgentOS and Graphiti retired (root decisions) but still in `compose.yaml` | `modules/Probata/probata/deploy/compose.yaml` (`agentos-api`, `graphiti-mcp`) | Accidental deploy | `[ASK USER]` retire file |
| 48 deploy YAMLs, live vs retired unknown | Incremental Coolify apps (`*-trial.yaml`, `_retired/`) | `modules/Probata/probata/deploy/` | Drift | Inventory against Coolify |
| Two SurrealDB SDK pins and image versions | Separate modules evolved independently | `probata/pyproject.toml` (`>=1.0.4,<2`), `Intake/backend/pyproject.toml` (`==3.0.0b8`), `deploy/compose.data-surreal.yaml` (`v3.1.4`), `deploy/surreal-case.yaml` (`v3.2.4`) | Incompatible behavior | Align versions |
| Two stage models | Legacy 26-stage graph (custody/hash) plus context-first workflow | `engine/stagegraph`, `engine/AGENTS.md`, `engine/proffer/context_first.go` | Wrong path for new sources | `[ASK USER]` which is current |
| Stale env template | `example.env` still lists `NEO4J_*`, `DB_*` | `modules/Probata/probata/example.env` | Misleading setup | Rewrite |
| Hardcoded tailnet IPs | Defaults in compose and scripts | 212 tracked non-doc files (`100.91.190.107`, `100.72.169.40`) | Breaks on host move | Move to config |
| Go version skew | Nested CI pins Go 1.25.7 vs `go 1.26.6` | `validate.yml` vs `engine/go.mod` | Build drift | Align when CI moves |
| Named volume instead of bind mount | Owner container rule says bind mounts (global `~/.claude/AGENTS.md`); `Legal-desktop/compose.yaml` follows it | `modules/tool-runner/compose.yaml` (`oauth-state`), `deploy/compose.yaml` volumes `pgdata`, `neo4j_data` | Backup/ownership drift | `[ASK USER]` convert or accept |
| Production TODO/FIXME | 55 markers, 2 `STUB:` (`server/timeline/generation.py:30,86`) | `git grep` (excludes tests, docs, vendor) | Hidden gaps | Triage; STUBs need `docs/URGENT-TODO.md` entries per live-only policy |

## 3) Security Concerns

| Risk | OWASP | Evidence | Current mitigation | Gap |
|---|---|---|---|---|
| Missing inbound auth on Intake placement/search | A01 | `shared_placement.py`, `api.py` | Tailnet-only publish; Dev-mode write refusal; allowlist regex of paths | No app-level check |
| Caller-supplied SQL endpoint | A03 | `POST /filesystem/duckdb` -> `run_lake_query` (`api.py`) | "bounded to documents/chunks views", `limit` | Not reviewed here [TODO] |
| Auth bypass flag | A07 | `LEGAL_WORKSPACE_BYPASS_AUTH` (`Legal-desktop/api/legal_workspace/config.py`) | Defaults `false` in `config.py`, `.env.example`, `compose.yaml` | Prod guard on the flag unverified [TODO] |
| Secret hygiene | A02 | Key-pattern scan hit 3 test/fixture files | Token files, no tracked `.env` | The 3 hits not opened [TODO] |
| Public ingress for tool-runner | A05 | `tool-runner/compose.yaml` Traefik labels, host `mcp.mitechconsult.com` | OAuth via Authentik; sessions in memory | In-memory sessions lose state on deploy (`OPERATIONS.md`) |
| Sensitive data near the tree | n/a | `docs/private/` and `.bifrost/` exist untracked under Probata (scan tree) | `modules/Probata/probata/.gitignore` ignores `docs/private/`; `.bifrost/` is untracked | Not inspected by constraint |

## 4) Performance and Scaling Concerns

| Concern | Evidence | Current symptom | Scaling risk | Suggested improvement |
|---|---|---|---|---|
| Large source files mix concerns | 54 tracked first-party files over 800 lines, 12 over 1,500, e.g. `Consignatio/casebible/r2-b2-migration-codex/src/r2_b2_manifest/builder.py` (3,150), `server/analysis/ai_content.py` (1,880), `runtimeapi/proffer_preview.go` (1,793), `proffer/workflow.go` (1,698), `postgres/raw_pipeline_repository.go` (1,656) | n/a | Review and merge cost | Split by responsibility |
| Workbench proxy chain | UI -> Workbench API -> Go runtimeapi -> Temporal -> Python worker | n/a | Latency, failure surface | [TODO] no measurements found |
| Weaviate batch semantics | `engine/weaviate/store.go` header (422 on duplicate POST; batch replaces) | n/a | Replace-on-write cost on re-index | Retire per TARGET |
| In-memory counters | `workbench/api/app/runtime/metrics.py` | per-process only | Wrong under multiple instances | Use real metrics backend |

## 5) Fragile/High-Churn Areas (90 days, tracked `modules/`, git log)

| Area | Why fragile | Churn signal | Safe change strategy |
|---|---|---|---|
| `engine/profferworker/worker.go` | Central wiring | 55 commits; its test 36 | Change with `worker_test.go` and registry-name JSON |
| `workbench/web/src/components/sources/sources-screen.tsx` | Active UI | 37 | Run smoke contract `sources-screen.contract.test.mjs` (17) |
| `engine/proffer/workflow.go`, `types.go`, `workflow_test.go` | Workflow determinism | 27, 22, 22 | Preserve change IDs; run workflow tests |
| `workbench/web/src/lib/api-client.ts` | 1,653 lines, shared client | 23 | Contract tests before edit |
| `engine/temporal/cmd/starter/main.go` | Start surface | 21 | Same |
| `sql/bootstrap/schema_snapshot_20260907.sql` | 40,943-line snapshot | 20 | Verify in a transaction then roll back (owner practice) |
| `deploy/proffer-worker.yaml`, `deploy/temporal-worker.yaml` | Deploy config | 17, 16 | Redeploy explicitly (auto-deploy is off) |

Note: the scan's raw churn list shows pre-import layout paths; the table above is recomputed from `git log` limited to existing tracked files.

## 6) `[ASK USER]` Questions

1. [ASK USER] Does the 2026-10-21 "neural chunking is task-specific" rule apply to the human-messaging chunk path (`DEFAULT_CHUNKER`, Go `chunks.go` check), or only AI chats?
2. RESOLVED (owner, 2026-10-30): retire `working.cdc_dead_letter` and the unused CDC outbox helpers. Docs treat them as retired; dropping them from the schema snapshot and the live database is a separate schema change, not yet done.
3. RESOLVED (owner, 2026-10-30): Intake `/placement/*` takes the service bearer (the same credential as `/context/*`), implemented in `shared_placement.require_service_token` with tests. Intake search routes were not part of this change and remain tailnet-only.
4. RESOLVED (owner, 2026-10-30): the Go and Python jobs moved to root workflow `.github/workflows/probata-validate.yml`. The mandatory live integration job stays in the nested file until its Tailscale/DB/SBV secrets are configured.
5. RESOLVED (owner, 2026-10-30): `engine/tool-gateway.exe` and the two evidence `.zip` files were untracked and moved under `to_be_deleted/`; they remain in Git history.

## 7) Evidence

- `modules/Probata/probata/server/context_chunks/config.py`, `.../engine/humancontext/chunks.go`, `.../server/context_chunks/portable_ai.py`
- `modules/Probata/probata/sql/bootstrap/schema_snapshot_20260907.sql`
- `modules/Consignatio/Intake/backend/src/casebible_index/shared_placement.py`, `api.py`, `backend/deploy/superindex.compose.yml`
- `modules/Probata/probata/.github/workflows/validate.yml`, `.github/workflows/probata-workbench.yml`
- `modules/Probata/probata/deploy/compose.yaml`, `modules/Legal-desktop/compose.yaml`, `modules/tool-runner/compose.yaml`
- `codebase-scan.txt` (HIGH-CHURN, TODO sections; raw output kept outside the repo); `git log --since=90.days`, `git ls-files`, `git grep` run 2026-10-30
