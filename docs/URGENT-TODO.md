# Urgent Propria follow-ups

- [x] Coolify Write hosted CLI. Updated the legacy package, loaded its hosted skill through ContextForge, and verified a reversible application-description write with the runtime credential.
- [ ] Coolify in ChatGPT. Resolve the old Coolify RW connection's internal error and verify the new hosted CLI tools in that harness.
- [ ] MemSearch. Restore a working hosted connection and verify a real search.
- [ ] Search MCP. Incorporate `claude-context` into Search.
- [ ] SurrealDB, PostgreSQL, and Tailscale MCP access. Review a shared storage discovery entry point with separately scoped database providers.
- [ ] Cloudflare. Federate the existing vendor-hosted `https://mcp.cloudflare.com/mcp` through ContextForge with Cloudflare OAuth enabled.
- [ ] ContextForge. Provide access to the gateway and documentation skills for using it.
- [ ] Connector metadata. Fill supported fields with accurate descriptions and verify what clients display.
- [ ] Holdings TASK-68. Install Filestash SQLite full-text search and the requested file widgets, verify the existing tree and exact file opens, and match authorized local-disk and shared-drive access from OpenList. Check the dedicated Backblaze connector and native virtual filesystem against the scoped production credentials.

- [ ] Workbench Sources (TASK-72). Owner ruling from live review on 2026-11-30. Vault is physical. A Cell has a table-backed identity and a physical home. A Package is a logical grouping recorded in a table. Apply adds the selected files to a new or existing Cell, physically places them in its home, writes metadata, and makes the Package available before processing. A move between Cells must place the files and associated metadata in the destination Cell. Verify exact destination versions before publishing success and report retained source copies. Replace active Package-level `.propria/` with `.PACK/` rather than leaving both active. Preserve Cell-level metadata as a distinct migration to `.CELL/`. Use the SurrealFS React file browser donor for an actual navigable Cell and Package folder tree and manual picker, with Type and Location filters and folder-boundary controls. Restore exact-file preview and access to the native SBV viewer for supported backups. Label a Package member as a Package file and expose its Cell, Vault and physical path separately. Provide a one-click refresh and live processing details, including the current step, last progress, counts when available, any issue, and an ETA only where supported. Review unresolved types against detected formats without silently classifying uncertain files. Keep catalog-wide work outside Apply.
- [ ] Workbench action queue. Check why the failed SMS adoption proposal and the older ChatGPT candidate review continue to appear under Waiting on you across Cells after the rebuild. Live reads on 2026-11-30 still returned a failed proposal and a P3 candidate review. Distinguish historical records from actions that still need a decision.

Defer the platform-wide atomic tool catalog until the Think and Family Court rewrites. It should let the owner or an agent discover and run individual workflow steps on demand.
