# Workbench rebuild — implementation tracker

Byline: ChatGPT, 2026-10-17; updated 2026-10-18. Scope: the owner's approved operator-experience rebuild, not a backend replacement.

## Current accounting

The full rebuild is **not complete**. PR #15 was an incremental enhancement, not completion of the approved redesign. The default/expanded/mobile workspace screenshots are explicitly synthetic interaction references; they are not integrated product pages or production acceptance.

The implementation branch is `codex/workbench-unit-workspace-20261017` in [PR #17](https://github.com/Cursedpotential/propria/pull/17), based on Workbench revision `7eb2981bfb72b2f1341c56aad14a4d6052878769`. The main branch has independent changes; do not replace it with the deployed branch or discard concurrent work. The unrelated knowledge-reconciler PR #16 is not part of this slice.

**Latest code checkpoint: `777bfa17ef8cf4413ee8dee8b81afaf15a18e77b` (2026-10-18).** Original-folder browsing, unimported file visibility, raw-lineage attachment resolution, inline SBV media and a unit-wide Media & files representation are implemented and passed their new synthetic checks. The previous statement that the branch supplies only attachment counts is superseded. This is still **not** a verified live inventory or playback test of the owner's export. See [the source and CI receipt](../reviews/2026-10-18-workbench-unit-original-media.md).

The earlier attempted Codex helper stopped before coding; changes were implemented directly. During the October 18 continuation the desktop connection did not respond, so repository writes and CI used the GitHub connection. The earlier desktop worktree may be behind the remote branch; inspect its status and concurrent edits before updating. No unattended coding worker is active or promised.

## Work packages still required

An item is not complete merely because its backend exists, its screen compiles, a mockup looks right, or a deployment is healthy. A connected operator journey is required. These are implementation tasks from the approved conversation, not new approval requests or estimates.

| ID | Work package | Current work / remaining work | User-visible completion test |
|---|---|---|---|
| WB-01 | Application flow and common selection | Selected-source inspection is recomposed in this branch. Source/member/record, representation, text filter and original-folder selection survive route changes. The broader shell, navigation, category-oriented discovery, complete reading-position restoration, mobile and accessibility work remains. | Find a unit, inspect it, change representation, return and reopen without losing context. No global-search panel dominates opened content. |
| WB-02 | Organized library | Prior source filters are usable building blocks. Broader categories (human messaging, AI chats, contacts, documents, geo, media, work products, unclassified), ownership and version facets, source-family grouping and saved views remain. | Find material by meaning and category without sorting through unrelated raw filenames. |
| WB-03 | Complete units, directories and package links | Registered Facebook JSON siblings share one qualified conversation-directory view. NEW: the original-source adapter browses actual objects and nested folders, including unimported files, and shows saved ancestor unit marks without redefining the normalized scope. Native/catalog identity, permanent manifest membership, archive members, relocated-source aliases, missing-part accounting and arbitrary/nested atomic-unit editing remain. | Open message_7.json and see every known part and associated file, including not-yet-imported members. Any directory at any depth can be an atomic unit; nested membership survives. |
| WB-04 | SBV messaging and attachment reader | Existing SBV message bubbles now receive raw-lineage original attachments. NEW: inline image expansion, audio/video controls, original document links, full attachment metadata, a generation-scoped gallery and distinct missing/unresolved/provider-error states. Actual export playback, lost reference recovery, complete Facebook donor adaptation and platform-specific replies/reactions/edits/calls remain. | Read across part boundaries, open each attachment, distinguish missing bytes from an unresolved/unimported reference, and trace every item to its source. |
| WB-05 | PostgreSQL normalization inspection | This branch supplies actual normalized-record readback, full selected-record payload and latest-per-source generation inventory. Attachment references now retain normalization-to-raw lineage. Original-to-normalized field comparison, raw/member coverage, losses/skips and correctness validation remain. | Compare a source field to its stored PG value and account for all members without mistaking equal counts or a success receipt for correct normalization. |
| WB-06 | Expandable editable inspector and identities | Compact card plus expanded PG/detail panel reuse existing metadata/context review/foreshadowing and identifier tools. First-/third-party correction, scoped participant/contact/alias/entity reassignment, custom metadata, bulk edits and downstream refresh indication still need full in-place integration. Existing global-alias edits must not masquerade as one-message corrections. | Change the right association at the chosen scope, save, reload, verify persistence, and leave unrelated sources unchanged. |
| WB-07 | Lineage reconciliation | Retained source versions and raw attachment occurrences are accessible. Cross-file original/derived families, old agent/script work, repeat imports, historical extraction comparisons, projection generations, preferred versions and uncertain/orphaned links remain. | Identify several derivatives of one original and resolve their relationships without deleting originals or collapsing independent occurrences. |
| WB-08 | Processing controls, profiles and Tool Runner | Existing extraction selectors/results are reused per native conversation. Version-pinned whole-unit actions, approved type/schema profiles, known-schema matching, mapping/transformation previews, repair/retry, and contextual integration of the independent Tool Runner remain. | See what can be extracted and what has been extracted; run the chosen existing tool on the displayed scope and inspect the actual resulting artifacts. |
| WB-09 | Chunk and Weaviate inspection | Dedicated source-aligned chunk browser and indexed-object inspector remain. Use the agreed RAGFlow/Retab/Extend and Weavit/turbopuffer donors as appropriate, without adopting a replacement vector database. | Open a full chunk, inspect boundaries/overlap/generation, highlight source messages and confirm its actual indexed representation. |
| WB-10 | Advanced search and scope | This branch adds literal whole-unit PG search before pagination. Complete global federation across existing index/Super Index, Weaviate keyword/vector/hybrid, structured/metadata, media and graph retrieval remains, with actual supported filters and coverage. Original-file browsing and the attachment gallery explicitly do not inherit the message-text search. | Search Case Vault, imported content or both; retain provenance, facet scope, versions and partial-source failures. Within-unit search does not require Super Index. |
| WB-11 | AI-chat context lane | Keep existing parsers and direct-Weaviate context ingestion. Complete roles/branches/tool-output/source-package viewing, searchable readback, generation/chunk visibility and recovery of historical imports remain. | Import and retrieve a complete AI chat as context, without routing it through human-message normalization or evidence promotion. |
| WB-12 | Entities, events, timeline and graph contributions | Existing extraction/context-review primitives are reused, but full association/correction and source-linked event/schedule/timeline contributions remain. Neo4j and SurrealDB require distinct actual destination readbacks; neither is replaced or silently populated by viewing. | Follow a message to its extracted entity/event and any genuine graph contribution, then back to the original. Save a correction with clear provenance and affected versions. |
| WB-13 | Other source-specific viewers | Documents/OCR (Retab/Extend), structured tables/databases, images/media (PhotoPrism/Immich/other agreed donors), audio/video/transcripts, geodata/maps, archives and unknown sources remain separate capability tracks. Original attachment playback is not completion of those specialized workspaces. Retab is not a global donor ranking. | Category selection opens the correct functional reader, with source-grounded outputs, attachments and full metadata instead of a generic JSON card. |
| WB-14 | Activity, integration and acceptance | Preserve Temporal/Go execution, actual attempts, errors, retries and outputs. Current code has full frontend CI and passing added API tests, but real SQL/provider/browser acceptance is still open. Complete route/state/accessibility tests, real package browser acceptance on VPS, API readback and release integration remain. | Run the actual user journey through the deployed revision, including persisted corrections and missing/partial states. CI, screenshots and container health alone do not close this row. |

## Immediate implementation order

The coherent release target remains **Library → complete source unit → SBV conversation/attachments → expandable record/identity inspector → extraction/chunks → readback**. WB-01 through WB-06 and the necessary parts of WB-07/WB-08 are connected work, not separate substitute demos. Unit membership and attachment resolution are first dependencies, because a polished reader on a partial or wrongly grouped source is still wrong.

The original-file and retained-attachment connections are now implemented. Next, verify their actual schema/grants, source locators and media streams against the selected package, finish native/catalog membership and alias/coverage gaps where the real data exposes them, and connect original-to-normalized comparison and scoped corrections. Do not restart parser development, substitute an unrelated donor, or declare live acceptance from the synthetic fixtures.

Parallel work can cover authoritative catalog/attachment adapters, the common workspace composition, scoped correction/identity contracts, and independent fixture/browser verification. Keep path ownership explicit. Do not spawn workers and leave their status unverified.

After the initial complete messaging path, reuse the same selection/inspection contracts for AI chats and the other category-specific viewers. Finish full search and lineage reconciliation through their existing owning stores; do not invent another index to avoid integration. The organized library and lineage reconciliation remain foundational to the first complete milestone.

## What this branch actually adds

- Read-only API routes under `/api/imported/sources/{source_id}/unit`, `/unit/messages` and `/unit/records/{record_id}`.
- Original-file routes under that unit: `files`, `file-preview`, `attachments`, and `records/{record_id}/attachments/{attachment_id}`. All use existing read adapters and do not initiate ingestion.
- Registered Facebook sibling grouping based on the **same exact qualified conversation directory and recorded format**. No grouping by person name, message body or basename across directories.
- Actual original-object/folder listing, provider pagination, exact import-registration links and saved atomic ancestry. This is separate from registered normalized-message coverage.
- Inventory of each exact source key's latest retained version and latest normalization generation. Older generations remain in source history; selecting the latest is a stated display policy, not an owner preference or correctness attestation.
- A chronological, cursor-paged message read across the selected generation set, with literal text filtering before pagination and explicit member/conversation narrowing. Cursor fingerprints prevent mixing changed scopes or generations. Unknown timestamps remain unknown.
- Retained attachments from the existing normalization-to-raw-record lineage, preserving raw occurrences, full URI/name/type fields and native metadata. Inline SBV rendering and a whole-unit/member gallery reuse the existing version-pinned original reader.
- Actual selected PG record fields, source/version/generation/ordinal and readback time, including a separately marked historical record when requested.
- A separate selected-unit page composition: member navigation, SBV-centered working content and a compact inspector expanding below. Global discovery/search is not mounted in this state. The Media & files representation preserves source/member/record and original-folder context.
- Existing context-review/foreshadowing, full file-metadata correction and identifier editing components are reused when a valid source operation exists. Missing operation links do not turn into fake saved edits.
- Existing native conversation extraction targets are resolved from the complete unit inventory, not just loaded message pages. Their outputs load on expansion. Existing extraction dispatch is NOT newly claimed to pin an entire unit to the displayed generation set.

### Deliberate limits, not completed features

Normalized conversation grouping still covers **registered imports**, not a complete permanent catalog unit. Unimported original JSON parts are now visible in file browsing but are not silently parsed into the normalized conversation. Full native manifest correlation, archive-contained members, relocated source aliases, arbitrary/nested owner-unit editing and reference recovery remain WB-03/WB-04.

Original preview uses a current provider HEAD and pins that version/ETag for the read. It is **not** proof that those bytes equal the historical ingestion source. Missing raw-lineage fields cannot be restored by displaying a media card. No live read of the owner's seven-part export or actual attachment playback has been performed in this implementation turn. The branch must not be represented as satisfying that acceptance scenario yet.

The selected normalized payload is real stored-data readback code, not a validation report. Raw-original comparison and parser/schema correctness are still WB-05. Some reused editors operate on an existing source operation or a global registry alias; local source/mention-specific correction needs WB-06 rather than relabeling those operations.

No new graph projections, embeddings, source processing jobs, schema changes, case-data mutations or production deployment were executed while developing this slice. Tests use synthetic records.

## Donor reuse accounting

Existing SBV viewing code is actually reused, now including the original-attachment slot alongside its unchanged derived-media path. The original media component reuses SBV's media-kind presentation and the Workbench's existing source reader instead of reinstating SBV's retired backend. RAGFlow layout influence and SBV ports are already documented in the Workbench's `THIRD_PARTY_NOTICES.md`. The other agreed donors remain capability-specific integration work; their names in this tracker are not claims that their code or UI is integrated.

## Perspective-correct annotation source of truth

[As-Lived, Hindsight, and Foreshadowing — owner-approved use case](https://github.com/Cursedpotential/propria/blob/68f369eb738ef3fe27966ef49a1173ea18047d68/modules/Probata/probata/docs/AS-LIVED-HINDSIGHT-USE-CASE.md) is the controlling explanation. Do not restart that design discussion, introduce routine ingestion blockers, or call the downstream walk complete because the reviewer can set a flag. Source messages remain eligible when knowable; later annotations must not leak through ranking, graph links, derived text or agent memory.

## Verification and handoff

Exact source paths, tests and readback limits are recorded in [the October 18 receipt](../reviews/2026-10-18-workbench-unit-original-media.md). Windows browser execution is prohibited; real browser checks belong on a VPS or in CI. Real database/package/attachment and deployed VPS browser acceptance remain outstanding until recorded against the exact release.

The historical 31 complaint families remain a required reconciliation input. This task tracker preserves the approved scope, but it does not claim a complete 31-row complaint audit or closure where the underlying ledger has not been independently recovered.

### Current CI receipt — 2026-10-18

Code head `777bfa17ef8cf4413ee8dee8b81afaf15a18e77b`, [Actions run 39099262781](https://github.com/Cursedpotential/propria/actions/runs/39099262781):

- TypeScript, ESLint, Vite and Storybook: passed. Existing React-refresh and large-bundle warnings remain.
- Browser-free frontend suite: **222 passed, 4 opt-in browser tests skipped, zero failures**.
- Full API suite: **970 passed, 2 skipped, 2 failed**. All 34 added attachment/original-file tests pass. The two inherited structure tests still report repo-to-service imports and oversized unrelated files; neither was suppressed.
- CI used Python 3.12 and Node 22. The tests use synthetic provider/PG responses. They establish code behavior and compilation, not production SQL compatibility, full export completeness or real playback.

### Historical local validation — 2026-10-17

At code head `7705a0b45262eb3501a7733de1c9c737bbe44e75`: TypeScript, lint, Vite and Storybook passed; browser-free suite **213 passed, 4 skipped**; API **936 passed, 2 skipped, 2 inherited failures**. All eight original selected-unit tests passed. Local runtime was Node 26 / Python 3.13, and no live SQL/package or browser journey was performed. These dated results remain history, not the current media-integration result.

Deep links preserve the selected record for exact PG inspection, but seeking the message stream to an unloaded/historical record and restoring its scroll position still require WB-01/WB-05. Do not treat record-inspector access as complete source-context navigation acceptance.
