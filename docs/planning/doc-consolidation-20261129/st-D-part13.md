
### docs/codebase/ARCHITECTURE.md (2026-10-30)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3-4 | 2026-10-30 | agent | "AS IS = code today. TARGET = owner store-role direction of 2026-10-30; target statements are not claims about code." | status-vocab | n |
| 2 | 10 | 2026-10-08 / 10-30 | agent (cites owner) | Constraints: "(1) context-first ingestion, no admission/custody gate (root AGENTS.md, owner 2026-10-08); (2) one case identity with independent Dev/Live flags; (3) services run on VPSs over the tailnet, not on the desktop" | constraints | n |
| 3 | 16-21 | 2026-10-30 | agent | AS IS flow: Workbench web -> Workbench API (8020) -> Go runtimeapi `/reference-import/*` -> Temporal -> Go ProfferWorkflow (`context_first.go`: register source, decode, prepare, extract, embed, publish, verify) -> Python worker Activities (Chonkie chunk, publish) -> sinks Weaviate, PostgreSQL, SurrealDB | flow | y (Weaviate sink as AS IS) |
| 4 | 26 | 2026-10-30 | agent | "`POST /reference-import/conversations/send-to-surreal` (`runtimeapi/conversation_extraction_api.go`) is the explicit Surreal hand-off." | contract | n |
| 5 | 32-44 | 2026-10-30 | agent | Module responsibilities (owns / must not own): engine/proffer, runtimeapi, postgres (175 files), surrealsink, server/context_chunks, workbench/api ("Direct canonical writes in Dev" forbidden), Intake/backend ("Local rename/move (forwarded to engine)" forbidden), Legal-desktop ("Evidence store" forbidden), tool-runner, FL-MCP ("Local file DB (rejects `rocksdb://`)"), vestigia | ownership, contract | y (vestigia) |
| 6 | 46-55 | 2026-10-30 | owner (per doc "owner 2026-10-30") | Store roles TARGET (owner 2026-10-30): PostgreSQL "Process and metadata journaling only"; SurrealDB "Actual and normalized data"; Weaviate "Retired"; DuckDB "Separate server"; Neo4j "Sidelined"; Chonkie "Stays" | store-roles | y (Weaviate retired, Neo4j sidelined) |
| 7 | 57 | 2026-10-30 | owner (root AGENTS.md per doc) | "Evidence promotion is a separate, owner-directed process (root AGENTS.md); older evidence code stays intact and is not invoked by context ingestion." | evidence-promotion | n |
| 8 | 63 | 2026-10-02 | owner (per doc "Owner rule 2026-10-02") | Docstring contract "Inputs / Outputs / Effects / Choose when" (docs generated from docstrings) | docstring-rule | n |
| 9 | 64-65 | 2026-10-30 | agent | Fail-closed auth wrappers (`tailnetServiceAuth`, `overlayAuth`, `profferServiceAuth`); bearer token from mounted file `*_TOKEN_FILE` "Keep secrets out of env/URL" | auth, contract | n |
| 10 | 72-74 | 2026-10-30 | agent | Risks: multi-store dual-write; "[ASK USER] Which is authoritative for new sources?" (26-stage legacy graph vs context-first workflow); two SurrealDB SDK pins (`>=1.0.4,<2` vs `==3.0.0b8`) and two server images (v3.1.4, v3.2.4) | open-decision | y (legacy custody stage graph) |

