# Docstore v1 and committed-source publication preflight

**Status: candidate verified; live release and publication pending.** This report records read-only production discovery and isolated candidate verification. It does not claim that the new scheduler is installed or that the new audit documents have reached the live index.

Baseline repository: `Cursedpotential/propria` at `40e20801c94c9da9bd98cf291863c97739b91709`. Evidence recorded 2026-11-29 UTC. Exact candidate hashes, counts and test results are in [preflight-evidence.json](preflight-evidence.json). The operational procedure is [docstore-source-publication.md](../../../modules/Probata/probata/docs/runbooks/docstore-source-publication.md).

## What the runtime actually showed

The deployed Docstore uses **CocoIndex 1.1.0**, Python 3.13.18 and SurrealDB SDK 3.0.0-beta.11. It already satisfies the requested v1 major version. The separately advertised Docstore control-wrapper version is not the CocoIndex package version.

The running processes were the service supervisor, API and hosted MCP process. There was no persistent indexing process. The existing daily root cron entry referenced `/data/probata/bin/docstore-nightly.sh`, but that file had mode `0664` and was not executable. Its last successful log entries were November 11. The script's redeploy-and-index design also did not transfer current Git documentation into the current bind-mounted source tree.

The latest recorded run, `e38ca5a9b45041f7a2d1ee1c68b6fb45`, finished on November 28 with `preserve_existing=true`: ingestion was skipped and zero documents were newly indexed. Its source attribution was valid for the existing mirror: 1,305 expected and observed documents, zero missing, unexpected or hash-mismatched records. This established consistency with that mirror, not freshness against the current repository.

The repository Docstore pipeline is separate from optional custom Surreal-memory ingestion and native SurrealMemory. This change does not replace or repurpose those systems.

## Reviewed implementation

The existing scheduler entry point now fetches committed `main` through the already-authorized Docstore read-only deploy key and a bare object cache. No worktree, branch or second application is created. Git archives carry the exact commit and all seven declared physical roots. The source processor executes inside the existing Docstore container.

The publisher validates the archive commit, complete roots and source policy before constructing a complete manifest. It retains all existing mirror-only files by raw SHA-256, plans and applies through the existing governed API, then requests the ordinary full-source CocoIndex worker. It requests no source retraction, approval promotion or tracking rebuild. Changed originals are preserved by the existing source-sync quarantine mechanism.

A five-minute replacement of the existing cron entry provides ongoing committed-source polling. It does not redeploy or restart the application. Its schedule lock prevents overlap. Unchanged polling skips only after a verified prior publication, matching deployed input/config/metadata fingerprints, a currently completed worker, no pending enrichment, fresh attribution and two matching mirror snapshots. Failure creates a durable failed receipt and remains eligible for retry.

The metadata correction adds the shared CSV fingerprint to all six non-Probata memoized file processors and their actual mount callers. Their component identities and complete app declaration remain unchanged. A normal run therefore receives the persistent lifecycle metadata changes instead of relying only on body changes.

The source uploader and publisher share a 2 MiB per-file limit. The 32 MiB aggregate, 5,000-file manifest and 40 MiB HTTP bounds remain in place. This supports the currently authorized `docs/OWNER-STATEMENTS.md` source, which is 1,206,359 bytes, while unchanged larger historical sources can remain retained by hash.

## Source and historical policy

The global registry `blocked_patterns` are explicitly scoped to repository publication. The Git archive selector enforces them. Runtime admission continues to use project exclusions and the existing historical exclusion policy. This preserves the owner's earlier authorization for private compact summaries to remain in Docstore.

The read-only inventory found 24 currently admitted compact summaries affected by those global publication blocks: 12 private mirror-only top-level summaries and 12 previously committed Probata summaries. All remain retained and runtime-admitted. Their outdated guidance is superseded through the separately reviewed persistent mapping CSV. No global runtime exclusion or historical retraction is introduced.

