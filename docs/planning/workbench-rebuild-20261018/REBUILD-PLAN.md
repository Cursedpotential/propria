# Probata Workbench: concrete workflow rebuild plan

Byline: Codex, 18 October 2026. Owner: the current Workbench audit/rebuild-planning chat. Status: implementation-ready planning package; no application implementation, deployment, processing or case-data change was performed by this task.

This is the current plan for this lane. The [10:55-11:00 EDT owner correction](GRAPH-ROUTING-AND-HINDSIGHT.md) specifies broad Neo4j graphs, focused Surreal curation, the Hindsight revisit mark, Send to Surreal throughout review and automatic Timesketch timeline population, VIP conflict review and preserved relative time pointers. See [timeline population and conflicts](TIMELINE-POPULATION-AND-CONFLICTS.md). It replaces the sequencing and screen proposals in the October 15 plan, preserving that plan and its evidence in [evidence](evidence/Workbench-rebuild-and-repair-plan-2026-10-15.md). The October 14 browser audit and October 15 contact readbacks are dated observations, not a fresh October 18 live acceptance run. The current owner corrections govern conflicting historical wording. In particular, the October 18 09:48 EDT clarification retains the initial file hash and defers full custody until explicit owner approval after analysis, including for normalized data. See [the conversation and extraction reconciliation](EXTRACTION-GRAPH-AND-LIFECYCLE.md); the [October 17 architecture reconciliation](../../ARCHITECTURE-REFERENCE-RECONCILIATION-2026-10-17.md) remains background with that clarification applied.

The [11:34 EDT review-mark addition](ORIGINAL-AND-EVIDENCE-MARKS.md) adds **Known original** and **Evidence candidate**. These saved owner annotations support individual/bulk review and filtering without changing source classification or beginning custody.

The [AI export consolidation clarification](AI-EXPORT-CONSOLIDATION.md), requested 18 October and recorded 19 October, prioritizes completeness across native/provider/browser exports over selecting an original AI file. Create one complete durable master, store attachments once, preserve conflicts/branches and verify coverage before reversible AI-export quarantine, without blocking raw search. The owner added a [cross-platform schema template](schema/README.md) on 19 October; database projections are not the sole copy.

## Outcome and boundaries

Rebuild the user-facing workflow around a continuous collection and source package. Preserve the existing parsers, source catalog, original objects, viewers, correction writers, Go engine, Temporal workers and transfer machinery. A ground-up infrastructure reinstall would not repair the verified missing contact materialization or disconnected review experience.

The first delivered slice is **AI chats → readable/searchable context → complete extracted results → review/corrections → broad Neo4j graph projections and inspection → owner-selected Surreal analysis**. See the [October 18 graph-routing and Hindsight correction](GRAPH-ROUTING-AND-HINDSIGHT.md), which controls earlier contradictory wording in this package. It must also support using a clue found in an AI chat to search human messages and open the independent original result. Contacts and all other types then use the same collection/review shell with their own adapters. Do not make AI completion wait for the contact registry, human-message normalization, or the later temporal-analysis interface.

Owner requirements carried into every work package:

- AI conversations remain context, always. Their bodies/messages do not enter PostgreSQL or human-SMS normalization. Chunks, summaries, extracted claims and AI-created work retain that origin; copying them into a graph does not make them evidence or corroboration.
- Intake retains the **initial hash of the original file**, with its source/version and computation or existing-verification basis. Normalization of human data, extraction, review and analysis remain context processing. They do not invoke full custody, formal evidence hashing/sealing, packaging or admission. Full custody begins only after analysis and the owner's explicit approval of selected eligible material. AI chats remain ineligible. Do not interpret the initial file hash as custody completion, or demand approval merely to store/search context.
- Preserve native exports, original bytes, sidecars, attachments, branch relationships, source occurrences and permanent homes. A package is not reduced to its principal text file.
- The existing Go engine invokes tools as individual Temporal Activities. Temporal owns durable run state and recovery. n8n supplies useful integrations and visual composition under that execution contract.
- Review covers all extracted artifact families, including created documents and works; it is not limited to conversations or entities. Events, schedule mentions and time-linked interactions populate the context timeline automatically; people/entities link to them and the broad graph. Manual event addition supplements this output.
- Conflicting accounts and dates are first-release priorities. Preserve distinct recollections and source families, show an accessible Conflicts comparison, retain alternatives and relative-time edges/anchors, and record reversible working resolutions without false precision or implicit evidence approval.
- First-party and third-party devices, source/account owners, address-book owners, providers and communication participants are distinct concepts.
- Bulk intake, selection, review and corrections are first-class capabilities. Ordinary viewing/search remains a read, not a job submission.
- Keep the horizon/cutoff and with/without-hindsight query-filter controls and their loading dependencies in the later analysis workspace (no walks; owner rule 2026-11-15). Include the owner's quick **Hindsight** checkbox here: mark for return, optional note, marked-only filter, bulk mark/clear and stable source/passage navigation. Retrospective annotations stay separate from originals and later perspective-correct retrieval.
- Keep Docstore/development search separate from the case/context corpus. Neo4j/DozerDB is part of the extraction/graph workflow: retain the Semantica and SAT-RAG projection lanes and their independent versions/receipts. Intake, legal-library and Docstore stores retain their own ownership; do not use those stores as substitute case-graph sinks.

