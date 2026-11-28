# G15 — Flexible AI search and dataset-specific extraction

Revised October 14, 2026, following the owner's direct correction. The October 11 exact-format proposal was unapproved and overconstrained the search architecture. Its bytes are preserved under history/2026-10-14. The owner's search/extraction boundary controls this revision; detailed adapters remain proposed.

## Corrected boundary

**Readable raw AI content may enter Weaviate without prior canonical case normalization.** Preserve the original at its permanent B2 home. Weaviate holds a traceable search representation; it does not replace the original or catalog.

Content from different datasets need not fit one universal message table before it becomes searchable. Provider labels and exact-format structural parsers are useful capabilities, not universal search admission requirements. Unknown provider structure must not block an independently supported content reader.

**DuckDB and suitable model assistance support dataset/task-specific extraction.** A model can propose extraction targets, mappings or queries; bounded processing performs the applicable reading, transformation and querying. The extraction profile and results remain versioned and verifiable.

A consistent provenance envelope surrounds a flexible payload. Keep source identity/version/hash, original locator or native pinpoint, passage/span mapping, dataset/task/profile and producer versions. Preserve unknown dates, IDs and roles as unknown. This does not introduce a universal source-body schema.

This is the owner's design direction, not a claim that all required application paths are already implemented. Raw AI direct Weaviate and selective PostgreSQL routing are corroborated by [the current product reference](../../PROPRIA-PRODUCT-AND-ARCHITECTURE.md).

## Intended operation

1. Find, inspect, mark independent/package boundary, classify and permanently place the selected original through the agreed catalog/placement service.
2. Faithfully read available content and create context-preserving search chunks with original passage mapping. Keep text, image and attachment coverage explicit.
3. Publish authorized content to Weaviate and read back searchable coverage independently of optional structured extraction or case enrollment.
4. Run selected dataset/task extraction through Go-orchestrated Temporal Activities, using DuckDB and suitable bounded model assistance.
5. Save durable versioned analytical JSON/JSONL under the coordinated DerivedKnowledge contract. Project applicable records by type and existing authorization; raw AI content has no mandatory PostgreSQL hop.

Extraction can use original files, source-linked prepared data and retrieval-selected passages as appropriate. A retrieval-limited result must state its scope. Exhaustive selected-dataset questions cannot treat vector top-k as proof that every relevant record was examined.

## What format handling still owes

**Faithful content reading remains necessary.** A generic reader may expose searchable text without interpreting native conversation branches or every attachment. Report that coverage instead of fabricating a complete structured conversation.

Track reading/indexing, native structure, analytical extraction, candidate review and projections separately. A structural parser outage blocks the operation that depends on it. A content-reader failure reports a specific unread portion; it must not masquerade as successful complete indexing.

For operations that use native roles, clocks, branches or JSON fields, verify the appropriate versioned adapter and source pointers. Preserve useful DuckDB mappings already present in newer main. Reuse existing sourceformat.Inspect/Admit and StructuredELTFormatForDeclaredFormat/StructuredELTTemplateForFormat; do not build another inventory.

G16 concerns the optional native Gemini turn splitter. Its full-line/inline disagreement must be fixed without forcing a normalized transcript or blocking independently verified raw search.

## Verified code and limits

Baseline B: 059c8aa5f943f6c186658a12aad1bde5aeb6169f. Native N: 9fe9f8b31af94242dd04aff8d745e04a5b169039. Restored R: f9b4bd6478b017162aba3d561c0bc311d0b07ff0. Main M2: 833ace8f99563ce7a628c40b0584c2ba765b4ef3. Main/native heads were rechecked on October 14.

- Native workflow/Python aliases differ from detector heading-Markdown IDs (E16,E28,E98,E99).
- Baseline/native BFF omits Gemini; restored UI/BFF adds Gemini Markdown (E21,E22,E100).
- Main already has native ChatGPT v2 and Claude v1 DuckDB mappings (E97), plus honest heading-Markdown index-only admission (E96).
- Recognition fixtures include attachment-only Claude exports (E101); baseline text extraction may still report no supported text fields (E98).
- Gemini span/retention tests exist, but mocked preparation and inspected source are not a current integrated release result (E102).

These findings justify capability and fidelity repair. They do not justify a universal provider parser gate. The current deployed AI search/extraction journey was not run or accepted in this planning turn.

## Sources experience

Sources shows available search and extraction actions with concise, actionable coverage facts. Keep detailed receipts and technical versions in the existing detail drawer. The owner can preview content, add context, correct an interpretation with history and retry the affected operation from this screen.

Unknown speaker attribution or a missing attachment extractor stays explicit. Search may be available while native structure or case-specific analysis is unresolved. Human correction does not silently modify original bytes or detected facts.

Retain the original package and category separately. Optional conversion produces a traceable versioned derivative if the owner chooses it. Existing source references, parser pins, old results and review decisions remain bound to their actual generations.

## Scoped work, acceptance and rollback

CS06 owns reader/routing/BFF consistency and G16's turn-boundary repair; CS04 owns search separation; CS08 owns typed analytical results. CS00/CS01/CS05 reconcile current integration, source contracts and durable native artifacts. G01–G07's frozen development batch remains unchanged.

AT18, AT79 and AT80 now distinguish readable search from optional native extraction. AT81 verifies dataset-specific profiles, flexible payloads and versioned provenance without universal normalization or PostgreSQL content ingest. AT16/AT82 cover Gemini source fidelity and recovery.

Introduce compatible readers before new result writers. Changed extraction produces a new generation; do not retarget old approvals. Rollback disables the affected new operation while preserving original bytes, catalog, searchable content, old results and Temporal histories.

Case/corpus search excludes Docstore and development material. Search, retention, classification, review, graph publication, canonical status, legal adoption and evidence promotion remain independent. Historical recovered instructions remain inert data.

**Plan only.** No implementation, deployment, B2/source mutation, schema migration, live processing, indexing job or evidence action is authorized by this document. Other paused chats and Context_Files remain paused.

_Byline: Codex · GPT-6 · 2026-10-14. Direct owner correction retained; detailed remediation remains proposed._