Both Git copies of the October 14 UI audit handoff are preserved. The existing indexed `propria/planning/workbench-rebuild-20261018/evidence/handoff.md` remains canonical; only the new duplicate Probata path `reviews/10-23/outputs/handoff.md` is excluded. Both originals have Git blob `38fef1ed23f3530d72b2f63f66a38a3178d5f152` and body SHA-256 `4d2f23e2b77e0b328f4933e8efa2b7424a5a27e5a404de51de6c7a77fb78a25e`.

Historical retention was inspected at the real write boundary. A newly named CocoIndex retirement preserves a document body, but can still delete associated chunks and edges. Already-retracted document/chunk/edge targets are preserved. Therefore a separately authorized future exclusion must first use the existing guarded status-only retirement and verify before/after identities and hashes if full historical chunk preservation is required. This publication requests no such retirement.

## Exact prospective source plan

The exact `40e20801` seven-root archive was 177,285,120 bytes. The isolated plan used the actual `source_sync.operation("plan")` validator against a read-only production mirror hash snapshot, with the reviewed alias exclusion applied explicitly in memory. The committed baseline registry was not falsely represented as already containing that change.

| Measure | Count |
|---|---:|
| Existing mirror Markdown files | 1,918 |
| Selected committed Markdown files | 1,556 |
| Complete incoming mirror files | 2,210 |
| Runtime-admitted index sources | 1,597 |
| Changed sources | 416 |
| New sources within that changed set | 292 |
| Changed UTF-8 bytes | 8,764,703 |
| Retained mirror-only files | 654 |
| Retained mirror-only files admitted at runtime | 41 |
| Retained mirror-only files excluded at runtime | 613 |
| Publication-blocked compact summaries still admitted at runtime | 24 |
| Requested source retractions | 0 |
| Remaining normalized-body collisions among selected committed sources | 0 |

Plan ID: `4101960109b26c5ad8ffa6fdc72ce5357fbad062906da7a64b5302276f5e70e5`.

The complete raw mirror digest and the eligible source-attribution digest measure different sets. Their counts and digests are separately recorded in the JSON. This prospective plan predates the final code, runbook and cleanup receipt commit; release must produce a fresh authoritative live plan for its exact new source commit.

## Verification

The isolated existing VPS devbox ran the six publisher tests together with the existing source-sync root and receipt suites: **80 passed in 5.65 seconds**. Python compilation passed for the changed publisher, source-sync and flow modules; Bash syntax passed for the scheduler. Every executed candidate file's SHA-256 matched the frozen local candidate bytes.

The checks cover incomplete roots, wrong archive commit, complete exact-plan application, changed-original preservation, retained mirror-only sources, failed-worker receipts, current-worker/pending/config skip guards, exact 2 MiB and one-byte-overflow boundaries, the unchanged 32 MiB aggregate bound, and a blocked Git summary that cannot overwrite its authorized mirror-only original. The source-plan/apply tests use the actual implementation in isolated directories. Worker replies are controlled test fixtures; no production index was called by those tests.

The metadata input binding passed compilation and independent source review. Actual metadata-only lifecycle propagation to the live document and chunk rows remains a release acceptance check.

## Enrichment and remaining live checks

The three pre-existing pending enrichment paths all have remote-LLM enrichment records whose content hashes exactly match their current document hashes. Their records date to September 26/28 and November 12. The existing ordinary worker skips matching enrichment and clears the stale journal after successful completion; it needs no new provider call for those three unchanged bodies.

New or changed content can still require remote enrichment. Publication must not be marked fully verified while that work is pending or failed. The unchanged skip gate intentionally rejects such a state.

The root release owner must deploy the committed image, reconcile the staged registry atomically, make and apply the fresh exact source plan, run the ordinary complete worker and read back selected new documents/chunks and historical lifecycle states. The single cron entry then needs an observed invocation and a verified unchanged skip. The worker can materialize excluded ADR projection files; any resulting final mirror drift fails safely and requires explicit inspection rather than a silent exception.

No live source apply, indexing, deployment, cron installation, service restart or lifecycle mutation was performed as part of this preflight.

