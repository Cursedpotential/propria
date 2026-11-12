# AI conversations: combine complementary exports and remove duplicate presentation

Byline: Codex, 19 October 2026. Authority: the owner's 18 October 17:25 EDT clarification and 19 October request to retry the update, in chat `01a13a49-2627-7e40-809e-7d71d43177b6`. Planning only: no source corpus was processed, merged, moved or deleted.

## Desired result

For AI chats, content completeness matters more than choosing an original. Present one usable conversation assembled from every reliably matched export: native provider JSON, browser-plugin exports, Markdown, HTML and supported later formats. Add the turns, tool calls/results, attachments, generated works, metadata and branches that are missing. Show verified overlapping content once. Do not force a winner for an entire file when different copies contribute different things.

**Known original is optional, secondary source metadata for AI chats.** It is not a prerequisite or ranking override for consolidation, search, extraction or review. Keep the existing control for other source types. AI conversations and their derivatives remain context-only; combining exports does not normalize their bodies into PostgreSQL or make them evidence.

## What the owner sees

An incoming copy shows **Already included**, **Adds content**, **Has differences**, or **Possible match**, with a concise comparison: for example, “Adds 4 turns, 2 tool results and 1 attachment; 18 turns already included; 1 differing reply.” Counts must come from the actual comparison and distinguish retained bytes from unresolved attachment references.

The reader opens the **Combined conversation** by default, with its branches and complete files. **Export copies** opens the retained inputs and lets the owner see which copy supplied any passage or asset. Keep a stable conversation link, useful collection/search filters and bulk reconciliation. The ordinary path does not require manually declaring an original or approving every identical turn. Show uncertain matches or conflicting variants for focused review; raw readable search remains available while those issues are unresolved.

## Match, compare and combine

1. **Establish conversation identity.** Use provider/account scope and native conversation/turn IDs, branch/parent links and available origin metadata. Browser exports missing IDs use ordered turn/role/context anchors and explicit match evidence. Similar titles, timestamps, text or embeddings alone are not enough to merge conversations. Record match basis and confidence; leave ambiguous copies separate and reviewable. Separate chats retelling the same event are not duplicate exports.
2. **Inventory each component.** Preserve roles, exact content, turn order, alternate replies/edits, native times and uncertainty, tool-call IDs/arguments/results, attachments/asset references and actual bytes, created works, citations, formatting and supported metadata. A missing component in one export does not mean it was deleted. Unknown/truncated/unparsed content remains visible and source-linked.
3. **Build the complete view.** Reuse identical aligned components; add unique components and enrich incomplete representations. Choose the richest faithful representation per component, not by a universal JSON-over-Markdown rule or newest/largest-file rule. Record any display conversion and its native source locator. Never concatenate two overlapping transcript bodies or invent joins to obtain an apparently complete conversation.
4. **Retain differences.** Different text, metadata, timestamps, tool payloads, file bytes or reply branches remain attributable variants. A truncated preview may yield to an intact version when correspondence is established; unexplained differences remain visible. Preserve alternative replies as branches and genuine edits as revisions, rather than splicing them into a conversation that never occurred. A model may suggest alignment but cannot silently decide uncertain identity or rewrite content.
5. **Remove duplicate presentation and work.** Show one logical turn/asset where identical identity/content is established, while preserving all source occurrences that support it. Do not remove repeated messages at different positions, identical-looking replies on different branches, distinct tool calls, or same-name attachments with different contents. Collapse duplicate search hits and derived findings by established conversation/component identity; repeated exports are not independent corroboration.

## Incremental processing and existing tools

Extend the existing retained-source adapters, source/package catalog, versioned derived artifacts and review overlays. Go orchestrates bounded comparison, reconciliation and publication tools as separate Temporal Activities; reuse DuckDB where suitable, existing parser gaps, Chonkie and source-linked Weaviate publication. No competing ingestion service, universal human-message normalization or full-corpus reindex is introduced.

Use a versioned composition manifest that maps each combined component to exact source occurrence/version/native locators, comparison decisions and alternatives. Preserve the existing source home and atomic export/package membership. This is a proposed extension to existing contracts; current code must be checked for the correct writer before implementation.

A repeated unchanged import reports no new content and reuses valid extraction/index results. A complementary import processes only added/changed components and the bounded neighboring context needed for chunking or extraction. A changed composition creates a new version; unchanged component identity remains stable. Retain per-component coverage, failure receipts and idempotent resume so a timeout cannot duplicate turns, assets, graph edges or timeline members. If a dependency requires broader reprocessing, expose its exact scope instead of claiming a delta-only run.

Hindsight, notes, source marks and selected Surreal references remain pinned to their original subjects and versions. Map them to a combined view only through verified component correspondence; expose ambiguity rather than losing or copying annotations indiscriminately. New material is not silently appended to an already selected Surreal set. Invalidate affected extractions, timeline placements and graph projections visibly; preserve account conflicts and read back each updated destination independently.

## What “get rid of the dupes” means

Remove verified duplicates from the active reading, search and processing view. Retained source exports are the recovery basis, not extra copies the owner must read. The composition can be undone or split without losing source material or annotations.

Physical storage cleanup is a separate, receipt-backed operation after component coverage and retained-copy integrity are verified. Do not infer that a fully represented transcript makes its export ZIP, attachments or sidecars disposable. This planning task performs no cleanup. Under the repository rule, any later approved removal moves eligible files to the owning `to_be_deleted` area; only the owner permanently deletes them.

## Implementation and acceptance

R1 includes complementary-copy handling in the AI-first slice; R2 supplies bulk comparison/reconciliation; R4/R5 preserve timeline/graph/Surreal references; R6 validates recovery and coverage. Reuse current source/reader contracts and the existing [G16 fidelity contract](../probata-remediation-01a1293c-20261011/G16-GEMINI-TURN-BOUNDARIES.md) and [G19 version/rebuild contract](../probata-remediation-01a1293c-20261011/G19-PORTABLE-ARTIFACTS-AND-REBUILD.md) rather than reducing native content to a flattened transcript. These are related design sources, not proof of a deployed multi-export merger.

- **A45:** Native JSON plus browser Markdown/HTML and a later export yield one complete conversation containing the union of missing turns, tool calls/results, attachments and created works, with exact component support.
- **A46:** Confirmed overlapping components are displayed/processed once; repeated text, unrelated similar conversations, different accounts, separate event retellings and same-name/different-byte assets remain distinct.
- **A47:** Conflicting content, branches, edits, uncertain roles/times, truncated passages and unresolved attachments remain reviewable without guessed joins or silent replacement.
- **A48:** Reimport adds nothing; a richer copy adds only its delta and necessary dependent context. Interrupted/partial processing resumes without duplicates or a false completeness claim.
- **A49:** Stable links and marks reopen correctly; composition correction/split preserves annotation history, invalidates affected outputs and does not silently widen a selected Surreal set.
- **A50:** AI intake/search needs no Known original decision. Duplicate collapse remains reversible and context-only; retained packages stay intact and no physical deletion/custody action occurs.

Required proof is an authorized controlled multi-format browser journey plus component coverage, composition, processing and index/readback receipts. This document does not claim implementation or live acceptance.
