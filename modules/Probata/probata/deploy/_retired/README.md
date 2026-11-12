# Retired deploy definitions

Moved here, never deleted. No running Coolify app uses these files (checked 2026-11-12). Reason for all: owner 2026-10-31 Neo4j dead / Agno retired.

- `data-neo4j.yaml`: Coolify compose app `data-neo4j` (Neo4j graph database). Neo4j is dead; no Coolify app.
- `data-graphiti.yaml`, `data-graphiti-case.yaml`: Graphiti MCP (temporal graph memory on Neo4j) apps. Neo4j is dead; no Coolify app.
- `docker/graphiti-mcp/`: our Dockerfile, config and patches for the Graphiti MCP image, used only by `data-graphiti-case.yaml`.
- `docker/agent-ui/`: Dockerfile for the Agno Agent UI. Agno is retired; `exec.yaml` already notes agent-ui was removed.
- `compose.surreal-phase1.yaml`, `unified-operator-surface.yaml`, `workbench.yaml`: moved here earlier by another session; not described by this session.

_Byline: Claude Code · Sonnet · 2026-11-12_
