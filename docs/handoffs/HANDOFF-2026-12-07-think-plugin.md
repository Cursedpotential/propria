# Think plugin handoff

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f

Date: 2026-12-07

[TASK-307](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-307) owns the Think implementation under [TASK-291](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-291).

- **Dead and pivoted:** The provided FastMCP example was reference material. The requested runtime uses Go and advertises a Tailscale Service using tsnet.
- **Rulings:** One plugin and one MCP. Include the actual Think methods, corpus reasoning for messages and events, document handling, graph creation and memory, and cached discoveries for compaction. Owner instructions were read back verbatim in Engram `conv_9wikaP5SFeJvJvYma-t9h`.
- **Uncommitted workspace artifacts:** The local verification datastore and scripts are ignored under `.runtime/think-reference-review/`.
- **Blocked on owner or infrastructure:** Production SSH to both VPS hosts and the production Coolify endpoint timed out. The public Think route returned 401 and its protected-resource metadata returned 404. No production network registration or deployment was applied.

The implementation is in [modules/think](../../modules/think/README.md) at commit `9b7474eeb`. The legacy catalog contains 84 original methods and six integrated workflows. There are 20 MCP tools and five integration skills. Go serves one MCP route and uses a private pipe to a worker running embedded SurrealDB 4, so the datastore and Tailscale identity can use one durable volume. Reasoning and graph operations use caller-supplied observations and method execution.

The Go build passed. A local Streamable HTTP client discovered all 20 tools, loaded the original method instructions and the 90-entry catalog, created a graph, wrote and read a supplied document, linked an observation to its evidence, and restored a checkpoint. The embedded worker separately passed message and event ingest, memory write and recall, same-version retry and version conflict checks, and checkpoint reopen after a worker restart. A separate graph of 78 supplied documents returned correct coverage and two distinct ranked pages.

For production, recover the existing Think deployment target and tailnet approval. Build the single image, configure the persistent volume and mounted secrets, attach its actual private tsnet service address to the existing owner-scoped ContextForge virtual server, and verify a fresh client can sign in and perform the whole workflow. Keep the work in progress until the hosted path passes.
