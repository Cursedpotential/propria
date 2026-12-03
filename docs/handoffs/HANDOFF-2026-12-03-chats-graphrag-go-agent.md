# Chats GraphRAG Go agent handoff

Session: 01a23798-43c5-78d2-9253-319c9a9dbb6c

- **DEAD / PIVOTED** — See [current system register](../DEAD-PIVOTED.md) and the [Chats decision](../decisions/2026-12-02-bulk-ai-chat-conversation-documents.md#reading-imported-conversations).
- **RULINGS** — Matt asked whether legal/reference and history need two agents, then approved one dedicated Chats agent with separate tools. The [Chats decision](../decisions/2026-12-02-bulk-ai-chat-conversation-documents.md#reading-imported-conversations) holds the ruling.
- **UNCOMMITTED** — This handoff covers planning. Implementation is tracked on [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22).
- **BLOCKED ON OWNER** — None for this planning increment.

The live bulk export has 203 conversation documents. `analysis/main` returned zero conversation and chunk records during planning verification. The [build plan](../planning/2026-12-03-chats-graphrag-go-agent.md) links the checked code, reference behaviors and the acceptance sequence. Go retrieval, embedding readback and the Workbench flow are pending.

Resume with TASK-22's existing backend owner. Index one pinned export and publish a source-linked passage search and reopen contract. Workbench acceptance starts with an actual history passage whose original turn and surrounding context can be opened from the search result.
