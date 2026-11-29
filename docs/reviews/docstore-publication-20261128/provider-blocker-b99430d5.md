# Docstore provider rejection and stopped publication

**November 28, 2026 (Eastern); technical timestamps below are UTC. Status: publication blocked, exact worker cancelled, complete indexing not verified.** The [machine-readable receipt](provider-blocker-b99430d5.json) binds the terminal worker/publication state, source-apply hashes, final retained log and actual partial database counts.

## What happened

The ordinary run `b99430d56a4e45aca0ab253d8bafa1c9` began against commit `3564acf5b5ec81f216ecc2754ca844ed1da79a82` with 1,598 admitted sources. The repaired passage input type was present, and documents and chunks were actually written. Later, NVIDIA embedding requests returned **HTTP 422: `input rejected by content safety screening`**. The retained trace reports `litellm.BadRequestError` and `openai.UnprocessableEntityError`, followed by failed component builds.

The root release owner stopped this exact owned run through the native cancellation operation after identifying the provider rejection. The final worker receipt is `cancelled` at `2026-11-29T04:48:09.703427+00:00`, with `WorkerCancelled`, 2,672 elapsed seconds and `cdc_verified=false`. Publication `ff62349202d24965a91fb5937c33beda` is **failed**, with the reason that the exact worker did not verify the complete source. The normal completion gate was not weakened.

The embedding model remained **`nvidia/nemotron-3.5-embed-1b`**, with 2,048 dimensions and passage/query purpose from the existing registry. Context descriptions use the separate **`nvidia/nemotron-3.5-lightning-30b-a3b`** model. No model, endpoint or content change was used to get around the provider screening. The [earlier passage-parameter repair](embedding-fix-release.json) and [two-request readiness probe](embedding-passage-probe.json) remain valid evidence of request configuration and dimensions; they did not certify acceptance of every corpus passage.

## Source application and partial writes

The source application remained verified: all **2,211** incoming mirror hashes matched the actual mirror, with **654** retained-only files and **no requested source retractions**. This retry's plan changed one subsequent committed source; the preceding initial application had already added or refreshed the main report set. Source application and indexing completion remain separate results.

At `2026-11-29T04:49:46.356773+00:00`, after cancellation, the store contained **2,357 document rows and 29,624 chunk rows**. **603** documents had an update timestamp after the run began. These totals include historical material; they are not counts of current approved guidance or fully verified source publications. Per-component writes that completed before cancellation remain in the target store. Cancellation does not roll back those writes.

The pending enrichment journal still contained **419** documents. Complete enrichment, graph completion and final source attribution were not established. Exact preservation of prior historical bodies and chunks is a separate before/after verification against the frozen baseline; row totals alone cannot prove it.

## What the retained errors establish

The fully flushed ingest log is 1,708,922 bytes and 27,046 lines, SHA-256:

```text
b62ed44e11128dbc07c1db1b8387832aa08773a0797e8b96880b2aa70fde747f
```

It contains **66 `component build failed` blocks** and **264 occurrences of the HTTP 422 screening message**. Each failure appears repeatedly in chained tracebacks. These figures do **not** establish 66 unique affected documents or 264 provider requests. The first screening message is on line 9 and the last on line 26,964. The blocks do not carry per-request timestamps; the log's final modification time is `2026-11-29T04:48:09.659033+00:00`.

**Exact rejected source identities and their lifecycles are not recoverable from the explicit diagnostics in this log.** There are no emitted stable-path, source-path, document-ID or chunk-ID values attached to the rejection. All 276 Markdown-path announcement lines are `docstore: AUTO-MAPPED` messages. They establish ordinary metadata routing, not a link between those sources and a provider rejection. No path mentioned in those announcements is labelled rejected on that basis.

The raw log remains in the existing private worker state. This Git-safe receipt contains only counts, identities, hashes and bounded technical error text; it does not copy source bodies, vectors, credentials or the raw log.

## Separate contextual-retrieval limitation

The same log contains **15,854 optional-context fallback warnings**. The existing [contextual chunk path](https://github.com/Cursedpotential/propria/blob/3564acf5b5ec81f216ecc2754ca844ed1da79a82/modules/Probata/probata/scripts/docstore/flow_docs.py) catches `ContextProviderUnavailable`, reports the exception type, and continues with the original chunk as embedding input. The warning preserves `HTTPStatusError` but not the HTTP response status or source identity.

Those warnings are separate from the fatal embedding rejection records. They cannot all be attributed to HTTP 422 from the available evidence, and successful contextual descriptions cannot be claimed for the affected chunks. No new request was made to reproduce or classify those failures during this review.

## Remaining recovery boundary

The completed reports, original images, diagrams, deployed passage-input correction and source-transfer evidence remain usable. The corpus is only partly refreshed, so the latest source commit is not proof that every projected body, lifecycle, chunk or vector is current.

Before another whole-source publication, resolve the provider's documented handling of this legitimate document workload through an approved provider configuration or support path. Preserve exact originals and lifecycle dispositions. Any future failure diagnostics should identify the exact source and chunk without logging their text. Diagnose the optional-context HTTP failures independently. Do not split, rephrase, encode, switch models or silently omit records to evade the screening or manufacture a successful publication receipt.

The recurring publisher must not repeatedly submit the same blocked workload. Scheduler installation and scheduled-push acceptance remain unverified in this receipt. Historical-preservation checks and the final artifact checkpoint can proceed without another embedding request.

## Observation method

This review used existing durable worker/publication receipts, bounded retained-log analysis and read-only aggregate queries through the existing Docstore database connection. It did not start a CocoIndex application, inspect or reset its tracking database, run tests, alter source/configuration, or make provider calls. The root's separately recorded native cancellation is the only intervention described here.
