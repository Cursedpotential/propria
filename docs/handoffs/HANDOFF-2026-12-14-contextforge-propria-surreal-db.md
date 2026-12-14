# Main Propria database MCP

December 14, 2026. Session: `01a26bdf-26be-7683-a49d-9f688f46533f`. Engram handoff: `conv_ugxEgJhet0iMTvXdBwdj0`.

- **DEAD:** The old tool-runner hub remains retired. Historical OVH endpoints were not migrated in this scope.
- **PIVOTED:** The requested database tools connect to the Linode application database. The vendor-hosted Cloud DB registration is a separate connection.
- **RULINGS:** Use ContextForge as the MCP entry point. Give the owner a write-capable connection to the SurrealDB instance the application uses. The first verified grant is `analysis/main`. Existing credentials are preserved.
- **UNCOMMITTED:** See the [deployment receipt](../receipts/2026-12-14-contextforge-propria-surreal-db.md) for the route definitions and live state.
- **BLOCKED ON OWNER:** Any expansion of the current database grant should name the additional databases and their intended existing scopes. Current verification of the `analysis/main` read/write path is complete.

The deployment receipt has the real write, independent readback, and cleanup checks. The [existing hosted MCP assignment](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-291) retains the other catalog and backend gaps.
