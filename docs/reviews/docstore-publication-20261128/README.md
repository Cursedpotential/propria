# Docstore publication and cleanup — November 28, 2026

**Execution checkpoint: artifact preservation is committed; the publisher and current-search repair are deployed; ordinary ingestion is running. Scheduled publication and final historical-preservation acceptance remain pending.** This record saves completed evidence without converting a source upload or healthy deployment into a successful indexing claim. Technical observation timestamps use UTC; the review date is Eastern.

The owner's instruction covers all five audit/report families, diagrams, original images and mockups, Docstore cleanup, CocoIndex v1 verification and active committed-source publication. The [five-family register](../five-audit-status-20261128/README.md) links the complete reports, original assets, graph plan, work-product expectations and remaining implementation work. Those artifacts are committed as `40e20801c94c9da9bd98cf291863c97739b91709`.

## Verified releases

| Boundary | Recorded result | Evidence |
|---|---|---|
| Audit and asset preservation | 29 explicit paths, including seven original PNGs; full donor report, five ledgers and handoff; original audit/diagram sources; all 42 original graph-handoff Git blobs verified | [Five-family register and manifests](../five-audit-status-20261128/README.md) |
| Publisher, retrieval and lifecycle implementation | 18 explicit paths committed at `41c03382be13d5387c8c9109a3fbb5fefe4ffc5b`; all Git blob readbacks matched | [Release manifest](release-manifest.json), [publisher review](publisher-review.md), [retrieval review](retrieval-review.md) |
| Focused verification | 80 publisher/source checks and 30 retrieval checks passed in the existing VPS devbox; controlled worker fixtures are identified as fixtures | [Preflight report](preflight-report.md), [preflight evidence](preflight-evidence.json), [retrieval test evidence](retrieval-test-evidence.json) |
| Initial live deployment | Both existing services matched all 15 resident release files and were healthy | [Initial code verification](live-code-verification.md) and [data](live-code-verification.json) |
| Public current/history routing | Thirteen bounded live checks passed across HTTP and both MCP search routes; exact active remains narrower than current working guidance | [Live routing before ingestion](live-routing-preindex.md) and [data](live-routing-preindex.json) |
| Required passage embedding input | One constructor argument added at `3564acf5b5ec81f216ecc2754ca844ed1da79a82`; existing VPS compilation and two tiny live provider requests passed with 2,048 finite dimensions | [Fix release](embedding-fix-release.json), [provider probe](embedding-passage-probe.json), [independent review](embedding-passage-review.md) |
| Corrected live deployment | Both existing services match all 15 expected resident files, including the corrected embedding constructor; both healthy | [Corrected code verification](live-code-verification-after-embedding-fix.md) and [data](live-code-verification-after-embedding-fix.json) |

Both live services report **CocoIndex 1.1.0**. The installed software already satisfies the requested v1 major version. This is separate from the Docstore wrapper's version label and from final approval of the working Propria specifications.

## Ordinary publication boundary

The initial committed-source application verified every hash in the 2,211-file Markdown mirror. It added or refreshed 417 files, including 293 new files, retained mirror-only sources, and requested no source retractions. The ordinary full-source snapshot contains 1,598 admitted documents across the existing seven registered roots.

The first publication `5898abcb51474bc796eb8b6f2060d104` correctly remained **failed** after worker `6d3bc7abcd244ed38914a4b281f32aee` rejected the missing passage input type. The [failure diagnosis](failure-6d3bc7ab.md) binds the retained log and the exact constructor-level cause. Search used the separate query purpose; successful search was not proof that passage ingestion worked.

After the normal corrected deployment, publication `ff62349202d24965a91fb5937c33beda` started ordinary worker `b99430d56a4e45aca0ab253d8bafa1c9` at 2026-11-29T04:03:42.884048Z against commit `3564acf5b5ec81f216ecc2754ca844ed1da79a82`. Its reviewed plan retained 2,211 mirror files, admitted 1,598 sources, updated one subsequent committed source, and requested no retractions. **This checkpoint does not assert that the retry has completed.** Tracking was not reset or rebuilt, and the worker did not use the preserving shortcut that skips ingestion.

