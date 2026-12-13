# Hosted MCP development contract

Scope of this plugin release is agent skills and references. The next phase attaches a verified service endpoint and grants authorized environment access. Keep the server in the approved single Ubuntu-light Propria custom MCP runtime using Go/mcp-go, with private upstream Seafile access and ContextForge/Logto ingress following the active routing plan. Design the workload to work in ChatGPT and local code agents. Verify SDK and host protocol support before advertising any revision or extension.

The current MCP specification points to 2026-07-28, with a stateless core and per-request version/capability handling. Implement current Streamable HTTP semantics as supported by the SDK and keep tested 2025-11-25 interoperability where required by actual hosts. Use official MCP authorization and Protected Resource Metadata. Bind authorization to the MCP resource audience. Keep Seafile API credentials and infrastructure permissions inside service adapters. OAuth to MCP and OAuth to Seahub are separate. Do not pass through client access tokens to Seafile. Register the future verified URL in portable root mcp.json, with OpenAI-specific OAuth metadata under the server's extensions when required.

## Code mode as the default workflow surface

Use two typed tools. `seafile_search_capabilities` returns versioned operation definitions, schemas, side effects and examples by topic. `seafile_execute` runs a bounded workflow using typed bindings. For code execution use an isolated executor behind the existing service, with no ambient process, filesystem, network, token or Docker socket access. Provide vetted adapter methods inside it. Reserve privileged server actions for narrow separately authorized host adapters. Use a read-only first increment. Auth and resource-level checks apply to every adapter call, including calls reached via code. Return stable structured output, concise text, bounded pagination and per-operation diagnostics. Record plans, receipts and audit correlation server-side. Use explicit state and idempotency for write batches. Jobs must survive reconnects independently of the MCP transport. Implement Tasks or another supported extension only after testing capability discovery and client interoperability.

| Domain | First read operations | Later, individually authorized |
| --- | --- | --- |
| Server | Version, health, service inventory, storage and backup status | Approved restart and maintenance workflows |
| Libraries | List, inspect, browse authorized paths and report version history | Create library, upload, rename/move, change shares |
| Search | Authorized file full-text and metadata filters | Explicit index rebuild workflow |
| Storage | Inventory classes, library placement, migration preflight report | Approved move operation, with receipts and rollback point |
| Docs | Manifest, query docs and fetch source-tagged references | Versioned documentation publication |

Use native MCP resources for read-only docs and predictable URI templates such as `seafile-docs://manual/{version}/{page}` when supported. Expose tool fallback for hosts that do not browse resources. Provide unique descriptions, schemas and appropriate tool annotations. Treat tool annotations as UI hints only. Add prompts for useful repeatable workflows such as checking deployment health and reviewing a migration plan. For Phase 2 maintain single definitions of operations and schemas shared between tool discovery, executor and UI.

## MCP App where interaction pays off

Propose one Storage and Health view in Phase 2. Show actual library-to-backend placement, search/metadata/thumbnail health, and migration preview or job progress. Use the MCP Apps extension and a `ui://` resource referenced from the tool's UI metadata. Serve a scoped sandboxed view with explicit CSP and use the host bridge for tool calls. Return an accessible structured fallback usable in tools-only clients. Browser views do not receive backend credentials. Reuse the same adapters and resource authorization as code mode. Use the existing Seafile UI for browsing and Office editing where it already covers the workflow.

## Build sequence

1. Verify mcp-go's supported revisions and register a read-only info and docs surface in the existing server. Compare the actual ContextForge exposed tool descriptors with upstream. Test init/version behavior, tools and docs discovery, authorization redirects and resource audience enforcement through real clients.
2. Add Seafile read adapters for health/library/search with representative denial and paging tests. Maintain a capability inventory and machine-readable input/output schema for each operation.
3. Wire an isolated code executor and verify required time, result size and call bounds with deterministic sample workflows. Avoid inventing Seafile API routes. Read the upstream API reference and test through the actual deployed version.
4. Implement the read-only MCP App where host support exists. Add reviewed write workflows only when management tools enter scope. Test retry/idempotency, postcondition, audit and restoration.

- [MCP specification](https://modelcontextprotocol.io/specification/2026-07-28)
- [MCP Apps SDK and extension](https://github.com/modelcontextprotocol/ext-apps)
- [Code mode design example](https://blog.cloudflare.com/code-mode-mcp/)
- [OpenAI plugin development](https://developers.openai.com/plugins)
- [Seafile Web API](https://manual.seafile.com/13.0/develop/web_api_v2.1/)
- [Propria MCP runtime decision](https://app.stele-ai.dev/p/propria-bhian/nodes/KNOW-321)