## Verified problems that drive the work

| Finding | Actual observation and impact | Priority and disposition |
|---|---|---|
| Completed import cannot reliably open | Activity's completed import path produced HTTP 409 for a missing mode receipt; a different Read route worked. A user cannot trust completion or find the result. | P1; reconcile result access with actual receipts, never manufacture a receipt. |
| Repeated message display | Repeated bodies appeared with distinct original record IDs. Source/version/generation cause was not established. | P1; trace occurrences and generations before changing presentation. No content-based deletion. |
| Analysis surface fails | `/api/analysis/projections` returned 404; retry did not repair it. | P1; capability/API reconciliation and independent graph read surface. |
| Contact mapping never materialized | A real retained card and parsed candidate agree; the traced completed run was `dry_run:true` and rolled back. Registry association was absent. | P1; preserve parser, expose candidates/held state, resolve the existing application dependency and verify eventual saved mappings. |
| Ambiguous identity form | “Who is …?” asks for a Name with no source-owner/address-book/participant distinction and no parsed-contact suggestion. | P1; explicit role-specific questions and an affected-record preview. |
| Content loses the screen | Original preview buried; 390px viewport retains unusable desktop panes. | P1; content-first review and a single-pane phone flow. |
| Bulk and package work is fragmented | Existing batch and package components have different scopes and contracts; inspected corrections and header views do not establish complete bulk review. | P1; shared selection manifest and typed adapters over existing writers. |
| Terminology and counts mislead | Dry-run “created” counts were simulated; unknown-number breakdowns showed fabricated zero values; unrelated controls appear for ordinary files. | P1/P2; truthful states, meaningful labels and source-specific controls. |

The original [audit](evidence/Probata-live-browser-audit-2026-10-14.md), [gallery](evidence/evidence-gallery.html), [click sequence](evidence/click-sequence.csv), [contact diagnosis](evidence/contact-pipeline-diagnosis-2026-10-15.md) and [history ledger](evidence/historical-complaint-ledger-2026-08-31--2026-10-15.md) carry the underlying observations. No P0 incident was demonstrated. Context-to-evidence leakage or original-data loss would fail a P0 acceptance gate; that is a required prevention test, not a claim those incidents were observed.

## Screens and the complete journey

Use connected destinations: **Sources**, **Review**, **Timeline**, **Graph**, **Surreal selection**, and **Activity**. Search is available in Sources and within the current collection. Imported conversations and Extractions become source-specific views within Review, with existing deep links redirected without losing source identity. Existing case context remains available through the current shell; do not create a new case selector or duplicate case store.

| Step / destination | What the owner does | Result that must remain visible |
|---|---|---|
| 1. Sources | Open a folder, package, saved search or indexed item; select one, several, a folder or all matching results. | Parent path, source type, account/device context, package membership, loaded/total count, exact selection. |
| 2. Sources → Review | Open the original and decide relevance. | Large readable content, attachments and source context; Back returns to the same filter, position and selection. |
| 3. Review / Properties | Inspect the initial file hash and source traceability. | Exact source/version/locator, hash algorithm and basis; missing/pending/failed hash is explicit. This is an initial file integrity record, not full custody. Inspection must not be mislabeled evidence approval. |
| 4. Sources or Review | Choose Process/Extract, with the detected handler and appropriate choices; preview the batch. | The exact input set, tool/model/version where applicable, supported/unsupported counts and run receipt. |
| 5. Review | Open Results and compare against Original; navigate every produced artifact family. | Coverage, missing/uncertain pieces, supporting spans, generated files, entity/relationship records and extraction versions. |
| 6. Review | Fill gaps, edit metadata or associations, alone or in groups. | Before/after preview, affected records, saved revision, conflicts and reopen/readback. |
| Next. Graph | Inspect Neo4j lane results, then add selected context to Surreal analysis or inspect existing Surreal materialization. | Explicit store/lane/generation, exact selection and per-sink receipts; records, entities and relationships with source navigation. Reading starts no extraction or analysis job. |

```mermaid
flowchart LR
  S[Sources: folder or search] --> V[Original and properties]
  S --> P[Preview selected processing]
  V --> P
  P --> T[Go workflows in Temporal]
  T --> W[Weaviate context searchable]
  T --> R[Complete extraction results]
  R --> C[Review and bulk corrections]
  R --> L[Populate context timeline and Timesketch]
  L --> C
  R --> N[Versioned Neo4j lane projections]
  C --> N
  N --> I[Inspect graph and source]
  I --> M[Preview selected context for analysis]
  M --> G[Surreal selected analytical context]
  W --> H[Find related human messages]
  H --> V
  G --> V
  T --> A[Activity and durable receipts]
  A --> R
```

The diagram is a user journey, not a new runtime or an assertion of existing deployment. The later as-lived analysis is intentionally absent.

## First release: AI chats that can actually be used

