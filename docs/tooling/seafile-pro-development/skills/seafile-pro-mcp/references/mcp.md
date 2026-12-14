# Hosted MCP development

Use the existing Linode MCP runtime through the [named Seafile MCP endpoint](https://seafile.mcp.mitechconsult.com/mcp) declared in `mcp.json`. Connect the ChatGPT plugin using the owner's Logto account. Call `seafile_docs` with no arguments to list skills, with `query` to find relevant pages, or with `page` to return the complete Markdown.

Use `seafile_instance` for `status`, `libraries`, `create_library`, `directory`, `read_text` and `write_text`. Start with `status` to verify the connection. Use `libraries` to select the library ID and pass an absolute library path for folder and file operations. Use `replace=true` to replace an existing text file. The Seafile account token is stored in the runtime's server-side connection file.

ContextForge controls access to the private virtual server. Seafile permissions apply to the operations performed by the configured account.

## Add management and analysis

Build typed operations in the existing MCP code-mode runtime. Keep a small discover/execute surface for workflows that combine operations. Reuse Seafile API methods for content, libraries and shares and LiteLLM aliases for model calls. Use the same operations regardless of whether the request comes from the model or an MCP App. Accept file/library identifiers and explicit analysis instructions. Return provenance, selected files and model or operation results. For changes that can be retried, return the affected IDs and verify the result. Add operational functions within the same authenticated route when needed.

| Domain | Operations |
| --- | --- |
| Files and libraries | Browse, search, fetch selected files, analyze, upload, move and update files and metadata |
| Server and storage | Health, backend placement, maintenance and migration using the supported Seafile operation |
| Search and AI | SeaSearch, OCR, tagging, summaries and document analysis through the configured LiteLLM route |
| Documentation | List, search and fetch the bundled development guides |

Use Streamable HTTP through the runtime bridge. Verify the revision offered by the deployed Go SDK and ContextForge with actual clients. The current MCP spec is 2026-07-28. An MCP App is optional when a table of storage placement or health saves work. Use the MCP Apps host bridge and the same operations. Browser and Office editing can continue through Seafile directly.

- [MCP specification](https://modelcontextprotocol.io/specification/2026-07-28)
- [MCP Apps](https://github.com/modelcontextprotocol/ext-apps)
- [Seafile API](https://manual.seafile.com/13.0/develop/web_api_v2.1/)
- [Seafile AI and LiteLLM](../../seafile-pro-ai/references/ai.md)
