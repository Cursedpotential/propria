# Database and graph MCP App

Proposal for owner review, December 14, 2026.

The operator opens a database workspace inside an MCP-capable client, chooses an authorized scope, and switches between a table and a relationship graph. Selecting a row, node, or relationship opens the same record inspector and its exact source references. This uses the layout idea from [SurrealDB Studio](https://surrealdb.com/docs/reference/studio) and the existing [Think App bridge](../../modules/think/graph_app.go).

## First operator flow

1. Open the workspace through ContextForge. The app shows connections, namespaces, and databases the caller can access.
2. Pick a table, open a real record, and inspect its fields with the actual record and revision IDs.
3. Open **Graph** to see the selected record and its neighboring typed relationships. Keep the selected record when switching back to **Table**.
4. Select an edge to see its direction, predicate, qualifiers, and cited sources. Follow **Open source** to the native reader at the pinned original.
5. Open the query panel to see the SurrealQL that produced the current view and run an authorized read. Show the execution scope and any truncation or paging in the result.

Think already serves its React Flow canvas over an authenticated MCP App bridge. Reuse the bridge and graph interaction. Connect the new view to the existing scoped Surreal tools through ContextForge. Database credentials stay with the tool server. The UI receives records and citations through the same authorized MCP calls as the client.

## Service interface

- Ship version-matched documentation and examples alongside the tools. Publish a skill for the usual record and graph investigation tasks.
- Use code mode for composing operations. Expose direct actions such as **Open workspace**, **Open record**, and **Expand neighbors** for frequent use. Give the operator a manual command where a single action is the whole task.
- Run each view against the same scoped result. Updates, mutation, schema management, and live subscriptions depend on the owning database's contract and permissions.

## Acceptance

Choose one real authorized database for the first slice. Open a real relationship in both table and graph views, inspect both endpoints, and reopen an exact original source. Verify the signed-in app in a cloud client and a local MCP App host, with readback through the ordinary ContextForge route. The existing Think app confirms the graph pattern. This proposed database workspace still needs its own acceptance.

Related work: [Hosted MCP conventions](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-291), [Think workspace](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-307), [MCP Apps protocol](https://blog.modelcontextprotocol.io/posts/2026-01-26-mcp-apps/).
