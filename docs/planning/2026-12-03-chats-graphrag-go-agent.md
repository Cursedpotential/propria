# Go Chats agent build plan

[TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22) owns Chats retrieval. The [Chats decision](../decisions/2026-12-02-bulk-ai-chat-conversation-documents.md#reading-imported-conversations) records the accepted direction. This plan describes the implementation and acceptance sequence for the existing repository.

## First result

Find something Matt described in an official bulk chat export and open the actual passage with the preceding question and follow-up. Search should work by exact wording and by paraphrase. Show who said it, whether the text includes pasted material, when the conversation happened, and any event date or uncertainty actually present in the source. Retain the full conversation and allow a reader to expand beyond the matched passage.

The dedicated Go Chats agent reads from SurrealDB. History is its first tool set. Legal/reference is a later tool set in the same agent. A single request can eventually bring together a source-linked timeline passage, the legal discussion around it, and the original law or draft cited. The system can extract typed candidates from those passages when a specific question calls for them. Review and publication into Analysis follow the existing [analysis graph contract](../../modules/Probata/probata/docs/specifications/analysis-graph.md).

## Existing components and verified state

| Component | What the plan uses |
| --- | --- |
| Studio and B2 | The live `chats/claude_20260530` package contains 203 conversation documents and 3,525 turns. Its `.PACK/conversations.json` manifest pins source and checksums. Start with this package and retain its exact archive identity. [Conversation document reader](../../modules/Probata/probata/server/studio/chat_documents.py) · [Chats Cell in Workbench](https://workbench.int.mitechconsult.com/workspace?view=units&container=ctr_e2f13a3a82cc1fcbf0826f29ad7835c5&studio_container=ctr_e2f13a3a82cc1fcbf0826f29ad7835c5) |
| Go and Temporal | Reuse the existing Go engine, model configuration, and Temporal worker. The existing executor is tied to Intake tools and instructions. Put Chats instructions, tools, and access scope in a separate agent and share the existing runtime pieces where they fit. [Intake executor](../../modules/Probata/probata/modules/engine/agent/executor.go) · [Worker startup](../../modules/Probata/probata/modules/engine/cmd/proffer-worker/main.go) |
| SurrealDB | Use bound SurrealQL through the Go client. The December 3 live read of `analysis/main` reported zero `conversation` and zero `chunk` records. The inspected `chunk` definition has a full-text index and no vector field. Indexing and vector readback are open work. [Go client](../../modules/Probata/probata/modules/engine/surrealsink/client.go) · [Current chunk schema](../../modules/Probata/probata/sql/surreal/analysis-main/database/schema/tables/chunk.surql) |
| Embeddings | Use the existing embedding registry and its model key, dimensions, and passage/query input modes. Verify the generated vector and query vector use the same model space. [Registry](../../modules/Probata/probata/server/core/embedding_model.py) |
| Platform API and MCP | Publish the backend operation in the Platform API and reuse its types in Workbench and generated MCP tools. The current OpenAPI has planned native conversation/turn reads. Passage search and source reopening still need a published contract. [Architecture and lanes](../specifications/PRP-002_System_Architecture.md#1-architecture-in-one-view) · [OpenAPI](../specifications/platform-api.openapi.yaml) |

## Sources, passages, and time

- Derive searchable passages from the approved AI-chat chunks and preserve stable source coordinates. Each match carries the Package, pinned occurrence and version, archive member where applicable, native conversation and turn IDs, and exact source span. Reopening follows those coordinates to the original turn and its neighbors.
- Use the author and role from the export. Keep Matt's account, AI replies, pasted messages or transcripts, and cited documents identifiable in the original context. Preserve ambiguity where attribution cannot be established from the source.
- Carry the exact wording alongside interpreted dates. Use the project's existing temporal fields for the event time or interval, when it was said, when it was known to the relevant person where supported, and when the record was stored or revised. Preserve unknown dates and imprecise ranges. A chat timestamp is the statement time unless the text independently establishes the event date.
- Follow Graphiti's source-backed episodes and validity intervals for timeline relationships. Keep conflicting accounts with their respective sources. Link a revision as a correction or supersession when the sources support that relationship. A question about what was known on an earlier date must exclude later knowledge. A current reconstruction of that earlier period can cite later clarification and label it.
- Surface exact keyword and semantic matches before graph expansion. Expand from the selected passage through source-linked relations with date and Package scope intact. Retain the rationale for any added match so the reader can trace it back to its passage.

[Source and temporal semantics](../../modules/Probata/probata/docs/specifications/analysis-graph.md#4-time-and-knowledge) · [Claim fields](../../modules/Probata/probata/sql/surreal/analysis-main/database/schema/tables/claim.surql) · [Graphiti relationship fields](https://github.com/getzep/graphiti/blob/main/graphiti_core/edges.py#L235-L263)

## Backend and Workbench contract

This is the proposed operation shape for the backend owner to publish in `platform-api.openapi.yaml`. Field spelling and final paths come from the published API.

| Operation | Input | Output that Workbench and MCP need |
| --- | --- | --- |
| Search passages | Required Package and query. Optional time range, time basis, and known-as-of date. | Ranked passages with source coordinates, releasable excerpts, author/role and time basis. Return keyword, semantic, and graph contribution where available. Distinguish an indexed search with zero matches from a Package awaiting indexing. |
| Open a passage | Source coordinates returned by search, resolved under the same owner scope. | Exact original turn and ordered neighboring turns, with the matched span highlighted by the client. Surface the pinned version and native conversation identity. |
| Read indexing status | Package and exact source version through the existing activity or Package-read surface. | Version, operation state, counts and error where applicable. The UI can explain why a selected export has no searchable results yet. |

Backend work stays on TASK-22 with its existing owner. Workbench consumes the published contract. First show ranked results and a direct path to the original conversation. Add keyword, semantic, and graph views over that same response when the backend exposes their contributions. MCP uses the same operations and source links through the platform gateway. The legal/reference tool set can later query existing Advocatio/reference sources for authorities, strategy discussion, and exact draft revisions while preserving their respective provenance and review state.

## Implementation sequence and live acceptance

| Phase | Work and integration points | Exit evidence |
| --- | --- | --- |
| 1. Index one pinned export | Resolve the live Package manifest through Studio and read the approved chunk path. Reuse the existing indexed source identity and embedding registry. Manage any needed index/schema change in the `analysis-main` SurrealKit project using its rollout procedure. Use the VPS devbox for builds and real-data verification. | An actual passage from the Package reads back from the deployed database with exact source coordinates and a vector of the configured dimension. The Package activity identifies the same pinned version. Repeating the same indexing request preserves existing identities. |
| 2. Port retrieval to the Go Chats agent | Port the official example's full-text, vector, and graph retrieval functions using the Go client in `modules/Probata/probata/modules/engine/`. Use the existing worker and Platform API. Publish the request/response shapes in `docs/specifications/platform-api.openapi.yaml`. | From the live API, a distinctive phrase and a paraphrase both bring back the intended real passage. An indexed query plan shows the relevant vector index. A real source reopen matches the turn text and coordinates from the same pinned version. |
| 3. Verify history and Workbench | Expose the published reads in the existing Workbench. Select two real passages when the later turn actually changes or clarifies what was known. Use this pair for the temporal test. | In Workbench, open the matched passage and see the surrounding conversation, attribution, and source version. Compare current and earlier knowledge views and verify the displayed difference against both original turns. Record the result with TASK-22. |

For each phase, record the source version, the operation or user-visible action, and the readback in TASK-22. Apply SurrealKit through the repository's existing rollout sequence of `rollout plan`, `rollout start`, and `rollout complete`. Use the existing project's deployed services and authorized test data.

## Failure cases to check during implementation

| Check | Observable outcome |
| --- | --- |
| Two imports include the same native conversation ID. | Each result opens the exact version and archive member from which it was indexed. |
| Reindex runs again or is interrupted. | Repeating the operation gives one set of searchable results for the pinned revision and exposes a truthful activity state. |
| The embedder model or dimensions change. | The query and index use compatible vectors, and the live plan confirms indexed search. All provider configuration comes from the existing project settings. |
| The event date is missing, or a later turn conflicts with an earlier turn. | The UI shows the available date and labels its basis. Both accounts can be reopened, and actual corrections retain the earlier context. |
| A Package is missing indexed passages or a query has no matches. | The API and Workbench distinguish the indexing state from completed search with zero results. |

## Reference behavior to carry forward

| Source | Behavior in Propria |
| --- | --- |
| [Official SurrealDB RAG example](https://github.com/surrealdb/examples/tree/main/surrealdb-rag) and [query functions](https://github.com/surrealdb/examples/blob/main/surrealdb-rag/schema/common_function_ddl.surql) | Port document retrieval followed by graph detail and graph expansion into the Go agent. |
| [SurrealDB hybrid search](https://surrealdb.com/docs/learn/data-models/vector-search/hybrid-search) | Keep the full-text and vector match lists inspectable and fuse the rankings before graph expansion. |
| [T-GRAG](https://arxiv.org/pdf/2508.01680#page=3) | Retrieve each requested period in scope and compare the passages that support each period. |
| [SAT GraphRAG v5](https://arxiv.org/html/2505.00039v5) and [version history](https://arxiv.org/abs/2505.00039) | Show which draft or authority version a legal discussion used and trace changes to the specific source. |
| [Graphiti](https://github.com/getzep/graphiti) | Attach time-aware relationships to source episodes and preserve the context surrounding a correction. |
| [SurrealDB Agent Memory architecture](https://surrealdb.com/docs/agent-memory/welcome/how-it-works) | Move from a matched passage to related records with source links for both. |
| [SurrealDB Agent Memory learning guide](https://surrealdb.com/docs/agent-memory/learn) | Keep experiential accounts, original documents, and derived records identifiable in retrieval. |
| [Robin Hood](https://surrealdb.com/docs/agent-memory/cookbooks/showcase/robin-hood) | Compare what someone knew then with what a later source clarifies. Keep aliases reviewable. |
| [Pompeii](https://surrealdb.com/docs/agent-memory/cookbooks/showcase/pompeii) | Verify the exact source link on each returned claim and record missing or incorrect matches during the live sample. |
| [Domesday](https://surrealdb.com/docs/agent-memory/cookbooks/showcase/domesday) | Compare a relationship before and after a dated change with a source for each view. |

The first port uses a single official Package, the current Go worker, and direct SurrealDB queries. The API operation shape, rollout sequence, and acceptance probes in this plan are implementation proposals. The backend publishes the exact contract and verifies the schema against live data as part of TASK-22.