1. **Choose sources in bulk.** Recognize native ChatGPT/Claude/Gemini exports and imported text/HTML variants without inferring provider identity from extension alone. Preserve export/package members and branches. Allow unknown provider/role/time rather than filling them by guesswork.
2. **Make context searchable directly in Weaviate.** Existing Go/Temporal orchestration resolves retained sources and invokes the registered preparation/chunking/indexing tools. Use the accepted Chonkie topic-chunk path where applicable. Index chunks with stable source/version/branch/span references, ordering and classification. No normalized AI-message table or universal PostgreSQL transit is introduced. Catalog metadata and processing receipts can retain their existing store ownership without copying the AI body there.
3. **Keep readable search available during extraction.** Show separate facts: source available, searchable, extraction running/partial/complete, review state, and graph state. Uncertain role extraction does not make already readable context disappear. Search snippets open the exact source passage, not a serialized JSON envelope.
4. **Extract the full useful content.** Cover entities, events, statements/claims, relationships, history, strategy, legal work products, complete created documents, tool outputs and attachment references where present. Do not replace complete created works with summaries or only code fences. Unsupported or unresolved segments remain visible, with a specific gap and source locator. “Complete” means the declared extraction scope was accounted for, not that every extracted assertion is true.
5. **Populate the timeline and review in a native AI conversation viewer.** Extraction produces source-grounded event/schedule candidates and linked people/relationships; the registered workflow populates the configured context timeline and Timesketch projection automatically. Show partial or unplaced events honestly and expose conflicts/relative pointers.  Preserve user/assistant/tool roles, alternatives/branches and ordered turns. Show Original / Results / Files / People & relationships / Properties for that package. Open generated documents as files with their source spans. Correction overlays change derived views, not the original export.
6. **Use clues to find the independent source.** Select a phrase/person/event from an AI result, choose “Find in messages,” review the proposed query and target corpus, then open matching human-message sources. Link a lead to the independently retrieved record as a lead/reference. AI text alone never establishes that the alleged event happened.
7. **Inspect graph extraction and select for analysis.** Retain the broad extracted graph, including machine candidates, in the existing Neo4j/DozerDB projection lanes through their bounded adapters; inspect their relationships, gaps and exact source support. Preview selected artifact IDs/revisions, graph snapshot versions, supporting references and required dependencies for Surreal analysis. Execute the explicit selected transfer and independently read back each destination. AI-origin flags survive joins, exports and downstream graph traversal; mixed-origin entities retain assertion-level provenance.

AI acceptance must include native multi-branch export, Gemini mixed role boundaries, imported Markdown/HTML, attachments, a complete generated work, an undated passage and an unsupported fragment. The first usable slice includes bulk selection and a small but real correction path, not a single-file demo whose batch features are deferred.

## Combine AI export copies into one complete conversation

Native JSON and browser-plugin Markdown/HTML may contain different parts of the same AI conversation. Build one **Combined conversation** from reliably matched components: add missing turns, tool calls/results, attachments, generated works and metadata; collapse verified overlap in reading/search/processing. Compare and select the richest faithful representation per component instead of declaring one entire export the winner. Preserve alternate branches and conflicting text/times; related conversations discussing the same event remain distinct.

Show Already included / Adds content / Has differences / Possible match, counts from actual comparison, Export copies and exact contribution links. Stable provider/account/conversation/turn/branch identity and ordered context govern matching; similarity alone cannot authorize a merge. Unchanged reimports reuse results, while richer copies process their delta and necessary dependencies through existing Go/Temporal tools. Persist versioned master manifests/content files and shared attachment objects through the existing G19 storage route; preserve exact source receipts, package membership, annotations and affected-output invalidation. Independently inventory and compare every component, then cold-reopen without original exports/databases. Only fully covered redundant AI containers qualify for reversible quarantine. Quarantine still uses physical space until owner deletion; report active/quarantine/cache bytes separately. **Known original is optional and secondary for AI chats**, never a storage/search/extraction prerequisite. See [the complete consolidation contract](AI-EXPORT-CONSOLIDATION.md) and A45-A55. The [schema, examples and offline checker](schema/README.md) are a portable template, not product implementation or a universal database migration.

## Data and action contracts

These are proposed contract extensions/adapters to existing schemas, not permission to introduce duplicate stores or impose a universal normalized message model. Resolve actual fields against current code before implementation.

| Contract | Minimum meaning | Compatibility requirement |
|---|---|---|
| Source reference | Existing source/occurrence/package IDs; retained version; native member/turn/page/media locator; source type; initial original-file hash with algorithm/basis/state. | Original identifier and catalog remain authoritative. Reuse the correct existing hash; obtain a missing initial hash through the existing bounded tool. No per-record custody chain or evidence-tier placeholder is created to satisfy normalization. |
| Ownership context | Device, account, source producer/exporter, source provider/custodian, address-book owner and participant attribution, each with basis and uncertainty. | Source ownership must not silently become sender identity. Multiple devices can contain distinct occurrences of the same communication. |
| Extraction result | Source reference, extractor/model/version, run and generation, artifact family, content locator, support spans, coverage and unresolved items. | Preserve native text and family-specific structure. No AI-body migration into human-message tables. |
| Selection manifest | Frozen explicit IDs/revisions, or a server-resolved query snapshot with exclusions; action; scope/count; expiry and digest. | “All matching” is not “all loaded.” Changing a filter must not silently change an already previewed affected set. |
| Correction plan | Field semantics; leave/set/clear; expected item revisions; before/after values; applicability and conflicts; actor and optional explanatory note. | Compose existing attributed overlay/identity writers; leave originals intact. Distinguish blank, null, false and zero. Do not require a justification to edit ordinary metadata. |
| Batch result | Per-item requested/applied/skipped/conflicted/failed/unknown outcome and receipt; aggregate counts derived from those entries. | Partial success survives retry. A timeout is unresolved until reconciled, not permission to repeat a successful write. |
| Analysis manifest | Exact source/artifact revisions and provenance; explicit derived dependencies; AI/context classification; destination capability and input count. | Existing thread-level transfer is insufficient for arbitrary selected findings. Extend its supported contract instead of pretending a UI checkbox narrows the backend payload. |
| Curation selection | Persistent cross-source exact references/revisions for Send to Surreal, distinct from Hindsight and evidence approval. | Common typed adapter preview across retained sources, PG, Neo4j, Weaviate, Timesketch and supported other truth stores; explicit dependencies and per-item status. |
| Projection receipt | Requested vs stored vs rejected IDs, target store identity, workflow/activity/external IDs, source revision and readback evidence. | A queued response, completed workflow or graph rendering is not independently verified storage. |

