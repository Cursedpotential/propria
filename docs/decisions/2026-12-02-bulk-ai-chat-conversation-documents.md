# Official bulk AI chat exports

Matt settled the first AI chat import on December 2, 2026. Use one `chats` Cell and one Package per official bulk export. Studio takes the exact selected ZIP as the Package's original and creates the Package listing. Each native conversation or thread becomes one JSONL document in that Package. Preserve the native conversation ID, metadata, and turns so the document can be traced back to the pinned export.

DuckDB can do the deterministic split as a tool in the existing LangChainGo runtime. Give the agent a receipt with the source version and document counts. Conversation content stays in the source and the derived documents.

Individual Markdown exports and extraction for Analysis are separate work. Brain retirement is recorded in [DEAD-PIVOTED](../DEAD-PIVOTED.md). Track implementation on [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22).