### docs/codebase/CONCERNS.md (2026-10-30)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3-4 | 2026-10-30 | agent | "Evidence-backed from tracked source; nothing was executed." | status | n |
| 2 | 10 | 2026-10-30 | agent | AS IS stores contradict TARGET (Postgres 297 tables canonical; Weaviate and Neo4j deployed; DuckDB embedded): "[ASK USER] per-store migration order; mark deprecated writers in code" | open-decision | y (Weaviate, Neo4j) |
| 3 | 11 | 2026-10-21 | agent (cites owner rule) | "Context chunker default conflicts with owner 2026-10-21 rule (neural not the general default)"; `DEFAULT_CHUNKER = "neural_distilbert"` in `server/context_chunks/config.py:32`; `engine/humancontext/chunks.go:50` rejects any chunk whose `Chunker != "neural_distilbert"`; AI-chat path compliant (explicit chunker + reason for `neural_*`) | chunking, open-decision | n |
| 4 | 12 | 2026-10-30 | agent | Go engine tests and Probata Python tests/lint/naming gate not run by GitHub (nested workflow) | ci | n |
| 5 | 13 | 2026-10-30 | owner (RESOLVED per section 6) | "Intake `/placement/*` now requires the service bearer (2026-10-30)"; search routes (`/search`, `/filesystem/duckdb`, `/messages/search`) lack dependencies; compose publishes `100.91.190.107:8765` | auth | n |
| 6 | 14 | 2026-10-30 | owner | "RETIRED by owner decision 2026-10-30": `working.cdc_dead_letter` and helpers (`cdc_claim_batch`, `cdc_ack`, `cdc_dead_letter_event`); SQL objects still exist until schema change drops them | cdc, retired | n |
| 7 | 15 | 2026-10-30 | agent | "Tests use fakes widely despite the owner's live-only policy"; `[ASK USER]` scope of the policy | testing, live-only | n |
| 8 | 16 | 2026-10-30 | agent | Binary and archives tracked: `engine/tool-gateway.exe` (~63 MB), 2 evidence `.zip`, 2 `node_modules` files | repo-hygiene | n |
| 9 | 17 | 2026-10-30 | agent | "Advocatio defaults to SQLite; PG path 'has never run'" | legal | n |
| 10 | 24-31 | 2026-10-30 | agent | Debt: stale `deploy/compose.yaml` declares `agentos-api`, `graphiti-mcp`; 48 deploy YAMLs; two SurrealDB pins; stale `example.env` lists `NEO4J_*`; 212 files hardcode tailnet IPs; Go 1.25.7 vs 1.26.6; named volumes vs "Owner container rule says bind mounts"; 55 TODO/FIXME, 2 `STUB:` (`server/timeline/generation.py:30,86`) needing `docs/URGENT-TODO.md` entries "per live-only policy" | debt | y (AgentOS, Graphiti, Neo4j) |
| 11 | 38-43 | 2026-10-30 | agent | Security: Intake placement/search auth; caller-supplied SQL at `POST /filesystem/duckdb`; `LEGAL_WORKSPACE_BYPASS_AUTH` default false; "In-memory sessions lose state on deploy" (tool-runner OAuth via Authentik); `docs/private/` and `.bifrost/` untracked | security | y (Authentik) |
| 12 | 70 | 2026-10-30 | agent | Open question 1 "[ASK USER] Does the 2026-10-21 'neural chunking is task-specific' rule apply to the human-messaging chunk path..., or only AI chats?" | open-decision | n |
| 13 | 71 | 2026-10-30 | owner (RESOLVED) | "RESOLVED (owner, 2026-10-30): retire `working.cdc_dead_letter` and the unused CDC outbox helpers." | owner-ruling, cdc | n |
| 14 | 72 | 2026-10-30 | owner (RESOLVED) | "RESOLVED (owner, 2026-10-30): Intake `/placement/*` takes the service bearer (the same credential as `/context/*`), implemented in `shared_placement.require_service_token` with tests." | owner-ruling, auth | n |
| 15 | 73 | 2026-10-30 | owner (RESOLVED) | "RESOLVED (owner, 2026-10-30): the Go and Python jobs moved to root workflow `.github/workflows/probata-validate.yml`. The mandatory live integration job stays in the nested file until its Tailscale/DB/SBV secrets are configured." | owner-ruling, ci | n |
| 16 | 74 | 2026-10-30 | owner (RESOLVED) | "RESOLVED (owner, 2026-10-30): `engine/tool-gateway.exe` and the two evidence `.zip` files were untracked and moved under `to_be_deleted/`; they remain in Git history." | owner-ruling, repo-hygiene | n |

