---
status: proposed-for-owner-approval
version: 1.0.0-rc.1
---

# Interaction and expanded-view contracts

Compact cards summarize work. Opening a card navigates to a complete working surface and does not start processing, accept membership, move files, edit metadata, or change evidence status. The owner approved distinct Proposed / Completed views inside one Knowledge Processing card. Messages and AI Context remain separate domain views.

## Shared navigation and state

1. Before opening, retain selected source/version, originating card, scroll position and focus target.
2. On expansion, show module title, source breadcrumb and **Back to all cards** above the working controls. Focus the module heading without losing the original return target.
3. Module state is keyed by source/version and module: active view, selected record, filters, sort, cursor, reading location, pane widths and draft identifiers. Do not key drafts only by display name.
4. Returning restores overview scope, scroll and focus to the invoking card. Reopening restores the module state. Browser Back/Forward follows the same state model; deep links resolve source/revision/record explicitly.
5. Navigation does not silently discard or save edits. Show unsaved/persisted/conflict state accurately. If storage cannot preserve the draft, give Save/Discard/Stay choices before leaving; never claim “Draft saved” without a receipt. A changed source keeps the old draft associated with its original revision.
6. Live updates do not move focus, replace text being edited, reset a selected record or scroll the reader. A stale source revision prompts a deliberate refresh/reconciliation.

**Proposed view-state contract:** source identity + native revision; module/view; selected locator; query/filter/sort; scroll anchor and offset; focus return key; draft ID/base revision. This is UI state, not a new domain database. Reuse current routers and retained workflow state. Persistence details must be confirmed per slice; a React component remaining mounted is not durable draft storage.

**Return destinations are explicit.** Back to all cards always goes to the selected-source workspace overview. When arriving through Search, also show Back to search results, preserving query/filter/selection/scroll. A breadcrumb can return to another invoking module. Sources intake entered from Search retains that origin through processing. A direct deep link has no invented return history: overview focus falls back to that module's card, and Search focus falls back to its query field. Browser Back follows actual navigation history rather than rewriting it to the overview. These rules take precedence over the card-origin shorthand above.

## Per-card contract

| Card | Compact summary | Expanded geography and actions |
|---|---|---|
| Sources | Current selection/container/package; source type; measured members/bytes; staged/accepted/placement state separately | Dremio-derived tree and listing, explicit preview/details, selected membership review. Visible Stage selection and Accept steps; separate placement workspace. Original documents open their appropriate reader from here. |
| Metadata | Source type, platform/export, holder/participants when known, revision and unresolved fields | Field groups beside original metadata; original, interpreted and corrected values distinguishable. Edit permitted derived/shared metadata, give rationale, inspect history and resolve conflicts. |
| Provenance | Original locator, source revision, lineage summary and last known verification where relevant | Lineage list with selected-record inspector; original/member/range locators, transformation runs and receipts. Copy/open source, inspect versions. Missing links remain visible and correctable. |
| Messages | Coherent human-message preview, participants, timestamp/date range, attachments and current location | SBV-derived conversation list and reader with a contextual inspector. Visible Original / Readable / Twin controls, message/media navigation, source inspection, annotations/review as supported. Processing commands do not replace the reading surface. |
| Context | AI conversation/topic, native roles, created works and reference-document count with scope | Conversation/topic navigator, full AI conversation reader and created-work/reference inspector. Exact-turn search opening; inspect branches, created-work revisions and origins. Change a created work's working/reference role through a traceable operation. |
| Knowledge Processing | Separate Proposed state and latest Completed state for the selected source; running/failed/stale information without blending counts | Visible Proposed / Completed tabs; source-span viewer, chunk/work list and inspector. Proposed supports preview/adjust/validate/execute. Completed supports inspecting retained output, revisions and retrieval tests. See detailed contract below. |
| Timeline | Event distribution, count unit, time range/timezone and unresolved-time indicator | Timesketch-derived filters, timeline/event table and source inspector. Compare observed/extracted/inferred events, inspect corrections, edit permitted interpretations and open sources. |
| Geo Data | Recorded points, derived paths and visits where measured; processed scope, date range and run state | Vestigia-derived map plus synchronized result table, time scrubber, filters, legend and selected feature inspector. Inspect uncertainty and source; edit permitted place/derived interpretations with history. |
| Graph Relationships | Bounded related-entity/edge preview, relationship labels and textual equivalent | Graph + query/filter controls + assertion/source inspector. Explore neighbors, inspect edges, reconcile permitted entity mappings. Keyboard-readable relationship list is a first-class alternative. |
| Claims & Knowledge | Working assertions, support/conflict/gap labels, questions requiring attention | Claim/proof chart, contradictions, working questions and assessment views with source comparison inspector. Preserve alternatives, rationale and revision history. Preparation work is not forced through an evidence workflow. |
| Activity & Workflow | Current named run, last successful step, waiting/failure, measured progress and as-of | Cross-domain run list, step details and supported controls: retry/resume/cancel only when actually provided. Human review and processing completion stay separate. Links open the relevant domain at the affected item. |
| Audio & Video | Media count/duration when known; transcription/processing states, transcript availability and language if known | Source player synchronized with segment transcript and processing inspector. Select supported transcription options, inspect jobs, correct derived text/speakers, search segments and open exact timestamps. Preserve original recording and versions. |