Completion requires the exact normal worker to finish, zero missing/unexpected/hash-mismatched source attribution, successful enrichment with an empty pending journal, ready vector indexing with no orphan chunks, and unchanged final mirror and deployed-input fingerprints. Native publication/run receipts remain in the existing durable worker state. They preserve failed attempts as well as successful ones.

## Cleanup and retention

The [39-source governance cleanup receipt](../../receipts/2026-11-28-docstore-governance-cleanup.md) and [preservation manifest](../../receipts/2026-11-28-docstore-governance-cleanup.manifest.json) freeze the exact before-state, rationale and retained requirements. Thirty-seven source lifecycles require transition to superseded; two already superseded summaries remain unchanged. The deployed mapping carries those dispositions to documents and chunks through the ordinary ingestion path. Their final live application remains pending at this checkpoint.

Four existing obsolete architecture flags were separately superseded, and one explicitly synthetic flag was retracted, using revision-guarded writes and independent readback. Source bodies were not modified by those flag actions. The other 70 observed active docs-domain flags were not declared semantically reconciled.

The [fresh prior-retirement baseline](../../receipts/2026-11-28-docstore-prior180-before.json) records exact identity, body/text hashes and lifecycle status for 180 documents and 1,645 chunks immediately before this ordinary run. It supports a true before/after preservation check. The original cleanup manifest also preserves all 24 private compact-summary mirror hashes, the other ten mirror-only sources and four previously retracted duplicate projection rows. Three documented sources have intentional Git-body reconciliation boundaries; their prior mirror versions are retained by source apply and must be verified separately from the 36 unchanged bodies.

Current search includes active, unverified and proposed working material; superseded/retracted history requires explicit history selection. `current` is a lifecycle filter, not proof that every claim in every returned document has been semantically reverified. Dated audit findings retain their inspected baseline and must be read with the current conformance/disposition records. Exact active search retains its existing meaning. Source indexing does not grant final specification approval. Original PNGs are committed assets linked by searchable Markdown; this pipeline does not claim image embedding or image-content search.

## Recurring source publication

The committed [publication runbook](../../../modules/Probata/probata/docs/runbooks/docstore-source-publication.md) defines one publisher for the existing seven roots. The host uses the existing read-only Git credential and a bare source cache, exports an exact main commit, applies a bound source plan, then runs the existing normal worker. It preserves replaced source bodies and all explicitly retained mirror-only sources. Code deployment remains a separate normal release operation.

The replacement schedule polls committed sources every five minutes using the existing `/data/probata/bin/docstore-nightly.sh` entry point. A verified unchanged commit can skip only when the current worker, source attribution, pending work, mirror hashes and deployed input fingerprint also remain valid. Failure remains eligible for retry. The [installation procedure](scheduler-install-procedure.md) and [independent review](scheduler-install-review.md) preserve the previous script and complete private root crontab, install mode `0755`, and replace exactly the existing daily entry.

**Installation and scheduled-ingestion observations are pending.** The final acceptance record must identify the actual cron event and the new evidence commit it publishes. A manually started run is not evidence of a scheduled push.

## Remaining project work

The [graph conformance review](../five-audit-status-20261128/graph-verification.md) retains the complete 110-capability scope and concrete native-review, typed publication, storage/reference, graph-query, work-revision and full review-access gaps. Saving the seven original mockups does not complete the UI prototype/adapters. Donor parity and remaining historical requirement reconciliation also remain open. TASK-11 and TASK-33 retain this scoped follow-through; TASK-34 owns final specification approval. This checkpoint does not close those broader tasks.

Earlier preflight and deployment records retain their original pending statements because they describe those observation boundaries. Later successful acceptance must add explicit evidence rather than rewrite a failed or incomplete historical result.
