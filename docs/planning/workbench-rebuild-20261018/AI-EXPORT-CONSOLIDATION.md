# AI conversations: one portable master, shared attachments and verified export retirement

Byline: Codex, 19 October 2026. Authority: the owner's 18 October 17:25 EDT clarification and 19 October request to retry the update, in chat `01a13a49-2627-7e40-809e-7d71d43177b6`. The owner's 19 October 19:18-19:22 EDT corrections now require an actual stored master, shared attachment objects, completeness verification, redundant-export quarantine, and a cross-format schema. Planning/template only: no source corpus was processed, merged, moved or deleted.

## Desired result

For AI chats, content completeness matters more than choosing an original. Create one complete durable master per logical conversation, assembled from every reliably matched export: native provider JSON, browser-plugin exports, Markdown, HTML and supported later formats. Add the turns, tool calls/results, attachments, generated works, metadata and branches that are missing. Show verified overlapping content once. Do not force a winner for an entire file when different copies contribute different things.

**Known original is optional, secondary source metadata for AI chats.** It is not a prerequisite or ranking override for consolidation, search, extraction or review. Keep the existing control for other source types. AI conversations and their derivatives remain context-only; combining exports does not normalize their bodies into PostgreSQL or make them evidence.

## The master is durable files, not database-only content

The [portable master schema and examples](schema/README.md) define a shared, extensible envelope for any supported platform, medium or format. The master consists of a manifest, structured JSON/JSONL content/relationship records, verification receipts and stable references to shared attachment objects, persisted through the existing B2/Case Vault object route. Databases serve projections and permitted catalog records; they are not the only copy. AI bodies stay outside PostgreSQL and human-SMS normalization.

Store each verified attachment byte sequence once in its access domain. Retain every occurrence's native name, role, locator and metadata. Same-name/different-byte files remain separate. Source PDFs, recordings and images stay as binary assets; extracted text never substitutes for their bytes. New generations reference unchanged immutable components rather than creating complete duplicate attachments. An optional download ZIP is assembled on demand, not maintained alongside permanent duplicate HTML/Markdown/JSON renderings. Reuse bounded preview caches.

The common core covers identity, actors and separate ownership roles, ordered content, exact/relative/unknown times, native locators, attachments, relationships, review marks and provenance. Typed profiles retain branches, email headers, tool payloads, page/region/media offsets and structured records. Unknown/native fields survive in namespaced extensions or retained payloads. This is a portable interchange contract, not a universal relational normalization or a new global graph taxonomy.

## Verify completeness, then quarantine redundant exports

1. Independently inventory **every** input package member, conversation, turn/branch, field, tool call/result, attachment byte object, created work, sidecar and unresolved component before composition. A ZIP may contain unrelated conversations and shared assets.
2. Verify every input component's exact master destination, including native metadata and differing variants. Compare actual content and structure. Equal counts, matching hashes, or a successful parser exit cannot alone prove semantic completeness. Missing/truncated/unknown unique information blocks retirement of its contributing export.
3. Verify shared-asset closure, native-source mappings, prior-generation references, notes/marks and graph/timeline/Surreal selections. Preserve references pinned to prior versions and avoid falsely claiming independent corroboration from duplicate exports.
4. **Cold-reopen the conversation using only the master and its assets**, without original exports or live databases. Confirm all supported content, branches, files, metadata and source-contribution references are usable. Projection rebuildability is a separate receipt from rerunning extraction.
5. Once independent coverage and cold-reopen receipts pass, the existing Go/Temporal route can designate only fully covered redundant **AI export containers** for reversible quarantine. Check the whole package and all dependents before moving a ZIP, not just one represented chat. Quarantine must be idempotent, recoverable and report exact before/after locators. No repeated full archive copies as a substitute for a verified move/designation.
6. Quarantine retains the bytes until the owner permanently deletes them. Use the owning `to_be_deleted` contract; when an object-store move would imply deletion or unsafe relocation, use an explicit reversible catalog designation and preserve the object. No permanent deletion is performed by the agent. After owner deletion, receipts/hashes remain, but exact original-wrapper bytes may no longer be recoverable; never silently call the master the original export.

Track active, quarantined and temporary/cache bytes separately. **Quarantine does not free physical storage.** Physical savings follow only actual owner removal of redundant bytes; the active working set and unnecessary ongoing duplicates can shrink earlier. Do not embed whole redundant exports inside the master and claim that their storage was eliminated.

The master can be corrected or split while preserving retained content, historical contribution mappings and annotations. This cannot promise byte-for-byte reconstruction of an export wrapper after the owner permanently deletes it. A shared schema does not authorize retiring ordinary documents, recordings, images, evidence originals or unrelated source packages. This task performs no corpus consolidation or quarantine.

## Implementation and acceptance

R1 includes complementary-copy handling in the AI-first slice; R2 supplies bulk comparison/reconciliation; R4/R5 preserve timeline/graph/Surreal references; R6 validates recovery and coverage. Reuse current source/reader contracts and the existing [G16 fidelity contract](../probata-remediation-01a1293c-20261011/G16-GEMINI-TURN-BOUNDARIES.md) and [G19 version/rebuild contract](../probata-remediation-01a1293c-20261011/G19-PORTABLE-ARTIFACTS-AND-REBUILD.md) rather than reducing native content to a flattened transcript. These are related design sources, not proof of a deployed multi-export merger.

- **A45:** Native JSON plus browser Markdown/HTML and a later export yield one complete conversation containing the union of missing turns, tool calls/results, attachments and created works, with exact component support.
- **A46:** Confirmed overlapping components are displayed/processed once; repeated text, unrelated similar conversations, different accounts, separate event retellings and same-name/different-byte assets remain distinct.
- **A47:** Conflicting content, branches, edits, uncertain roles/times, truncated passages and unresolved attachments remain reviewable without guessed joins or silent replacement.
- **A48:** Reimport adds nothing; a richer copy adds only its delta and necessary dependent context. Interrupted/partial processing resumes without duplicates or a false completeness claim.
- **A49:** Stable links and marks reopen correctly; composition correction/split preserves annotation history, invalidates affected outputs and does not silently widen a selected Surreal set.
- **A50:** AI intake/search needs no Known original decision. Consolidation stays context-only; composition corrections preserve available content and annotations, and source availability is honest. Quarantine follows the new A51-A54 contract; no permanent deletion or custody action occurs.
- **A51:** One portable master generation cold-opens independently of original exports and databases; permitted catalog/search projections can be rebuilt from its exact files and assets.
- **A52:** Verified identical attachment bytes have one durable object with all occurrence metadata; new generations reuse unchanged assets and no permanent duplicate renderings/archives are created.
- **A53:** Independent source inventory and semantic coverage catch missing turns, branches, fields, tools, assets and sidecars; unresolved unique content blocks retirement.
- **A54:** Whole-package and shared-reference checks precede reversible AI-export quarantine; retries recover safely, availability stays honest, active/quarantine/cache byte counts are separate, and only the owner permanently deletes.
- **A55:** The same versioned envelope transfers chat, human messages, documents, media and structured records, preserving native extensions, roles, uncertain time and exact locators; schema validity is distinct from completeness.

Required proof is an authorized controlled multi-format browser journey plus component coverage, composition, processing and index/readback receipts. This document does not claim implementation or live acceptance.
