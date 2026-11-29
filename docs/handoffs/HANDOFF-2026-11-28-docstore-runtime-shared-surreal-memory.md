# Handoff — Docstore and shared MCP Runtime use the same Surreal Memory

## DEAD

The two old production Memory caller credentials were rejected by the self-hosted database. The Surreal Cloud Agent Memory quota investigation remains closed.

## PIVOTED

Both existing hosted Docstore listeners now use `https://surreal.tilapia-skilift.ts.net/mcp` and the existing `probata_memory/memory` database. Each listener has its own scoped database Editor.

## RULINGS

Repair the 401s in both applications. Verify a real write and recall through each, with the same database scope. Keep the deployed applications on manual deployment and use the existing governed Memory functions.

## UNCOMMITTED

No release source changes remain uncommitted. The shared local worktree and index were preserved. The source fix is [`b4b5bf80f`](https://github.com/Cursedpotential/propria/commit/b4b5bf80f709939a7ac4885477a781fda65d9548). Two sourced operational facts remain in `propria/mcp-verification` for comparison.

## BLOCKED ON OWNER

None for this Memory repair. The standalone Docstore worker reported unhealthy before the repair. The verification here covers the two Memory tool surfaces and the public recall routes.

## Repair and deployment

- Both private listeners previously used the retired Memory login. The underlying `read_memory` and `write_memory` handlers existed in source but were absent from the hosted backend registry. The patch registers these two operations behind the existing authenticated Docstore dispatcher. The initial MCP tool list still uses the existing Docstore tool surface. Native SurrealQL is outside the dispatcher.
- The transport sends both database selection and database authentication scope headers for Memory. Dedicated Editors `propria_docstore_memory` and `propria_mcp_runtime_memory` authenticated to `probata_memory/memory` and were denied root and Analysis metadata access. Each Coolify production environment was read back after the update, with preview settings untouched. [SurrealDB authentication scope](https://surrealdb.com/docs/reference/protocols/http-protocol#authentication)
- Manual Coolify deployments finished at [`25d066eec`](https://github.com/Cursedpotential/propria/commit/25d066eec457bb6884c182cc3b632d01a0f9d78e) for standalone Docstore (`z6f9cm0apgfqtyxzfjmsbwg3`) and the shared MCP Runtime (`7ceydr1uxz12j5ktteq3fmby`). Auto-deploy remained off for both. The deployment trigger used the current [Coolify deployment API](https://coolify.io/docs/api/endpoints/deployments/deploy-by-tag-or-uuid).
- Each authenticated deployed listener rejected anonymous initialization and refused a write request in read mode. Explicit write mode executed the existing `fn::remember` path. A fresh session on each listener used `fn::recall` and matched the exact record ID, claim, and source URL. Each listener also recalled the other listener's record.

| Writer | Record | Exact stored claim |
|---|---|---|
| Standalone Docstore | `memory:u9f6vnmi4zase2l0f31d` | The standalone Docstore control MCP listens on private service port 8175. |
| Shared MCP Runtime | `memory:qmq32wqjczmcddvsm5cg` | The shared MCP Runtime serves the Docstore picker alongside the existing MemSearch server on separate private ports. |

Both facts use SurrealDB `probata_memory/memory` and application scope `propria/mcp-verification`. The source links are the pinned [standalone Docstore manifest](https://github.com/Cursedpotential/propria/blob/b4b5bf80f709939a7ac4885477a781fda65d9548/modules/Probata/probata/deploy/docstore.yaml) and [shared MCP Runtime manifest](https://github.com/Cursedpotential/propria/blob/b4b5bf80f709939a7ac4885477a781fda65d9548/modules/Probata/probata/deploy/mcp-runtime.yaml).

The authenticated [public ContextForge Docstore route](https://mcp.mitechconsult.com/docstore/mcp) independently recalled both IDs. The [existing ContextForge MemSearch route](https://mcp.mitechconsult.com/memsearch/mcp) recalled the prior `CEDAR-ORBIT-Q7K9-20261128` fact after the shared app rollout.

Engram continuation `conv_xr2xK_2VbYKk5NzjNUZyn`. Wider routing and authentication coordination remains in [Stele TASK-35](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-35).
