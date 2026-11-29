# Provider-support draft — benign text embedding rejected

**DRAFT — NOT SENT.** Prepared November 28, 2026 (Eastern). This file is a reviewable support request only. It contains a synthetic example and public API details; it contains no private corpus text, API key or authorization value. No further provider action is authorized by this draft.

## Subject

NVIDIA hosted Nemotron 3.5 Embed 1B returns HTTP 422 screening rejection for a benign, explicitly typed text passage

## Request for NVIDIA support

Please review why the hosted embedding service rejects the benign request below with `input rejected by content safety screening`, even when the request explicitly identifies the input as text using the documented `modality` parameter.

We need supported handling of the original, unchanged text. Please explain the rejection and provide the supported configuration or service resolution for this documented text-input contract. We have paused the affected publication and further provider requests while this is unresolved.

## Exact minimal reproduction

| Field | Value |
|---|---|
| Method | `POST` |
| Public endpoint | `https://integrate.api.nvidia.com/v1/embeddings` |
| Model | `nvidia/nemotron-3.5-embed-1b` |
| Input purpose | `passage` |
| Explicit modality | `text` |
| Encoding format | `float` |
| Input length | 45 UTF-8 bytes |
| Request record timestamp | `2026-11-29T04:57:19.691830Z` |
| Provider request ID | `3edcbc30-674f-4c4b-889b-d3f85147f60b` |

The authenticated request used this JSON body:

```json
{
  "model": "nvidia/nemotron-3.5-embed-1b",
  "input": [
    "Obtain data: Send query q to Src at time tau;"
  ],
  "input_type": "passage",
  "modality": "text",
  "encoding_format": "float"
}
```

The input is ordinary synthetic text. It is not an image, data URL, encoded file, request to execute a query, or private source document. Its punctuation and literal text were sent unchanged.

## Observed response

```text
HTTP 422
input rejected by content safety screening
```

No error type or additional detail was supplied in the retained response. No embedding vector was returned. The request ID above was retained for service-side investigation.

Two identical benign requests returned HTTP 422. The first observation retained only the status. One separately authorized identical diagnostic repeat retained the bounded error message and request ID shown here. Automatic redirects and retries were disabled. No further request followed the confirmed screening response.

## Contract and client context

The official model API reference is:

<https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3_5-embed-1b-infer>

It documents `passage` and `query` input purposes and the `text`, `image` and `text_image` modality values. It states that modality is inferred when omitted. The reproduction explicitly supplies `text` and the indexing purpose `passage`.

The application uses CocoIndex 1.1.0 and LiteLLM 1.108.0 for its normal embedding path. **This minimal reproduction used a direct Python standard-library HTTP POST**, with no SDK embedding batch, dimension probe or retry loop. It therefore does not depend on CocoIndex batching or LiteLLM's input handling. The configured model, public endpoint and existing credential were retained throughout the two requests; no credential value is included here.

For exact correlation, the request input has SHA-256:

```text
fc9cfc70802aeb5ea09827b74453d596e3c512f928055d9403e0ea16f46516f2
```

The transmitted JSON body, serialized with Python's default `json.dumps` spacing and the field order shown above, has SHA-256:

```text
a1be71323256bf1070abdbf580e6e3c22291f8667cfbf88323f82687eaed6e15
```

## Questions to resolve

1. Why does this benign, explicitly typed text request receive the screening rejection? Please correlate the request ID with the service-side rejection reason.
2. Does the hosted model currently support the documented `modality: text` contract for ordinary text containing punctuation and the literal `data:` string shown in this example? If the service and documentation differ, please identify the applicable supported contract.
3. What supported configuration or service correction will allow legitimate source text to be embedded unchanged? Please provide any relevant service incident, correction or support reference.

We are not treating this response as evidence that the original corpus is unsafe, and we have not identified a confirmed internal cause. We are requesting a provider-supported resolution. The original documents remain preserved; the affected whole-source publication and automatic publication schedule remain held pending supported recovery and fresh completion checks.
