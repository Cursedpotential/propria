# G22 — Retain library-validation artifacts and preserve historical reads

October 15, 2026. **Core resolution approved by the owner; implementation remains open.** G21 core is accepted: retain the wiki home and links, with cleanup deferred unless blocking.

## Plain-English gap

Library validation saves its supporting snapshots and results in DerivedKnowledge/family-court/library-validation. The folder is not automatically a mistake. The risk is introducing another competing result family or changing the address without preserving older references.

## Verified current source

Main a07664db17d65de9c3284c7ba6d08abffde56693 was compared with remote main this turn. E118 pins the literal Compose destination and the separate, empty DERIVED_ROOTS_JSON configuration. E119 confirms Go reads the validation bucket/prefix from environment. The implementation is configurable, while this Compose entry is a literal; effective live overrides were not inspected.

E120 confirms hash-addressed versioned writes and exact provider-version, hash and byte-length readback. Read also checks the currently configured bucket/prefix. Therefore, changing only that setting can reject formerly valid saved references. Configurability alone does not provide historical compatibility.

E121 confirms the existing Go ToolkitLibraryValidationWorkflow uses bounded Temporal Activities. Existing artifact tests cover exact version, corrupt bytes, bounds and wrong prefix; they were inspected, not executed here. Current live artifacts, shared-store bindings, effective destination and phone/workdesk round-trip remain unverified.

## Accepted core resolution

1. Retain this existing collection and all saved artifact versions, snapshots, descriptors, signatures and review records. Keep final original sources fixed. Do not physically reorganize data merely to simplify folder names.
2. Treat validation results as a named artifact family within the existing DerivedKnowledge/catalog/output relationships. Reconcile portable JSON/JSONL record metadata with the agreed common envelope. No parallel inventory or universal content schema is needed.
3. Link each saved result to its exact source identity/version/hash and applicable claim/pinpoint, proposal/output generation, validator/configuration version and execution receipt. Preserve exact artifact provider version/hash/length and all original signed payload bytes. Metadata adapters may reference existing signed descriptors; rewriting a signed payload to fit a wrapper would invalidate its signature.
4. Reference retained HTML/PDF/binary snapshots from the JSON records. Do not force every retained byte into JSON or treat source snapshots as disposable temporary files. Historical fetched observations and later revalidation remain distinct.
5. Revalidation creates a new generation. Prior checks, review decisions and approved versions remain inspectable; approval does not automatically transfer to changed content. Storage success is distinct from validation, publication, adoption, canonical projection and evidence promotion.
6. Reuse the existing Go/Temporal validation lane. Sources opens the relevant retained result and its provenance through existing shared relationships, with status, recheck/revalidation and actionable errors. Workdesk/mobile retain their authorized shared record IDs and exact supporting refs; viewing is an authorized read.
7. Defer cosmetic path cleanup. If a future destination change becomes necessary, first reconcile exact catalog mappings and validation-reader ownership. Compatible bounded historical readers must precede changed writers. Retain the old scope for authorized reads; do not broaden access to arbitrary B2 prefixes.

## Ownership, dependency and release scope

Owner: toolkit validation and derived-record contract, coordinating with the existing Case Bible catalog owner. CS01 defines portable metadata; CS07 provides durable generation/readback integration. CS09 covers a proven configuration/reader blocker; cosmetic cleanup is later L02.

Severity P2 for this path issue. A demonstrated missing result, inaccessible history or incorrect binding may be a release blocker for that affected journey. The folder name alone does not block urgent Sources placement work.

The already reviewed Case Vault v1.2.2 permanent-home and lossless package rules remain unchanged. No new global gate, evidence promotion or expansion of frozen G01–G07 implementation is authorized.

## Acceptance and rollback safeguards

AT45 retains path compatibility; AT88 adds old/new approved-scope fixtures, exact-version reopening, integrity/signature failures, common metadata adapters, new-generation revalidation, lost-response reconciliation and rollback. Confirm Sources result access and authorized shared phone/workdesk records without creating duplicate authorities. Tests are planned, not run.

An authorized future route change requires effective runtime readback, an affected-reference map, compatible readers and rollback proof. Rollback restores the prior write configuration while retaining authorized historical reads, both generations, every original/version and receipts. Never roll back by deleting artifacts or replacing old refs with latest-object reads.

No B2 operations, schema/application changes, test execution, deployment, indexing or physical migration occurred here. Related-update retrieval returned no literal matches. The supported cross-provider reconciliation adapter was unavailable; complete history coverage remains unverified.

_Byline: Codex · GPT-6 · 2026-10-15. Core design accepted; no automatic repair._

## Owner approval — October 15, 2026

The owner accepts keeping validation results where they are, preserving old versions and links, and making them accessible from Sources. No implementation, physical migration or live operation is authorized by this design approval.
