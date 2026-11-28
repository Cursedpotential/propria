# Donor functionality, amount and integration boundaries

Date: 2026-11-16. Codex `/root`, chat `01a1e504-2443-74e2-bf4c-3c57a81257b0`, with the explicitly requested Research delegation.
Status: research and recommendations. No new donor installation, application implementation, purchase, service, data migration or deployment is selected by this document.

Matt's governing direction is to fit cards to actual backend output, minimize hand-rolled code, and reuse established shapes, formats and functionality. A donor can contribute an intact application, a library, real component code, or a useful pattern. The amount must be explicit. The historical register's one-line disposition is reconciled against primary documentation rather than treated as a command to transplant everything.

## Full register coverage and reading depth

| Register range | Detailed findings | Coverage interpretation |
|---|---|---|
| Rows 1–25 | [DONORS-001-025.md](DONORS-001-025.md) | Every identity investigated; includes five core readers/document donors. morluto is an unresolved profile; the Messenger topic is a listing. Several broad UI catalogs have overview-level coverage only. |
| Rows 26–85 | [DONORS-026-085.md](DONORS-026-085.md) | Charts, rendering, media, animation and utility families; aliases remain mapped to their original row numbers. Ambiguous demos require an exact source before a code recommendation. |
| Rows 86–127 | [DONORS-086-127.md](DONORS-086-127.md) | Interaction/calendar, selected app/grid/timeline donors and extraction tools; later backend additions included. goin18/naufal identity limits remain explicit. |
| Later design-register additions | Table below | Cloudscape, Carbon, assistant kits/SDKs, BoardUI and Ginexys; primary documentation opened during this audit. |
| Owner-added Dawarich | [DAWARICH-COMPATIBILITY.md](DAWARICH-COMPATIBILITY.md) | Actual repository cloned at immutable revision; both extension directions, JS components and Ruby HTTP reuse assessed. |
| Later 152-entry register | [REGISTER-152-SUPPLEMENT.md](REGISTER-152-SUPPLEMENT.md) | All25later aliases/families mapped, with three additional development-tool leads; historical mentions do not authorize152integrations. |

The source register is `docs/planning/workbench-rebuild-20261018/DONOR-ADOPTION.csv` (127 data rows). Coverage means a row was investigated and its evidence/limits recorded. It does not mean all 127 are distinct applications, all documentation was available, or every component/test in a broad catalog was read. No blanket claim of battle-tested behavior is made from a README. Existing donor pins, actual consumers and backend entry points are recorded separately in [REVIEW.md](REVIEW.md).

Documentation-backed descriptions below are separated from this review's proposed Propria use. Current docs can differ from the pinned source already copied into Propria; implementation must use the selected revision, not assume a current website certifies that copy.

## Later UI and agent families

