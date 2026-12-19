# TASK-346 P2 — Single Unified SurrealDB MCP Plugin (OpenCode Staged Build Handoff)

Date: 2026-12-19
Repo: `E:\AI_Workspace\Projects\Propria` (base: `main` at `27db507a5`)
Stele: `TASK-346` (P2 SurrealDB)
Audit basis: `P2_report.md` (OpenCode read-only audit on free Nemotron)

## Owner Ruling (Non-Negotiable)

**ONE singular SurrealDB plugin / ONE ContextForge virtual server / ONE client-facing endpoint** aggregating **ALL** SurrealDB instances (primary Linode/Hetzner, cloud, Agent Memory, docs, intake, and custom workspace) with:
- **Dynamic `instance → namespace → database` discovery** (ZERO hardcoded hosts, IPs, ports, DB names, or `analysis/main`-only scope).
- **Full authenticated read/write** across every authorized instance (no arbitrary read-only restrictions).
- **Minimal visible discovery + Code Mode** (advanced admin/bulk/query/graph operations behind Code Mode).
- **Complete packaged entry-point skill, docs, agents, commands, and graph UI** (Surrealist HTTP 502 noted as a separate live cutover gate).

## Hard Rules

1. **Branch:** Create and work on `feat/task346-p2-surreal-staged` from `main` (never commit to `main`, never push, never deploy).
2. **NO HARDCODING:** Zero hardcoded `100.x` IPs, ports, static `SURREAL_MCP_UPSTREAM_URL` single-target lock, static `analysis/main` restrictions, or credentials. Load the instance registry strictly from runtime env/config file (`SURREAL_INSTANCES_FILE` or `SURREAL_INSTANCES_JSON`).
3. **Preserve transition compatibility:** Do NOT delete existing named-resource JSONs yet; add the unified endpoint/discovery config alongside them so live clients aren't broken before owner cutover approval.

## Exact Ordered Deliverables

### 1. Multi-Instance Aggregating Transport (`modules/Probata/probata/deploy/docker/surreal-mcp-transport/`)
- Replace single `SURREAL_MCP_UPSTREAM_URL` lock in `main.go` with an env/file-loaded **instance registry** (each entry: `id`, `upstream_url`, optional `default_ns`, optional `default_db`, optional `memory_context`, `kind`: `database | memory | cloud | workspace`).
- **Remove the `database XOR memoryContext` restriction (`main.go:29-34`)** so ONE transport instance serves both database namespaces AND Agent Memory contexts simultaneously.
- Route per-request dynamically by instance selector header/field (plus a `list_instances` / `discover` operation exposing registered instance IDs, capabilities, namespaces, and databases via `INFO FOR NS` / `INFO FOR DB`).
- Preserve vendor-credential boundary, `Basic` → WebSocket `signin` bearer exchange per instance, `/healthz`, and configurable `PORT`.
- Add Go unit tests verifying: (a) multi-instance routing (2 DBs + 1 memory context in one registry), (b) unknown instance rejected with `400`/`404`, (c) anonymous request rejected with `401`, (d) no `database XOR memoryContext` failure.

### 2. Unified Protected-Resource & Discovery Config
- Add a unified named-resource metadata file and ContextForge proxy template alongside the existing 3 legacy files (`propria-surreal-db`, `surreal-agent-memory`, `surreal-cloud-db`) pointing to the single client-facing SurrealDB endpoint and active Logto issuer env var (`${LOGIN_HOST}`).
- Zero hardcoded server UUIDs or IPs in the new template.

### 3. Single Comprehensive Entry-Point Skill & Docs
- Draft/update the canonical SurrealDB entry-point skill (`SKILL.md` inside the plugin/docs location found in the repo) documenting:
  - Dynamic instance/ns/db discovery & multi-target selection (primary, cloud, memory, docs, intake, workspace).
  - Read/write query, graph traversal, schema inspection, and Code Mode examples.
  - All bundled agents, skills, docs, graph UI pointer, and selective slash commands.
  - Explicit note retiring separate `propria-surreal-db` / `surreal-agent-memory` / `surreal-cloud-db` confusion once cutover is approved.

### 4. Verification & Receipt
- Run `go build ./...`, `go vet ./...`, and `go test ./...` inside `modules/Probata/probata/deploy/docker/surreal-mcp-transport/`.
- Append `## Build Result` to this handoff file listing exact files changed, branch/SHA, checks run, and the exact V1–V8 live verification checks from `P2_report.md` required on the VPS before owner cutover approval.
