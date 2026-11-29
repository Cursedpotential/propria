# Committed documentation publication

Status: working operational runbook. Publishing or indexing this runbook does not approve draft product specifications. Live completion is established by the exact deployment, publication and worker receipts, rather than by this document's presence.

## Ownership and source policy

The single Docstore application uses CocoIndex v1 and its existing durable tracking state. The existing `/data/probata/bin/docstore-nightly.sh` entry point publishes committed documentation; Coolify remains responsible for manually authorized application releases. A source poll neither deploys nor restarts the application.

The repository registry declares seven physical documentation roots. Publication translates those roots into the seven existing staged aliases and preserves their canonical document prefixes. The complete source manifest includes every current mirror file; files absent from Git are retained by exact raw SHA-256. The publisher requests no source retractions, approval promotions or tracking rebuild.

`blocked_patterns_scope: repository-publication` means the global `blocked_patterns` apply to files selected from Git. Runtime indexing continues to use each project's `included_patterns`, `excluded_patterns` and the existing historical exclusions. Previously authorized private compact summaries therefore remain on the mirror and in historical retrieval. Their outdated guidance is classified by the persistent mapping CSV as superseded. Do not treat absence from Git as withdrawal of the owner's private indexing authorization.

The exact duplicate `modules/Probata/probata/docs/reviews/10-23/outputs/handoff.md` is excluded from Probata indexing. The existing `docs/planning/workbench-rebuild-20261018/evidence/handoff.md` remains its canonical indexed evidence route. Both Git originals remain preserved; at commit `40e20801c94c9da9bd98cf291863c97739b91709` they have identical blob `38fef1ed23f3530d72b2f63f66a38a3178d5f152` and SHA-256 `4d2f23e2b77e0b328f4933e8efa2b7424a5a27e5a404de51de6c7a77fb78a25e`.

Images, mockups and diagrams stay preserved in Git with their Markdown links. This Markdown index does not invent image embeddings.

## One scheduler and one source cache

Use the existing read-only Docstore deploy key on the host. Never copy the private key into a container or print it. The bare cache is source-transfer storage, not another checkout or application:

```text
/data/probata/volumes/docstore-worker/git-source-cache.git
/data/probata/secrets/docstore-git/id_ed25519
```

The cache has the approved Propria origin, no working tree and no branch/tag refs. Fetch updates only `FETCH_HEAD`; `git archive` supplies exact committed objects and an embedded commit identity. SSH host verification remains enabled.

Install the committed script with mode `0755` at the existing entry point after preserving the prior script. Replace the existing root crontab line with this single entry:

```cron
*/5 * * * * DOCSTORE_GIT_REPOSITORY=/data/probata/volumes/docstore-worker/git-source-cache.git /data/probata/bin/docstore-nightly.sh
```

Do not leave the old daily entry alongside it. The host schedule lock prevents overlapping publications; the source API and worker retain their own lock. An already running worker is left alone and checked on the next poll.

## Release and initial publication

1. Commit and deploy the reviewed application files through the existing Coolify application. Confirm the running image contains the publisher, metadata fingerprint binding, source limits and intended retrieval defaults.
2. Translate the committed source registry into the existing staged layout atomically under the worker lock. Change physical source roots to the established aliases; preserve all seven project IDs and canonical prefixes.
3. Make a fresh complete source plan from the exact deployed/approved Git commit. Review the selected sources, complete incoming count, changed hashes, retained mirror-only files and zero retractions. A prospective scratch plan is not an authoritative live API plan.
4. Apply only that exact plan through `/sources/apply`. The existing API preserves prior changed bodies in its quarantine and verifies every incoming mirror hash before indexing.
5. Run the ordinary full-source CocoIndex worker with `full_reprocess=false`, `tracking_rebuild=false` and `retract_paths=[]`. This is the default publication path; a preserving run that skips ingestion does not prove new content or metadata reached the index.
6. Require the exact run to finish, source-to-index attribution to verify, the enrichment journal to be empty, and the final mirror/input fingerprints to remain unchanged. Read back selected new documents, their chunks and the superseded historical identities before declaring publication complete.
7. Install the single scheduler entry and observe its next invocation. Verify the same unchanged commit takes the verified skip path; a later committed source change must produce a new source plan and worker receipt.

The per-source uploaded Markdown limit is 2 MiB. The aggregate uploaded content limit stays 32 MiB, the complete manifest stays bounded to 5,000 files and the HTTP body cap stays 40 MiB. Unchanged larger historical sources may be retained by hash without re-uploading their bodies.

## Receipts, skipping and failure

The existing worker-state mount holds `nightly.log`, `source-sync.json`, run receipts and `publications/<id>.json` plus `publications/latest.json`. A publication receipt binds the source commit, selected Git hashes, complete source-plan digests, retained-only keys, deployed input fingerprint and exact worker run.

An unchanged poll skips only after the prior publication was verified, the deployed transform/metadata/config fingerprint still matches, the current worker is complete, pending enrichment is empty, current attribution verifies and two mirror snapshots agree. A failed publication never inherits an older success. Source or metadata changes, pending enrichment and failed/degraded workers require a fresh normal run. Nonzero failures remain in the durable log and receipt and are retried by the existing schedule.

An optional enrichment failure prevents a fully verified publication; it must be resolved or reported as a limitation. Do not weaken the gate merely to make a scheduled poll green. Historical stale journal entries whose enrichment content hash already matches are skipped by the existing worker and cleared on successful completion.

The worker may materialize excluded generated ADR Markdown. The final mirror guard intentionally fails if any mirror file changes unexpectedly during publication, including excluded generated files. Inspect and reconcile the exact change before retrying; do not exempt arbitrary drift.

## Historical retention

Recurring publication does not retract documents. Exact lifecycle changes belong in persistent source metadata or a separately reviewed named operation.

For a separately authorized source exclusion, a normal CocoIndex named retirement preserves a document body but may retire its chunks and edges. To preserve all historical text and edges, use the existing guarded status-only `cdc_verify.retire_unexpected_projection` operation under the sync lock before CocoIndex stops tracking those outputs. Verify the exact before/after document and chunk identities and hashes. The connector drops deletion requests for already-retracted document/chunk/edge targets. Do not assume a broad exclusion or `retract_paths` alone guarantees chunk preservation.

## Current and historical retrieval

Normal documentation search uses `current`: active, unverified and proposed documents remain visible, while explicit supersessions and retractions are excluded. Explicit `active` remains an exact lifecycle selection, and `all` includes retained history. The API, actual MCP operation schemas, categorized tools and terminal commands share this vocabulary. A flag is an independent advisory overlay; changing a flag does not change its source document's lifecycle.

Verify the installed CocoIndex package inside the running Python environment. The service image tag and control-wrapper version are different version domains. The [five-audit register](../../../../../docs/reviews/five-audit-status-20261128/README.md) records preserved reports and current graph/work-product requirements; final specification approval and complete implementation remain separate open work.

## Validation of this change

The publisher and source-sync changes were tested in an isolated task directory inside the existing VPS devbox: 80 tests passed, covering source limits, complete root guards, exact plan binding, retention, preserved originals, failure receipts, current-worker skip checks and blocked Git summaries retained from the mirror. Python compilation and Bash syntax checks passed. These checks do not replace the live deployment and publication receipts.

