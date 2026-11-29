# Documented text-modality probe

**November 28, 2026 (Eastern). Result: the one authorized benign request returned HTTP 422. The documented text-modality change is not a proven recovery for the blocked publication.** [The exact receipt](text-modality-contract-probe.json) records the request boundary, registry identity, installed forwarding behavior, candidate hashes and limitations.

## Supported contract

The official [NVIDIA Nemotron 3.5 Embed 1B API reference](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3_5-embed-1b-infer) accepts `text`, `image` and `text_image` as input modalities. A caller can specify a common modality for its items; the server otherwise infers it. The same contract distinguishes passage indexing from query embedding and gives 2,048 as the native vector dimension.

Docstore's configured input corpus is Markdown text. Its existing registry identifies `nvidia/nemotron-3.5-embed-1b`, 2,048 dimensions and the NVIDIA hosted embedding endpoint, but does not declare a modality field. The proposed bounded candidate adds `modality: text` to the existing passage constructor's `extra_body` and to the existing query request JSON. It does not change the registry, model, endpoint, dimensions, input purpose or text preprocessing.

Read-only inspection of installed CocoIndex 1.1.0 confirms that `_build_call_kwargs` retains the constructor kwargs when forwarding the embedding request, including the existing `extra_body` object. The candidate therefore uses the same supported forwarding mechanism as the already-deployed passage-purpose correction. The installed operation-source hash is recorded in the receipt. No new CocoIndex application or tracking state was opened.

## One bounded request

The root authorized exactly one new benign synthetic request with this unchanged text:

```text
Obtain data: Send query q to Src at time tau;
```

The request used `input_type: passage`, `modality: text`, the existing model and endpoint, and the credential already inside the current Docstore container. It was one direct HTTP POST. Redirects and retries were disabled; no SDK dimension probe was run, no private source was sent, and no input helper rewrote the synthetic string.

The result was **HTTP 422**. No vector was returned, so dimensions and finite-value checks are unavailable. No further request followed that result. The response body was not retained because the authorized output was dimensions/finite values or the HTTP error code only. Consequently, this probe cannot establish whether its response used the same screening message as the earlier corpus failure, or a different validation reason.

## Interpretation and stop boundary

The official modality field is a legitimate way to identify text input. This single result shows that adding it did not produce a successful embedding for the authorized benign request. It does not establish the cause of the provider response or that a corpus document is unsafe. No inferred multimodal-parsing theory is promoted to a confirmed diagnosis.

The two-file candidate remains prepared for review and is explicitly **unproven as a recovery**. After the failed probe, no compilation, tests, deployment, ordinary indexing retry, source mutation or tracking change was performed. No rejected document was split, rephrased, encoded, sent to another model, or resubmitted to another endpoint. The cancelled worker and failed publication remain recorded in the [provider-blocker receipt](provider-blocker-b99430d5.md).

Provider-supported resolution or a separately reviewed valid configuration is still required before the blocked whole-source publication can be declared recovered. The completed artifact, source-preservation and metadata-readback work can continue independently.
