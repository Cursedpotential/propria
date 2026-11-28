---
status: proposed-for-owner-approval
version: 1.0.0-rc.1
---

# Donor and reference register

Propria is a custom synthesis. No donor is a complete design solution. Use real donated code where chosen, preserve useful behavior, and adapt its domain model, interaction and appearance to the actual workflow. A single surface can draw from several donors. A donor's default theme never outranks the approved PNG.

The standing application choices are in [DONORS.md](../../DONORS.md). Its old whole/part/likeness labels do not override the owner's November 5 instruction to adapt and combine. Browser components operate as UI; server processing still follows the current Propria API/Activity contracts. Do not interpret “donor” as requiring a browser control to execute inside Temporal.

## Required adoption record per component

Before implementation, record upstream repository and immutable revision; exact component/files; license/notice for that revision; source capability checklist; behavior retained; Propria adaptations; API/state mapping; token mapping; accessibility obligations; test evidence; and upgrade ownership. Reference-only ideas are labeled as such. A component being eligible does not mean it is selected, installed, wired or accepted.

Adapting appearance must not remove important donor capabilities. If functionality needs to be deferred, name it in the slice review instead of shipping a reduced imitation under the donor's name. Do not install every candidate library or run parallel chat runtimes just to say all sources were used.

## Established donors and source map

Paths below are relative to `modules/Probata/probata/modules/workbench/web/` unless stated otherwise. They were inspected for source use on November 5; they are not runtime acceptance receipts.

| Domain | Contribution and source | Adaptation / current limit |
|---|---|---|
| Sources | Dremio tree, listing, breadcrumb, details, wiki/labels; `src/donors/dremio/UPSTREAM.json`, `CAPABILITIES.md`; pin 26.0.5 / `799ccbda`; imports in `components/catalog/catalog-mode.tsx` and `components/studio/intake-mode.tsx` | Keep browsing richness. Replace Dremio domain semantics with independent preview/selection/stage/accept/placement. Wiki/label mutations require actual BFF support. |
| Messages | SBV fork and `src/components/sbv/message-browser.tsx`; reader/toolbar and native message/media behavior. Provenance: `modules/Probata/probata/modules/forks/sbv/UPSTREAM.md` | Human communications remain native. Add whole-row interaction, visible view controls, exact-source return and shared metadata. AI context uses its separate master reader. |
| Context | Existing `ai-context-package-workspace.tsx`, `AiMasterReaderHost`, RAGFlow `TxtPreviewer` subset where actually imported | Preserve roles, topics, branches, created works and source occurrences. Add working/reference role and source-linked revisions; do not treat a chat UI SDK as the historical-source reader by default. |
| Knowledge Processing | RAGFlow chunk/results/preview/configuration/retrieval UI; `src/app/unit-workspace/chunk-reader.tsx`, `platform-ui/donors/ragflow/UPSTREAM.json` | Preview subset pin `bcbfc676f32168aa16ee9f25231231d31d70b69c`; dataset register separately cites `94369fc`. Reconcile per component. No RAGFlow server adoption. Add reproducible Proposed / Completed semantics. |
| Chunk/vector inspection | turbopuffer-gui and Weavit UI | Owner-selected contributions; exact source identity/pins and capability inventory remain implementation prerequisites. Do not substitute an invented lookalike. |
| Source documents | Retab and Extend extraction/preview/markup/review behavior | Exact repository identities remain unresolved in the donor register. Preserve as product references until source can be identified. Original documents open from Sources/Search; no new document card assumed. |
| Timeline | Timesketch investigation/analyzer capabilities | Owner's later option B: React vis-timeline with approved Surreal adapters/Activities, not an automatic whole OpenSearch deployment. Preserve investigative behavior through a capability checklist. |
| Geo Data | `modules/vestigia-geodata_processor/vestigia/ui/src/app/page.tsx`: MapView and ResultsTable; map controls, legend, scrubber and KnownPlaceEditor | Reuse existing product work. Current events API reports events/page counts; no verified Workbench points/paths/visits summary or adapter. Do not transplant its runtime or data source unexamined. |
| Claims / investigation | INITE Brain, Synapse and Taro | Keep source/assertion/provenance semantics. Live readiness, selected components and source bindings must be checked at the slice; historical deployment is not full UI integration. |
| Shared controls | shadcn, ReUI, Origin/COSS, resizable panels and existing local controls | ReUI pin `067aa0dc7f8bbfec1cd76fc5ad31f842be5f569a` supplies tabs/alerts; Origin supplies popover/copy/resizable and other selected controls. Use manifests per file. Skin to semantic tokens; no global donor CSS takeover. |
| Audio & Video | Existing media viewers/processors where verified | Dedicated donor/application choice is open; no unsupported transcription engine is selected by this design. Identify actual processing and transcript contracts before wiring. |

Xplorer stays a separate AI-assisted file-management project, not a replacement intake picker. Agno remains excluded from active recommendations. No legacy infrastructure cutover follows from these UI choices.

## Newly accepted reference families

These official sources were checked on November 5. The suggestions are proposed component fits, not installation decisions.

