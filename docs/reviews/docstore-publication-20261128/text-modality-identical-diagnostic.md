# Identical benign probe — retained provider diagnostic

**November 28, 2026 (Eastern). Result: HTTP 422 with the provider message `input rejected by content safety screening`. All provider probing stopped after this response.** The [separate diagnostic receipt](text-modality-identical-diagnostic.json) preserves this follow-up without rewriting the [original status-only observation](text-modality-contract-probe.json).

The original probe artifact and its original process output were both rechecked. They retained only HTTP 422; no response body or request ID could be recovered. The root then authorized exactly one identical diagnostic repeat, solely to retain the bounded error fields and request ID.

The repeat used the same 45-byte benign input, model, endpoint, input purpose, explicit text modality, encoding format and original container credential. No text or request parameter changed. Redirects and retries were disabled, and no private corpus input was submitted.

```text
Obtain data: Send query q to Src at time tau;
```

| Diagnostic | Recorded value |
|---|---|
| Request record timestamp | 2026-11-29T04:57:19.691830Z |
| HTTP status | 422 |
| Error message | input rejected by content safety screening |
| Error type / detail | Not supplied |
| Provider request ID | 3edcbc30-674f-4c4b-889b-d3f85147f60b |
| Exact JSON payload SHA-256 | a1be71323256bf1070abdbf580e6e3c22291f8667cfbf88323f82687eaed6e15 |
| Input UTF-8 SHA-256 | fc9cfc70802aeb5ea09827b74453d596e3c512f928055d9403e0ea16f46516f2 |
| New requests under this authorization | 1 |

Only 78 characters of sanitized diagnostic text and request identity were returned. Raw response headers, authorization values and vectors were not exposed. There were two benign text-modality requests in total across the two separate authorizations: the first retained only the status, and this second retained the diagnostic. No request followed the confirmed screening response.

This result confirms that the service rejected this benign, explicitly typed text request with the screening message. It does not establish which original corpus passages failed or that their content is unsafe. It supplies a concrete provider-support reference without treating an inferred multimodal-parsing explanation as a confirmed diagnosis.

The [documented text-modality candidate](text-modality-candidate.patch) remains unapplied and unproven as a recovery. The cancelled worker, failed publication and pending completeness checks retain the status recorded in the [provider-blocker receipt](provider-blocker-b99430d5.md). No normal indexing run, deployment, source mutation, input rewrite, alternate model or alternate endpoint was used for this diagnostic.
