# Graph routing, Hindsight, Surreal curation and Timesketch timeline correction

Byline: Codex, 18 October 2026. Authority: the owner's messages in chat `01a13a49-2627-7e40-809e-7d71d43177b6` at 10:55, 10:56, 10:59, 11:00 and 11:05-11:06 EDT, including explicit confirmation that the timeline fork is Timesketch, checked alongside PROJECT_CANON, D-093/D-106/D-107/D-143/D-144 and the October 17 owner-approved hindsight explanation. This is a planning correction, not an implementation, migration, processing run or deployment receipt.

The later [11:34 EDT review-mark addition](ORIGINAL-AND-EVIDENCE-MARKS.md) adds Known original and Evidence candidate alongside Hindsight and Send to Surreal. They are independent saved annotations with exact-version scope and no automatic custody or evidence admission.

## Neo4j is the broad graph; Surreal is curated analysis

The plan's earlier main journey under-specified Neo4j and incorrectly made selected Surreal inclusion appear to be the first useful graph stage. The current owner clarification controls: **retain the broad extracted graph in Neo4j/DozerDB; put a curated, pointed selection into SurrealDB.** Do not require the owner to review every extracted relationship or select it for Surreal before retaining and inspecting it in Neo4j.

PostgreSQL retains existing canonical structured records, candidate/override metadata, source identities, lineage, projection coordinates and receipts where those contracts apply. Canonical relationship/assertion records in PG do not replace the Neo4j graph. Nor does this require every source body to pass through PG. AI-chat bodies/messages remain outside PG and human-message normalization; retain originals and publish searchable context directly to Weaviate under the existing contract. Initial original-file hashing and processing lineage do not trigger full custody.

All graph-capable extraction outputs belong in the broad Neo4j projection, including machine candidates and disagreements. Carry extractor/config/version, exact source support, assertion status, uncertainty, endpoint identity and source occurrence/version. Uncertain association remains uncertain; projected does not mean verified, formally admitted or curated for Surreal. Preserve each tool's result and distinguish repeated source occurrences from independent corroboration. Unsupported mappings or invalid writes need an explicit retained error/result and retry path; they are not silent omissions or a reason to demand manual approval of the entire graph.

Preserve existing Semantica and SAT-RAG projection lanes and their distinct generations/receipts. The current canonical names are Semantica `evidence` and SAT-RAG `sat-temporal` (D-106 corrects the older underscore spelling). The historical database name `evidence` does not give context or AI-derived assertions formal evidence status. Three selectable entity extractors and two graph lanes are different concepts: inspect the actual adapters and retain extractor provenance rather than inventing a one-to-one mapping or fusing outputs by name.

SurrealDB is the deliberately selected analytical workspace. Preview the precise source/artifact revisions, required dependencies and graph versions being included, execute that selected materialization through Go/Temporal, and independently read it back. Broad graph extraction does not automatically broadcast the entire corpus into Surreal. A later explicit selection is the ordinary journey. The same overall request may include Surreal materialization only when the owner has selected that input set and its referenced inputs are ready; temporal proximity does not substitute for curation. Selected Surreal inclusion is still context/analysis, separate from later full custody and evidence approval.

```mermaid
flowchart LR
  S[Retained sources and initial file hash] --> W[Searchable Weaviate context]
  S --> E[Source-grounded extraction]
  E --> P[Canonical metadata and assertions where applicable]
  E --> N[Broad Neo4j extraction graph]
  P --> N
  N --> V[Inspect entities, edges and original support]
  V --> C[Choose a focused analytical set]
  C --> R[Curated Surreal analysis]
```

This is the intended journey, not a live data-flow attestation. Original bodies keep their existing storage ownership; the PG node is not a universal text hop. Graph projection is a bounded Activity with a durable receipt and resumable batches. Viewing is an ordinary read. Keep the broad data scope while limiting each query/expansion response, with honest total/loaded/remaining counts; do not confuse UI paging with extraction coverage.

The viewer must identify the store, lane, generation and current source/correction version. Neo4j records, relationships, graph and supporting source must be inspectable before any Surreal curation. Surreal can present its curated analytical view using the same source-linked interaction vocabulary. A correction invalidates affected projections visibly; reconcile each sink independently and preserve its prior provenance. One successful destination does not mean every destination saved.

## Hindsight means a quick mark to revisit

The owner wants a **Hindsight** checkbox available while reviewing: mark something now so it is easy to find, reference and reopen later. Include it in the first useful review slice. It must not be removed along with later analysis-mode and walk controls.

