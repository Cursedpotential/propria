# Workspace cards, backend outputs and donor review

Date: 2026-11-16. Author: Codex `/root`, chat `01a1e504-2443-74e2-bf4c-3c57a81257b0`, with read-only Research agents `donor_audit` and `backend_outputs`.

Status: source-backed research and recommendations for discussion. Application source, dependencies, services and case data were not changed. This report is not deployment or owner acceptance. Source inspection included concurrent uncommitted changes; those findings are identified below.

Owner continuation at12:46–12:50EST: commit this review and every Research report, send Claude an Agent-to-Agent Bridge handoff, and defer Dawarich. Matt confirmed Codex owns frontend wiring using the card handoffs; Claude owns backend gaps and every deployment. The research status above describes the completed audit increment; implementation now continues separately under [HANDOFF.md](HANDOFF.md).

Implementation follow-through: [F1 Metadata](../../receipts/2026-11-16-codex-frontend-F1.md), [F2A Activity](../../receipts/2026-11-16-codex-frontend-F2A.md) and [F2B Proposed chunk review](../../receipts/2026-11-16-codex-frontend-F2B.md) have exact-source VPS receipts and independent review reports in this folder. Package-owned draft storage, actual per-file stages and source-bound plan review now have frontend implementations. Deployment, populated E1 decisions and owner acceptance remain separate; [TASKS.md](TASKS.md) records the current prerequisites.

Expanded deliverables: [donor documentation and boundaries](DONOR-BOUNDARIES.md), [rows 1–25 and core readers](DONORS-001-025.md), [rows 26–85](DONORS-026-085.md), [rows 86–127 and backend additions](DONORS-086-127.md), and [Dawarich compatibility in both directions](DAWARICH-COMPATIBILITY.md). The original bounded source review below is supplemented by those documentation reads. Recommendations do not select or install every donor.

## Direction

Fit each card to its real data and task. Keep Propria's approved shell, token system and source identity, and reuse established components and workflows underneath it. Some donors can supply working components; others provide a useful interaction or data pattern. Transplanting every donor is not a requirement.

Matt's clarification in this chat on November 16 at 11:34–11:36 EST prioritizes minimizing hand-rolled code and drawing on existing, tested shapes and formats. Evaluate the total code and maintenance burden, including adapter code. A superficially reusable application that needs a second router, controller, store and API can cost more than a focused component. Conversely, do not rebuild a mature capability because its first wrapper is disconnected.

The practical order is: existing connected Propria component; compatible maintained package; isolated donor internals; donor interaction/data pattern; custom implementation only for the remaining product-specific gap. This is this review's recommendation, not a newly invented global rule.

## What was checked

- Required blueprint and intermediate-intelligence handoffs, `docs/OWNER-RULES.md`, `docs/DONORS.md`, active Workbench instructions and approved `docs/design/workspace-system/APPROVAL.md`.
- Engram donor conversation `conv_ijQJ3txhfp5dMcu3t5Sov` in full, including later corrections; current E1 findings were checked by the backend Research agent. The owner's new donor clarification was saved and read back in the same donor conversation, sequences 9–11.
- Live Unity `platform_bldr.code` registration and the existing read-only query helper on `ovh-files`. At the query, the index reported Propria `c88add8a8`, plugin revision `368560f18`, indexed `2026-11-16T16:13:38Z`, 86,666 entries and 442,973 call edges. The index is populated. Its lexical and Temporal-name call edges are search aids, not a complete verified dependency graph.
- Current source around Workbench routes, cards, selected-source state, retained context, donor consumers, Platform mounts and per-file review contracts. The donor audit's source head was `861db9edd`; the shared checkout can advance independently.
- Current official TanStack documentation on validated URL search, loader dependencies and identity-aware Query keys. No framework migration is recommended.

