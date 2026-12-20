# TASK-346 P2 — Single Unified SurrealDB MCP Plugin (OpenCode Staged Build Handoff)

Date: 2026-12-19
Repo: `E:\AI_Workspace\Projects\Propria-task346` (isolated worktree of `E:\AI_Workspace\Projects\Propria`, base `main` at `27db507a5`)
Branch: `feat/task346-p2-surreal-staged`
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

## DEAD

- Single `SURREAL_MCP_UPSTREAM_URL` single-upstream lock in `surreal-mcp-transport/main.go`.
- `database XOR memoryContext` restriction (`main.go:29-34` on `main`): one transport instance served EITHER a DB/ns OR one Agent Memory context, never both.

## PIVOTED

- `surreal-mcp-transport` is now a multi-instance aggregating transport: one endpoint, one registry, per-request instance selection.
- Legacy named-resource JSONs retained; unified named-resource JSON + proxy template added alongside them.

## RULINGS

- Instance registry loaded strictly from `SURREAL_INSTANCES_FILE` or `SURREAL_INSTANCES_JSON` (file wins when both set).
- Each entry: `id`, `upstream_url`, optional `default_ns`, optional `default_db`, optional `memory_context`, `kind`: `database | memory | cloud | workspace`.
- Per-request routing via `X-Surreal-Instance` header; `list_instances` / `discover` operation exposes ids, capabilities, namespaces and databases (live probe via `INFO FOR NS` / `INFO FOR DB`, best-effort).
- Vendor-credential boundary preserved: incoming Logto/ContextForge `Authorization` never crosses; outbound `Authorization` is the vendor credential, with Basic → WebSocket sign-in bearer exchange per instance.
- `/healthz` preserved (`204 No Content`), configurable `PORT` preserved (`:8080` default, `127.0.0.1:$PORT` when set).

## UNCOMMITTED

- `modules/Probata/probata/deploy/docker/surreal-mcp-transport/main.go` — rewritten aggregating transport (`buildMux` + per-instance authorizers, discovery ops, health, PORT listen).
- `modules/Probata/probata/deploy/docker/surreal-mcp-transport/database_auth.go` — per-instance `databaseAuthorization` construction; test-only insecure-TLS hook gated behind `SURREAL_MCP_TRANSPORT_TEST_INSECURE`.
- `modules/Probata/probata/deploy/docker/surreal-mcp-transport/registry.go` — new: instance registry loading and validation.
- `modules/Probata/probata/deploy/docker/surreal-mcp-transport/registry_test.go` — new: mixed-kind load (no XOR failure), validation rejections, get/list.
- `modules/Probata/probata/deploy/docker/surreal-mcp-transport/routing_test.go` — new: multi-instance routing to correct upstreams/headers, unknown instance `404`, missing selector `400`, anonymous `401`, per-instance Basic→WS sign-in exchange, `/healthz` `204`, discovery ops.
- `modules/Probata/probata/deploy/docker/surreal-mcp-transport/docs/SKILL.md` — new: comprehensive entry-point skill (manifest, registry, auth, discovery, Code Mode flow, selective commands/menu, docs/skills/agents loading paths, instance selection examples, cutover/retirement note).
- `modules/Probata/probata/deploy/hetzner/proxy/named-resources/surrealdb-unified-named-resource.json` — new: unified named resource (`${SURREAL_MCP_ENDPOINT}`, `${LOGIN_HOST}/oidc`).
- `modules/Probata/probata/deploy/hetzner/proxy/surrealdb-unified.yaml.in` — new: ContextForge proxy template (env-var rendered, no hardcoded UUIDs/IPs).
- `docs/handoffs/HANDOFF-2026-12-19-task346-p2-surreal-opencode-build.md` — this receipt.

## BLOCKED ON OWNER

- Live VPS cutover gate (V1–V8 below): may not be executed here — no deploy is permitted from this staged worktree. Owner runs V1–V8 against the live ovh-files instance (or agreed staging clone) before switching proxy routes to the aggregated endpoint. Prior named resources/instances remain as fallbacks until owner sign-off.
- Surrealist HTTP 502 (`surrealist.yaml:16`, `surrealist.tilapia-skilift.ts.net`) — graph UI fix is a separate live cutover gate per the owner ruling.

## Objective and verified state

