# Hosted OpenCode MCP profile and SalemNet classification

[TASK-343](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-343) · December 18, 2026

The existing headless OpenCode worker on Linode uses its private `XDG_CONFIG_HOME`. Its normal endpoint is [OpenCode](https://opencode.int.mitechconsult.com/). Merge [mcp-profile.json](mcp-profile.json) into that worker's existing `opencode.json`. Keep the existing inference provider and delegate agent. The profile loads each endpoint from its corresponding `mcp-urls` file in the worker configuration. Write only the URL into each file.

| Alias | Existing MCP |
| --- | --- |
| `stele` | [Stele](https://app.stele-ai.dev/api/mcp) |
| `engram` | [Engram](https://mcp.getengram.app/mcp) |
| `surreal` | [Propria SurrealDB workspace](https://propria-surreal-db.mcp.mitechconsult.com/mcp) |
| `contextforge` | [ContextForge](https://contextforge.mcp.mitechconsult.com/mcp) |
| `coolify` | [Coolify](https://coolify.mcp.mitechconsult.com/mcp) |
| `drive_triage` | The private Drive Triage child of the shared Linode MCP runtime |

Reload the existing worker when idle. Read back `/mcp` with the normal OpenCode client authentication. Complete a provider's consent in OpenCode when it reports `needs_auth`. The Drive Triage connection runs over the internal tailnet route and the separately registered ContextForge route remains available to authorized clients.

The [classification worker](classify-drive.py) runs inside the devbox as its existing application user. It uses the `salemnet` Drive Triage account, checkpoints Drive inventory, and submits one Nemotron Lightning OpenCode session per batch. It validates that the model called Drive Triage and returned the exact indexed item IDs. Results contain metadata-derived categories, tags, source version and the OpenCode session ID. Failed batches leave prior committed batches available. The runtime index covers PDF, Google Docs, Word, OpenDocument Text, rich text and plain text/Markdown.

Start or resume the existing `propria-salemnet-drive-classification.service` job only when it has no active process. The private run folder contains `status.json` and numbered result batches. After completion it also contains the combined `classifications.jsonl`. Index checkpoints, OAuth grants and classification rows belong on their existing private volumes.