Coverage limits: CCC semantic search refused to start because of its protected-run guard; that guard was left intact. The Memsearch connector returned an internal error. Docstore related-update retrieval reported partial literal-match coverage. This is not an exhaustive audit of all past agent transcripts or every donor feature. Opening the reference PNG through the image tools did not complete, so visual conclusions here use the approved specification and active token source; no fresh pixel comparison is claimed. No build, application test, browser journey or current product deployment was run for this research increment.

The sibling historical-resource scan is a separate, private research input. No source text, code, schema or excerpts from `dev-resources` are reproduced in this committed report. Recommendations below are independently supported by current Propria source and public documentation.

## Existing entry points and linking contract

| Boundary | Owning source | Implication |
|---|---|---|
| Browser entry and shell | `workbench/web/src/router.tsx:120`; `src/app/unit-workspace/page.tsx:58` | Extend the existing workspace and routes. The present source has twelve overview entries; Context and Document Reader also have distinct expanded destinations. A card count does not define the domain model. |
| Selected-source navigation | `src/app/unit-workspace/workspace-state.ts:18`, `:57`; `src/lib/context-reader-client.ts:8` | Preserve current source-kind routing, explicit selection pins and generation identity. Keep native and canonical coordinate systems distinct until the existing adapter resolves them. |
| One Platform app | `server/api/main.py:73`, `:116`, `:125` | Studio, E1 review, intermediate projections, Geo, search and Workbench already meet in one app. Do not introduce a donor-specific service or another relay simply to fill a card. |
| Canonical reader aliases | `server/intake/mount.py:89`, `:121` | `/api/context-reader`, `/api/unit-catalog` and `/api/intake/packages` reuse native Intake handlers, not new network relays. |
| Container overview | `server/api/intermediate_routes.py:169`; `server/analysis/intermediate/overview.py:26` | Reuse adopted membership, exact generations and retained publications for summaries and source links. Treat the candidate-source issues below as unresolved. |
| Existing source-return helpers | `src/lib/intermediate-client.ts:39`, `:52` | Open the exact source record or complete saved work revision; do not recreate these links separately in every card. |
| Review and progress | `server/review/routes.py:256`, `:270`, `:280`, `:330`; `engine/packageprocess/types.go:164` | Per-file P1/P2/P3 decisions and progress are already distinct. A card presents them; the browser does not become another workflow engine. |

Paths in the table are under `modules/Probata/probata/`; `workbench` paths are under `modules/`, and `src/` paths are relative to `modules/workbench/web/`.

Use the existing identifiers as a small shared selection context, rather than a new universal payload schema:

```text
container_id + membership_revision
package_id (unit_id in the canonical reader)
occurrence_id + version_id + generation_id
conversation_id + ordinal/native locator
item_id + revision_id + publication_id for derived works
workflow_id + file_key for processing/review
plan_ref + plan_revision for P2; batch_key + revision for P3
```

Not every action needs every field. Carry the exact fields required by the owning contract and preserve absent/unknown values. A display name, path or list index never substitutes for stable identity. Source spans retain their declared coordinate system. A rename or placement change must not break source links.

