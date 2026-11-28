# G23 — Correct future recovery destinations without breaking historical references

October 15, 2026. **Proposed resolution; not approved or implemented.** G22 core is accepted: retain validation results, versions and links, with access from Sources.

## Verified gap

Current main 52a46986da859d33d0d52df1d5a2883985db8eb0 still hard-codes lowercase recovery/library-sources for package preservation (E122) and its synthetic provider probe (E123). The October4 correction plan retained in current main identifies the existing Recovered domain (E127). That dated document is a review plan, not proof of physical relocation or current object counts.

Verification regenerates archive and receipt references using the same destination helper (E124). Ref generation and coordinate admission share the literal root (E125); catalog registration uses these helpers too (E126). Replacing the write constant alone can therefore reject historical refs or redirect retry destinations.

Severity P1 for future-write correctness. Current deployed writer version, actual invocation and affected object set remain unverified. No live provider probe, B2 listing, body read or application test was run.

## Proposed resolution

1. Correct only newly authorized preservation operations to the existing Recovered/library-sources destination, preserving the agreed suffix structure. Reconcile this bounded legacy preservation contract with shared placement ownership; do not add a competing mover or inventory.
2. Install exact historical-reference compatibility before changing writers. Preserve strict account/bucket/scope checks, provider versions, hashes, receipt bytes and catalog identities. Historical lowercase refs remain readable and verifiable through an explicitly bounded adapter.
3. Pin destination contract/version to the durable operation. Existing retries must use their recorded identity and reconcile provider outcomes before any further write. A configuration change must never silently copy the same source to a second root.
4. For incomplete legacy operations, show physical, verification and catalog states separately. Reuse verified retained bytes; stop uncertain further writes until a recovery action is explicitly resolved. Do not automatically continue writing beneath the wrong root or invent an unrecorded replacement operation.
5. Update preservation, independent verification, catalog registration and synthetic probe contracts coherently. Keep conditional create and versioned recovery guarantees distinct, with exact readback and no unsafe fallback. Synthetic probe objects remain operational test artifacts, not originals, evidence or case-corpus inventory.
6. Keep existing objects where they are during this repair. Preserve source identity, atomic ZIP/package boundaries, historical locations, versions and citations. Receipts remain as written; append later lineage instead of rewriting old claims.
7. Expose location discrepancies, exact retained refs, verification failures, conflicts and retry/recheck actions from Sources. A source must not look complete when only its copy succeeded. Ordinary processing never moves final sources or implies evidence promotion.

Go/Temporal continues to orchestrate bounded preservation and recovery Activities. Existing shared placement is the integration seam; exact adapter fields and owning implementation lane remain to reconcile. Query-only viewing remains an authorized read.

This corrects a specific existing recovery-preservation writer. It does not file all ordinary sources by recovery provenance or replace SourceCorpus categories. Recovery provenance remains catalog metadata under the accepted Case Vault rules.

## Separate historical relocation

Any physical correction of old lowercase objects is a separate proposal requiring current exact-version inventory, destination collision checks, independent SHA-256 readback and an affected-reference map. Historical October4 counts and provider SHA-1 listing cannot substitute for those checks.

A reviewed migration would preserve every original/version and full package membership, establish explicit old-to-new lineage, verify destination bytes before changing current catalog locators, and prove historical link compatibility. This discussion authorizes no migration, rename or deletion.

## Dependencies, acceptance and rollback

CS01/CS02 establish the agreed destination, identity and operation contract. CS09 coordinates preservation, catalog and reader changes. Compatible readers precede new writers; the frozen G01–G07 batch is not expanded by this plan.

AT45 retains cross-root compatibility. AT89 covers new authorized destination, old archive/receipt refs, conditional/versioned modes, collisions, partial placement, lost responses, destination changes during retry, synthetic-probe separation and Sources recovery visibility. All tests are planned, not run.

Rollback disables the new write path while retaining bounded reads of both historical and newly authorized destinations, exact versions and receipts. Do not restore new lowercase writes as a rollback shortcut. Do not remove retained artifacts or substitute latest-object reads for pinned originals.

Related-update retrieval for the exact correction document returned no literal matches. The supported cross-provider reconciliation adapter was unavailable. Immutable source evidence and current owner decisions were reviewed; complete external history coverage remains unverified.

_Byline: Codex · GPT-6 · 2026-10-15. Proposed remediation; no automatic repair._