- One click saves the mark and allows reading to continue; no required explanation.
- Optional notes can be added or edited independently of toggling the checkbox.
- A Hindsight/marked-only filter and visible marked state recover the items later.
- A stable source/version/member/passage link restores the item and surrounding context; paging, reload and later sessions preserve it. If the source has changed, resolve the retained version or show a precise unavailable/stale state.
- Bulk mark/clear uses the same explicit selection/revision and per-item receipt contracts as other bulk edits. Checkbox interaction must not accidentally select/deselect the collection row.
- The generic revisit mark need not claim that something predicts a future event or is true, relevant, evidence, or selected for Surreal. It starts no extraction or analysis run.

Reuse the existing review/foreshadowing overlay rather than invent a separate annotation system. Inspected source contains a per-message checkbox in `modules/Probata/probata/modules/workbench/web/src/components/review/context-review.tsx` and a separate service write in `modules/Probata/probata/modules/workbench/api/app/service/context_review.py`. The present UI submits the note with a flag toggle. Independent note editing, cross-type/native-AI locators, filter/return and bulk behavior need verification and extension. The SQL design alone does not prove current database application or live persistence.

For retained AI and other unnormalized sources, extend the supported overlay subject binding with source/package/member/native locator references. Do not fabricate a normalized AI message to save a flag, and do not copy AI bodies into PG to support annotation metadata.

The [owner-approved use-case explanation](../../../modules/Probata/probata/docs/AS-LIVED-HINDSIGHT-USE-CASE.md) preserves the later perspective boundary: retain the original, keep retrospective annotations separately attributable, and prevent future-aware flags/notes/links/ranking from entering an earlier as-lived agent context. The review checkbox does not require the walk engine to be available. A simple revisit marker does not itself supply future knowledge; later retrospective content added to it retains its proper annotation time and basis.

## Send to Surreal throughout the workflow, with a final curation page

The owner requires a **Send to Surreal** checkbox throughout review and a dedicated page to inspect and send a focused set from any supported database/source of truth. This is independent of Hindsight: one means revisit, the other means select for analytical inclusion. Neither means formal evidence approval.

Use an attributed, persistent curation selection shared by source items/passages, extracted works/entities/assertions/edges, search results, graph inspectors and timeline members. The checkbox records the exact selected reference/version and displays **Selected for Surreal**, rather than falsely claiming a completed write. Offer **Send selected to Surreal** for the current selection and a persistent **Review Surreal selection** link/count. The full curation page is always available; it must not become a mandatory separate approval ceremony for every individual item.

The final page has Selected and Browse/add views. Show origin/store/lane, item type, original-source link, source and correction versions, annotation/context classification, optional user note, dependency expansion, destination status and exact affected count. Remove/deselect, bulk selection, sorting/filtering and direct source reopening work there. Reconcile the same assertion surfaced through PG, Neo4j, Weaviate and Timesketch by stable source/assertion identity and revision, not by matching display text. Do not silently add every graph neighbor or whole conversation when one edge/passage was selected.

Use the existing governed source adapters and extend their selection granularity:

| Origin | What can be selected | What must remain attributable |
|---|---|---|
| Retained source / Case Vault package | File, member, passage, attachment, complete created work | Original/version/member/native locator and initial-file-hash basis |
| PostgreSQL | Canonical event, identity, assertion, metadata or other supported structured record | Record/revision plus original source support; PG coordinates do not replace source authority |
| Neo4j/DozerDB | Entity, relationship/assertion, selected subgraph or lane result | Lane/generation, original assertion identity, extractor and exact supporting sources |
| Weaviate | Retrieved source passage or supported derived artifact | Resolve indexed chunk/version to retained original; a snippet/score is not an independent fact |
| Timesketch fork | Selected event/member, timeline collection or supported annotation | Canonical member/revision/projection generation and exact source; OpenSearch hit is serving state |
| Other governed source-of-truth adapters | Supported legal/application/created-work records and future source types | Owning record/version, access and original citations; adapter declares compatible transfer shape |

Each adapter provides typed preview, source resolution, supported dependency expansion and transfer receipt. Missing support appears as a concrete unsupported item; it does not disappear or cause a substitute store to be invented. Keep case/context browsing and independently owned documentation/development indexes scoped under their existing contracts.

An explicit Send action freezes the selection and expected versions and invokes the existing Go/Temporal selected-artifact materialization. Show queued, sending, saved, partial, stale, failed and unknown/reconciling states separately, with per-item destination receipts. A checked box or completed workflow is not verified Surreal persistence. Reopen and independently reconcile selected IDs/revisions against stored IDs, support references and declared dependencies. Retry only unresolved/failed effects. Do not broadcast broad Neo4j changes into Surreal automatically.

