# Propria provider adaptation

The upstream Nest backend and native embedding-space/write-width guards remain active. Propria selects a native NVIDIA provider; OpenAI and BGE-M3 implementations remain available for upstream compatibility.

## Embeddings

Set `EMBEDDER_PROVIDER=nvidia`, a separate `NVIDIA_API_KEY` (`nvapi-` credential), and `NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1`. The NVIDIA client does not use the chat key, chat endpoint, model prefix or fallback configuration. NVIDIA inference failures propagate; no other embedding model is tried.

The declared space is `nvidia:nvidia/nemotron-3-embed-1b:2048:l2`. Model identity and width come exclusively from `EMBEDDING_SPACES`. The provider validates response count, unique indices, vector width, finite components and nonzero finite norm, then **normalizes locally**. NVIDIA's model card establishes the width but does not promise output normalization; local normalization makes the descriptor true. Do not treat existing OpenAI/BGE vectors or a same-width different model as compatible. Existing row-space tracking, guards, HNSW width derivation and reindex machinery are preserved; this change does not claim that the upstream per-tenant active/dual-space state machine is fully wired.

NVIDIA requires asymmetric `input_type`: query reads use `query`, persistent `embedForWrite` and `embedManyForWrite` use `passage`. Bulk `embedMany` defaults to passage, consistent with its ingest/reindex callers. The service includes role in cache identity for asymmetric providers, so identical text cannot reuse a query vector as a passage vector. Symmetric providers retain their existing cache identity. The provider batches at most 16 nonempty inputs and restores API index order; empty strings retain the upstream zero-vector convention. Requests set `encoding_format=float`, `truncate=END`, matching Propria's existing `casebible_index/nim.py` adapter. Truncation affects the derived vector request only; original source bytes remain preserved.

Primary references, inspected 2026-10-30:

- [NVIDIA model card: native width 2048](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3-embed-1b).
- [NVIDIA endpoint contract: query/passage and truncation](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3-embed-1b-infer).
- Existing local adapter: `modules/Consignatio/Intake/backend/src/casebible_index/nim.py`; existing default model: neighboring `config.py`.

The NVIDIA model card describes a larger model context than the hosted endpoint's input description. This adaptation assumes neither length claim for source processing; it sends the explicit existing END policy. No inference or model capability was tested against the network.

## Chat configuration

The existing shared chat client already accepts `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_MODEL_PREFIX`, and optional `OPENAI_FALLBACK_*` routing. This adaptation does not change it. The Propria launcher requires the LiteLLM proxy (`http://100.72.169.40:4110/v1`, owner 2026-10-31), refuses fallback settings, and accepts only the LiteLLM route names `default` and `brain-extract`; the deployment uses `brain-extract` (owner 2026-11-11 13:57, because `default` returned garbage through LiteLLM that day). The proxy chooses the provider model: Nemotron 3 Ultra since 2026-11-12, with the route's 16,000-token output limit replacing the Brain's own cap (see `RUNTIME.md`). _(Updated 2026-11-12, Claude Code · Opus 5.5.)_ _(Updated 2026-11-11, Claude Code · Opus 5.5; the OpenRouter route is gone.)_

All inspected backend chat model overrides:

```text
OPENAI_CHAT_MODEL
ENTITY_JUDGE_MODEL
PREDICATE_SEMANTICS_MODEL
PREDICATE_IDENTITY_MODEL
AGENT_QA_MODEL
MAPPING_ASSISTANT_MODEL
SEARCH_RERANKER_MODEL
SYNTHESIZE_MODEL
WINDOW_DERIVER_MODEL
SCENES_ENRICH_MODEL
SCENES_BELIEF_MODEL
AGGREGATE_COMPOSER_MODEL
ARC_COMPOSER_MODEL
DREAMS_CORROBORATE_MODEL
DREAMS_RESOLVE_MODEL
DREAMS_SUMMARY_MODEL
MULTI_HOP_PLANNER_MODEL
RETRIEVAL_VERIFIER_MODEL
```

`ENTITY_JUDGE_MODEL`, `MAPPING_ASSISTANT_MODEL` and `RETRIEVAL_VERIFIER_MODEL` have their own upstream paid defaults; setting only `OPENAI_CHAT_MODEL` is insufficient. Stored platform settings are applied before validation at boot and can override environment configuration: the deployment wrapper must reconcile or reject conflicting stored settings before use. This provider change makes no deployment/readback claim.

These are **different** model surfaces and must not be assigned chat model IDs: `CHAT_ROUTE_NLI_MODEL` and `EXTRACTOR_LOCAL_NER_MODEL` are local model paths; `SEARCH_CROSS_ENCODER_MODEL` is the separate external rerank API; `SEARCH_CROSS_ENCODER_LOCAL_MODEL` is a local reranker; `MINICHECK_MODEL` and `TYPESAFE_MODEL` target distinct verification endpoints. `BGE_M3_REMOTE_MODEL` belongs to the retained BGE provider. `TAG_MODEL` is an EXIF constant, not model configuration. Keep unapproved remote routes/credentials disabled in the wrapper.

The standalone code-memory capture helper `src/code-memory/capture/llm-extractor.ts` constructs its own OpenAI client with `opts.apiKey` and `opts.model ?? DEFAULT_CHAT_MODEL`. No runtime import of that helper was found under `src/` (only a type import in its verifier); its CLI callers require separate explicit model/endpoint adaptation before use. The shared runtime environment does not establish its provider route.

## Verification

Original modified files were copied and SHA256-compared before edits under `E:/backup/Propria-rebuild-current/brain-provider/`. No dependency was added. The new `test/nvidia-embedder.unit-spec.ts` uses a stub SDK and tests request roles, normalization, response ordering, blank inputs, malformed responses, role-separated caches, configuration and failure propagation. It performs no model calls or database operations.

Run from the donor root with existing Linux dependencies:

```sh
NODE_OPTIONS='--experimental-vm-modules --no-warnings' pnpm exec jest --config ./test/jest-unit.json --runInBand --testPathPatterns='nvidia-embedder|embedding-space|embedder-(many|write-guard|space-guard|fallback-key|warmup-retry)'
pnpm exec tsc --noEmit -p tsconfig.spec.json
```

The provider's authoring environment has no donor `node_modules`; the parent owns Linux dependency/build verification. A stub test passing does not establish model quality, live model availability, hosted-vector indexing or application acceptance.
