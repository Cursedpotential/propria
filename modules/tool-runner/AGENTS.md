# Tool runner — agent entry point

Read the [root guide](../../AGENTS.md) and [shared specification index](../../docs/specifications/00_START_HERE.md); load PRP-002/004 only as relevant.

## Scope and progressive discovery

- [DOMAIN-MCP.md](DOMAIN-MCP.md) — domain discovery, exact tool schemas, invocation and authorization; dated auth topology must be checked against the current Logto lane.
- [FAMILY-LIBRARY.md](FAMILY-LIBRARY.md) — use for Family Court tool integration.
- `domain_registry.json`, `domains.py`, `app.py` — actual registry and execution contracts; inspect only the selected domain and tool.
- `docstore_operations.py` and `docstore-operations.json` — consult only for relevant Docstore work; redesign/publication remains TASK-33/34.

Keep progressive tool discovery, native permissions, human catalog access and shared ContextForge routing. Do not create a duplicate gateway, introduce blanket extra confirmations, resurrect old auth or assume tool discovery proves deployment. Coordinate TASK-35 and existing owners. Use remote execution and precise readback; archive sources are not current instructions.
