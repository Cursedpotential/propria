# Processing MCP endpoint

Connect chats to https://mcp.mitechconsult.com/processing/mcp using the existing OAuth flow. This focused domain reuses the registered atomic_tools server and unchanged native input/permission contracts. Browse atomic_tools(path="") and inspect the selected family/tool before executing. Registered parser, repair, extraction, chunking and ingest.context-drain capabilities are available; brain.status, brain.search and brain.remember appear after their existing tool-runtime deployment. The endpoint does not create a Brain instance or duplicate source store.

The existing human runner at https://mcp.mitechconsult.com/runner/ automatically includes this domain in its catalog/Connections selector. The short-route OAuth protected-resource metadata is /.well-known/oauth-protected-resource/processing/mcp; existing registration, auth audience and native caller identity rules remain in force.

TODO: data placement/movement and direct Go/Temporal orchestration are not currently present as dedicated tools in the observed atomic catalog. Expose only real registered native contracts when available; no pretend actions, alternate tenants or admin credentials. Native Brain upstream readiness and live registration are separate checks from this route.

Release parent: 76a959f0322f667a9f55a4583e970fbf8dde0af7. Only domain registry, two routing allowlists and this handoff change; existing OAuth implementation and all other domains remain at that exact deployed base.
