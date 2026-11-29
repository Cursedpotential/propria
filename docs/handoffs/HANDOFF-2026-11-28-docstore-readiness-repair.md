# Handoff — Docstore container readiness and live Memory recall

## DEAD

The old Docker health check used the previous indexing run result as an availability check.

## PIVOTED

Docker now checks `/ready`, which reads one active indexed document from the live SurrealDB Docs store and returns HTTP 503 if it cannot. `/health` retains the existing indexing status contract and failed receipt.

## RULINGS

Find why Coolify marked standalone Docstore unhealthy, repair it, deploy it manually, and verify the actual probe and ContextForge Memory recall. Source reconciliation and publication remain governed by their existing scope.

## UNCOMMITTED

No release edits remain uncommitted. The shared workspace and existing index and receipts were preserved during the change.

## BLOCKED ON OWNER

None for the authorized readiness repair. The sources and indexed projection still differ. The currently missing and unexpected paths require the existing Docstore source-reconciliation workflow under [TASK-65](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-65).

## Finding

- The existing Docker command fetched `/health` and exited 1 because its JSON `ok` was false, despite HTTP 200 and API and store reporting up. The persisted run `ff9ddf41cc1640978ad592be7fd14877` timed out in the ingest stage after 43,206 seconds and the ingest child exited `-9`. The old job finished failing on November 14.
- Live search through ContextForge returned results before the repair. The read-only attribution check found 1,305 expected source documents, 1,484 observed indexed documents, 1 missing and 180 unexpected, with zero hash mismatches. Those counters were reproduced after deployment.

## Release and live acceptance

- [`a7a445d4c`](https://github.com/Cursedpotential/propria/commit/a7a445d4c9784c2c16a4f37216578f92bc634af5) adds the live index readiness endpoint, points the standalone Compose healthcheck at it, and updates the existing manifest assertion. It preserves `/health` and the source-attribution checks.
- Standalone application `ywo2qvc5catoa79zgdur5o2j` finished manual deploy `hz9lptksvxlvrjoi67wf1rbp` at that commit. The running API blob matched Git. The rendered Docker command targeted `/ready`, its latest probe exited 0 with zero failing streak, and `/ready` returned HTTP 200 with `ok: true` and `index: readable`. Docker reached `healthy` and Coolify reached `running:healthy`. Auto-deploy remains off.
- `/health` continued to show the same failed run. `/attribution` continued to show the mismatch. No indexing run or projection retraction was performed.
- The redeployed standalone listener and the authenticated [public ContextForge Docstore route](https://mcp.mitechconsult.com/docstore/mcp) independently recalled `memory:u9f6vnmi4zase2l0f31d` with its exact claim and [pinned source](https://github.com/Cursedpotential/propria/blob/b4b5bf80f709939a7ac4885477a781fda65d9548/modules/Probata/probata/deploy/docstore.yaml), using `propria/mcp-verification`.

Engram continuation `conv_xr2xK_2VbYKk5NzjNUZyn`.
