# Cancelled ingestion — exception and stop-boundary review

Reviewed November 28, 2026 (Eastern), after the release owner reported cancellation of worker `b99430d56a4e45aca0ab253d8bafa1c9` at 2026-11-29T04:48:09Z. This review read the deployed application and installed CocoIndex source. It made no provider request, did not start an application or worker, and changed no runtime configuration, source, tracking state or code.

## What the installed error paths establish

1. **The embedding HTTP 422 is not a transient retry condition.** Installed CocoIndex 1.1.0's `ops/litellm.py` permits a fixed group of transient HTTP statuses and 5xx responses in `_is_retryable_litellm_error`; 422 is outside that set. Its normal transient retry loop therefore does not treat this response as a recoverable rate-limit/network error.

2. **Batch isolation is a separate mechanism.** The installed `LiteLLMEmbedder._embed` wrapper translates non-timeout, non-global failures into `RetryWithSmallerBatch`. The documented implementation bounds splitting at a single input, where the original error is raised. This explains why multiple exception appearances or component failures cannot be counted as unique source documents or as an unbounded transient retry loop. This review does not recommend running or exploiting batch splitting on refused inputs.

3. **The exact retained log format identifies a missing propagating handler at the failing boundary.** In installed `component_ctx.py`, the `component build failed:` logger is used when the current handler chain is absent; that branch logs and returns. A configured chain that keeps raising instead propagates through readiness. The application installs a raising handler around the outer file mounts, but the observed nested error path did not use it. Therefore the application can continue processing other work after these logged component errors. The read-only inspection establishes this boundary; it does not claim a full engine deadlock or a unique failed-source list.

4. **Successful completion still has a separate error gate.** `flow_docs._run_checked` awaits the update result and then rejects missing stats, nonzero `num_errors`, or work still in progress. The ordinary worker also rejects a nonzero/timed-out/diagnostically failed ingestion child before reaching normal graph, enrichment and exact source-attribution completion. Unresolved component errors cannot be presented as a verified publication.

5. **A running status was not evidence that the run remained healthy.** The worker's durable status is written at stage boundaries. Its log drain reads buffered blocks; a small or initially empty retained log is not evidence that no work or errors occurred. The configured long ingestion timeout can leave the worker running while other components progress after background failures. No infinite-loop conclusion is necessary to justify stopping the exact failed attempt.

The independent final-log inventory reported 66 component-failure blocks and 264 appearances of HTTP 422/safety-screening text. The repeated traceback appearances are **not** 264 provider requests. The same log contains optional-context warnings whose HTTP status was not retained; those warnings must not all be classified as the same embedding refusal. Exact rejected source identities cannot be recovered from the available error blocks.

## Existing normal cancellation boundary

The authenticated `DELETE /runs/{run_id}` route selects only the API-owned process with that exact active run ID and sends it termination. The worker handles SIGTERM/SIGINT as `WorkerCancelled`. `run_support.run_child` catches that interruption, kills only the ingestion child it created, waits for that child and joins log capture. The worker's finally block writes the terminal cancelled status and append-only receipt with CDC unverified.

This path preserves the source mirror, normal tracking database and completed partial writes; it does not reset tracking or erase history. The publication watcher treats cancellation as a terminal unsuccessful run and records failure. Subsequent full-body/source/index readback is still required because cancellation does not roll back previously completed component writes.

The root used that exact native cancellation path. This review did not issue the cancellation itself. Later recovery must preserve this cancelled attempt and its partial readback, rather than rewrite it as a successful publication.

## Evidence identities

| Inspected source | SHA-256 |
|---|---|
| Corrected application `scripts/docstore/flow_docs.py` | `0c7de7e664f6d6831548b86d80968c800b2b718b039bd5f5effd34d188ef9ff8` |
| Installed CocoIndex `ops/litellm.py` | `263c67f351ecbefdc70aba560d025f203aa89a04f3ee8da2c940151ee6ed5faf` |
| Installed CocoIndex `_internal/component_ctx.py` | `af0b329552e771fd512deb8f4549348cddce9edbbe7c8471b4d5dfead105a14c` |
| Installed CocoIndex `_internal/app.py` | `6bd461ce603f31b9f9607342909db3bbfa67438a6d214f767d47fd5e543f7267` |
| Final retained ingestion log, independently inventoried | `b62ed44e11128dbc07c1db1b8387832aa08773a0797e8b96880b2aa70fde747f` |

The application source is bound to release `3564acf5b5ec81f216ecc2754ca844ed1da79a82`. The installed library paths were read from the deployed Docstore container `c78d0f0c8eb4`; no new CocoIndex environment or provider operation was created.

## Remaining engineering boundaries

The observed fail-fast gap and missing source-aware error identity are concrete diagnostic limitations. A future correction should preserve the ordinary failure gates and make terminal component failures visible with their exact source boundary. This review does not supply or deploy such a change. It also does not authorize resubmitting rejected content, altering content, switching models/providers, weakening a filter, skipping refused records or claiming a partial index as complete.

The frozen [post-cancellation source and retrieval readback](postcancel-source-retrieval.md) records which of the twenty selected report/specification sources actually reached the index.

