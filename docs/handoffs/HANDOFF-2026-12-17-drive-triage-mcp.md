# Drive Triage MCP installation

Session: Engram `conv_Stk6r2OdbBKzf1sLh4jGQ`  
December 17, 2026 · [TASK-331](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-331)

Matt asked to install Drive Triage in the shared MCP runtime and ContextForge, then provided the Apps Script source. The resulting Node child reuses the supplied HTTP wrapper and ports the original Drive ranking and bundle rules. Deployment and account configuration live in the [Drive Triage module](../../modules/Probata/probata/deploy/docker/mcp-runtime/servers/drive-triage/README.md). The live runtime matches [80dc768f6](https://github.com/Cursedpotential/propria/commit/80dc768f6b71f6bf4b4e8daf853314d85de46b4e).

The shared Linode runtime preserved its nine existing child entries. The dedicated private ContextForge virtual server returned all nine Drive Triage tools. Through the [private address](https://contextforge.int.mitechconsult.com/servers/8014ba3478954c4bb796e60e3226dcaa/mcp), anonymous initialization returned 401. The authorized session verified `list_accounts` and `get_index_status` against Salem85. The runtime index started empty. VPS fixture acceptance covered exact-duplicate ranking, protected bundles, zero-filled binaries, Google-native files with no size, quarantine preview, and NDJSON readback. Live verification used operations without Drive file moves.

The existing grant supports Drive access and writes. Activity lookup requires a separate Drive Activity scope. If adding a second account, configure its own verified OAuth document and confirm its alias through `list_accounts`. The old Apps Script export and runtime rollback details are referenced in the Engram handoff.