- `go build ./...`, `go vet ./...`, `go test ./...` all pass inside
  `modules/Probata/probata/deploy/docker/surreal-mcp-transport/` (see `## Build Result`).
- Unit tests cover: (a) multi-instance routing (2 DBs + 1 memory context in one registry), (b) unknown instance rejected `404` / missing selector `400`, (c) anonymous request rejected `401`, (d) no `database XOR memoryContext` failure.
- No `100.x` IPs, ports, server UUIDs, credentials, or `analysis/main`-only scope hardcoded in the changed code.
- Legacy named-resource JSONs (`propria-surreal-db`, `surreal-agent-memory`, `surreal-cloud-db`) untouched.

## References

- `P2_report.md` — `C:\Users\matts\.gemini\antigravity\brain\9a7afd7a-c4db-4db1-8514-47a9fd5c951a\scratch\P2_report.md` (read-only audit basis)
- `modules/Probata/probata/deploy/docker/surreal-mcp-transport/docs/SKILL.md` — entry-point skill
- `modules/Probata/probata/deploy/hetzner/proxy/named-resources/` — legacy + unified named resources
- `docs/planning/mcp-discovery-20261128/LIVE-INVENTORY-2026-11-28.md` — instance and virtual-server inventory

## Resumption plan

1. Commit the above on `feat/task346-p2-surreal-staged` (do not push).
2. Owner runs V1–V8 live verification against the VPS; on pass, switch proxy routes to the aggregated endpoint and keep prior named resources as fallbacks.
3. Owner signs off cutover; then retire the duplicate named resources.

## Build Result

Checks run inside `modules/Probata/probata/deploy/docker/surreal-mcp-transport/` on `feat/task346-p2-surreal-staged` (base `27db507a5`), Go 1.26.7:

- `go build ./...` — pass
- `go vet ./...` — pass
- `go test ./...` — pass (14 tests: registry loading/validation, multi-instance routing, unknown/missing selector rejection, anonymous rejection, per-instance Basic→WebSocket sign-in exchange, `/healthz`, `list_instances`/`discover`)

Files changed:
- Modified: `modules/Probata/probata/deploy/docker/surreal-mcp-transport/main.go`
- Modified: `modules/Probata/probata/deploy/docker/surreal-mcp-transport/database_auth.go`
- New: `modules/Probata/probata/deploy/docker/surreal-mcp-transport/registry.go`
- New: `modules/Probata/probata/deploy/docker/surreal-mcp-transport/registry_test.go`
- New: `modules/Probata/probata/deploy/docker/surreal-mcp-transport/routing_test.go`
- New: `modules/Probata/probata/deploy/docker/surreal-mcp-transport/docs/SKILL.md`
- New: `modules/Probata/probata/deploy/hetzner/proxy/named-resources/surrealdb-unified-named-resource.json`
- New: `modules/Probata/probata/deploy/hetzner/proxy/surrealdb-unified.yaml.in`
- New: `docs/handoffs/HANDOFF-2026-12-19-task346-p2-surreal-opencode-build.md`

Live cutover gate (V1–V8, from `P2_report.md` Stage 4 — run on the VPS before owner cutover approval; not executed in this staged, no-deploy build):

| ID | Check | Expected result |
|---|---|---|
| V1 | `GET /healthz` on aggregated endpoint | `204 No Content` |
| V2 | Anonymous `GET /mcp` (no vendor credential) | `401` |
| V3 | Authenticated query per registered instance → `RETURN [session::ns(),session::db()]` | `200` + expected ns/db for analysis/geo, case, docs, intake, cloud, memory context |
| V4 | Write then readback: scratch record via aggregated endpoint, read back, delete | End-to-end authenticated read/write `200` |
| V5 | Discovery: each registered instance routes correctly; unknown instance rejected | Correct routing + `400`/`404` for unknown |
| V6 | Graph UI: Surrealist connects to aggregated endpoint and renders a graph | Graph renders (fixes 502) |
| V7 | Code Mode / skills / agents: authenticated tool invocation through aggregated endpoint | Tools list + call succeeds |
| V8 | No analysis/main-only: same endpoint serves `analysis/geo` (SPATIAL) and `case/main` | Both succeed on one endpoint |

All of V1–V8 pass against the live ovh-files instance (or an agreed staging clone) → switch proxy routes to the aggregated endpoint; keep prior named resources/instances as fallbacks until owner sign-off.