### docs/codebase/CONVENTIONS.md (2026-10-30)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 8-18 | 2026-10-30 | agent | Naming: Python `snake_case`; tests `test_<topic>.py`; Go `snake_case.go`, tests `_test.go`; TS kebab-case, alias `@/*` -> `./src/*`; env vars `UPPER_SNAKE` product-prefixed (`INTAKE_*`, `LEGAL_*`, `TRACEIQ_*`, `PROFFER_*`); SQL `<name>_<yyyymmdd>.sql`; "Retired names are gated (`Proffer` not UIW; `Vestigia` not TraceIQ Rebuild; `Advocatio` for `Legal-Workspace`)"; canon `docs/NAMING.md` (D-137..D-142) | naming, contract | n |
| 2 | 25-28 | 2026-10-30 | agent | Tooling: ruff 0.15.17 (line length 120 Probata, 100 Advocatio/Intake), mypy 2.1.0, `.editorconfig` tabs for `*.go`, ESLint ^9 flat config rules (`eqeqeq: always`, `no-console`, `prefer-const`, `no-var`), tsconfig strict | tooling | n |
| 3 | 33-36 | 2026-10-30 | agent | Python `from __future__ import annotations`; Go module `github.com/Cursedpotential/probata/engine`; "`vendor/` committed" (later dropped 2026-11-12 per repo-cleanup); lazy-import rule for heavy optional libs | imports | n |
| 4 | 42-47 | 2026-10-30 | agent | Errors: Go `%w` wrapping, generic HTTP text; Python `HTTPException` fail-closed; slog / logging; "Owner rule: fail closed; uncertainty is recorded as metadata, not a hidden default (root `AGENTS.md`)." | errors, owner-rule | n |
| 5 | 57-59 | 2026-10-02 | agent (cites owner) | "Every tool, Activity, workflow, route and MCP tool carries a docstring: first line one sentence, then 'Inputs / Outputs / Effects / Choose when' (root AGENTS.md, owner 2026-10-02)."; files carry byline `tool/platform · model · date`; "Git: stage explicit paths only; one Git root; worktrees under `_worktrees/`" (worktree rule since superseded); "[ASK USER] Is the docstring rule meant to be enforced by a gate? No checker was found." | docstring-rule, byline | n |

### docs/codebase/INTEGRATIONS.md (2026-10-30)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 6-22 | 2026-10-30 | agent | Integration inventory: NVIDIA NIM (`NVIDIA_API_KEY`), Ollama/OpenRouter, Cloudflare R2 / Backblaze B2, Temporal (`temporalio/auto-setup:1.29.7`, UI 2.53.3), Tailscale/tsnet, Authentik + Traefik, ContextForge (virtual server of 105 tools), Portkey (`CF_GATEWAY_TOKEN`), n8n, Coolify (auto-deploy off), Docstore/ctl, CourtListener, Infisical | integrations | y (Authentik, Portkey, R2 retired) |
| 2 | 28-35 | 2026-10-30 | agent | Data stores AS IS vs TARGET: PostgreSQL 18 `probata-db` ovh-files; SurrealDB (Go `engine/surrealsink` over HTTP); Weaviate (AS IS; "TARGET retired"); DuckDB (`pg_duckdb` + in-process; TARGET separate server; `POST /filesystem/duckdb` caller SQL "bounded to documents/chunks views"); Neo4j sidelined; Milvus (memsearch) "not a product dependency"; SQLite (Advocatio) | store-roles | y (Weaviate, Neo4j) |
| 3 | 39-42 | 2026-10-30 | agent | Secrets: env var NAMES in `*.env.example`; mounted token files (`PROFFER_PLACEMENT_SERVICE_TOKEN_FILE`, `PLATFORM_API_BEARER_SECRET_FILE`, `PROBATA_RECORDS_TOKEN_FILE`, `ANALYSIS_SURREAL_USER_FILE`); Windows Generic Credential for Intake Surreal | secrets, contract | n |
| 4 | 46-49 | 2026-10-30 | agent | Reliability: placement relay 15 s; Weaviate human-source GET bounded 4 MiB; "fail-closed (503 with 'no local source was moved'); no silent local fallback." | reliability | n |
| 5 | 58-65 | 2026-10-30 | agent | Inbound auth summary: runtimeapi tailnet peer allowlist + bearer; Workbench API Authentik headers + trusted-proxy CIDRs; Advocatio API Authentik JWT + BFF signature; Intake `/context/*` service bearer ("`/datasets/*` RETIRED 2026-10-30, ADR-0101"); Intake `/placement/*` service bearer required (owner decision 2026-10-30) | auth, contract | y (Authentik) |