State is multi-dimensional. “Searchable” can coexist with “Extraction incomplete.” “Normalized” and “Initial file hash recorded” do not imply “In custody” or “Evidence.” “Review saved” does not imply “Graph updated.” “Simulation finished” never means “Contacts saved.” A corrected result revision marks affected Neo4j, Timesketch and Surreal projections as out of date; regenerate only the selected affected projection after preview. It must not reprocess an entire corpus or silently overwrite reviewed results.

The later lifecycle is context intake with initial file hash → normalization where appropriate → extraction/review/analysis → explicit owner selection and approval → separate formal custody/evidence workflow → verified completion receipt. This last workflow is outside the current screen and release scope; normalized human messages do not enter it automatically. A generic Review Save/Confirm button is never that approval.

## Bulk review and edits

The collection toolbar shows the selected count and scope, with **Review selected**, **Edit metadata**, **Process**, and **Add to analysis** only when supported for the selection. Type-specific actions appear after capability checks. Preserve selection across paging, opening records, Back and reload through a server-backed manifest or equivalent existing durable selection mechanism.

The edit sheet shows common values, “Mixed,” unavailable fields and conflicts. Every editable field offers **Leave unchanged**, **Set**, or **Clear** when clearing is valid. Preview lists affected items and changes. Identity reassociation and merges have their own impact previews; a display-name edit must not merge people. Selection membership is frozen before mutation. Optimistic revision checks reject changed members with an understandable repair path.

Execution wraps the existing per-item writers in Go/Temporal work units. Track item receipts and reconcile ambiguous outcomes before retry. Successful items remain successful; retry applies only to unresolved/failed items after refreshed revisions. Reopen queries persisted state. No save banner relies solely on browser state. A bulk edit to 1,000 items must not send 1,000 bodies through a browser payload or Temporal history: use source/selection/result locators.

Review has a queue of **Needs information**, **Conflicting values**, **Extraction incomplete**, and **Ready to inspect**. These are useful filters, not a new approval gate for basic context storage/search. Review decisions about derived analysis remain distinct from context intake and from later formal evidence actions.

## Known original and evidence-candidate marks

Add **Known original** (the exact source copy the owner recognizes and wants to use) and **Evidence candidate** (an eligible item shortlisted for later evidence review). Single-click save, optional notes, marked-only filters, stable return links and bulk leave/set/clear use existing correction/annotation contracts. Known original does not verify a hash, replace copies or resolve factual conflicts. Evidence candidate does not approve promotion or trigger full custody; AI conversations and their derivatives remain context and cannot receive that mark. All four marks—these two, Hindsight and Send to Surreal—are independent. Preserve source versions and honest save/partial/conflict states. See [the complete mark contract](ORIGINAL-AND-EVIDENCE-MARKS.md) and A41-A44.

## Hindsight: save this place and return later

The owner's **Hindsight** checkbox belongs on each reviewable item or passage, with a compact visible marked state and accessible label. A single click saves the mark and lets reading continue; no mandatory explanation. Provide an optional note editable independently, a Hindsight/marked-only collection filter, clear and bulk mark/clear actions, selected-count preview, and a stable link that reopens the exact original item/passage with its context. Persist across reload, paging and sessions. Marking a row must not accidentally change the bulk selection.

Reuse the existing foreshadowing/review overlay seam after checking its actual runtime. Its normalized-record-only scope needs a retained-source/package/member/locator binding for AI and other unnormalized content; no AI-body normalization is introduced. The user's generic revisit mark does not assert that an event was predicted or that a claim is true. It changes neither relevance/identity nor evidence eligibility, starts no extraction/projection, and creates no new approval step. Retrospective notes/links remain separate from the original. The current source saves the note only with a flag toggle; independent note edits, mark filtering, stable return and bulk support require verification/extension. See the [owner-approved explanation](../../../modules/Probata/probata/docs/AS-LIVED-HINDSIGHT-USE-CASE.md) and the current correction for later perspective isolation.

## Contact mapping and device attribution

The verified Contact A trace is source → parser → **dry-run rollback** → missing live registry association → no reader suggestion. The parser retained the candidate. The repair must finish that boundary and expose its status; asking the owner to type every known contact again is not a repair.

