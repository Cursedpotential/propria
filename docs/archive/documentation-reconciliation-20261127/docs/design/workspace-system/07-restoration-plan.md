---
status: proposed-for-owner-approval
version: 1.0.0-rc.1
---

# Restoration plan and implementation map

**UI work has not started.** The owner requires the completed design system and approval first. This is a concrete sequence for after approval, with current source evidence and unverified bindings separated. It is not a claim that the live main page has been fixed.

## Read-only baseline

The inspected checkout was `main` at `dd8673657025be9185cbac8e337ea11b98f52a01`. The working tree contains concurrent changes, including root/module routers, shared design guidance and a native ChatGPT panel; none are owned or overwritten by this package. Source inspection used narrow searches and exact-file reads. The Smart Explore launcher was unavailable at its configured path, so bounded source searches were used as fallback. No case storage was scanned.

The two visual artifacts inspected are the owner-approved PNG and the owner's supplied October 29 empty-state capture. The older capture demonstrates visual differences, but does not establish today's deployed state. The approved first row starts around y=140; the older empty implementation starts around y=165, with stronger borders and more blue-gray surfaces. Empty and populated states are not interchangeable acceptance evidence.

## Existing source map

Paths below are relative to `modules/Probata/probata/modules/workbench/` unless stated otherwise. Line locations are navigation hints from inspection, not immutable references across concurrent edits.

| Responsibility | Existing source | Observed limit |
|---|---|---|
| Main shell/card registry | `web/src/app/unit-workspace/page.tsx` (registry ~54, shell ~131, render ~173); `web/src/app/datasets/page.tsx` aliases it | Current nine-card registry needs approved naming/domain reconciliation; no twelve-card implementation exists here |
| Shell CSS | `web/src/app/unit-workspace/workspace.css`; main/Storybook import `web/src/app/globals.css` | Multiple font/color sources; nested `.pw-shell .ds-*` rules affect donor interiors; no inspected import from shared design-contract tokens |
| Sources | `SourcesCompactCard`, `SourcesView`, `useSourcesLive`, CatalogMode/IntakeMode | Preserve existing selection/membership/placement contracts; do not rewrite workflow to fit PNG sample |
| Metadata | `components/context/context-source-metadata.tsx`, `useContextSource`; `lib/context-reader-client.ts` | Retained ContextSelection branch exists; raw-source metadata summary needs explicit mapping |
| Messages | `ContextMessageReader`, `SourceMessagePreview`, SBV message-browser | Existing raw/retained branches; validate actual source type and full return behavior |
| Context | `web/src/app/read/page.tsx`, `components/packages/ai-context-package-workspace.tsx`, `AiMasterReaderHost`, `lib/ai-master-reader-model.ts` | Existing source locators/native roles/generation bindings; new compact Context summary/reference-role operation not verified |
| Knowledge Processing | `app/unit-workspace/chunk-reader.tsx`, UnitIntakeWorkspace datasets, RAGFlow donor components | Compact chunks placeholder; complete Proposed/validation/execution/Completed contract not established |
| Provenance / Timeline / Claims / Graph | Branches in main registry currently fall through to placeholder | Source data elsewhere does not establish this card's integration |
| Activity | UnitProcessProgress mounted at both sizes | Must split read-only compact summary from expanded operational controls |
| Geo Data | `modules/vestigia-geodata_processor/vestigia/ui/src/app/page.tsx`, map/table/control components and events/bounds routes | No Workbench adapter located; returned event counts are not requested points/paths/visits summaries |
| Search | `web/src/router.tsx`, `components/mobile/search-view.tsx`; intake search clients and discovery/retrieval/knowledge methods | `/m/search` is a notice with links, not a working search; no first-class desktop search found |
| Catalog and live B2 browse | `api/app/runtime/intake_containers.py` roots/tree/catalog routes | Live one-level paginated B2 browsing exists; general live uncataloged filesystem query not established |
| Indexed search | `api/app/runtime/intake_discovery.py`, `api/app/service/intake_discovery.py`, `web/src/lib/api-client.ts` searchDiscovery | Upstream `/filesystem/search` searches an index; no inspected UI caller |
| Audio & Video / Photos | No dedicated source map certified by this scoped check | Media binding evaluated in its own slice; Photos deferred |

