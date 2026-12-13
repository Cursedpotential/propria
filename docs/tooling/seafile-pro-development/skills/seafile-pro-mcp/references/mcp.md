# Hosted MCP development

Use the existing Hetzner MCP tool container and ContextForge route. The docs entry has one tool, `seafile_docs`. Call it with no arguments to list skills, with `query` to find relevant pages, or with `page` to return the complete Markdown. Install it with the companion runtime directory and the existing `servers.json` volume configuration.

ContextForge continues to provide the existing sign-in and membership. An authorized connection can use the content, analysis and write operations the owner requests as those bindings are implemented. Keep one integration and reuse the existing authorization path. Seafile permissions and the existing execution environment apply to the operations.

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