TanStack Router should own shareable selection/view/filter state, and Query should own remote reads, mutations and invalidation. Include the actual data-affecting identity in cache keys and, when loaders are used, in validated loader dependencies. Keep transient pane sizes and scroll anchors separate from durable server decisions. Official references: [search parameters](https://tanstack.com/router/latest/docs/framework/react/guide/search-params), [external data loading](https://tanstack.com/router/latest/docs/framework/react/guide/external-data-loading). Apply these ideas within the installed React/Vite stack; no switch to Start or Next.js is needed.

## Donor findings and card fit

| Surface | Reusable investment found | Recommended shape and boundary |
|---|---|---|
| Sources | Dremio port pinned `799ccbda47e6f2e1bfacf1ccbded174e00d4150a`, consumed by `components/catalog/catalog-mode.tsx:5` and `components/studio/intake-mode.tsx:7`. Tree, listing, breadcrumbs and details exist. | Keep the familiar tree → list → selected details flow. Present candidate approval blocks and adopted membership separately. The container is the full dataset under current owner rules; do not inherit the port's older package-as-dataset assumption. Wiki/label writes remain unavailable in `src/lib/intake-capabilities.ts:5`. |
| Messages | Actual SBV-derived `MessageBubble` is used by `components/read/unit-workspace.tsx:157`; its provenance is recorded in `components/sbv/message-bubble.tsx:1`. | Keep native conversation/call/media reading, source fields and corrections in the expanded SBV-centered view. Show coherent message content in the compact summary. Preserve holder-relative direction and format-specific fields. Bubble reuse alone is not full fork parity. |
| AI Context and created works | Canonical reader, container overview, retained publications and full-text work endpoints already exist. `retained-context.tsx:10` maps existing retained context into several workspace sections. | Conversation/topic navigator → full native-role conversation → exact created-work revision and origin. Keep Context distinct from human Messages. Preserve readable full conversations independently of chunking or analysis. |
| Knowledge Processing | Newer RAGFlow adaptation pins `bcbfc676f32168aa16ee9f25231231d31d70b69c`; `WorkspaceChunkReader` consumes `ChunkResults` in `chunk-reader.tsx:47`. Other product consumers also exist. | One card with Proposed/Completed. Proposed is the actual P2 plan and source-aligned boundary review; Completed is retained output with generation, source spans and retrieval inspection. Reuse RAGFlow result/preview composition rather than restoring a separate datasets app. The current page explicitly has no Proposed preview (`page.tsx:311`). |
| Vector and property inspection | Pinned Weavit `VectorView` and turbopuffer `PropertyInspector` adaptations exist. Only their joint Storybook story was found as a TS/TSX consumer. | Secondary inspectors inside chunks/search detail. Reuse named-vector/dimension inspection and Fields/JSON/filter/copy where useful. Do not create new primary cards, vector databases or controllers for these views. Their source is present; product wiring is still missing. |
| Metadata | Canonical source metadata plus P1 decision routes and per-file revision contracts exist. | Compact: missing/conflicting/unapproved fields. Expanded: source value, proposed interpretation, correction and provenance side by side, with per-file approval and relevance. This is an exception/review surface rather than another generic JSON dump. |
| Claims & Knowledge | E1 P3 held-batch decision contract exists; current ordinary summary remains unloaded. | Review queue grouped by conversation/event/kind, with quote, speaker, extractor, alternatives, conflict and exact source. Compare competing accounts side by side. Keep unticked items held and factual/relevance/evidence states distinct. Data availability must be established before populating the card. |
| Timeline | Selected Timesketch fork is retained; `vis-timeline` is installed, but no Workbench runtime import was found in the donor audit. The overview summary is explicitly unloaded (`workspace-summary.tsx:273`). | Use the installed timeline library for time navigation and the fork's event-investigation patterns: event list, window, labels, annotations, saved views and source return. The basic existing package timeline is not full Timesketch adoption. Keep message posting times separate from asserted event dates and discovery times. |
| Graph Relationships | Existing graph module and selection boundary exist. No full current Brain graph acceptance was established. | Bounded graph plus a first-class relationship list and selected assertion/source inspector. Reuse a compatible graph renderer if the existing one cannot supply required behavior. Graph node/edge labels must retain source, kind and review state; do not turn structural package links into interpersonal claims. |
| GPS Location Data | Existing Geo module, MapLibre/ApexCharts/Glide stack and a detailed module-local component inventory. Owner subsequently added Dawarich as a serious functional foundation; its source was cloned and reviewed. | Evaluate keeping Dawarich's Ruby HTTP backend and map/timeline behavior versus adopting its plain-JS MapLibre units into current React. Preserve Propria's advanced source/provider/correction/report work. PostGIS ownership, occurrence mapping and approval semantics are explicit decisions in DAWARICH-COMPATIBILITY.md; no integration or raw-ingest change was performed. |
| Documents | Existing Document Reader destination. Later in this audit, official links resolved Retab UI to `sacha-ichbiah/retab-ui` and Extend UI to `extend-hq/ui`; see the primary-doc matrix. | Original page/readable text ↔ extracted field/span ↔ correction inspector. Evaluate their actual viewer/source-citation/OCR/field-review components before writing custom review machinery. Fields/JSON alone is not page-aligned document review. No new document card is implied by a reader. |
| Audio & Video | Separate approved domain; complete current transcription/player path was not established in this bounded audit. | Standard media player synchronized with timed transcript and speaker/segment inspector. Choose a maintained component for any missing player/editor functionality; retain source and derived transcript revisions. Do not fabricate duration, speaker identity or coverage. |
| Activity & Workflow | Per-member E1 progress includes stage, waiting time, revision, generation, error and review/plan references. | A per-file run table and step detail, with direct links to the exact P1/P2/P3 decision. Keep successful parsing/readability, waiting review and failed downstream stages independently visible. The compact view answers what is happening and what needs attention. |
| Agent Chat | Installed Ant Design X and TanStack AI, shared SessionController, token adapter and portal-based compact/expanded presentation. | The strongest existing example of package reuse with one controller and shared state. Preserve the owner's compact composer/model-picker exception and top-middle placement. Reuse its composition principle without coupling other domains to chat internals. |

Source manifests: `src/donors/{dremio,weavit-ui,turbopuffer-gui}/UPSTREAM.json`, `src/platform-ui/donors/ragflow/UPSTREAM.json`, and the SBV/Timesketch fork `UPSTREAM.md` files. Pins were read from manifests; no blanket maintenance, parity or testing certification is inferred from a pin.

`docs/DONORS.md` currently understates the newer RAGFlow product consumers and says Weavit/turbopuffer are unpinned. Reconcile those rows with their owning session before using the register as an implementation checklist. The file is already modified by concurrent work; this review did not overwrite it. Xplorer remains the separate file-management project, not the Sources picker.

## Display and navigation proposal

Keep the existing charcoal surfaces, Inter type, restrained blue/slate accents, quiet boundaries and density from `src/app/unit-workspace/workspace-tokens.css`. Use semantic `--pw-*` roles and the existing shared grid theme; do not import a donor's global theme or introduce another palette. The older root `design-contract` is not the current Workbench theme authority.

The overview should be a useful selection/status surface. A card shows a short coherent sample or relevant exception, measured counts with scope, and a clear open action. The expanded view supplies the appropriate established workspace: tree/list/detail, source-aligned review, synchronized map/table, timeline/event list or player/transcript. Equal card styling does not require identical contents or forcing every domain into the same three-pane layout.

Preserve the owner's Agent Chat placement and separate Messages/Context domains. Source type and available output should determine reading emphasis. The current twelve-slot grid and distinct Context destination should be evaluated together before proposing any slot change; do not add empty cards or silently replace an approved domain.

```mermaid
flowchart LR
  S[Sources: container / package / file] --> R[Messages / Context / Document Reader]
  S --> W[Activity: per-file stage and wait]
  R --> P1[Metadata: P1 review]
  P1 --> P2[Knowledge Processing: P2 plan]
  P2 --> P3[Claims: P3 held candidates]
  P3 --> V[Timeline / Graph / living work products]
  V --> R
  P2 --> R
  P3 --> R
  W --> P1
  W --> P2
  W --> P3
```

The arrows describe navigation and source relationships. Actual execution remains in the existing Go/Temporal workflow, with the owner's decisions at the existing review pauses. Reading existing output is not gated on finishing later stages.

Counts and status must reflect the actual contract. A canonical record is not necessarily a message; a source account is not an accepted atomic claim; a generated work is not an approved final document. The current overview is bounded, including 20 packages and displayed-work truncation. Use cursors/detail reads and disclose coverage; never turn a returned-page length into a total or a caught read failure into zero results.

For formats and schemas, reuse the current shared registry and owning generated contracts. A format inspector should show the selected format, schema version, native fields and resulting record shape without becoming a second parser configuration system. Human messaging, second-party source perspective and AI native roles retain their separate contracts. Reuse existing JSON Schema/OpenAPI and source-span representations before inventing new DTOs. Any later schema/vocabulary editing UI must follow the registry owner's supported revision/write path; a historical ontology or a donor's field names do not automatically become platform authority.

The backend process donors (SBV, DuckDB, Chonkie, Brain and its external extraction adapters) belong behind the existing engine and registry. Synapse/Taro remain selected investigation references in the donor register; their primary documentation is considered in the expanded matrix, while complete current runtime consumption remains unverified. The expanded review investigates the 127-row historical register with aliases, unresolved identities and documentation-depth limits retained. It does not certify runtime parity or remove selected capabilities.

## Integration findings to resolve before binding new screens

1. **Resolved concurrent-source observation: missing import.** The earlier uncommitted `server/analysis/intermediate/service.py:17` imported absent `server.temporal.intermediate_chunk_activities` and called its obsolete Activity. During this review the E1 owner set those candidate edits aside; current source no longer has that import. The established replacement remains the package chunk-plan path. This was never proof of a deployed failure and is not an outstanding defect on the final source readback.
2. **Resolved concurrent-source observation: response/type drift.** Earlier candidate `overview.py` suppressed chunk-receipt read errors and exposed `chunk_receipts` while the browser required `chunking`. Current readback again exposes `chunking: 'no_chunk_receipt'` and the candidate receipt/error-suppression block is absent. Future P2 integration still needs truthful unavailable/absent/partial/failed semantics; the removed candidate mismatch must not be reported as current behavior.
3. **P2 has a persisted plan but lacks a demonstrated browser read adapter.** `server/temporal/package_chunk_plan_activities.py:324` stores a lossless `payload_json`; `PlanStore.get()` is at `:348`. The audit found no browser GET for that plan in the inspected review/intermediate routes. The small missing piece is an authorized read of the existing plan reference, not another model call, preview engine or receipt format.
4. **Search backend and shell exposure differ.** The shared search module is registered in the Platform app, while `page.tsx` still disables first-class Search. Connect the existing module after verifying its current scope/result contracts; avoid rebuilding search per donor. Runtime search acceptance was not established by this review.

## Suggested implementation order and observable checks

1. Use the final source readback and expanded donor boundaries; the two candidate import/response problems above were removed during this audit. Confirm deployed revision separately, and resolve any remaining P2 read contract with the active engine owner.
2. Complete one linked reading path: adopted container → package → exact conversation/record → complete created work → exact source → Back. Use existing Dremio navigation, canonical reader, retained-work helpers and Query cache. Verify selection, version, generation, scroll and filters survive reload/Back as specified.
3. Bind Metadata/P1 and Knowledge Processing/P2 to the existing per-file waits. Display the stored plan at its actual revision. Correct one field/boundary, read the saved decision back, and verify stale revision gets a visible 409. Keep previously completed output readable while a new plan waits.
4. Bind the P3 held-candidate review when its complete backend path is verified. Check that unticked candidates remain held; source quotes/roles/locators survive; corrections remain after the next extraction; no processing status is relabeled as evidence.
5. Add Timeline/Graph/work-product views over those same accepted identities. Check every event, edge and assertion opens its exact source; message posting time is not substituted for event/discovery time. Reuse compatible visualization components and established interaction patterns.
6. Evaluate Documents and Audio & Video against their actual backend outputs and installed packages before selecting additional donors. Reconcile only demonstrated missing capabilities.

All later installs, builds, lint, tests and browser checks belong in the existing VPS devbox with the exact task source copied in. Use existing services and stores. A successful component build establishes neither donor parity nor a deployed user flow. The decisive acceptance is the real source-linked workflow in the served application, followed by owner review of the appearance.

The research supports this direction with concrete source evidence. Detailed layouts and any card/category changes remain recommendations for discussion; no new design baseline or implementation approval is claimed.
