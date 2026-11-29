# Failed ordinary run: missing passage input type

Status: diagnosed; correction and retry are owned by the root release agent. This investigation was read-only.

## Exact failure

- Release under inspection: `41c03382be13d5387c8c9109a3fbb5fefe4ffc5b`.
- Container: `dd67985fcee4`.
- Ordinary run: `6d3bc7abcd244ed38914a4b281f32aee`.
- Publication: `5898abcb51474bc796eb8b6f2060d104`, correctly retained as failed.
- Reported complete source snapshot: 1,598 documents.
- Retained ingest log: `/data/probata/volumes/docstore-worker/runs/6d3bc7abcd244ed38914a4b281f32aee-ingest.log`.
- Log size: 822 bytes; SHA-256: `234921bc1de9b7ac7dc66932065620037c3b582474abd558ff065968105b42d6`.

The terminal error is `BadRequestError`, HTTP 400, with message:

> 'input_type' parameter is required for asymmetric models

## Root cause

The existing `flow_docs.configure_environment()` constructs `LiteLLMEmbedder` with the configured model, endpoint and API key, but omits the embedding purpose. The deployed registry specifies model `nvidia/nemotron-3.5-embed-1b`, 2,048 dimensions, query input type `query` and document input type `passage`.

The installed CocoIndex 1.1.0 embedder obtains vector dimensions by sending an initial `hello` embedding request in `_get_dim()`. That request precedes the source-file mounts and receives only constructor kwargs. Supplying an input type only at individual `.embed()` calls would not fix the initial probe. The existing recall path already sends the registry-derived query input type.

The failure is consistent with NVIDIA's documented requirement for asymmetric embeddings: indexing uses passage mode and searching uses query mode. The official documentation lists this exact missing-input-type HTTP 400 failure. Source: [NVIDIA NeMo Retriever Embedding NIM API usage](https://docs.nvidia.com/nim/nemo-retriever/embedding/2.4/use-the-api-openai.html).

## Smallest recommended correction

Add one constructor argument to the existing `LiteLLMEmbedder` initialization:

```python
extra_body={"input_type": EMBEDDING_SETTINGS.input_type("passage")},
```

This retains the current model, endpoint, vector dimensions, complete CocoIndex app and durable tracking state. It covers the initial dimension probe and both ordinary/contextual chunk embedding paths.

The installed CocoIndex implementation forwards constructor kwargs into every `litellm.aembedding` request. Installed LiteLLM 1.108.0 and its OpenAI client support `extra_body` for additional JSON properties; this was confirmed from their deployed source, without making a provider request.

The embedder's memo identity is `(model, kwargs)`. Correcting the embedding purpose may therefore invalidate cached vectors through the normal engine. Do not bypass that dependency or rebuild/reset tracking to hide it.

## Bounded validation before retry

Validate the constructor request wiring in isolation, then make one small authorized passage-embedding probe with the same deployed registry and credential. Require 2,048 finite output values. Publish and deploy the reviewed correction through the normal release flow, then retry the normal complete publication and require its own successful worker/attribution receipt.

This investigation made no code changes, provider calls, retry, source mutation, tracking reset or live index write. The log and initialization ordering establish the request defect; source and historical preservation acceptance remains with the separately recorded post-run checks.

