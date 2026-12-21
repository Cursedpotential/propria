# LiteLLM embedding and reranking acceptance

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f
Date: 2026-12-21
Stele: TASK-294, COMP-160

> Use the unrestricted key to test the embedding models through LiteLLM, then verify the platform key can call only the embedding models we approve. Keep all the keys and settings in Coolify.

> We used Nemo. 3. Embedding 1b

> We'll need the matching rerank.

- **DEAD** · No provider or route retired.
- **PIVOTED** · The existing production Nemotron 3.5 Embed 1B names now route to DeepInfra through LiteLLM and OpenRouter. The retrieval model and embedding contract stayed the same.
- **RULINGS** · Keep the approved Nemotron Embed 1B model contract at 2,048 dimensions, with query and passage roles. Verify the matching Nemotron 3.5 Rerank 1B route separately. Coolify is the provider credential and deployment variable store. LiteLLM enforces the virtual key model list.
- **UNCOMMITTED** · No application code changed. Coolify holds the versioned live LiteLLM configuration pointer and provider credential references. A second model name is managed in the live LiteLLM database.
- **BLOCKED ON OWNER** · No further owner action for the embedding switch. NVIDIA's free embedding deployment still failed in the probe and its separate hosted matching reranker did not return in the earlier test window.

## Embedding provider results

The OpenRouter requests ran via the existing LiteLLM upstream credential. All four previously registered OpenRouter free embedding routes were probed with a public Git documentation query. Nemotron 3.5 Embed 1B and 8B returned upstream `DEGRADED function cannot be invoked`. Free Liquid 350M and free Llama Nemotron Embed VL 1B V2 returned `No endpoints found`.

NVIDIA NIM and OpenRouter Free reached the same degraded provider function for Nemotron 3.5 Embed 1B. Both existing NIM model IDs were authorized for the platform key. Both returned the upstream degradation error under that key.