Do not rewrite backend stores, authentication or deployment topology to solve presentation. Existing service status must be checked at the start of each integration slice; an earlier agent's “deployed” report is not proof that its exact UI call path works now.

## Ordered delivery after approval

| Slice | Concrete result | Required proof before calling it complete |
|---|---|---|
| 0. Activate approved baseline | Record approval; add exact package pointer to Workbench router; bind scoped tokens; preserve unrelated products | Manifest identity and reviewed router/token diff; no stale design authority in the active brief |
| 1. Restore shell and compact overview | Match reference surfaces/type/spacing/proportions, approved names and expanded domain layout; meaningful real read-only summaries where data exists | Equal-state screenshot comparison, keyboard/zoom checks, truthful empty/unsupported states; no donor-function regression |
| 2. Complete Sources and navigation | Select/Stage/Accept/later placement, whole-row preview, metadata and return-state behavior | Real selected source, membership receipt and independent placement state; return without lost draft |
| 3. Complete Messages / Context / Document Reader | SBV human reader, native AI master reader, created-work/reference views and exact source reading | Exact-hit opening and return for each source type; revisions and original locators verified |
| 4. Deliver first-class Search | Unified lane/results design, processing status, capability-aware live discovery and intake handoff | Indexed + processed + uncataloged discovery cases; partial failure, truthful coverage and completed intake round trip |
| 5. Complete Knowledge Processing | Real Proposed preview/validation and Completed results/retrieval | Proposal/input binding, stale-plan rejection, output/readback and source-span comparison |
| 6. Complete time/geo/relationship/analysis views | Adapt actual donors and existing outputs; map/table/claim/source relationships | Scoped metric definitions, real adapters, provenance, text alternatives and corrections |
| 7. Complete Audio & Video | Source player, transcript lifecycle, timestamps, supported processing controls | Real retained transcript/readback, partial segments, source-time search and correction history |
| Later. Photos and legal editing | Separate owner-reviewed requirements, donor evaluation and integration plans | No premature app adoption; Ginexys license/API/MCP questions resolved if selected |

This is an order of implementation, not permission to postpone foundational Search into an indefinite backlog. Its source contracts can be evaluated alongside the reading slice after approval, but UI ownership remains bounded. A disconnected card is not reported as a completed feature; the source map/gaps stay visible until real integration passes.

The [container-linked derived workspace](09-container-derived-workspace.md) is a shared dependency of slices 2, 4 and 5: Sources owns the Originals/Extractions/Derived Works navigation, the existing durable processing path owns retained-output → source-catalog → content-index publication, Search owns lookup/coverage, and Knowledge Processing owns proposed/completed output presentation. Establish exact identity, readback and partial-publication recovery before declaring any of these slices integrated. No duplicate payload store is introduced.

## Binding gaps to resolve without changing the approved design silently

- Durable summaries for domains currently rendered as placeholders.
- Exact proposed-chunk plan/validation/execution contract and comparison to completed generations.
- Shared metadata raw/retained mapping and reference-role revision operation.
- Container-to-SurrealFS scoped-root binding, source-catalog output projection, content-index receipts and retry/reconciliation of partial publication.
- Search result identity/status across catalog, index, live storage and processed outputs; uncataloged live-query capability beyond folder browsing.
- Vestigia adapter and distinct point/path/visit totals, temporal/coordinate uncertainty.
- Media processor/transcript APIs, segment provenance and edits.
- Source document donor identities (Retab/Extend), chunk/vector donor pins, and any licensed component selection.

If a gap exposes a contradiction in the card's category or workflow, discuss it with Matthew before changing the design. Do not fill a missing contract with fabricated metrics, browser-only “success”, hidden auto-processing or an unrelated legacy endpoint.

## Release boundary

Only after source edits, required checks and review: verify target/revision, main-only deployment and rollback through the current governed release path. Browser proof uses the existing VPS environment. No release, service restart, source migration, schema change, data move or model call is performed by this design delivery.
