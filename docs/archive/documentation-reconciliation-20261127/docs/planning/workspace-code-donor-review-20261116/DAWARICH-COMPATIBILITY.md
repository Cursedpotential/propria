# Dawarich compatibility and reuse boundary

Date: 2026-11-16. Research by Codex `/root`, chat `01a1e504-2443-74e2-bf4c-3c57a81257b0`.
Status: **deferred by Matt on 2026-11-16 at12:47EST for later discussion**. Retain this source-backed research; no implementation choice or architecture exception is approved. No install, startup, import, migration or application change was performed.

Dawarich can serve a React application through its existing HTTP API. Ruby is not a reason to reject it or translate the application. The strongest reuse option is to retain its location backend and, initially, as much of its map/timeline interface as possible, then connect Propria's advanced analysis through bounded APIs. Its PostgreSQL/PostGIS data ownership and automatic processing/edit semantics require a concrete architecture decision: retaining the whole backend does not preserve Propria's present SurrealDB-only domain-data rule automatically.

Matt describes its basic functionality as about 85% of the desired experience. That is the owner's assessment of fit, not a measured implementation-completeness percentage. The feature match is substantial enough to evaluate Dawarich as a Geo foundation rather than treating it only as visual inspiration. It is not a replacement for Propria's document, messaging, legal, intake or case-wide review platform.

## Source and verification

- Actually cloned `https://github.com/Freika/dawarich.git`, shallow default branch, to `.local/donor-research/dawarich-20261116/`; immutable HEAD `f6b79c9b826f1d1e1ff7e0e3d7d1b252084dddfe`. The directory is ignored by the Propria repository.
- Read source, package manifests, database schema, route registrations, OpenAPI file and selected upstream tests. Tests were inspected, not executed. Their existence does not establish Propria integration or production reliability.
- Existing Propria deployment configuration names a Dawarich application (`deploy/dwarich/docker-compose.yml`, image `freikin/dawarich:latest`). Coolify's read-only application inventory returned `dwarich`, UUID `qydeoikhl57nxtqyepn05gyz`, `running:healthy`. The running image/revision and authenticated feature behavior were not checked. That deployment is not assumed to equal the cloned revision.
- Unity `platform_bldr.code` was read before source review. The reviewed index reported Propria `c88add8a8`, 86,666 entries and 442,973 lexical/Temporal-name call edges. Main advanced during research; direct current source checks supplement this older index. Its Dawarich results chiefly identify the existing deployment and owner-admin helper, not a completed application bridge.

