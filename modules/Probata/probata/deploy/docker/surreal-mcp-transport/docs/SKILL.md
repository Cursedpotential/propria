# SurrealDB MCP transport — unified entry point

Single ContextForge virtual server / single client-facing endpoint aggregating
**every** SurrealDB instance: primary, cloud, Agent Memory, docs, intake and
custom workspace. One transport instance serves database namespaces and Agent
Memory contexts at the same time; nothing (hosts, ports, namespaces, databases,
credentials) is hardcoded.

## Manifest

| Item | Value |
|---|---|
| Plugin | `surreal-mcp-transport` (Go module `propria-surreal-mcp-transport`) |
| Location | `modules/Probata/probata/deploy/docker/surreal-mcp-transport` |
| Entry point | one aggregated `/mcp` endpoint plus unauthenticated `GET /healthz` |
| Instance registry | `SURREAL_INSTANCES_FILE` or `SURREAL_INSTANCES_JSON` at startup |
| Listen | `:8080` by default, or `127.0.0.1:$PORT` when `PORT` is set |
| Docker | `EXPOSE 8080`, distroless static image |

## Instance registry (no hardcoding)

The registry is loaded once at startup from `SURREAL_INSTANCES_JSON` (inline
JSON array) or `SURREAL_INSTANCES_FILE` (path to a JSON file). The file wins
when both are set. Every entry:

```json
[
  {
    "id": "primary",
    "upstream_url": "https://surreal-primary.example/mcp",
    "default_ns": "analysis",
    "default_db": "main",
    "kind": "database"
  },
  {
    "id": "cloud",
    "upstream_url": "https://surreal-cloud.example/mcp",
    "default_ns": "probata",
    "default_db": "docs",
    "kind": "cloud"
  },
  {
    "id": "memory",
    "upstream_url": "https://surreal-memory.example/mcp",
    "memory_context": "shared-graph",
    "kind": "memory"
  },
  {
    "id": "docs",
    "upstream_url": "https://surreal-docs.example/mcp",
    "default_ns": "probata",
    "default_db": "docs",
    "kind": "database"
  },
  {
    "id": "intake",
    "upstream_url": "https://surreal-intake.example/mcp",
    "default_ns": "intake",
    "default_db": "main",
    "kind": "database"
  },
  {
    "id": "workspace",
    "upstream_url": "https://surreal-workspace.example/mcp",
    "default_ns": "main",
    "default_db": "main",
    "kind": "workspace"
  }
]
```

- `id` — selector clients use in the `X-Surreal-Instance` header; must be unique.
- `upstream_url` — HTTPS MCP endpoint of the instance (no embedded credentials).
- `default_ns` / `default_db` — SurrealDB namespace/database applied unless the
  request overrides them with `Surreal-NS` / `Surreal-DB` headers.
- `memory_context` — required for `memory` instances; sent as `X-Spectron-Context`.
- `kind` — `database` `cloud` `memory` or `workspace`.

The old `database XOR memoryContext` lock is removed: one registry mixes
database namespaces and Agent Memory contexts freely.

## Authentication and vendor boundary

- `X-Propria-Surreal-Authorization`: vendor credential required on `/mcp`
  (Bearer, or Basic for per-database sign-in). Exactly one value; anonymous
  requests get `401`.