No generic three-pane arrangement is imposed on every donor. The geography above is a task-oriented proposal. Real donor capabilities must survive adaptation; the slice plan names the exact components and any intentionally deferred abilities.

## Sources: deliberate membership and later placement

The established lifecycle is **select → Stage selection → Accept durable membership → separate later physical placement**. Preview focus, checked rows, staged membership, accepted membership and storage placement are independent. A folder is not automatically a container. Packages may name files, archive entries or record ranges; show the correct counting unit.

Clicking a row focuses its preview; a checkbox changes membership selection. Whole-row activation is available without conflating these two actions. Stage shows the candidate set and differences. Accept acts on the reviewed membership revision, with a receipt and actionable conflict if that revision changed. Returning home never implicitly accepts. Placement may happen days later and has its own destination, source/destination inspection and operation receipt. Unprocessed search results enter this same path, not a parallel intake implementation.

Accept means accepting the selection/membership into the chosen workflow. It does not mean evidence approval. Existing context can be read/searched without a new admission gate.

## Knowledge Processing: proposed work and completed output

The owner selected a single card with two explicit views. The compact card can simultaneously report “Proposed: ready for validation” and “Completed: revision …, as of …”. If no proposal or output exists, say so. A newly generated proposal must not replace or masquerade as retained output.

### Proposed

Use the **actual processing engine's preview/plan capability** to expose source revision, processor/configuration version, normalization decisions, proposed boundaries, source spans, candidate counts, oversized/undersized units, gaps and warnings. Show coherent surrounding text next to selected boundaries; for AI context, preserve roles/topics and created-work separation. For human messages, respect conversation continuity and source occurrences.

The user can inspect, adjust supported settings/boundaries, regenerate, and validate the exact proposal. Changing a relevant input invalidates its prior validation. A stale source revision cannot silently use an old proposal. Execution should identify the validated plan or equivalent reproducible inputs. If the backend cannot consume an exact proposal, the UI must disclose that gap and the slice must reconcile the contract before promising identical output.

Proposed state: no proposal → generating → ready → validation recorded → submitted → running. Failures, cancellation and source/configuration changes are explicit branches. Validation is a design requirement for this chosen knowledge-processing interaction, not a global prerequisite for source intake or search. Do not manufacture a preview in browser state and label it “what will be chunked”.

### Completed

Show actual retained chunks and created works by source revision/output generation, processor run, native source span and output identity. Provide source/open-original actions, boundary inspection, correction history, superseded output and retrieval tests. A query result states which query, index/generation, ranking method and scope produced it. Retrieval score does not imply factual support or evidence strength.

Compare proposed versus actual output when both are available: applied boundaries, count differences, omitted spans and reasons. An edited completed chunk creates a new derived revision; it does not overwrite original source content. Re-index/reprocess consequences must be explicit and tied to real supported commands. Completed output can remain readable while a new proposal is pending; the older output is labeled accurately.

**Required binding before implementation:** plan/preview identity, exact input revision, configuration, validation association, execution command and retained-output readback. These are design contract concepts, not invented API routes. The currently inspected Workbench code does not establish this complete lifecycle.

## Messages, Context and reference documents

Messages presents qualifying human communications through the adapted SBV reader. Context presents AI conversations and created works through the existing AI master/package reader. Keep native roles, branches, source occurrences and exact locators; an AI hit opens the full conversation at the matching turn. Both are searchable.

Use separate dimensions: **origin** (human message / AI conversation / original document / AI-created work / other source), **working role** (context / draft / reference), and **processing/review state**. A created work promoted to reference retains its source conversation, author/role, original content, revisions and attribution. It becomes available from reference collections and cross-links without cloning it into an unrelated record or removing its context origin.

