# Exact-key B2 history recovery check

Byline: Codex / GPT-6 / 2026-10-07.

Status: completed read-only check; no replacements found within this scope.

- Workflow: `restoration-b2-history-20261007-run02`.
- Run: `01a11655-abda-7475-9b99-24affb01dcd1`.
- Two completed Temporal Activities: paginated history listing and exact-version body validation.
- Scope: the 60 unresolved original B2 keys in the completed `zero-repair-20261007-run06/repair_manifest.json`.
- All 60 exact-key listings completed. They contained 120 records: 60 upload payloads and 60 non-payload actions.
- All 60 unique upload payloads were read completely, with provider checksum verification: 29,424,988 bytes. Every payload was zero-filled. No usable historical payload was found.
- Source dates, discovery dates, and canonical survivor selection were not inferred from provider upload dates.

This does not establish unrecoverability across aliases, other buckets, local sources, archives, extracted units, or recycle-bin original-name mappings. Those remain part of the bulk recovery work.

Proof chain: `launch-receipt.json` pins the executed driver; `temporal_receipt.json` records terminal execution and source hash; `scope.json` pins the baseline manifest and exact provider versions; `validation.json` pins the scope digest and individual complete-body hashes and outcomes. Original receipts are retained on ovh-files at `/data/consignatio/restoration-audit-20261005/zero-repair-history-20261007-run02/`.

The predecessor run is retained separately. Its 60 listing failures came from the shared metadata helper rejecting the history API before any provider listing request. One narrow read-only API correction and one batch retry resolved that root cause. No originals, damaged versions, or catalog entries were changed by this check.
