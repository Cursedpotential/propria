# U10 bulk review checkpoint

Byline: Codex · GPT-6 · 2026-10-21. Implementation in progress, not deployed.

## Reservation

Branch `codex/wb-bulk-review-20261020`, verified origin/main
`7d9727a46b3ece1f3dbee31991f3942f636eb042` (remote and local agree).
Own new Workbench `api/app/{types,repo,service,runtime}/bulk_review.py`,
`api/tests/test_bulk_review.py`, `web/src/components/review/bulk-review-panel.tsx`,
`web/src/lib/bulk-review-client.ts`, their scoped specimens/tests and this handoff.
One additive router composition in owned `runtime/review_overlays.py`.
U18 donor files are dependency copies, unchanged; source receipts retained.
Do not edit U04/U02 business controllers or U01 shared execution registration.

## Verified existing seams and dependency request

The named legacy `source_metadata.correct_metadata` requires a subject digest,
rejects JSON null corrections and addresses preview files. Its Hindsight sibling
requires normalized human-message IDs. They cannot be the context-first AI path.

Preserved branch `codex/backend-package-review-20261012` at `5ccd35c25` provides
`postgres/source_package_review.go`, `source_package_review.sql` and
`runtimeapi/source_package_review.go`: native source-version metadata writes to
the SAME `context.source_metadata_correction` ledger, nullable legacy coordinates,
attributed replay and expected-revision checks, with JSON null support.
U10 composes its metadata operation via the existing native HTTP route. Parent
must reconcile/integrate that source and reviewed schema through its owner;
U10 neither applies production DDL nor copies candidate-commit machinery.
That branch has unrelated dirty proffer/worker changes; those remain untouched.

Source-level review is independently implementable. Passage/result mutation
needs U04/U09 authoritative locator/generation validation and is explicitly
unavailable until that adapter is supplied; no invented normalized AI IDs.
U01 owns durable multi-command scheduling. Each U10 command is independently
retryable; no context processing, extraction, transfer or evidence action starts.

## Preflight limits

Read current shared common/U10/owner-correction/full handoff and module-first
contracts; governed `document:n76j29ilvjllkr3dc14n` read successfully. Related-update
query returned partial coverage (ADR lookup unavailable). Built-in memory,
memsearch and injected CNF/.remember were consulted. Full independent Codex-week
and Claude transcript sweeps were not completed. Installed required thinking
skills were read; karpathy-guidelines was not found in the skill inventories.
