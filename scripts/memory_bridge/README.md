# Propria — Engram → existing Memsearch

Engram holds authoritative Engram conversations. This code writes **only search projections** into the existing Memsearch/Milvus collection `agent_session_memory_nemotron3`, using its existing NVIDIA embedding provider. It does not create a second memory archive, container, daemon, embedding service, or Milvus collection.

## Authentication and operation

On Cursed-WS, reuse the already-installed Windows Codex MCP registration in `~/.codex/config.toml` (`mcp_servers.engram`). The adapter reads its bearer value at runtime and POSTs to `https://mcp.getengram.app/mcp`. Do not copy the key into source or logs. Env `ENGRAM_API_KEY` is only an override.

```powershell
$python = 'E:\AI_Workspace\plugins\forks\memsearch\.venv\Scripts\python.exe'
$base = 'E:\AI_Workspace\Projects\Propria\scripts\memory_bridge'
& $python "$base\bridge.py" sync --dry-run
& $python "$base\bridge.py" sync
& $python -m unittest discover -s $base -p test_bridge.py -v
```

- The first sync enumerates Engram's accessible conversations, fetches complete message pages and embeds into the **existing** collection.
- Source references are `engram://conv_ID/msg_ID`; full messages remain in Engram. Search chunks include the actual roles, timestamps, and tool references available.
- The small `~/.memsearch/.engram-sync-state.json` checkpoint contains conversation IDs and version stamps **only**, never the message content. Future runs skip unchanged conversations.
- `--conversation-id <id>` scopes a live test; `--force` rechecks all conversations. `--reconcile-deleted-conversations` is optional and only appropriate after complete enumeration.
- Revised content at the same Engram message ID replaces the previous search chunks. Explicit `supersedes_message_id` metadata can retire an earlier search projection. **Current Engram MCP readback did not preserve metadata supplied with append_messages**, so ordinary appended corrections remain separate historical messages unless Engram exposes a durable supersession link. Do not imply the old record was deleted or forgotten.

## ChatGPT source packages

`chatgpt_export.py <original-conversations.json-or-Data-Export.zip> [--dry-run]` projects native ChatGPT conversation and node IDs, branch parent/children, roles, tool metadata and available attachment references into the same Memsearch index. The input original/ZIP remains untouched, located by its actual path and SHA-256. No intermediate export is made.

This tool supports **actual available exports**. It does not have an unrestricted ChatGPT-hosted history API. A fixture dry-run proves only parser handling, **not historical ChatGPT coverage**. Full original branches and nontext source payload remain in the preserved package; the index holds searchable references.

## Live acceptance (2026-10-28)

- Windows Codex Engram MCP and credential reused; verified direct initialize HTTP 200 and authenticated get_conversation.
- Saved real Engram conversation `conv_CnqnefAZq8lpQ0ze_WXem`, searched its exact Memsearch source.
- Initial indexed test: 1 chunk. Repeat: 0 inserted, 1 unchanged.
- Appended a correction; new message was search result #1. The old message remains historical because append metadata was not retained in Engram readback.
- Account backfill: 100 Engram conversations, 1,399 chunks inserted, no errors. Incremental dry-run: 0 changed of 100.
- Automated schedule should reference the stable canonical Propria path after verified installation and must not launch a second watcher.