Use these separate labels and questions:

| Field | Question presented to the owner |
|---|---|
| Device owner | Whose device is this export from? |
| Account owner | Which person's account produced these records? |
| Provided by | Who supplied this copy to you? |
| Contact list belongs to | Whose address book supplied these names? |
| Name in this source | What exact label did this source contain? |
| Person linked to this number/account | Which person is this identifier associated with, and on what basis? |
| Sender / recipient | Who sent or received this communication in this source's direction model? |
| Mentioned person | Who is discussed, without implying they participated? |

First-party device ownership can help interpret direction after the export's semantics are established. Third-party ownership requires its own source context; “incoming” means incoming to that device/account, not necessarily to the owner of Propria. Contact labels are source observations, not automatic proof of identity. Shared accounts, reassigned numbers, conflicting names and time-limited associations must remain representable. Preserve multiple source occurrences; group duplicates for viewing only after lineage is known.

Implementation sequence: recheck the old device-holder filing dependency → enumerate current contact candidates and held clusters → preview applicable mappings and downstream links → execute the authorized existing registry writer → read back registry aliases and linked participant/party records → expose the same identity in Review and Graph. Candidate suggestions may be displayed before commitment, labeled as unsaved. Historical relinking is a separate affected set from future routing.

Contact A's October 15 baseline is 2,157 unlinked message-participant rows plus 34 call-party occurrences, not 2,191 unique communications. Its card candidate was preserved at card index 7 and parsed item 16. The dry run's 511 proposed people / 496 numbers and partial archive discovery do not prove full coverage or saved identities. Refresh those counts before implementation; this plan does not authorize applying the held real import.

## Surreal curation and Timesketch timeline creation

A **Send to Surreal** checkbox is available throughout source/result/search/graph/timeline review. It persists an explicit selection and shows selected versus saved state honestly. A dedicated **Surreal selection** page reviews that set and can add material from any supported source-of-truth adapter. The Send action materializes only that selected, version-pinned set with visible dependencies and per-item receipts; it is not a formal evidence action. Hindsight remains an independent revisit flag. The [current correction](GRAPH-ROUTING-AND-HINDSIGHT.md) defines the complete page and transfer contract.

**Automatic timeline population is a P1 core deliverable using the retained Timesketch fork.** Build it alongside the AI-first slice and bulk workspace. Extract events, schedule mentions and time-linked interactions into the configured context timeline automatically, then let the owner add/link missing events or curate membership/grouping, preserve uncertain/stated/actual times, use the existing PG generation/projector and fork importer, and support the fork's dense chronology, filtering and round-trip individual/bulk edits. Retain direct source links and Hindsight/Surreal selection on timeline members. A timeline populates and remains usable before Surreal inclusion or a later horizon-delta query; AI-derived events remain context. The [conflict and relative-time contract](TIMELINE-POPULATION-AND-CONFLICTS.md) makes account comparison, uncertain intervals/pointers and reversible resolution first-release work. Reconcile existing partial seams before adding commands or deployment wiring.

## Neo4j graph inspection and selected Surreal analysis

Graph includes Neo4j/DozerDB extraction projections and selected Surreal analytical materialization. Identify store, lane and source generation for every result; do not silently combine Semantica and SAT-RAG findings or make Surreal a prerequisite for inspecting Neo4j. Graph opens already stored records without starting a run. Offer **Records**, **Relationships**, **Graph**, and **Source** views of the same scoped selection. Default to a bounded neighborhood around the selected entity or source, with explicit loaded/total or unknown counts, pagination and “Expand connections.” Start with a proposed default budget of 50 nodes/200 edges per response; calibrate against actual API and browser performance. A capped response must never be labeled the full graph.

Use the recovered owner graph design and exact vocabulary, not a new reduced edge list. The retained vocabulary has 37 families, 78 core record types and 462 family-local edge entries (432 unique predicate strings). [GRAPH-FAMILY-COVERAGE.csv](GRAPH-FAMILY-COVERAGE.csv) accounts for every family. Show applicable source/device/account/message/attachment/extraction/identity/relationship edges immediately, with exact predicate, endpoints and support. Existing analytical relations can be inspected without running later as-lived analysis. Template presence is not proof a relation is stored: show returned, not produced, unmapped and unavailable states separately. Preserve the full template; neither invent missing edges nor create empty navigation destinations for every family.

The interface answers: What is this? Where did it come from? Why are these connected? What is uncertain? Which revision am I viewing? Selecting an edge opens its relation type, direction, supporting assertions and source passage. Different claims about the same pair remain distinct; confidence is not truth. AI-derived connections visibly remain context. Provide a searchable relationship list with the same information for keyboard/screen-reader use and dense graphs.

Use ordinary language for the inspection task. For example, show "This name appears in this message" with the exact highlighted span, "This number is linked to this person" with the contact source and association basis, and "These two extractors disagree" with their separate outputs. These are display descriptions of supported mapped records, not new graph predicates or facts inferred by the interface. Actions are "Show source," "Compare results," "Correct this field," and "View connected records." Technical IDs and raw predicates remain available in Details.

