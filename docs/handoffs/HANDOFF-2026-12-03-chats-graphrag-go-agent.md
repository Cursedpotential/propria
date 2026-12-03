# Chats GraphRAG Go agent handoff

Session: 01a23798-43c5-78d2-9253-319c9a9dbb6c

- **DEAD / PIVOTED** — See [current system register](../DEAD-PIVOTED.md) and the [Chats decision](../decisions/2026-12-02-bulk-ai-chat-conversation-documents.md#reading-imported-conversations).
- **RULINGS** — One dedicated Go Chats agent with separate history and legal/reference tools. RAGFlow is the basis for the whole legal workflow, including extraction and retrieval. Its storage integration uses the existing Propria backend. See the [Chats decision](../decisions/2026-12-02-bulk-ai-chat-conversation-documents.md#reading-imported-conversations) and the [donor decision](../DONORS.md#ragflow-at-the-studiointakeprobata-transition).
- **UNCOMMITTED** — This handoff covers planning. Implementation is tracked on [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22).
- **BLOCKED ON OWNER** — None for this planning increment.

The live bulk export has 203 conversation documents. `analysis/main` returned zero conversation and chunk records during the initial planning check. The approved Go SDK `v2.0.1` builder passed a read-only traversal on live SurrealDB `4.0.1`. It matched and reopened both endpoints of an existing confirmed `identifies` edge. A reviewed Chats correction edge, indexing, the Platform API retrieval contract and Workbench acceptance are pending. See the [build plan and live SDK evidence](../planning/2026-12-03-chats-graphrag-go-agent.md#go-integration-and-storage-refactor).

Resume with TASK-22's existing backend owner. First resolve the official Package's pinned source and processing generation to its approved P2 plan reference, revision, digest and eligible chunk IDs. Then trace the selected upstream Go storage calls to the existing Propria authorities in the [storage refactor plan](../planning/2026-12-03-chats-graphrag-go-agent.md#go-integration-and-storage-refactor). TASK-23 supplies reviewed relationship and temporal semantics for graph acceptance, and TASK-38 owns the legal application boundary.
