# G19 — Portable saved artifacts and rebuildable projections

October 15, 2026. **Core resolution accepted by the owner.** G18's recovery approach is accepted at design level. This document extends G14 durable review to retained chunk sets, extracted records, work products and downstream projections. It authorizes no implementation, live extraction, schema/provider mutation or deployment.

## Verified gap

Native Python stage bundles use file URIs tied to an exact source/run scratch directory (E25). Prepared bundles already contain native records, mapped topic chunks and original references (E72); extracted works also refer to local files (E29). The native Go opener reads prepared/original artifacts under its configured filesystem root and verifies exact original bytes (E92/E93).

Retaining B2 package members and a catalog receipt is useful, but does not itself implement a portable reader for those embedded local references. Current main 5bcca7c1656a2e921421bf8689ceee22d35e460e already has versioned B2Artifacts.Put/Read and exact-byte verification (E109). Reuse that transport/verification pattern; its library-validation scope and prefix do not become a global native artifact destination.

Baseline 059c8aa5f943f6c186658a12aad1bde5aeb6169f and native 9fe9f8b31af94242dd04aff8d745e04a5b169039 remain separate inspected sources. Current remote main/native heads were rechecked. No clean-worker native reopening or full projection rebuild was run here.

**Severity P1.** Owner: durable/native artifact readers, DuckDB extraction and typed projection adapters. CS07 owns the portable result seam; CS01/CS02/CS05 reconcile source, version and native lifecycle contracts. G14 supplies trusted review opening; G18 supplies interrupted-operation recovery.

## Proposed durable result

Retain complete versioned chunk sets, extracted records, work products and applicable review/provenance artifacts. Source-local derivatives remain companions to unchanged originals; durable analytical JSON/JSONL uses the agreed DerivedKnowledge envelope with dataset/task-specific payloads. Preserve native package_members and producer-supplied derived files.

Use the existing Case Bible catalog and G12 source/output relationships. An exact generation manifest identifies required artifacts, provider locations/versions, hashes/lengths, schema/producer/profile versions and source/member/span links. Exact fields and typed adapters remain to reconcile; no parallel inventory or universal message schema is introduced.

A local cache is optional acceleration, never the only usable copy after durable completion is reported. Persist/read back required artifacts and register their relationships before reporting that generation complete. Search, retention, source verification, review readiness and each projection remain independent facts.

## Two different operations

**Reopen the saved result:** read exact retained bytes and original-version references. Preserve chunk IDs, candidate digests, revisions and decisions. No model rerun is required merely to view the same saved result on a different worker.

**Run extraction again:** use an explicitly selected extraction/model/configuration version and create a new generation. Preserve the previous result and its reviews. A changed result cannot appear under the old candidate identity or inherit its approval.

Use trusted durable readers to resolve embedded original and artifact references. Verified historical aliases may connect old file references to identical retained content; do not rewrite old payload bytes or silently substitute the latest source. If an exact version is missing, report the missing proof rather than fabricate an equivalent original.

Source verification may read the exact retained original again. G19 removes dependence on the old worker and unnecessary recopy; it does not prohibit original-byte checks. This corrects earlier overly broad CS07 wording about not reading the original again.

## Rebuild requested projections

Weaviate, SurrealDB, Neo4j and selective PostgreSQL tables consume the appropriate retained data under their existing contracts. Rebuild each requested projection from eligible exact generations, preserving applicable case scope, review decisions and projection versions. Do not treat one successful store rebuild as proof that every store is current.

Raw AI content can still reach Weaviate without canonical case normalization or a universal PostgreSQL hop. Flexible dataset/task extraction remains intact. Search rebuild, analytical graph publication, canonical promotion, legal adoption and formal evidence are separate actions and states.

An index or projection may use a changed mapping/profile version while retaining the original extraction generation. Record that distinction and independently read back its outcome. A content-changing extraction is a new generation, not merely an index refresh.

## Sources and recovery

Sources exposes saved generations and their available previews, including chunks and original supporting passages. The owner can reopen a retained result, inspect missing artifacts, add context and access the appropriate exact-operation repair or re-extraction action. Keep technical receipts/version pins in the existing details drawer.

A readable retained output with unavailable source proof must show that distinction. Missing/corrupt artifacts, unsupported versions and unresolved legacy references stay actionable; do not replace them with empty successful views. Ordinary independently verified search remains available where its own dependencies work.

Go owns retention, recovery, re-extraction and requested rebuild sequencing through bounded Temporal Activities. Ordinary viewing remains an authorized read. Reuse completed exact steps and reconcile lost responses before repeated writes, following accepted G18.

## Acceptance, migration and rollback

AT36 validates the envelope/payload and complete provenance round-trip. AT76 reopens actual native review on another authorized worker. AT84 distinguishes cold exact restoration, changed extraction and per-store projection rebuild, with missing/tampered references and historical decisions.

Compatible readers precede new writers. Preserve old URI/payload contracts, source/member identities, parser/model versions and Temporal histories. Any historical backfill needs a separately authorized dry-run inventory and exact old-to-durable mappings.

Rollback disables the affected new writer or projection mapping while preserving old/new readable generations, original bytes and review history. Do not delete derived results or relocate original packages. G01–G07 frozen development files remain unchanged.

All acceptance cases remain planned. This proposal does not resume other paused chats or Context_Files. G19-VERIFICATION.json records exact source pins, current sibling evidence and verification limits.

## Evidence

[Current exact-version artifact writer/readback](https://github.com/Cursedpotential/propria/blob/5bcca7c1656a2e921421bf8689ceee22d35e460e/modules/Probata/probata/modules/engine/extraction/libraryvalidation/artifacts.go#L15-L86) — E109. Existing native references and chunks are E25/E29/E72; trusted original checks are E92/E93. SOURCE-EVIDENCE.json provides all immutable code pins.

_Byline: Codex · GPT-6 · 2026-10-15. Source-traced proposal; no repair dispatched._

## Owner acceptance — 2026-10-15

The owner explicitly approved keeping saved results and approvals intact, making them available from Sources, and treating re-extraction as a new version. Implementation/live acceptance remains open. No repair dispatch or frozen-batch expansion.
