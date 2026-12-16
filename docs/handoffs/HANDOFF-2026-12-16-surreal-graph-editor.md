# SurrealDB graph editor verification

TASK-291 · 2026-12-16 · Engram conv_qpoCSHAv_hmHZEkEny7L0

## DEAD
The 2.0.1 query and catalog checks did not establish graph editing. The Hetzner managed Compose build skipped the database environment file outside Git.

## PIVOTED
The existing plugin now opens Graph alongside Query & code and Skills & tools. The same ContextForge connection serves three tools. The database remains on Hetzner with the original ten settings supplied by Coolify at runtime.

## RULINGS
Keep the primary tool list short. Remove blue from the app. Record the task list before changes and check the actual owner-facing result. The 8-point checklist is on TASK-291. Sequential verification session `surreal-graph-acceptance-20261216` and Unified Thinking ReAct run `093fcb47ee484cb7a373c16b40929193` hold the acceptance checks.

## UNCOMMITTED
Shared checkout has unrelated work and trails remote main. Published only explicit paths against current origin/main. Source marketplace was clean after release.

## BLOCKED ON OWNER
None.

## Objective and evidence
- [Installed ChatGPT app](https://chatgpt.com/plugins/plugin_asdk_app_6b22d25b27c481919faa517ba78af498) version 2.1.0, release `splugrel_6b22e6bbd2b081918742f952f4d484c4`. [Graph implementation](https://github.com/Cursedpotential/propria-plugins/commit/968add686b4cacdf65146c8b11cc4c784f97dafb) and [release](https://github.com/Cursedpotential/propria-plugins/commit/8841ba0147c29e96caa94dec39cf6e50029ff487). Hetzner Coolify deployments `ezkhs9rddt620prvwryj8p0c` and `jofxvsjxf5f22jcj8sqdvqd8`. The registered app binding remained unchanged.
- [Database repair](https://github.com/Cursedpotential/propria/commit/067231a17a00023639c84e7641b46b032cb28b40) and Coolify deployment `clhrocuv2kc4zlksjtvmetrm`. Managed Compose reported the host environment file skipped. Matched all ten running values against the original without printing secrets. Authenticated queries returned analysis/main, probata/docs and main/main. Catalogs returned 14, 14, 13 and 7 native operations including Agent Memory, whose recall returned a trace. The signed-in app opened the graph adviser. Both desktop caches matched 130 source files after newline normalization.
- Primary analysis/main. The installed connector created `tag:mcp_surreal_201_d6689de_20261216`, then separately read, updated and reread it. A stale conditional update matched zero rows. After the migration, ChatGPT Graph rendered the tagged table with four nodes and three edges. Selected the isolated tag in the tag table and changed its label to `SurrealDB 2.1 · ChatGPT graph edit verified`. Reload, a separate SurrealQL query inside the UI and an independent plugin SELECT matched. No existing case records were edited.
- Cloud main/main. Used existing mcp_deployment_receipt table. Signed-in ChatGPT created and edited `mcp_deployment_receipt:surrealdb_graph_21_968add6` and a directed native relation `mcp_deployment_receipt:graph_21_extends_201` pointing to `mcp_deployment_receipt:surrealdb_201_d6689de`. A duplicate create was rejected. The [final workspace](https://chatgpt.com/c/6b22e741-b75c-83ea-804f-339793c7897b) displayed three nodes and two links. Merged final release commit, version and deployment via the form. Reload, Stored record, and a separate connector query matched these and the original fields, relationship caption and both endpoints. Operational records retained for inspection.

## Limits and resumption
ChatGPT temporarily failed to reopen two earlier conversations and displayed retry times. Try in chat from the installed plugin repeatedly loaded the live database in fresh sessions. Graph Reload succeeded. Find on canvas searches up to 16 rows plus endpoints. Use Query & code for larger searches. The app uses charcoal, mint and amber. Both pane sizes were visually checked. The browser automation refused drag input inside a fractional iframe, so drag and pan remain unverified. Layout is view-local. No live Claude verification. Recheck any later deployments with the same record IDs before retrying a save.

## Single hosted plugin correction

### RULINGS
Use one hosted SurrealDB plugin. Its [existing ChatGPT app](https://chatgpt.com/plugins/plugin_asdk_app_6b22d25b27c481919faa517ba78af498) and its three hosted tools are the active source in Codex. The client URL is https://propria-surreal-db.mcp.mitechconsult.com/mcp.

### DEAD
The local marketplace registrations in both clients and the legacy standalone Codex Docstore binding were disabled. Leave those entries inactive. No hosted service was removed.

### PIVOTED
Claude Code is an HTTP client of the same URL. Its user configuration references the existing user environment variable. The marketplace package is no longer required at runtime.

### UNCOMMITTED
User settings belong outside Git. Original local packages retained disabled. No release or infrastructure changes for this correction.

### BLOCKED ON OWNER
None. Restart clients for prior tool catalogs to unload.

### Evidence and resumption
Codex CLI reported both local sources disabled. Claude Code reported Connected with the Windows user environment loaded and the old plugin-prefixed server was absent. The current shell did not inherit that user variable. No Claude model request was made. Hosted plugin readbacks matched the primary tag, cloud node and directed link. Docstore returned probata/docs. The hosted package contains three entry skills and five roles. Fresh remote discovery reported open-workspace, search and execute. Verify after any future client changes using the same records. ReAct verification c0a1ea6d4d644eefbbdce2e80d2ea0c2, Stele TASK-291 and Engram conv_qpoCSHAv_hmHZEkEny7L0.

## Direct connector correction · 2.2.0

### DEAD
The earlier statement about a single active client connection did not account for calls inside the workspace. Release 2.1 still used outbound MCP for every operation. Analysis and docs used SurrealDB's native MCP. Cloud and memory reached separate MCP adapters on Linode.

### PIVOTED
[Implementation](https://github.com/Cursedpotential/propria-plugins/commit/92d914054d5d2894ebc12f2533d5856b67d7c236) and [trace handling](https://github.com/Cursedpotential/propria-plugins/commit/85764f717019659a0c12fcff483013b0e6967e96) now serve the same private ChatGPT plugin and app binding. The hosted runtime bundles its schemas. Code mode issues HTTPS RPC or GraphQL to database origins, and REST to the configured Agent Memory context. Only the incoming ChatGPT app connection uses the MCP gateway. Existing standalone services remain available for other uses.

### RULINGS
One hosted plugin, no plugin-to-plugin delegation. The existing UI calls its own search and execute tools. The bundled catalog must be reviewed when provider schemas change.

### UNCOMMITTED
Runtime credentials remain in Coolify. No local client was reinstalled. The marketplace checkout was clean. Unrelated edits in Propria are excluded.

### BLOCKED ON OWNER
None.

### Evidence and resumption
- Private release splugrel_6b230d4b15b481919607a3b4f988b655. Existing Coolify app, deployments wii1ktajplbs74jfmosvnzfy then pfzo3gpuje20qutvlrrqo6a9. The previous host-only environment-file issue and database deployment are unchanged by this release.
- TASK-291, Unified Thinking ReAct 4d87f47c191545198569e7fc8803de13, Engram conv_qpoCSHAv_hmHZEkEny7L0. Existing three tools. Hosted inputs match the previous 14 analysis, 14 docs, 13 cloud and 7 memory schemas. The original 33 skill files remain discoverable.
- The connector changed only the existing deployment tag in analysis/main and read it back. In main/main it created mcp_deployment_receipt:surreal_workspace_220_92d9140 and mcp_deployment_receipt:direct_workspace_220_updates_210 pointing to the earlier graph release. Independent reads confirmed the stored commit and endpoints. Final runtime receipt updated and verified separately. Docstore scope returned probata/docs.
- Fetched the registered UI via the authenticated route. Ran its schema, page and record queries through the same execute tool. Four nodes, three directed edges, expected release ID and a revision fingerprint returned. Post-release browser rendering was unavailable in this session. Previous visual verification applies to the unchanged UI.
- Final verification sample from workspace outbound HTTP logs had 16 Cloud RPC, two Analysis RPC, one Docstore RPC, one memory REST. All 20 returned HTTP 200. No outbound MCP. Agent Memory returned a hit and trace. The provider separately returned 404 for the ID. The workspace preserves the inline trace and resolves trace_ref inside the same execution. Separate later lookups still depend on vendor retention.