## Timeline creation is core, using the retained Timesketch fork

The owner explicitly confirmed the existing **Timesketch** fork, not a new timeline library. It is a P1 core capability developed alongside the AI-first slice and bulk review, not deferred until as-lived analysis or evidence promotion. Sources, Review, Timeline, Graph, Surreal selection and Activity form the connected operator journey; preserve selection and direct return links across them.

Source inspection found the maintained fork at `modules/Probata/probata/modules/forks/timesketch/`, ADR-0060, the canonical timeline package at `server/timeline/`, and `personal_case_authority/importer.py` with a real PG-generation-to-OpenSearch import/readback/receipt path. The fork README reports historical fixture/scaffolding and a projector that was not executed end-to-end at that date. The timeline AGENTS packet explicitly excludes curation commands and route mounting from its own scope. These are reusable seams and explicit gaps, not proof that the timeline application is deployed and usable now.

Required timeline journey:

1. Extraction automatically populates the configured context timeline with source-grounded event, schedule and time-linked interaction candidates, and links extracted people/entities. No manual Add or Surreal selection is needed for each event. **Add to timeline** supplements extraction or curates a collection; compare before linking/merging. AI-derived events remain context. The [automatic population/conflict contract](TIMELINE-POPULATION-AND-CONFLICTS.md) controls account grouping, VIP conflict review and relative-time pointers.
2. Choose/create a timeline collection and review its members, grouping, display summary, participants and time basis. Personal history and relationship timeline remain distinct; an event on the relationship timeline does not assert the owner knew or experienced it.
3. Preserve occurrence time, native/source time, receipt/discovery/availability, annotation time, stated plan and actual outcome separately. Date ranges, approximate/relative dates, disputes and unknown times remain visible. Unknown/undated candidates remain in the reviewable event list until they can be placed; do not invent a date. A declared Timesketch display anchor does not replace the defended interval or exact original wording.
4. Build the versioned context timeline projection through the existing generation/projector and import it into the fork. Keep projection-integrity fingerprints distinct from formal evidence hashing/custody. Reconcile member IDs, counts, source references and per-member receipts after delivery; report skipped/unresolved members honestly. Structured candidate/projection metadata may use PG, while AI chat bodies remain outside PG.
5. Use the fork's timeline/search/filter/annotation shell for dense chronology and source inspection, with individual and bulk corrections. Adapt existing PG-authoritative curation commands where present; fill the missing command/route seams without making OpenSearch edits canonical. Save/reopen and correction return must be verified end-to-end, including stale and partially failed batches.
6. Keep Hindsight and Send to Surreal available for timeline members and supported collection selections. Send selected events/relations or a specifically chosen timeline to the curation page, retaining exact source/member revisions. A timeline need not be in Surreal before the owner can create, inspect or edit it.

Implement bounded tracks together: **T1** automatic context candidate/source bindings, account conflicts and relative-time assertions (including retained AI), **T2** canonical membership and generation/projector reconciliation, **T3** the Timesketch fork's usable source-linked timeline and bulk curation, **T4** Workbench navigation plus Hindsight/Surreal selection, and **T5** authorized representative VPS acceptance. Reuse the fork's existing application shell; keep its independently observable runtime and dependencies instead of reviving a second chronology store. Pin current runtime/service capability during implementation rather than treating dated UPSTREAM or schema files as deployment evidence.

Timeline curation, Neo4j broad graph storage and focused Surreal analysis remain different operations with shared source identity. They must coexist without inventing an intake custody gate, requiring the later walk engine, or claiming that a generated timeline establishes its events as true.

## Delivery and acceptance

The current handoff incorporates this correction and supersedes the initial coordination handoff `document:sxgh7n03jvs2wwe2oa17`; the earlier original body and dated receipt remain unchanged as history. Original browser/contact evidence is not superseded. The current REBUILD-PLAN, README and acceptance/requirement registers reflect this correction; pre-correction copies are retained under `revisions/20261018-before-graph-hindsight-correction/`.

Acceptance A33 requires broad Neo4j result retention/readback, independent lanes, truthful coverage, source/uncertainty preservation and curated Surreal selection. A34 requires saved mark/filter/link/note/bulk/reopen behavior on human and retained AI sources. A35 covers cross-source Surreal selection and its final curation page; A36-A37 cover Timesketch timeline creation, edits and uncertain-time/source preservation. A38-A40 require automatic population, first-release conflicting-account review and retained relative-time constraints/anchors. No code or real case data was changed here. The current source establishes the intended architecture and available seams, not live operational completion.
