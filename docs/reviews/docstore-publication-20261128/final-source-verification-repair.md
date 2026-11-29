# Shared MCP source-verification repair — November 28, 2026

**The shared MCP source-resolution defect is fixed, and the public 20-source verifier now works. The index remains partial.** The actual public operation at **2026-11-29T05:04:37.277745+00:00** found **13 matching stored documents and seven absent documents**, with **378 observed chunks**. The ordinary worker remains cancelled; this repair did not rerun ingestion.

The [machine-readable receipt](final-source-verification-repair.json) contains the bounded runtime inspection, exact public result, public health receipt, deployment identity, nonsecret configuration-change receipt, and comparison to the frozen [post-cancellation snapshot](postcancel-source-retrieval.json). Technical timestamps are UTC; this report date follows America/New_York.

## Configuration repair verified live

The earlier shared MCP service omitted `DOCSTORE_MULTI_ROOT_ENABLED`, although its source registry and mounts were present. Its legacy resolver could not resolve any of the twenty canonical source paths. The [frozen proposal](shared-mcp-multiroot-proposal.json) had already shown that one disposable read-only process with the flag set could resolve all twenty.

Root published one added Compose environment declaration:

```yaml
      DOCSTORE_MULTI_ROOT_ENABLED: "${DOCSTORE_MULTI_ROOT_ENABLED:-1}"
```

The deployed source is `modules/Probata/probata/deploy/mcp-runtime.yaml`, commit `34ca17fb69c6372e5d0e7b56d1d8beffb65b46f8`, Git blob `6009e017f3a8900a6b0864d9b6efe3081551bd22`, SHA-256 `e79bab1c55bc916cbec03c431f48ff1050166c8ea51cc444ac8e5b967bcdc6b2`. All other Compose bytes were preserved from the reviewed baseline `94c6e960f06b9462e0d5a49aa9dbfe33c5a00f66`.

The ordinary Coolify deployment `vkl1wmznxyy7qbwywgjylype` finished at **05:00:06 UTC**, reporting that exact commit. Independent live inspection at **05:02:20 UTC** observed:

| Live check | Result |
|---|---|
| Shared MCP container | `40918464394a` |
| Container health | Healthy; the last two bounded checks exited 0 |
| Installed CocoIndex | `1.1.0` |
| `DOCSTORE_SOURCE_ROOT` | `/app/docs` |
| `DOCSTORE_PROJECT_REGISTRY` | `/app/docs/docstore-source-registry.json` |
| `DOCSTORE_MULTI_ROOT_ENABLED` | `1`, in the running service |
| Canonical source paths resolved | **20/20**, without a process override |
| Raw source hash versus public expected hash | **20/20 equal** |

The bounded native configuration receipt confirms the requested variable is `1`, runtime enabled and buildtime disabled. Coolify created production and preview variants of that same key. Excluding those two requested-key variants reproduces the pre-change digest of unrelated environment values:

`10e185af686f6aa9fcf599cae08f7c80b8d58c8f5b088dbf3ac6958475045c35`

The native receipt is `/data/probata/volumes/docstore-worker/config-receipts/shared-mcp-multiroot-env.json`, SHA-256 `da429bcd038dafc148d81f529c03db74f48fd9156a70ab4f60c5e3293bc1bc29`. The JSON companion stores only the requested nonsecret setting and bounded verification fields.

## Actual public verification

The first post-deployment invocation returned generic MCP error `-32603: Internal error`. Its cause was not established. Capability discovery and public health then succeeded, and **one bounded repeat of the same read-only public operation returned all twenty results**. The receipt preserves both attempts; no transport cause is inferred.

The operation was `docstore_verify_index`, in `read` mode, using the prepared twenty canonical paths. It reported `indexing_triggered=false`, `worker_started=false`, and `all_cdc_verified=false`.

| Selected source | Stored result | Observed chunks |
|---|---|---:|
| Five-family register | Missing | 0 |
| Graph conformance review | Missing | 0 |
| UI audit | Missing | 0 |
| UI gallery | Missing | 0 |
| Modularity handoff | Missing | 0 |
| Three-audit reconciliation | Missing | 0 |
| Donor full report | Hash matches; unverified | 69 |
| Donor catalog ledger | Hash matches; unverified | 38 |
| Donor timeline ledger | Hash matches; unverified | 54 |
| Donor document ledger | Hash matches; unverified | 63 |
| Donor context ledger | Hash matches; unverified | 42 |
| Donor VPS ledger | Hash matches; unverified | 10 |
| Donor handoff | Missing | 0 |
| Graph specification | Hash matches; unverified | 14 |
| Graph storage contract | Hash matches; unverified | 20 |
| Graph delivery plan | Hash matches; unverified | 6 |
| Work-product specification | Hash matches; unverified | 11 |
| Capability catalog | Hash matches; unverified | 22 |
| Work-product contract | Hash matches; unverified | 17 |
| Publication runbook | Hash matches; unverified | 12 |

All thirteen present documents have lifecycle `unverified` and projection label `present_unverified`. Across the 378 observed chunks, the public verifier reported **zero invalid embedding dimensions, zero broken document links, and no truncated chunk result**. The expected embedding dimension remains 2,048. The [earlier structural readback](postcancel-source-retrieval.md) also checked consecutive ordinals.

Every compared source fingerprint, document result, projection result, lifecycle, chunk count, dimension/link count, truncation flag and CDC label is unchanged from the **04:52:07 UTC** frozen post-cancellation readback. Fixing source resolution exposed the actual partial index; it did not fill the seven absent projections.

### Seven absent projections

- `propria/docs/reviews/five-audit-status-20261128/README.md`
- `propria/docs/reviews/five-audit-status-20261128/graph-verification.md`
- `propria/docs/design/ui-ux-audit-20261128/README.md`
- `propria/docs/design/ui-ux-audit-20261128/GALLERY.md`
- `propria/docs/handoffs/HANDOFF-2026-11-28-modularity-unified-api.md`
- `propria/docs/receipts/2026-11-28-three-audit-reconciliation.md`
- `propria/docs/handoffs/HANDOFF-2026-11-28-donor-source-integration-audit.md`

All seven source files are present and readable in the mounted source mirror. This observation does not identify them as the exact inputs rejected by the embedding provider; the retained failure log does not contain sufficient source identities for that attribution.

## Health and acceptance boundary

Public health reports the API and store up. Its latest ordinary run is still `b99430d56a4e45aca0ab253d8bafa1c9`, cancelled at **04:48:09.703427 UTC**, with `WorkerCancelled`, `cdc_verified=false`, and no final source digest. The health field `enrichment_pending=0` is not proof that this run completed enrichment or publication.

For these thirteen stored documents, the operational `current` predicate admits their `unverified` lifecycle; the exact `active` predicate admits none of them. This is a status-predicate calculation. It does not certify the documents' claims as semantically current, approve specifications, or prove a successful embedding-backed search. Historical/current representative records remain documented in the prior frozen snapshot.

This verification made **no provider calls, no database or source writes, no ingestion start, and no hybrid search**. It does not establish full source coverage, completed CDC, fresh context for every chunk, the separate 39-source cleanup result, or scheduled active publication. Those acceptance conditions remain governed by their own receipts. No rejected source content was changed or resubmitted during this repair verification.