The registered paid alternate `embedding/openrouter-paid/nvidia/nemotron-3.5-embed-1b` produced one 2,048-dimensional query vector and three 2,048-dimensional passage vectors in two real requests through LiteLLM. The correct public passage ranked first. Using the identical input as a query and as a passage produced distinct vectors, cosine 0.8683503. A paid OpenAI control route produced 1,536-dimensional output. The tests used no private corpus text and wrote no index data. [NVIDIA embedding contract](https://build.nvidia.com/nvidia/nemotron-3_5-embed-1b/apireference) · [OpenRouter exact-model alternate](https://openrouter.ai/nvidia/nemotron-3.5-embed-1b)

## Access checks

The actual `propria-inference` platform key visibly permits four registered embedding IDs: `nvidia/nemotron-3.5-embed-1b`, `embedding/nvidia/nvidia/nemotron-3.5-embed-1b`, `jina-embeddings-v3`, and `voyage-4-lite`. The two Nemotron names point to the same model. Jina and Voyage were pre-existing grants and each returned a 1,024-dimensional vector.

The same platform key received a model-policy HTTP 403 for all 68 other registered embedding model IDs, including the paid exact-model DeepInfra route and OpenAI. Those 68 were absent from that key's model listing. The platform model list and existing grants were preserved.

## Reranking

`nvidia/nemotron-3.5-rerank-1b` is registered and permitted by the platform key. It timed out through LiteLLM at a 54-second client deadline, and NVIDIA's official endpoint also timed out in an independent request. NVIDIA Rerank 8B returned upstream degradation. Existing Jina Reranker v3 and Voyage Rerank 2.5 Lite routes both ranked the correct passage first. They were tested as separately named model options. [NVIDIA Rerank 1B contract](https://build.nvidia.com/nvidia/nemotron-3_5-rerank-1b/apireference)

## Direct OpenRouter follow-up

The deployed unrestricted key was also used for direct OpenRouter requests with public Git documentation text. The paid route identified DeepInfra and `nvidia/Nemotron-3.5-Embed-1B-BF16`. The query and three passages all returned 2,048-dimensional vectors. The relevant passage ranked first, and the three direct passage vectors matched the LiteLLM route at cosine 1.0 to ten decimal places. The free OpenRouter route and the direct hosted NVIDIA 3.5 route returned the same upstream degradation. The original NVIDIA 3 Embed 1B endpoint returned HTTP 410 and reported an end-of-life date of November 23, 2026.

The authenticated OpenRouter catalog returned $0.015 per million text tokens and $0.035 per million image tokens. Usage for 56 sample text tokens was $0.00000084. A 100-million-text-token embedding pass at that rate is $1.50. The direct comparison covered the current paid route and its LiteLLM proxy, while the [historical index compatibility test](../planning/unity-conversion-20261109/VECTOR-INDEX-UPKEEP.md) covered NVIDIA 3.5 query/passage behavior against stored NVIDIA 3 vectors. No index or production routing changed. [OpenRouter pricing](https://openrouter.ai/nvidia/nemotron-3.5-embed-1b) · [NVIDIA model card](https://build.nvidia.com/nvidia/nemotron-3_5-embed-1b/modelcard)

## Production provider switch

Matt confirmed compatibility and authorized switching the platform to DeepInfra while preserving the existing vectors, 2,048 dimensions, and query/passage roles. A fresh preflight succeeded directly through paid OpenRouter and the registered LiteLLM test route for a public Git query and eight passages. Free OpenRouter and direct NIM queries timed out. A direct provider-pinned OpenRouter probe returned `DeepInfra` and `nvidia/Nemotron-3.5-Embed-1B-BF16`.

The canonical Platform alias `embedding/nvidia/nvidia/nemotron-3.5-embed-1b` and the existing compatibility name `nvidia/nemotron-3.5-embed-1b` now target `openrouter/nvidia/nemotron-3.5-embed-1b`, pinned to DeepInfra. Both reference `os.environ/OPENROUTER_API_KEY`; the application resolves its existing protected OpenRouter key from Coolify. The bare model's existing LiteLLM database ID `55e3af07-2c28-4157-9b78-12fcccf47ab8` was patched in place. The Coolify ARM application `jvlmoripwsywlv0cnwl3mlzu` selected the new host config through `LITELLM_CONFIG_FILE` and completed deployment `73xm1itxykwwrpetsnpgyrex`. Config SHA-256 `bca2ce498422d7e3ad933e0b32c745ca5093b67a7ab5641e5bc978744f8084e3`; previous SHA-256 `13d4adbdc2016edbb62efb0598d5312fbf24ec020ce631763574bcffebfa288f` is retained for rollback. Only the canonical alias changed in the mounted configuration. The registry, keys, model grants and stored vectors required no changes.

Post-deploy, the actual platform key called both aliases using the normal request shape with `input_type` and model-native dimensions. On each alias, both the query and eight-passage batch returned HTTP 200 with finite 2,048-dimensional vectors at the requested indexes. Query and passage requests for identical text yielded distinct vectors, and the correct public passage ranked first. The explicit paid catalog test ID still returned HTTP 403 under the same platform key, which retained its 90 model grants. No indexing or re-embedding job ran.

## Nemotron reranking and Workbench source readback

Follow-up Engram `conv_2b1EzgitTlEtAQNTrCEps`. The LiteLLM component is COMP-160. Workbench unified search coverage remains under TASK-330. The older TASK-294 header points to the ContextForge upgrade and does not track this inference route.

The owner approved the 8B reranker or another working reranker. Reranking scores retrieved text and does not share the query and passage embedding space. OpenRouter rejected both exact 1B IDs with HTTP 400, and NVIDIA's hosted 1B route still timed out. OpenRouter's exact 8B ran on DeepInfra. Jina Reranker v3 and Voyage Rerank 2.5 Lite also passed the earlier public-text ranking check.

The existing `nvidia/nemotron-3.5-rerank-8b` LiteLLM deployment `549a82b1-2535-43b6-8c82-d78b6609f5d4` now calls OpenRouter's `/api/v1/rerank`. The Cohere adapter supplies the compatible request format. OpenRouter serves the model on DeepInfra. LiteLLM references the existing OpenRouter secret in Coolify. The actual Platform key returned HTTP 200 and ranked the relevant public passage first. No new grants, service restarts, corpus writes or re-embedding.

The existing `analysis/main` HNSW index `chat_passage_vector` returned stored Nemo 3.5 Embed 1B rows at 2,048 dimensions for a new query vector. SurrealDB's execution plan reported a `KnnScan` over that index. In the signed-in production Workbench, the package's Passage search showed complete coverage with 63 of 63 indexed and returned ten hits with semantic ranks. Inspect result on semantic rank 1 displayed Original passage in context and six full-conversation links for source turns. The inspected passage did not establish a specific pickup time. No excerpts or record IDs were recorded here.

Global Workbench Search still reports the vector lane as unconfigured. Package Passage search independently runs semantic retrieval and source reopening. This verification does not show the Workbench calling the 8B reranker. Reconcile the global lane and reopening against TASK-330 with the existing release owner.