Original PDFs, letters and records retain their own source types and possible later use. Do not label all documents “never evidence”. AI chats remain context; changing a created work to reference does not itself promote anything to evidence. Formal evidence use remains a separate owner-directed process, outside ordinary processing.

### Document Reader and references

**Document Reader** is a full expanded destination reached from Sources, a Search result, a source citation, or Context's Works/References view; it does not need an additional overview card. Its layout is a document/page navigator, main original/readable surface and resizable metadata/provenance/annotation inspector. Visible Original / Readable / Twin controls choose the display; page/span navigation, in-document find, zoom, supported markup and full source details remain available. Retab/Extend-derived capabilities are adapted only after source identity and API support are verified.

Opening a hit selects its exact page/span and briefly indicates the match while retaining surrounding context. A reference created from an AI chat opens its retained editable artifact revision and original-conversation link; an original PDF opens its actual source revision. Context's References view is the reference collection entry, with filters for origin and working role; Search can also filter to reference documents. This is a shared view of existing identities, not a second payload store. Source documents can be read here without being reassigned to AI Context.

For editing, distinguish original bytes, extraction, annotations and created-work text. Save is explicit where the owning contract requires it; conflict and draft preservation follow the common rules. Closing or returning restores the exact Sources/Context/Search origin, with Back to all cards separately available. A failed attachment or unavailable format provides source metadata and supported open/download behavior rather than a fabricated readable rendition.

### Complex-control accessibility

Resizable panes expose named keyboard-operable separators, current/min/max size and reset; arrow keys resize without trapping focus. Sources selection announces selected count and scope, distinguishes this page from all matching results, and never silently selects unloaded rows. Virtualized tables retain logical row position, header/selection semantics and access to off-screen records.

Map/list selection updates an announced selected-feature summary without moving keyboard focus to the map. Every map feature can be opened from the table. Transcript/player controls support keyboard play/pause/seek, current-time announcement on deliberate seeks and captions/transcript access. Selecting a transcript segment seeks to that span without taking focus; time updates do not continuously announce or scroll against a user's reading position. Synchronized views offer a visible follow-playback toggle. These behaviors are tested independently from shell keyboard navigation.

## Geo Data

Define **point** (source observation with timestamp/coordinate/accuracy when available), **path** (derived ordered sequence under a stated segmentation rule), and **visit** (source-supplied or inferred stay under a stated method). Show source-supplied and inferred visits distinctly. Counts reflect the selected scope and processing revision; a returned event-page length is not a total points count.

Map/list selections synchronize. Display timezone, time uncertainty, coordinate reference system, accuracy and missing data when available. Paths do not imply continuous observed travel between sparse points. Opening an inferred visit reveals contributing points, method and uncertainty. Recorded locations are not automatically proof that a named person was present. Corrections preserve original coordinates and the derived history.

## Audio & Video; deferred Photos

Transcription belongs to the audio/video workflow. Its output is a derived transcript with segment times, language, speaker identifiers where available, engine/run version, uncertainty and corrections. Separate machine-generated, corrected and reviewed states. Transcript search opens the player at the exact span and preserves a route back to the result. Conversion and extraction preserve the original recording and report which derived version is shown.

Unknown duration is unavailable, not zero. Failed segments show partial coverage. Diarization does not establish speaker identity. Large media processing is visible in Activity & Workflow while the domain owns its inputs, playback and results.

Photos is deferred by the owner. Retain requirements for image viewing, metadata inspection/extraction, provenance and corrections in the roadmap. Do not select a photo application or invent a populated photo card during the restoration. Existing image attachments remain readable from their source viewers.

## Common state matrix

| State | Display | Expected behavior |
|---|---|---|
| No source | Specific selection guidance, no sample content | Open Sources/Search without mutating anything |
| Not applicable | Explain the source-type limitation | Other domains remain usable |
| Not yet processed | Explicit processing status | Expanded supported initiation path |
| Loading | Stable geometry and restrained announcement | No flash of a previous source under a new heading |
| Successful empty | Zero matching records, named scope/filter | Filter controls in expansion; distinguish from failure |
| Partial | Available results plus missing portion and reason | Expose truncated/failed coverage and independent recovery |
| Stale | Last-known results, as-of/source revision and reason | Deliberate refresh/reprocess; retain readable history |
| Error | Local operation/error with retained source identity | Supported retry in expansion; no whole-app blockade |
| Draft conflict | Base/current revisions and affected fields | Compare/reconcile; no silent last-writer overwrite |
| Service unsupported | Explain the missing capability | Do not advertise a pretend working action |