- The incoming Logto/ContextForge `Authorization` header never crosses the
  boundary. The outbound `Authorization` is the vendor credential (Basic is
  exchanged per instance for a short-lived WebSocket sign-in bearer token bound
  to that instance's namespace/database).
- Per-request headers `Surreal-NS`, `Surreal-DB`, `Surreal-Auth-NS`,
  `Surreal-Auth-DB` override the instance's registered defaults.
- `GET /healthz` returns `204 No Content` with no authentication.

## Discovery: list_instances / discover

Send `GET /mcp` (or POST) with `X-Surreal-Instance: list_instances` or
`discover` plus a valid vendor credential. Response:

```json
{
  "instances": [
    {
      "id": "primary",
      "kind": "database",
      "upstream_url": "https://surreal-primary.example/mcp",
      "default_ns": "analysis",
      "default_db": "main",
      "capabilities": ["query", "write", "schema", "graph", "signin"],
      "live": { "namespaces": ["analysis"], "databases": ["main"] }
    },
    ...
  ],
  "count": 3
}
```

`list_instances` returns the registered ids, kinds, capabilities and
namespaces/databases. `discover` additionally probes each instance over its
RPC WebSocket with `INFO FOR NS` / `INFO FOR DB` (best-effort; unauthenticated
probes are typically rejected by SurrealDB, so any error is recorded alongside
the registered scopes and discovery never fails because of it).

Unknown instance id → `404`; missing selector → `400`.

## Code Mode discovery flow

1. Client opens the single MCP endpoint (`${SURREAL_MCP_ENDPOINT}`) in Code
   Mode with the vendor credential.
2. Calls `list_instances`/`discover` through `X-Surreal-Instance` to see every
   registered instance and its scopes.
3. Selects an instance per request with `X-Surreal-Instance` and issues
   SurrealQL queries, writes, schema inspections or graph traversals against
   that instance's namespace/database.
4. Code Mode composes operations across calls; each call is independently
   routed to the selected instance through the same authenticated endpoint.

## Selective commands / menu

Exposed as selective, manual commands (one action = one whole task):

| Command | Purpose |
|---|---|
| `surrealdb:list-instances` | `X-Surreal-Instance: list_instances` — show every registered instance |
| `surrealdb:discover` | `X-Surreal-Instance: discover` — instances plus live `INFO FOR NS/DB` probe |
| `surrealdb:open-workspace` | Select `workspace` / `primary` and open `RETURN [session::ns(), session::db()]` |
| `surrealdb:open-record` | Select an instance, open a record by table:id and inspect fields |
| `surrealdb:expand-neighbors` | Graph traversal from a record through its typed relationships |
| `surrealdb:schema-inspect` | `INFO FOR NS` / `INFO FOR DB` on the selected instance |
| `surrealdb:health` | `GET /healthz` — aggregated endpoint availability |

## Loading paths: docs, skills, agents

- **Docs:** version-matched SurrealDB docs and examples ship alongside the
  tools; the query panel shows the SurrealQL behind each view.
- **Skills:** entry-point skill = this file (`docs/SKILL.md` next to the
  transport). Selective commands above map to Code Mode/manual tasks.
- **Agents:** Code Mode agents bind to the aggregated endpoint through the
  vendor credential; every agent call selects its instance via
  `X-Surreal-Instance` and runs authenticated read/write against it.
- **Graph UI:** Surrealist points at the same aggregated endpoint
  (`SURREAL_MCP_ENDPOINT`) for the nodes/edges canvas — the Surrealist HTTP
  502 on the standalone studio is a separate live cutover gate, not part of
  this plugin.

## Instance selection examples

```http
# Primary analysis/main database
POST /mcp
X-Propria-Surreal-Authorization: Bearer <vendor-credential>
X-Surreal-Instance: primary
Surreal-NS: analysis
Surreal-DB: main

# Cloud docs database, per-request namespace override
POST /mcp
X-Propria-Surreal-Authorization: Basic <base64(user:pass)>
X-Surreal-Instance: cloud
Surreal-NS: probata
Surreal-DB: docs

# Agent Memory context
POST /mcp
X-Propria-Surreal-Authorization: Bearer <vendor-credential>
X-Surreal-Instance: memory

# Discovery
GET /mcp
X-Propria-Surreal-Authorization: Bearer <vendor-credential>
X-Surreal-Instance: list_instances
```

## Cutover

The legacy named resources `propria-surreal-db`, `surreal-agent-memory` and
`surreal-cloud-db` stay intact for transition compatibility; the unified
`SURREAL_MCP_ENDPOINT` resource and `surrealdb-unified` proxy template are
added alongside them. Retire the separate `propria-surreal-db` /
`surreal-agent-memory` / `surreal-cloud-db` confusion only after owner cutover
approval and live verification of the aggregated endpoint (V1–V8 checks in
the TASK-346 P2 handoff).
