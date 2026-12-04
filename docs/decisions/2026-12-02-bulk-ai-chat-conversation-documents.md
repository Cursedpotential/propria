# Official bulk AI chat exports

Matt settled the first AI chat import on December 2, 2026. Use one `chats` Cell and one Package per official bulk export. Studio takes the exact selected ZIP as the Package's original and creates the Package listing. Each native conversation or thread becomes one JSONL document in that Package. Preserve the native conversation ID, metadata, and turns so the document can be traced back to the pinned export.

DuckDB can do the deterministic split as a tool in the existing LangChainGo runtime. Give the agent a receipt with the source version and document counts. Conversation content stays in the source and the derived documents.

The existing agent exposes `split_chat_export` and `recover_chat_works` as separate Temporal activities on a pinned Studio placement. Conversation documents go under `conversations/`, with an exact source and checksum manifest in `.PACK/conversations.json`. Native artifact revisions go under `created-works/`, with the source turn, artifact ID, revision lineage, and confirmation status in `.PACK/created-works.json`. The revision files retain the exported work content. The Reference created-work identity and editable revision use the shared work record contract.

Individual Markdown exports and extraction for Analysis are separate work. Brain retirement is recorded in [DEAD-PIVOTED](../DEAD-PIVOTED.md). Track implementation on [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22).

## Reading imported conversations

On December 3, Matt chose [RAGFlow as the basis for the whole application](../DONORS.md#ragflow-at-the-studiointakeprobata-transition), integrated with Propria's custom workflows and selected libraries and services. Each application section gets its own agent. The dedicated Go Chats agent starts with history retrieval and returns source passages with their surrounding conversation. It uses the official SurrealDB RAG example for retrieval and Graphiti as the reference for temporal relationships. The separate Legal/Reference agent shares source links and retrieval infrastructure with Chats. See the [build plan](../planning/2026-12-03-chats-graphrag-go-agent.md).

The [RAGFlow legal workflow ruling](../DONORS.md#ragflow-at-the-studiointakeprobata-transition) also applies to the legal material recovered from chats. Legal extraction and retrieval use the shared source links and existing review contracts. See the [legal workflow acceptance check](../planning/2026-12-03-chats-graphrag-go-agent.md#legal-workflow-acceptance).

Matt selected the SurrealDB Go SDK v2 with its `surrealql` query builder for the MVP. The Go agents, Workbench and MCP use the one Platform API contract. Verify the direct API read on a real pinned conversation first. Workbench acceptance follows separately. See the [Go storage integration](../planning/2026-12-03-chats-graphrag-go-agent.md#go-integration-and-storage-refactor).
