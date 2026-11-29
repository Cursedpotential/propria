# Surreal skills and MCP runtime staging

## DEAD
New deployment claims based on a staged file. The retired auth bridge and legacy identity paths remain retired.

## PIVOTED
Keep the existing `propria-mcp-runtime` Coolify application. The first added build candidate is an isolated ContextForge documentation adapter using the existing pinned IBM search index. Studio confirmed the two separate hosted Surreal targets. Both are recorded in the staged release manifest.

## RULINGS
Each server gets its own advertised Tailscale service address. The owner superseded the staging hold and authorized manual deployment. Give each hosted target one read/write connection. Preserve existing virtual server memberships and Logto connections. Think, Family Court, Advocatio, Context Awesome, and Remote MCP remain outside this release.

## UNCOMMITTED
- The existing plugin checkout at `E:/AI_Workspace/Projects/coolify-write-hosted-20261128` has the six official skill directories, provenance, sync/index changes and package version 1.0.3 staged. The six files match their official Git blobs. Local package readback counted 17 official skills and two Propria guides. The sync Python source compiled on the VPS.
- The earlier [Coolify staging overlay](../../modules/Probata/probata/deploy/mcp-runtime.staged.yaml) remains staged in the checkout. The deployment uses the committed [main runtime Compose file](../../modules/Probata/probata/deploy/mcp-runtime.yaml). Parallel documentation edits are outside this change.

## BLOCKED ON OWNER
Automatic approval review rejected creation of the three advertised Tailscale services because assigning `tag:docker` requires explicit authorization for that scope. The requested scope covers `svc:surreal-cloud-db`, `svc:surreal-agent-memory`, and `svc:contextforge-docs-mcp`. Publishing the two Surreal connections additionally requires an Earth database `main/main` Editor credential and an Agent Memory context key with `memory:read` and `memory:write`. Studio displayed an existing Agent Memory key record with its secret hidden. The saved configuration inspected did not identify either usable vendor credential.

## Evidence and resumption
- Re-read the live ContextForge database. It has 20 registered virtual servers and 23 upstream records. Preserved active external registrations. The vendor Cloudflare API OAuth endpoint is staged and remains unpublished. CourtListener and Tailscale Docs remain unbound, as recorded in the inventory.
- Shipped the ContextForge documentation service and shared Go transport for the two Surreal targets in [commit `07cec1fd2`](https://github.com/Cursedpotential/propria/commit/07cec1fd25ab0547b886e129f7003c0821024974). Manual Coolify deployment `rwvwwrjg08ojweidza5olqzm` finished at that commit on `propria-mcp-runtime`. All three new containers are running on `ovh-files`, and the existing runtime reports healthy. Auto-deploy remains disabled.
- Live VPS checks returned `204` from each new health endpoint and `401` from both Surreal transports without vendor credentials. A real documentation MCP session listed `search` and `read_section`, found the ContextForge virtual-server OAuth section, and read the exact returned location `manage/sso/#mcp-and-ide-virtual-server-configuration` from the versioned IBM index. The existing Docstore Logto connector returned a real search result. The existing MemSearch ChatGPT connector returned MCP internal error `-32603` for status and search. MemSearch's private runtime listed its four tools and completed the same search without an MCP error.
- Studio showed the running SurrealDB Earth instance `a-bridge2-far` (4.0.0) on `main/main` and the running Agent Memory context `rustic-panther` in AWS US West (Oregon). Their account-specific endpoints and scope are in the [staged release manifest](../../modules/Probata/probata/deploy/mcp-runtime-release.staged.yaml). From the VPS, Earth `/version` returned HTTP 200 and the database MCP challenged unauthenticated requests with HTTP 401. The managed context endpoint returned an MCP `agent-memory` initialization response without credentials. Protected tool calls remain unverified.
- Each target uses the same connection for reads and writes. Its separate Tailscale service routes to a fixed vendor MCP transport in the existing Coolify app. The ContextForge gateway stores the vendor credential with a dedicated upstream header. Verify that an authorized read and write reach the selected target before calling the connection ready.