Graph reads use the correct governed backend adapter: the existing fixed-database Neo4j gateway contract for its lane and the analysis API for Surreal. Do not use Docstore/agent memory as a case-graph adapter. Server-side queries bind IDs and enforce store/lane scope. Bounded graph/record traversal powers normal navigation. No browser root credentials and no unrestricted query editor in ordinary Review. Existing Surrealist may remain an advanced operator tool; it does not replace the product's source-aware graph viewer.

Remove dependencies on as-lived projections/cutoffs from these reads. The quick Hindsight revisit annotation remains available and does not invoke those services. A missing future-analysis endpoint cannot blank the original, results or stored-record browser. Distinguish no stored graph, partial publication, stale projection, unavailable service and unsupported capability. Basic source dates can still sort/filter records; that is not as-lived analysis.

## Go, Temporal and n8n responsibilities

The execution topology is **Workbench action → existing Go workflow/API → Temporal → bounded Activity → existing tool → persisted result/receipt**. The Go workflow selects and sequences registered tools one at a time under the owner's current contract. A tool may use its documented internal batch behavior; adding competing orchestration or a parallel independent agent processor is outside this plan.

n8n is useful for existing connector integration, visual composition and bounded external service calls. A Temporal Activity can invoke a version-pinned n8n workflow and correlate its execution ID. n8n triggers may submit an intake request into the Go/Temporal entry point; they must not start an independent corpus-processing lifecycle. Preserve the existing adapter where possible. Keep workflow IDs, activity IDs, n8n execution/version IDs and artifact references correlated without copying sensitive bodies into logs.

Choose one retry authority for each boundary. Temporal owns the logical unit's retry/cancel/checkpoint policy. An n8n node's bounded transport retry must fit within that policy and the same idempotency key. A stable operation key includes selection/source revision, action and tool/config version, so retries and workflow restarts do not duplicate committed effects. Do not use wall-clock time as a deduplication identity. On timeout after an external success, read back its receipt before resubmitting. Authenticate callbacks, reject stale/duplicate completions and reconcile late completion after cancellation; canceling a workflow does not erase an already committed result.

Do not place filesystem/network/model calls in deterministic workflow code. Use Activities and retained locators. Keep histories bounded through appropriate existing child-workflow/checkpoint/continue-as-new patterns where needed. Worker/version compatibility and replay tests precede rollout. Extraction model calls use the existing Portkey route and existing tools; no provider-stack replacement is proposed.

