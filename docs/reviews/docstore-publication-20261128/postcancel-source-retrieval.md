# Partial source and retrieval readback — November 28, 2026

**The cancelled run did not complete publication.** This read-only snapshot was taken at 2026-11-29T04:52:07.631211+00:00, after the owner reported worker `b99430d56a4e45aca0ab253d8bafa1c9` cancelled and publication `ff62349202d24965a91fb5937c33beda` failed. No provider request, index start, source change, lifecycle write or test suite occurred during this verification.

The [machine-readable receipt](postcancel-source-retrieval.json) preserves every selected source/hash result, both runtime resolution checks, bounded public GET observations and the current/history eligibility calculation.

## Twenty current source targets

All **20 selected files are readable in the actual Docstore source mirror** at commit `3564acf5b5ec81f216ecc2754ca844ed1da79a82`. **Thirteen stored document bodies match their expected normalized source hashes; seven document and chunk projections are absent.** The thirteen present documents contain **378 observed chunks**, with the expected 2,048 dimensions, consecutive ordinals and correct document links. Their source verifier label is `present_unverified`: this is structural presence and source-hash agreement, not a successful worker or CDC claim.

| Selected source | Stored document result | Observed chunks |
|---|---|---:|
| Five-family register | Missing | 0 |
| Graph conformance review | Missing | 0 |
| UI audit | Missing | 0 |
| UI gallery | Missing | 0 |
| Modularity handoff | Missing | 0 |
| Three-audit reconciliation | Missing | 0 |
| Donor full report | Hash matches; unverified lifecycle | 69 |
| Donor catalog ledger | Hash matches; unverified lifecycle | 38 |
| Donor timeline ledger | Hash matches; unverified lifecycle | 54 |
| Donor document ledger | Hash matches; unverified lifecycle | 63 |
| Donor context ledger | Hash matches; unverified lifecycle | 42 |
| Donor VPS ledger | Hash matches; unverified lifecycle | 10 |
| Donor handoff | Missing | 0 |
| Graph specification | Hash matches; unverified lifecycle | 14 |
| Graph storage contract | Hash matches; unverified lifecycle | 20 |
| Graph delivery plan | Hash matches; unverified lifecycle | 6 |
| Work-product specification | Hash matches; unverified lifecycle | 11 |
| Capability catalog | Hash matches; unverified lifecycle | 22 |
| Work-product contract | Hash matches; unverified lifecycle | 17 |
| Publication runbook | Hash matches; unverified lifecycle | 12 |

The missing targets are not identified as the exact inputs rejected by the provider. The retained error log lacks the source/stable identities needed to make that attribution. This snapshot records what is present after interruption, not why each individual missing source is absent.

## Historical/current eligibility and exact readability

Public exact-ID GET returned all five representative records:

| Record | Actual lifecycle | Current predicate | Exact active predicate | Explicit all predicate |
|---|---|---|---|---|
| `document:docs_debt_md` | superseded | Excluded | Excluded | Eligible |
| `document:docs_change_order_md` | superseded | Excluded | Excluded | Eligible |
| `document:docs_master_todo_2026_09_09_md` | superseded | Excluded | Excluded | Eligible |
| `document:docs_decision_log_md` | retracted | Excluded | Excluded | Eligible |
| `document:propria_docs_planning_workbench_rebuild_20261018_rebuild_plan_md` | unverified | Eligible | Excluded | Eligible |

Eligibility was derived from actual parent-document statuses and the deployed `recall.py`/`CURRENT_STATUSES` predicates. No hybrid search was run, because that would make a new embedding request. Exact GET body lengths are bounded observations; they do not replace the independent full-body/text preservation checks.

The operational `current` scope includes active, unverified and proposed documents. It does not certify every returned statement as semantically current or grant final specification approval.

## Shared MCP resolution mismatch

The public `docstore_verify_index` operation stopped with `Selected source missing or unreadable; no indexing started`. Read-only inspection established:

| Runtime | Registry | Multi-root flag | Canonical targets resolved |
|---|---|---|---:|
| Docstore `c78d0f0c8eb4` | `/app/docs/docstore-source-registry.json` | `1` | 20/20 |
| Shared MCP `ce6d72697a52` | Same registry path; source root `/app/docs` | Unset | 0/20 |

The shared resolver therefore fell back to its legacy single-root rule. A single disposable read-only process with `DOCSTORE_MULTI_ROOT_ENABLED=1` resolved **20/20** canonical files, and all twenty raw source hashes matched the actual Docstore mount. This did not alter the running service, its configuration or its database.

For the partial readback above, the same deployed `verification.verify`/`assess` implementation ran against the actual Docstore mount with read-only database access. That preserves the public-tool limitation in the record while obtaining actual source and stored-row evidence.

## Acceptance remains open

Full ordinary ingestion, complete source attribution, all 39 cleanup dispositions, complete enrichment, and scheduled publication are not established by this snapshot. The seven absent report projections remain concrete incomplete work. The separate historical-preservation verifier owns the full 39-source and prior 180-document/1,645-chunk comparisons. Any later recovery must add a new receipt rather than overwrite this partial cancelled-run observation.