| Candidate | Useful contribution | Propria adaptation / decision |
|---|---|---|
| [Cloudscape split view](https://cloudscape.design/patterns/resource-management/view/split-view/) and [details hub](https://cloudscape.design/patterns/resource-management/details/details-page-as-hub/) | Resource collection, contextual inspector, detail navigation and collection preferences | Sources/Search may combine this with Dremio. Propria compact cards stay read-only; Cloudscape panel actions do not override that rule. |
| [Carbon data table](https://www.carbondesignsystem.com/building-blocks/core/components/data-table/guidelines) | Row selection, contextual batch toolbar, expandable detail and predictable table controls | Keep preview focus separate from checked membership; adopt behavior without Carbon's default theme. |
| [Glide Data Grid](https://docs.grid.glideapps.com/) | Dense spreadsheet work and custom cell editors | Preferred for genuine data-heavy operator grids, not every source list. Persistence/conflicts and keyboard behavior remain Propria responsibilities. |
| [CopilotKit](https://docs.copilotkit.ai/reference) | Assistant interaction, tool-result rendering and human-in-the-loop controls | This is the kit the owner explicitly meant. Evaluate as a workflow assistant layer; do not replace native source readers or existing backend ownership. |
| [Prompt Kit upstream](https://github.com/ibelick/prompt-kit) | Composable AI conversation/input/tool-interface parts | User's [llms-full.txt](https://www.prompt-kit.com/llms-full.txt) returned HTTP 403 during this research. Repository scope was verified; that supplied text was not read. |
| [assistant-ui](https://www.assistant-ui.com/docs) | Transcript, composer, attachments, tool results and application-backend integration | Candidate for an assistant surface. Choose one runtime arrangement for a slice; do not silently duplicate CopilotKit/AI SDK state. |
| [AI Elements](https://github.com/vercel/ai-elements/blob/main/packages/cli/README.md) with Vercel AI SDK | Conversation/message/input/citation/tool presentation and streaming support | Select relevant UI parts; runtime/model choice is separate. Adapt approval/tool actions to actual Propria commands. |
| [TanStack AI](https://github.com/TanStack/ai/blob/main/docs/ui/react.md) | Typed chat state/hooks and application-defined UI composition | Useful when custom markup is needed. A runtime does not establish a complete styled design system. |
| OpenAI SDK ecosystem | Client/agent/tool integration as appropriate | Owner eligible; exact SDK/API inspected only when selected. ChatKit was an assistant guess, corrected to CopilotKit, not the owner's intended named kit. |
| [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview) and [API SDKs](https://platform.claude.com/docs/en/cli-sdks-libraries/overview) | Agent/tool/session/streaming behavior | These are not assumed to supply a styled UI kit. Match a visible component source separately. |
| [BoardUI components](https://www.boardui.com/components) | Table selection/filtering/pagination, editable grids, compact statistics | Review each asset's [free/Pro terms](https://www.boardui.com/license). Avoid unexplained delta chips or decorative metrics. |
| [AdminLTE shadcn article](https://adminlte.io/blog/shadcn-ui-charts-templates/#shadcn-ui-charts) | Discovery reference for chart composition | Technical/component source is [shadcn Chart](https://ui.shadcn.com/docs/components/chart), not the roundup article. Define real data semantics before choosing charts. |

Example synthesis: Dremio tree/listing, Carbon-inspired batch selection, Cloudscape-inspired inspector, an appropriate Glide editing grid, selected assistant components and Propria tokens/state. The slice chooses only the pieces its workflow needs; no one library controls the entire app.

## Ginexys: retained for later legal/document work

The owner supplied a Perplexity conversation asking whether [Ginexys Developer Tools](https://marketplace.visualstudio.com/items?itemName=ginexys.ginexys) could become a human/agent embedded work surface with API and MCP. This is a deferred research lead, not an adoption instruction or current integration claim.

Primary repositories checked:

- [Table IDE](https://github.com/canworkstudios/table-ide): browser-native table transformation/export; repository MIT, with a separate commercial AI layer.
- [Construct](https://github.com/canworkstudios/construct): diagram/schema editing and exports; repository MIT.
- [Document Workbench / doc-extractor](https://github.com/canworkstudios/doc-extractor#license): source describes document extraction/OCR into editable representations. Current repository states AGPL-3.0-or-later after `v0.1.0-mit`, with a commercial option. The Marketplace pack's blanket MIT wording conflicts with that current source. Exact published VSIX composition/license remains unverified.

Useful architectural questions for the later evaluation: shared versioned artifacts, correction/back-annotation, stable selection/locators, accessible embedded editing, human-visible agent changes, and a supported API/MCP boundary. The pasted claim of a finished or readily reusable MCP bridge was not verified. Likewise, specific `lm.registerTool` names and full router behavior remain supplied research until inspected at a pinned revision.

Do not repeat the pasted assertion that browser-only embedding makes AGPL obligations a non-issue. Exact code/version, integration and license review are required before selecting a reuse mode; no legal compatibility conclusion is made here. No Ginexys installation, commercial purchase, MCP implementation or infrastructure change is part of the main-page restoration.