These boundaries are consistent with the checked [Temporal idempotency guidance](https://github.com/temporalio/documentation/blob/main/docs/best-practices/error-handling.mdx), [async completion pattern](https://github.com/temporalio/documentation/blob/main/docs/design-patterns/delayed-callback.mdx), [n8n sub-workflow navigation](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.executeworkflow) and [n8n error handling](https://docs.n8n.io/build/flow-logic/handle-errors-gracefully). They describe a proposed integration contract, not a tested current adapter. Current SDK/server compatibility must be pinned during implementation.

## Extensible data types and preserved components

Each source adapter declares detector/provider confidence; native package/member identity; supported parser/extractor versions; result families; coverage accounting; viewer; typed metadata fields; supported bulk actions; correction writer; route/evidence policy; and representative fixtures. Unknown types retain original access and an explicit unsupported-action state. Adding a new adapter should not require changing the collection shell, inventing a conversation schema, or adding another global navigation destination.

Use existing registries and docstrings as the source for generated tool/workflow catalogs. New API routes, Activities and tools need doc comments covering inputs, outputs, side effects and when to choose them. This planning table is not a parallel handwritten executable registry.

| Existing seam to preserve | Where the reviewed implementation was located | Required extension |
|---|---|---|
| Batch selection/dispatch | `sources-screen.tsx`, `process-selection.ts` | Server-resolved selection, correct counts, receipt-aware retry. |
| Native package review | `context-package-workspace.tsx`, `package-items-grid.tsx`, `package-item-editor.tsx`; API `runtime/context_packages.py` | Multi-selection, typed editors and whole-package coverage. |
| Metadata overlays | `file-metadata-screen.tsx`; API `types/source_metadata.py` | Bulk composition around the current single-item writer. |
| Conversation actions | `selectable-conversations.tsx`, `use-conversation-actions.ts`; API `types/conversation_actions.py` | Retain current limits; add explicit selection of artifacts instead of silently widening to whole threads. |
| Entity and relationship review | `entity-extraction-client.ts`, `entity-card.tsx`, `entities-panel.tsx`, `search-relationships.tsx`, `package-relations.tsx` | Shared source selection, support spans, paged graph/list, validation invalidation after edits. |
| Contact import | engine `contacts/workflow.go`, `activities/contacts_import.go`, `postgres/case_identity_contacts.go` | Candidate visibility, explicit held/materialized state and controlled relinking. |
| Raw AI and retained-source work | `ai_content.py`, Go `proffer/ai_content.go` / `ai_content_resume.go`, `context_chunks/chunker.py`, `AIChatStore`, retained-object readers | Remove normalized-generation assumptions for AI using existing source-binding branch; keep human SMS path intact. Confirm current sibling implementations before changes. |
| Three selectable entity/event extractors | engine `extraction/flow/conversation.go:95`; `server/tools/extractors/entity_events/`; `server/temporal/entity_event_activities.py` | Preserve `go-kimi-k3`, `semantica`, `langextract`, per-extractor results and comparison. Adapt all three to retained AI source windows without PG message normalization; keep existing normalized human inputs. |

Frontend/API evidence was inspected October 15 in `extracted-package-web-20261012` at `f3f92aeff` and `backend-package-review-20261012` at `5ccd35c25`. The raw-AI seam is also recorded in governed finding `note:ai_retained_source_binding_preflight_20261007`, retrieved October 18. These are source pointers and dated findings, not claims that those versions remain current or are deployed. Reconcile current branches and ownership before touching them.

The three-extractor registry was directly inspected October 18. Go + kimi-k3 contains rules/model/reconciliation steps; those are one selectable extractor, not three tools. Semantica patterns and LangExtract are the two additional selectable tools. Select one or several explicitly, compare source-grounded outputs by extractor, and keep disagreements visible. Do not automatically run all three or treat consensus as proof. Registry/model labels describe the inspected source; worker availability and actual model configuration require live verification. [EXTRACTION-GRAPH-AND-LIFECYCLE.md](EXTRACTION-GRAPH-AND-LIFECYCLE.md) specifies the adapters, existing limits and comparison acceptance.

## Concrete implementation groups and delivery order

| Group | Owner / bounded responsibility | Dependencies | Reviewable deliverable / completion gate |
|---|---|---|---|
| R0 — P1, contracts and existing release | Integration lead: pin live/UI/API/worker revisions and actual capabilities; preserve existing components; agree source/result/selection identity; repair completed-result access; remove as-lived dependencies from current screens. | First, narrowly scoped. Do not wait for every historical defect. | Existing result opens; failure is truthful; AI route has no normalized-generation, custody or temporal-analysis gate. |
| R1 — P1, AI first usable slice | Existing Go/context owner + Review owner: direct Weaviate intake, complementary AI export consolidation into durable master files, shared assets, completeness/cold-reopen verification and reversible redundant-export quarantine; complete extraction, basic bulk selection/corrections, Known original/Evidence candidate marks where eligible, Hindsight/Surreal selection, created-file access and source-linked search; event/schedule/linked-entity outputs automatically populate the parallel Timesketch track with visible conflicts and relative-time constraints. | Minimum R0 contracts. Reuse current retained-source/AI tools. | A real authorized representative AI collection completes the seven-step AI journey, with controlled writes for acceptance and exact readbacks. No AI bodies in PG. |
| R2 — P1, reusable bulk workspace | Workspace/API owner: collection/search across all pages, frozen manifests, typed batch edits and independent review-mark filters, persisted navigation, mobile/keyboard behavior. | R1 proves the contract; generalize its working slice. | Mixed-type multi-page batch preview/save/reopen; partial failure and stale revisions handled; unaffected records unchanged. |
| R3 — P1, contacts and device attribution | Identity/source-routing owner: resolve prior hold, expose parsed candidates, clear roles, registry application and separately scoped historical relinking. | R0; R2 for bulk UX. Read-only dependency checks can proceed during R1. | Controlled counterpart of Contact A maps source→candidate→registry→reader→graph. Actual case repair needs exact authorized scope and fresh readback. |
| R4 — P1, Timesketch timeline and source-specific viewers | Timeline/fork owner: T1-T5 automatic population, candidate/membership/projector/fork/bulk/source-link journey, VIP account-conflict comparison and relative-time resolution; viewer owners reuse SBV, Messenger and native type adapters. | Timeline begins alongside R1; R2 supplies bulk contracts. Other types do not block the first timeline. | Real context timeline automatically populated in Timesketch, exact-source/account/anchor open, conflicts/relative times retained, edits round-trip and read back; other types retain whole-package native views. |
| R5 — P1, Neo4j projections, graph viewer and selected Surreal analysis | Graph/analysis owners: retain the broad extraction graph in Semantica/SAT-RAG lanes, bounded resumable projection adapters, per-sink receipts, lane-labelled reads, Send to Surreal at each review stage and a cross-source final curation page. | Begin Neo4j inspection with R1; R2 supplies durable selection. Does not wait for all contacts or every adapter. | Per-lane IDs/generations match their manifests; selected Surreal set matches its separate receipt; Neo4j inspection remains usable before Surreal inclusion. |
| R6 — P1/P2, recovery and closure | Integration/acceptance owner: controlled failure, revision/replay/resume, accessibility, performance and complaint coverage. | Acceptance runs alongside each group; final sign-off after relevant groups. | Every claimed fixed HIST/F/C/OWNER row has release identity, browser repro and relevant readback. Remaining gaps remain open. |

R1 must not be postponed behind a generalized schema overhaul, donor survey or complete contact repair. R5 basic read-only viewing can begin as soon as its current API is reconciled; selected new publication follows R1/R2. Existing stopped Context_Files work remains stopped unless its owner resumes it. This plan defines successor contracts without resuming that chat or its jobs.

Immediate UX repairs include truthful simulated/saved labels, source-owner wording, source-specific controls, visible original/result links, clearer unknown counts and return-to-position. These can be reviewed independently but do not close the deeper failures. The architecture work is the retained-AI input adapter for all three extractors, durable cross-page selection and bulk correction contracts, contact candidate-to-registry materialization, exact selected-artifact Surreal transfer, and independent graph reads. The Timesketch candidate-to-fork creation and curation round-trip is also core architecture work. A visual redesign alone cannot supply those missing outcomes.

Release incrementally behind existing capabilities/feature controls with one case identity. Keep existing routes available through adapters until their replacement journey passes. Roll back a UI/API release by its supported release mechanism, preserving originals, completed receipts and revisions. Do not reset shared Live data, reapply old dry runs, rebuild databases or remove tools as a shortcut.

## Donor reuse and visual implementation

The [donor register](DONOR-ADOPTION.csv) records the recovered named applications and references with a concrete use or fit decision. The three original owner lists are preserved in `references/`. It does not claim every compatible donor has been integrated or that every historical conversation was exhaustively accessible.

Immediate reuse targets are the existing SBV viewer, Glide/TanStack collection machinery, current package editors, RAGFlow-style source/result inspection, a Messenger export viewer, shadcn/COSS/ReUI shell primitives and existing graph/record capabilities. Weavit UI and turbopuffer-gui provide inspection patterns, not new stores. Parser donors extend demonstrated gaps after current parser coverage is checked. The Timesketch fork is the primary investigation timeline application; generic calendar libraries are supporting references. Decorative motion and 3D references do not block this release. Pin upstream commit, license and adapted files before copying code; verify functionality on Propria data after adapting.

Design intent: one operator inspecting dense, heterogeneous material, with content taking most of the available space. Domain concepts are source, package, occurrence, extraction, correction and relationship. The distinctive interaction is a persistent collection next to a large source/result viewer, with a source-linked properties/findings inspector. Replace dashboard cards, generic JSON editing and repeated confirmation screens with real content, typed controls and exact affected-set previews.

Use the current `design-contract/tokens.json`: warm light canvas `#F5F3EE`, near-white surface `#FFFEFB`, graphite shell `#151E25`, indigo action `#4051B9`, semantic status colors and the existing dark equivalents. Instrument Sans/Segoe UI for controls, IBM Plex Mono for IDs only, Source Serif for documents. Preserve the 4/8/12/16/24/32/48 spacing scale and visible focus. Do not invent a new theme or add animated marketing chrome. Use existing accessible primitives; show loading, empty, unsupported, conflict, partial, stale and failed states as purposeful content.

On desktop, resize/collapse collection and properties while keeping content readable. On a phone, use one full-width view at a time with a persistent selected-count/action bar and return-to-position. Keyboard paths, accessible table/list alternatives, non-color status labels, focus restoration and reduced motion are acceptance requirements. No browser runs on the owner's desktop.

## Acceptance and closure

[ACCEPTANCE.csv](ACCEPTANCE.csv) contains executable scenarios and evidence requirements. [COMPLAINT-RESOLUTION.csv](COMPLAINT-RESOLUTION.csv) preserves all 31 historical families and adds current owner requirements. None is marked product-fixed by this documentation task.

Quality checks focus on package completeness, source-span fidelity, branch/role preservation, occurrence identity, ownership consistency, accurate stored counts, and source/revision/index agreement. Historical documents do not become “stale data” merely because they are old; staleness means a projection no longer matches the selected source/correction version.

For product changes, use applicable lint/build/smoke/Storybook checks and focused contract/replay tests. Browser journeys and large processing run on the authorized VPS/CI, with a genuinely isolated controlled source scope. The Dev toggle is not proof of isolation. Do not use private message bodies in screenshots or deliverables. Current real case corrections, promotion, expensive processing and destructive operations are not authorized by this plan.

Planning completion means these contracts, source pointers, priorities, donor decisions and acceptance gates are available locally and in the bounded hosted handoff. Product completion requires implemented source, required tests, deployed revision, actual representative browser journey and durable outcome readback. Search/index delivery is a separate check. See [LOCAL-DOCUMENTATION-AND-PLUGIN-HANDOFF.md](LOCAL-DOCUMENTATION-AND-PLUGIN-HANDOFF.md) for the repository-copy gap and repair request.

## Dispatch correction - 21 October 2026

The owner limited module execution to five active chats at a time. The 19 build briefs and all 126 donor/reference assignments are saved; five chats exist and 14 remain queued. Current batch membership, exact chat IDs, errors and next-group gates are in [the batch plan](dispatch/BATCHES.md), [control receipt](dispatch/BATCH-CONTROL.json) and [module register](MODULE-DELIVERY.csv). The current scope is module-first execution, with all 56 acceptance scenarios and 57 requirement rows still requiring actual product proof. This dispatch record is not deployment or live acceptance. No additional UI framework is selected; preserve TanStack, Storybook, Glide Data Grid and the existing stack, and fork/adapt compatible donor code before writing equivalent functionality.

## Latest owner correction - 21 October 2026

See [OWNER-CORRECTIONS-20261021.md](dispatch/OWNER-CORRECTIONS-20261021.md) for independently verified owner messages. Scan/tag -> split -> Chonkie chunking supersedes blanket NeuralChunker defaults. Actual app-donor adoption, integration, parent-coordinated deployment and live verification are the required outcome. D127 regl-scatterplot restores an omitted visual-map candidate; the current donor register has 127 rows. Preserve source/license/fit verification and all other owner boundaries.
