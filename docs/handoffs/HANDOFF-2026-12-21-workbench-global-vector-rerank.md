# Global Workbench vector search and reranking

December 21, 2026 · [TASK-330](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-330) · Engram `conv_uPNRrgoW1aUpD8EncxG1o`

- **DEAD** · No backend, model alias or corpus retired.
- **PIVOTED** · Global Workbench By content now searches existing chat-passage vectors, and hybrid search uses the same reranked vector lane. Exact citations open in the existing package reader.
- **RULINGS** · Matt authorized the Platform API rollout and asked to commit and merge. Reuse the existing Nemo vectors. The Coolify application selects the existing 8B LiteLLM alias.
- **UNCOMMITTED** · No changes to the shared checkout index or unrelated files. Implementation is on GitHub main.
- **BLOCKED ON OWNER** · Nothing for this change. TASK-330 still tracks sources outside this verified vector coverage.

## Source and rollout

Main commits `90b00e4ff5f2432055b7f0df4ba5135df9f10703` and `f2f1389510794106b6ecc97b47f3315f0a58a97a` connect the global content and hybrid lanes. The existing global content request previously skipped HNSW, and the live feature flag was false. The new vector lane uses the registered query embedding, reads only the existing HNSW, and sends the candidate texts to the configured LiteLLM reranker. Results preserve the original KNN distance and exact citation. They carry a separate rerank position and score. If the reranker fails, the response reports the failure and retains the original vector order.

The current Platform API had moved to `d2af5ed6e076873f74d6764690da3b4203ed6e3d` for Studio's Drive digest preservation. Release merge `dde8b128e5d2f5f62d8b8af58ccd60a11d680c10` preserves it and the existing Workbench compiler `5552a919d0bff2e3f0ed860785cb1db08741bb08`. Coolify deployment `euoormylwzb4matxmpahnium` finished and the Platform API went healthy. The Proffer worker kept its prior start time and was not redeployed. Coolify owns the vector enable flag and the reranker alias. No credentials were added or moved.

## Live readback

In the signed-in Workbench, open the top Search dialog, retain All sources, and search `cooperative planning for pickup`. The browser's actual By content request returned HTTP 200 and 20 rows. It reported `surrealdb_hnsw`, 2,048 dimensions, and stored model `nvidia/nemotron-3.5-embed-1b`. LiteLLM returned an OpenRouter request ID `gen-rerank-1797878618-QiC8qnX3hV9ND3TzO0Yk` and scores for all 20 candidates from `nvidia/nemotron-3.5-rerank-8b`.

The first result's rerank position was 1 and Workbench's Open record target exactly matched that result's citation URL. Clicking it showed Original passage in context with six original-conversation turn links. The result tab was left open for the owner. An independent live hybrid request also returned 20 reranked vector rows with valid open links and a separate OpenRouter request ID. Both pre- and post-rollout checks found the same 63 stored 2,048-dimensional Nemo passages. The patch performs no index writes or re-embedding.

Coverage is limited to the existing chat passages. File, Cell and other record coverage continues under TASK-330.
