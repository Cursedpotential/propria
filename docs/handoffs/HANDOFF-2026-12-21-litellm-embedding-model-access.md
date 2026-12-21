# LiteLLM embedding and reranking acceptance

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f
Date: 2026-12-21
Stele: TASK-294, COMP-160

> Use the unrestricted key to test the embedding models through LiteLLM, then verify the platform key can call only the embedding models we approve. Keep all the keys and settings in Coolify.

> We used Nemo. 3. Embedding 1b

> We'll need the matching rerank.

- **DEAD** · No provider or route retired.
- **PIVOTED** · The paid DeepInfra route for the exact Nemotron 3.5 Embed 1B model can be tested through the existing unrestricted OpenRouter credential. The retrieval default remains the existing asymmetric model.
- **RULINGS** · Keep the approved Nemotron Embed 1B model contract at 2,048 dimensions, with query and passage roles. Verify the matching Nemotron 3.5 Rerank 1B route separately. Coolify is the provider credential and deployment variable store. LiteLLM enforces the virtual key model list.
- **UNCOMMITTED** · No application code or Coolify settings changed. One provider route was registered in the live LiteLLM database.
- **BLOCKED ON OWNER** · No owner action for access verification. NVIDIA's free embedding deployment is degraded and its hosted matching reranker did not return in the test window. Automatically routing production embeddings to the paid alternate requires an explicit routing decision and comparison against the deployed index's vector space.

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
