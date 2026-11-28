# Docstore repair release — 2026-10-07

Byline: Codex / GPT-6 / 2026-10-07. This private coordination receipt records observed state; it does not establish successful deployment or document ingestion.

The public Propria repository received only the four frozen Docstore repair commits, integrated as `f5d299f2`, `659e06f4`, `c8d05b5d`, and `41a28a48`. The isolated code-only worktree is `_worktrees/docstore-release-20261007`, based on `7047d2cc6204843ab81189462179775b9d3172f0`. The ten changed paths contain runtime and focused tests. Exact source comparison against the tested repair branch `b5a8ce8a6696278661e564c62624a664e1432d34` and `git diff --check` passed. Original design documents, packet sections, owner steering and private source proofs were not included in this publication.

Worker-reported offline verification: control suite 332 passed / 3 skipped; combined ADR/source-sync suite 153 passed; portable client 46 passed. These overlapping suites are not live deployment or ingestion proof.

Coolify application `propria-docstore`, UUID `ywo2qvc5catoa79zgdur5o2j`, was observed healthy before release, using monorepo `/`, branch `main`, Compose `/modules/Probata/probata/deploy/docstore.yaml`, with auto-deploy disabled. The previous completed deployment was `1cafgick5bioqr22vmclwodo`, source commit `470485d76d1243a1d52546d6b67b70b05d0b70c9`; preserve this as the rollback reference rather than replacing stored data.

Manual deployment `lgtnunc0smde9o1ser02ae1s` was queued for the code-only release. Deployment completion, container health/image identity, exact deployed source hashes, bounded ADR selector response and emitted document-ID retrieval must be checked before authorizing selected source sync. The delivery chat owns the original two documents, packet selection, ADR-0100 generated projection, governed indexing, hash readback and CDC proof. No unnamed source retraction is authorized.

ADR-0100 was updated through the governed native API to accepted version 2 to record the owner's 18:11 EDT correction: existing Claude/Codex MCP/direct Tailnet access, no new human-login or analytical grant ceremony as an as-lived prerequisite. Generated projection path `docs/adr/generated/0100.md`, SHA256 `5f986905041fc25f3283c6eccb96573bbd1cdd23aded9a429bb970fcd07a5b0e`, remains unindexed at the update response. Independent bounded revision readback is pending the repaired live ADR reader.

## Live repair checks and superseding installation boundary

Coolify reported deployment `lgtnunc0smde9o1ser02ae1s` finished. A fresh hosted native ADR list with `payload.numbers=[100]` returned exactly one record, `adr:propria_0100`, accepted version 2; its decision matched the submitted correction after service whitespace normalization. This independently verifies the accepted correction and bounded reader. Container/image/source hashes are still separate checks.

The emitted document-ID parser accepted `docstore_document:126715dd061e307e5a825698701aa1b69f2d28fe2aff6a68b616938cbec254ef`, but the backend returned HTTP 502 `current revision linkage is invalid; no filesystem fallback`. Preserve this as a specific existing record-link integrity failure; do not bypass it with a filename or claim retrieval succeeded.

At 18:27 EDT the owner clarified that Propria is temporarily public for another agent's review; do not change repository visibility. Actual Docstore documents, private source mirrors, indexes, database state and credentials must remain outside GitHub and outside the code checkout. The existing Dockerfile copies all seven repository documentation roots into the image, which conflicts with this corrected installation boundary. A code-only image plus independently retained private server source mount is now required before syncing the supplied documents. Preserve all current source membership, hashes, canonical identities and runtime state before cutover; no deletion, unnamed retraction, history rewrite or source-index rebuild is authorized by this correction. The prior image/release remains the rollback baseline while the boundary repair is prepared.
