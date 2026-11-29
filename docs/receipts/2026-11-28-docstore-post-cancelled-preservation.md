# Docstore preservation after cancelled ingestion — November 28, 2026 (Eastern)

**Partial readback; not completed ingestion or publication acceptance.** The exact worker `b99430d56a4e45aca0ab253d8bafa1c9` was cancelled before these read-only checks and remained cancelled afterward. The primary capture completed at 2026-11-29T04:49:59.891416Z; the targeted clarification completed at 04:51:56.807511Z. This receipt records actual persisted state after interruption. It does not mark the full source index, the lifecycle cleanup or recurring publication complete.

The [complete metadata readback](2026-11-28-docstore-post-cancelled-preservation.json) retains the original check results and the later clarifications. It includes identities, hashes, byte counts and lifecycle metadata, without source bodies or chunk text. The [frozen cleanup manifest](2026-11-28-docstore-governance-cleanup.manifest.json) remains unchanged.

## Actual lifecycle application

| Measure | Observed after cancellation |
|---|---:|
| Target source documents present | 39 |
| Documents superseded | 30 |
| Documents still unverified | 9 |
| Documents whose every chunk is superseded | 24 |
| Documents with unfinished chunk lifecycle application | 15 |
| Current associated chunks | 3,373 |
| Superseded chunks | 2,452 |
| Unverified chunks | 572 |
| Active chunks | 349 |

The before-state contained 3,372 chunks. The one additional chunk belongs to the intentional DEBT source-content reconciliation. This is not an unexplained new source or a retraction.

### Nine documents still unverified

These source lifecycles remain unfinished. Unverified is included in the current working-guidance scope, so these nine cannot be declared retired from that scope. This receipt does not claim that a particular search query returned all nine.

| Canonical source | Current chunk statuses |
|---|---|
| `advocatio/docs/COMPACT-SUMMARY-2026-08-18.md` | 65 unverified |
| `advocatio/docs/COMPACT-SUMMARY-2026-08-19.md` | 52 unverified |
| `advocatio/docs/COMPACT-SUMMARY-2026-08-20.md` | 13 unverified |
| `advocatio/docs/COMPACT-SUMMARY-2026-08-21.md` | 189 unverified |
| `consignatio/Intake/docs/COMPACT-SUMMARY-2026-09-14.md` | 34 unverified |
| `consignatio/Intake/docs/COMPACT-SUMMARY-2026-09-17.md` | 42 unverified |
| `consignatio/docs/COMPACT-SUMMARY-2026-09-14.md` | 64 unverified |
| `propria/docs/decisions/2026-10-05-single-case-operating-flags.md` | 7 unverified |
| `propria/docs/decisions/2026-10-30-adr-0101-containers-packages-conversations.md` | 10 unverified |

### Six superseded documents with unfinished chunk metadata

The current-search parent-document guard is designed to exclude superseded parents even when individual chunk metadata lags. The mixed chunk state below still prevents a complete lifecycle-application claim.

| Canonical source | Current chunk statuses |
|---|---|
| `docs/COMPACT-SUMMARY-2026-09-14.md` | 32 unverified |
| `docs/COMPACT-SUMMARY/COMPACT-SUMMARY-2026-08-24.md` | 354 superseded, 64 unverified |
| `docs/PROJECT_CANON.md` | 29 active |
| `docs/awaiting-verification/summaries/COMPACT-SUMMARY-2026-08-12.md` | 64 active, 174 superseded |
| `docs/awaiting-verification/summaries/COMPACT-SUMMARY-2026-08-14.md` | 309 superseded, 64 active |
| `docs/reviews/2026-09-06-naming-and-rename-session-digest.md` | 319 superseded, 192 active |

## Source and text preservation

All 36 sources that were intended to keep their existing bodies retain their exact full-body hashes. Their 3,272 chunks retain the exact IDs and text digests captured before the run. Lifecycle changes are separate from text preservation.

All three intentionally reconciled document bodies match the expected committed Git text. Their prior source files were physically read at the exact retained backup locators recorded by source-apply generation `2551770e005749a680cc0e2385ccbb5c`; all three hashes match the frozen originals. That source application was verified even though its enclosing first publication remained failed.

| Intentional reconciliation | Before / after chunks | Chunk state after interruption |
|---|---:|---|
| `docs/DEBT.md` | 50 / 51 | New chunk-text digest; all 51 chunks superseded |
| `docs/MASTER-TODO-2026-08-18.md` | 21 / 21 | New chunk-text digest; all 21 chunks superseded |
| `docs/PROJECT_CANON.md` | 29 / 29 | Exact old chunk-text digest remains; all 29 chunks active |

**PROJECT_CANON is mixed-version partial output:** its document body matches the new Git source, while its chunks still have the exact prior identities and text. The normal indexing path did not finish this transition. No manual content or status repair was applied by these checks.

All 49 selected mirror files match the expected raw-byte hashes when resolved through the deployed staged registry. This includes all 24 unchanged compact-summary mirrors and the other ten mirror-only sources. The other ten indexed source bodies and their prior lifecycle statuses also remain unchanged.

### Prior 180 documents and 1,645 chunks

The fresh [before capture](2026-11-28-docstore-prior180-before.json), [after capture](2026-11-28-docstore-prior180-after-cancelled.json) and [exact comparison](2026-11-28-docstore-prior180-preservation-comparison.json) establish preservation of every captured identity, body/text hash, byte count and retracted status. All 180 documents and all 1,645 chunks passed, with no missing or changed captured record.

- Document identity/content digest before and after: `7697ded6fbd90e1b86913bb578f5c1c32a7ed22c337943bf399828c5c2af9974`.
- Chunk identity/text digest before and after: `24505d9e4f998b3720654ad976b7f2fb077036a703205ee0b2cf8a5e384312bd`.

This proves preservation for the exact captured retired records. It is not a whole-store assertion or a successful full-ingestion receipt.

## Verifier clarifications and remaining limits

The initial mirror checker incorrectly constructed five Propria paths with an extra `propria` directory. Its original missing-path results remain in the JSON. A bounded follow-up used the validated live registry and deployed `scope.ROOTS` mapping; all five files exist and all 49 mirror hashes match. Production was not altered to make the checks pass.

The four older opaque duplicate rows remain present with their exact original IDs, source paths, retracted statuses and stored `content_hash` values. Their bodies are present, but the independently computed present body hashes differ from those stored fields. The earlier capture recorded stored hashes rather than separate full-body hashes for these four. Therefore exact before/after body equality is **not proved** for those four rows; the discrepancy is not silently treated as a new change or as a passed preservation assertion. Their legacy hash semantics and historical body identity remain a separate verification issue. The complete readback records both values.

The cancelled ordinary run, nine unfinished document lifecycles, fifteen unfinished chunk sets, PROJECT_CANON mixed-version output and four-row body-hash limitation remain explicit. These findings do not cancel any retained owner requirement or approve the working specifications. No new provider request, pipeline run, database/schema write, source mutation, tracking reset or lifecycle repair was performed by this verification.