All Dawarich paths below are relative to that pinned checkout. [Pinned upstream tree](https://github.com/Freika/dawarich/tree/f6b79c9b826f1d1e1ff7e0e3d7d1b252084dddfe).

## Actual stack and interface

| Concern | Dawarich at the pin | Current Propria Workbench | Consequence |
|---|---|---|---|
| Application | Rails `~> 8.1.3`; Ruby development instructions name 4.0.9 | React 19, TypeScript, Vite; existing unified FastAPI host and Go/Temporal engine | Normal HTTP integration is viable; Ruby does not execute inside React. |
| Frontend | Turbo/Stimulus, Rails templates, Tailwind/DaisyUI; substantial plain JavaScript map modules | React components, `--pw-*` tokens, TanStack Router/Query | Whole Rails screens need hosting/embedding or adaptation. Plain JS modules can be wrapped without translating Ruby. |
| Map | MapLibre GL 6.16.0 in `package.json` | MapLibre GL 5.21.1 in Workbench manifest | Shared rendering model; APIs, tile refresh and plugin behavior need version-specific verification. A common library name is not drop-in compatibility. |
| Data | ActiveRecord plus PostgreSQL/PostGIS geography/geometry, JSONB, indexes and SQL | SurrealDB domain data; original bytes in B2; PostgreSQL process journal | Full backend reuse retains a real PostGIS dependency. Swapping the database is substantial backend work. |
| Jobs/realtime | Sidekiq/Redis, Rails jobs/callbacks and broadcasts | Go-started Temporal Activities; current API/query state | Keep one owner for each processing operation. A request starting a background job needs a durable completion/readback contract. |
| API | `/api/v1`, JSON reads/writes, API-key/Bearer authentication, pagination, OpenAPI | Unified API and platform authorization | Platform adapter can authenticate and scope requests; credentials remain server-side. A generic proxy alone does not establish source scope or write authority. |

Primary files: [Gemfile](https://github.com/Freika/dawarich/blob/f6b79c9b826f1d1e1ff7e0e3d7d1b252084dddfe/Gemfile), [package.json](https://github.com/Freika/dawarich/blob/f6b79c9b826f1d1e1ff7e0e3d7d1b252084dddfe/package.json), [schema](https://github.com/Freika/dawarich/blob/f6b79c9b826f1d1e1ff7e0e3d7d1b252084dddfe/db/schema.rb), [routes](https://github.com/Freika/dawarich/blob/f6b79c9b826f1d1e1ff7e0e3d7d1b252084dddfe/config/routes.rb), [OpenAPI](https://github.com/Freika/dawarich/blob/f6b79c9b826f1d1e1ff7e0e3d7d1b252084dddfe/swagger/v1/swagger.yaml), [API authentication](https://github.com/Freika/dawarich/blob/f6b79c9b826f1d1e1ff7e0e3d7d1b252084dddfe/app/controllers/api_controller.rb).

## Functionality worth preserving

| Capability | Source checked | What to retain and boundary |
|---|---|---|
| Points and bounded history | `services/api/points_api.js`, `Point`, API points routes | Paginated reads, import scoping, progress batches, area selection, explicit truncation and coordinate/accuracy/device fields. Preserve original occurrences even where the donor deduplicates its working points. |
| Tracks and map layers | `layers/base_layer.js`, `points_mvt_layer.js`, `tracks_mvt_layer.js`, `Track` | MapLibre source/layer lifecycle, tiled point/track rendering, heatmap and error handling. Tile URLs, epochs, property names and IDs belong to the backend contract. |
| Visits, places and trips | `VisitsController`, `Visit`, `Place`, `Trip` | Established visit/place editing, grouping and navigation. A visit's donor status is a domain label; it cannot confer Propria analysis/evidence approval. |
| Daily chronology | `TimelineController`, `Timeline::DayAssembler` | A structured day feed of visits/journeys/notes, summary and bounds, including cross-midnight shares and timezone-aware grouping. The API currently limits a request to 31 days; implement windowed navigation rather than silently truncating history. |
| Replay and linked selection | `managers/replay_manager.js`, controller `timeline_map_bridge.js` | Day/minute indexing, repeated fixes within a minute, map/feed linkage and selection. Adapt timezone and exact-record links to Propria. |
| Geometry helpers | `utils/route_segmenter.js`, `flight_arcs.js` | Existing route breaks, distance and antimeridian handling. These are candidates for selective real-code reuse with their dependency closure. They do not replace retained native paths or supply verified road-snapped speed. |
| Correctable map edits | `Points::Move`, `editing/point_edit_history.js` | Revision checks, stale-edit errors and undo/redo behavior are valuable proven shapes. `Points::Move` mutates the donor working point and recalculates the track; Propria must preserve the recorded value and record a correction separately. |

The API client is a concrete integration surface: `ApiClient` sets `baseURL = '/api/v1'` and mixes in point, track and visit/place APIs. Its translation, toast, privacy-zone and import-map dependencies need adapters in a Vite import. `ReplayManager` is ordinary JavaScript with i18n/day-navigation dependencies. `PointsMvtLayer` extends the donor `VectorTileLayer`, whose tile URL and freshness behavior is server-coupled. These files are reusable units, not already packaged React components.

The pinned source includes Ruby specs and JavaScript tests for map layers, timezone replay, timeline selection and revision-aware edit history. Some inspected tests use stubs/fake services. This is upstream regression material to preserve, not live acceptance evidence under Propria's no-mocks testing rule.

## Both integration directions

| Direction | Amount reused | New work | Assessment |
|---|---|---|---|
| Extend Dawarich's existing Geo application with Propria analysis | Most of its backend and map/timeline screens | Source identity bridge, platform auth/context, advanced analysis links/panels, design adaptation and correction/review commands | Highest immediate preservation of the functionality Matt already likes. Keep advanced case analysis in its existing Propria services. Avoid rebuilding those services in Rails. |
| Keep Ruby backend; show Geo in Propria React | Backend plus selected JavaScript map/replay/geometry modules | Unified API adapter, source mapping, React lifecycle wrapper, native controls/inspectors and styling | Strong long-term candidate when the common Workbench experience matters. Retains algorithms and services; more UI work than retaining the original screens. |
| Bring selected Dawarich JS into the current Geo module | Map utilities/layers/replay subset | Adapt current Geo DTOs, dependencies, tile support and React ownership | Fits the existing storage/engine direction most closely. Reuses less backend functionality. Do this by capability gaps, not wholesale file copying. |
| Port Rails backend to TypeScript, Go or Python | Concepts, schemas and algorithms by translation | Reimplement ActiveRecord/PostGIS queries, jobs, callbacks, APIs and regression coverage | Largest custom-code burden. No source evidence justifies choosing this first. |
| Ruby WASM, Opal or a desktop-bundled runtime | Little usable Rails service infrastructure | Rails/native-gem/database/runtime compatibility and packaging | No advantage for this server-backed web application. HTTP already provides the needed language boundary. |

**Recommendation:** evaluate the first two options as the leading reuse paths. Keep Ruby intact during the evaluation. The next decision is whether Dawarich may retain a PostGIS working projection, or whether Propria's existing storage rule must remain literal for this feature. The latter makes selective JavaScript reuse the practical first step; replacing PostGIS while claiming to retain the whole backend would hide a rewrite. No architecture exception is approved by this report.

## Linkage and ownership proposal

```mermaid
flowchart LR
    W[Propria workspace and Geo surface] --> A[Unified Platform API]
    A --> D[Dawarich HTTP API]
    A --> X[Existing advanced analysis and review APIs]
    D --> P[(Dawarich PostGIS working projection)]
    X --> S[(SurrealDB domain data and decisions)]
    T[Go and Temporal processing] --> A
    B[Retained originals in B2] --> T
    S -. approved source mapping and projection .-> P
```

This is a proposed service boundary, not a deployed bridge. The PostGIS projection is the explicit exception under consideration. It would be rebuildable from adopted, versioned inputs and approved corrections; it would not become a second authority for source identity, container membership or evidence.

Carry the existing container/package/member/version/generation and native occurrence locator through the adapter. Add the donor instance/import/point/visit/track identity as a mapping, never replace the native identity with a donor integer ID. Preserve one-to-many occurrence mappings: `Point` enforces uniqueness by user, timestamp and location, so two source occurrences may collapse to one donor working point. `raw_data` and `import_id` are useful, but do not establish lossless package membership or per-occurrence provenance by themselves.

Keep context/analysis/evidence stage in Propria. For example, editing a suggested visit in `VisitsController#update_visit` automatically supplies `status = 'confirmed'` when the status is omitted. That is a donor interaction rule, not Matt ticking a held P3 candidate. Likewise, donor deletes and point dragging must operate on a correctable projection or explicit platform correction, with recorded/provider values retained. No import or derivation starts before package adoption.

Propria owns route/search state and server-query state in a React integration; a wrapped donor map owns its MapLibre instance and its listeners. Define mount/update/dispose once, and connect selection callbacks to the existing URL state. Avoid simultaneous Stimulus and React control of the same DOM/map instance. MVT requests require same-origin scoped access as well as ordinary JSON requests; exposing a broad donor API key to browser code is unnecessary.

The current Geo code already has useful advanced behavior to retain: Recorded/Verified interpretations, source/provider inspection, revision-aware location assignments, multi-source/device analysis, report templates and saved report runs. Current `server/geo/AGENTS.md` correctly states that analysis-run results are session-cached, whereas report runs are durable. Moving basic location functionality to Dawarich does not make those analysis runs durable automatically.

## Concrete next proof, before choosing a transplant

1. Identify the running Dawarich version and verify its API against the pinned source; use the existing VPS devbox for any code execution. Do not install a second test service or use production as a test sandbox.
2. Make a capability checklist from the actual screens Matt wants: history browsing, map/feed selection, visits/places, replay, import scoping and editing. Compare each to current Propria behavior and mark essential versus optional. The 85% assessment needs this operational definition before estimating work.
3. Read one bounded already-authorized source window through a platform adapter. Verify count, timestamps/timezone, coordinates, device identity, duplicate occurrences and exact-source return independently. No import, normalization or write is implied by this read proof.
4. Demonstrate one selected donor map/replay unit inside the React lifecycle, including an empty range, failed request, repeated timestamp, cross-midnight/antimeridian case and Back/reload selection. Keep its test/source provenance pinned.
5. Separately demonstrate a reviewed correction with stale-revision handling and readback of both recorded and corrected values. Only after that decide which application owns the operator edit flow.

The research establishes compatible architectural seams and specific reusable code. It does not establish a working integration, a passing build, runtime performance or owner acceptance.