| Donor and primary documentation | Documented functionality / operation | Proposed amount and useful fit | Boundary / reading limit |
|---|---|---|---|
| [Cloudscape split view](https://cloudscape.design/patterns/resource-management/view/split-view/) and [details hub](https://cloudscape.design/patterns/resource-management/details/details-page-as-hub/) | Collection plus contextual panel; detail page previews related resources and links to full lists | Pattern inspiration for Sources/Search inspectors, related outputs and source-linked expanded destinations | No whole Cloudscape component/theme migration. Its interactive hub defaults do not override Propria's read-only compact cards. Both pattern documents read. |
| [Carbon data table](https://www.carbondesignsystem.com/building-blocks/core/components/data-table/guidelines) | Sorting, toolbar, selectable rows, expandable detail and single/batch actions; distinct from a spreadsheet | Interaction inspiration: focused preview versus checked membership; clear batch scope and contextual toolbar | Keep Glide for heavy editable grids. No Carbon theme/runtime just for this behavior. Official guidance/variants read. |
| [CopilotKit](https://docs.copilotkit.ai/) and [human input](https://docs.copilotkit.ai/human-in-the-loop) | React agent interface, shared state, tool rendering and approval/input responses; client-tool and backend-interrupt patterns | Conditional assistant integration for a specific missing tool/review interaction; whole chosen adapter only if it reduces current controller work | No second chat history/controller or replacement native reader. Its conversational input is not the durable Temporal P1/P2/P3 approval contract. Overview/HITL examples read; no deployment proof. |
| [Prompt Kit README](https://github.com/ibelick/prompt-kit) | Source components added through shadcn CLI, imported locally for AI interfaces | Part: a missing composer/message/tool component; otherwise reference | No separate runtime/backend implied. README/install example read; supplied llms-full URL was inaccessible in the prior review, and a full component-by-component audit is not claimed. |
| [assistant-ui architecture](https://www.assistant-ui.com/docs/architecture) | Components consume runtime context; local/external-store and protocol adapters connect backends; persistence can be hosted or own-store | Conditional components plus external-store adapter if there is a demonstrated advantage over installed Ant X/TanStack AI | No mandatory cloud or second source of conversation state. Adopting its components entails its runtime interface; they are not all free-standing markup. Overview and architecture read. |
| [AI Elements](https://github.com/vercel/ai-elements) | Shadcn registry copies React conversation/message/reasoning/code components; examples use AI SDK | Part: selected compatible component only | Current README announces deprecation at end of November 2026 and movement to shadcn/ui. Resolve the successor/pin before new adoption. README read; no framework migration from its Next examples. |
| [Vercel AI SDK](https://ai-sdk.dev/docs/introduction) | TypeScript provider/model abstraction, structured output/tool calls/agents and UI hooks/streams | Alternative runtime adapter only for a named capability gap | Do not layer its state on top of the current chat controller or replace Go/Temporal processing. Documentation describes current v7; installed source compatibility is a separate check. Overview read. |
| [TanStack AI](https://github.com/TanStack/ai) | Composable TypeScript provider adapters, streaming/chat/tool/structured/multimodal APIs and framework bindings | Retain installed chat integration; add only the selected package capability when required | Current README lists more than the installed feature set. No automatic upgrade or second agent engine. README read after a guessed docs URL failed. |
| [Ant Design X](https://x.ant.design/docs/react/introduce/) | Separate React UI, streaming Markdown, SDK and structured card packages | Retain current UI/Markdown use with one SessionController and local token adapter; selected missing components | Presence of its SDK/card renderer does not require adopting them. No second streaming state or donor-wide styling. Official current 2.10 overview read. |
| [OpenAI SDK ecosystem](https://developers.openai.com/api/docs/libraries) | Official API clients and language integrations; separate agent/chat products have their own APIs | Whole official client library where an existing provider/API integration needs it; reference for typed/streaming tool interfaces | This broad family does not select a styled kit or change owner choice of CopilotKit. No new model route or ChatKit migration inferred. Official SDK docs read; exact product/API remains conditional. |
| [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview) | Python/TypeScript library runs Claude Code capabilities: agent loop, tools, sessions, permissions/hooks | Bounded selected agent-service integration if needed, through existing platform tools | Not a styled UI library or replacement durable processing workflow. Distinguish Agent SDK from API client SDKs. Overview read; no installed/runtime claim. |
| [BoardUI table](https://www.boardui.com/components/data-table), [grid](https://www.boardui.com/components/data-grid), [catalog](https://www.boardui.com/components) | Copyable React/Tailwind controls; TanStack Table block with sorting/selection/pagination, and editable spreadsheet/range patterns | Pattern inspiration and one selected compatible block; its table's logic/render split is useful | Do not duplicate existing Glide or import a whole theme. Free/Pro assets differ; no purchase assumed. Catalog and both concrete component pages read. |
| AdminLTE chart roundup → [actual shadcn Chart](https://ui.shadcn.com/docs/components/chart) | Roundup is discovery; the technical chart source is shadcn/Recharts | Treat as row 13 reference, not another donor/runtime | Primary chart docs reviewed in row 13. No new package because an article lists it. |
| Ginexys [Table IDE](https://github.com/canworkstudios/table-ide) | Browser table import/edit/reshape, multi-format export, selection/undo and node/draw modes | Deferred Part/reference for legal/document table work, especially correction/export interaction | Existing grids remain primary. No whole app or claimed MCP integration. README input/output/features/docs map read. |
| Ginexys [Construct](https://github.com/canworkstudios/construct) | Vanilla browser vector/schema/diagram editor with engineering geometry and import/export | Deferred inspiration for an actual diagram-editing need | Not a case relationship graph engine; no mobile/3D program added. README purpose/start/architecture references read. |
| Ginexys [Document Workbench](https://github.com/canworkstudios/doc-extractor) | Browser PDF reconstruction with structure/geometry/reading order, editable HTML/SVG regions and source/visual-diff coordination | Deferred Part/reference for later document correction/back-annotation; compare Retab/Extend and current reader first | No default replacement extractor, no asserted finished API/MCP bridge, and no whole suite installation. README pipeline/source/coordinate references read; exact packaged extension behavior unverified. |

## Existing MapLibre plugin boundaries

These are already named in the current Geo component inventory. Their official READMEs were read as an additional check; this is not an instruction to install or upgrade them.

| Plugin | Documented operation | Amount / fit / stopping point |
|---|---|---|
| [MapLibre geocoder](https://github.com/maplibre/maplibre-gl-geocoder) | Control calls a supplied geocoder interface returning Carmen GeoJSON; supports forward/reverse/suggestion/place-ID methods | Whole UI plugin with the existing local visited-place adapter. It supplies a control, not a geocoding provider or verified place registry. No remote service change inferred. |
| [Nazka spiderfy](https://github.com/nazka/map-gl-js-spiderfy) | Spreads cluster leaves inside the map canvas, with selected/hover leaf callbacks and configurable limits | Whole selected plugin for stacked visit selection. It requires a clustered source; it is not automatic provenance grouping or evidence of separate places. Preserve leaf occurrence IDs and bounded expansion. |
| [WaterGIS export](https://github.com/watergis/maplibre-gl-export) | Map export control; bundled dialog and renderer provide image/PDF output, with separate maplibre2svg work in the monorepo | Whole installed export control. Inspect supported formats at the selected version. Exported map is a view/derived work; add current scope/basis/source attribution through the existing export boundary. No report engine replacement. |
| [Temporal control](https://github.com/mug-jp/maplibre-gl-temporal-control) | Named frames refer to layers already added to the map; next/previous/play/pause/goto toggle them | Whole selected playback control, with Propria-owned selected day/frame. Recreating the control requires restoring state; it is not a chronology engine or Temporal workflow. |
| [MapLibre theme](https://github.com/lhapaipai/maplibre-theme) | CSS control themes, dark mode, CSS variables, scoped variants and selectable icon sets | Selected CSS/theme bridge to `--pw-*` and current icon choice. Scope it to maps; no application-wide theme takeover. |

## Reconciled implementation boundaries

1. **Source reading and selection:** keep the existing Dremio-derived browsing path, native SBV/AI-context readers and exact-source navigation. Carbon/Cloudscape supply established interaction anatomy. They do not become catalogs, evidence authorities or another router.
2. **Metadata and output review:** reuse compatible source-linked viewer/field components from Retab or Extend, and existing form/filter/stepper primitives. The backend supplies per-file revision, native source value, proposal and decision. A UI edit never silently changes stage or approves a different generation.
3. **Knowledge Processing:** retain Chonkie/engine ownership and the current RAGFlow preview/results subset. P2 Proposed needs a stored-plan read contract; Completed opens a retained generation. Vector/property viewers are secondary inspectors. No extra RAG/vector application is needed to display those outputs.
4. **Investigation:** timeline and graph use established renderers plus source-linked event/assertion inspectors. Timesketch/Synapse/Taro provide domain behavior to preserve selectively under current store/engine contracts. Scheduling calendars and financial charts cannot substitute for uncertain investigative time.
5. **Geo:** retain the Dawarich source comparison for later owner discussion. Matt deferred its integration at12:47EST. Existing Geo behavior remains a reuse input; no Dawarich work is part of the active frontend lane.
6. **Agent Chat:** installed Ant X plus TanStack AI already illustrates low custom-code composition. Other kits remain eligible for a specific missing capability; one controller/history/stream owner is required per conversation surface.
7. **Processing tools:** prefer an established library or existing connected service for the actual format. It runs after package adoption behind an engine Activity. Detector candidacy never triggers extraction, and adopting a converter does not select its whole orchestration/server stack.

For any selected unit, the smallest useful review record is: exact upstream/pin and files, retained capability list, required dependencies, source/output/selection mapping, token/lifecycle mapping, observed parity and upgrade owner. This is a compatibility and maintenance record, not an instruction to install every eligible donor or invent another approval flow.

## Data and display shapes

Use established shapes where they match the backend. Do not collapse different semantics into one generic card schema:

| Backend output | Established presentation | Linkage needed |
|---|---|---|
| Container/package/file catalog | Tree/list/detail and related-resource hub | Container, package/member identity, exact version and stage |
| Source-native conversation | Virtualized messages, date/search seek, media detail | Conversation plus exact native record/role/occurrence; full source return |
| P1 metadata decision | Typed field comparison/correction form | File, decision revision, recorded/proposed/corrected value |
| P2 plan and chunks | Source-aligned boundaries; completed results and inspector | Plan revision, generation, start/end locators, speaker and dates |
| P3 held candidates | Selectable review queue with source preview | Batch revision, candidate IDs, kind/quote/provenance, explicit tick decision |
| Timeline event/assertion | Time window plus event list and evidence/source detail | Event time/uncertainty distinct from posting and discovery times |
| Geo observations/derivations | Synchronized map, daily feed/table and selected feature | Native occurrence and donor mapping, timezone, Recorded/Verified basis |
| Document extraction | Page/text plus field/region overlay and correction inspector | Source version, page coordinate system or text span, output/decision revision |
| Audio/video transcript | Player plus timed transcript and speaker/segment detail | Original media version, time interval, transcript revision/source |
| Run progress | Per-file stage ladder/table and decision links | Run/member, stage, wait/error and actual P1/P2/P3 references |

The custom work left is principally these adapters, exact identities, state/lifecycle composition and Propria's review decisions. That is the intended boundary: reuse decoding, rendering and interaction machinery; build only the product-specific connection and behavior that the donor cannot supply.

The sibling historical-resource inspection was completed privately. Its content is not copied, quoted or committed here; current recommendations are supported by the current code and public documentation cited above and in the detailed matrices.
