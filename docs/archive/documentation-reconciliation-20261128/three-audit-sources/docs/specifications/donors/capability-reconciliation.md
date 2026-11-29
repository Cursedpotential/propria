# Donor capability reconciliation — current source and delivery obligations

**2026-11-28; working reconciliation, not runtime acceptance.** Parent [current donor register](../../DONORS.md); shared [engineering](../standards/engineering.md), [storage](../PRP-003_Data_Knowledge_and_Storage.md) and [Analysis delivery plan](../../../modules/Probata/probata/docs/specifications/analysis-delivery-plan.md).

## Scope and classification

Owner correction: the nine core application donors are Timesketch, RAGFlow, SBV, Retab, Extend, turbopuffer-gui, Weavit UI, Dremio and INITE Brain. Taro and Synapse are potential donors only. Spacedrive and Filestash are Holdings component applications/infrastructure; SurrealFS is an existing workspace dependency. Their retained capability notes below are interface and integration context, not additional donor-adoption obligations. Legal donor families belong to their existing module reconciliation. Historical inventories are reference material, not the core backlog.

The [adoption contract](adoption-contract.md) defines the current proposed functional depth and boundaries. This file remains evidence of source integration and gaps, not authority to reduce scope.

**Owner correction:** Timesketch, Retab and Extend are near-whole functional application adoptions. The capability rows below are current evidence and a minimum scope, not a limit on what is to be retained. Reconcile the full capability inventory of each separately, preserving the union of overlapping functions in Propria. See the adoption contract.

## Evidence boundary

Source inspection used workstation main f8b166c408e8415fb988971b809d76bd68c652ec and fetched remote main c09074669d25cdd1e87728aa521ff749938ec287 (current donor documents, fork trees and Holdings provider routes compared). Original chosen-donor audits (October 30), November 16 review and 152-entry supplement, November 23 vector inventory, current source imports, manifests and owner decisions recovered from Engram are evidence. No fresh full upstream or live browser journey executed. Current pins below distinguish actual retained code from historical audit pins; neither is deployment proof.

Paths in tables are repository-relative, abbreviated as P = modules/Probata/probata, W = P/modules/workbench/web/src, I = modules/Consignatio/Intake/backend/src/casebible_index. Exact source anchors are supplied to continue the audit. Source-present does not mean fully wired; historical receipt does not mean current acceptance.

## 1. Source organization — Dremio and existing Holdings/Studio component interfaces

| Capability | Donor / current source | Disposition and acceptance |
|---|---|---|
| Unified external listing/search | Holdings; P/deploy/duckdb-elt/holdings/{catalog,lexical,migration}.py, holdings_http.py | Existing current implementation; verify provider scope, exact occurrence and lexical result; no duplicate catalog. TASK-24/66/69. |
| Native filesystem volumes, file intelligence and operations | Spacedrive; P/deploy/spacedrive/upstream-revision = 7c080dc2709a0c866f66f6475af2219aa0114234; patched OAuth/volume retention | Retain lane B; verify actual browse/refresh, restart and provider-native operation. Do not create a second authority for file identity. TASK-67. |
| Provider browse and bounded reads | Filestash; P/deploy/filestash/{README.md,holdings_access.py,holdings_broker.py,Dockerfile} | README reports revision f8b026614643161be867838fe4dee4e1a797c8e4. Stock filename search distinct from Holdings content search. Verify scoped access and exact B2 version/byte range; Drive exact revision not established merely by DAV. TASK-68/69. |
| Compare duplicates and incomplete exports | Holdings recovery + Studio grouping | Preserve independent occurrences, incomplete coverage, candidate equivalence, associated original/derivative and dependency context. No destructive automatic action. TASK-20/24/25. |
| Tree/list/breadcrumb and explorer | Dremio part: W/donors/dremio, UPSTREAM.json pin 799ccbda47e6f2e1bfacf1ccbded174e00d4150a | Actual tree, listing, breadcrumb, details source; current imports in sources/containers-listing, sources-regions and studio adapters. Root /sources redirects to workspace. Verify reachable UI and reuse it with Holdings/Studio instead of reviving retired Sources/Datasets. |
| Wiki, labels, details and useful virtual grouping | W/donors/dremio/{wiki,labels,tag-list,catalog-details-panel}.tsx | Source retained; exact current consumer and mutation wiring unverified. Container is full dataset analogy; package and collection semantics use current contracts. No Dremio engine. |
| Selection, preview, membership and placement | Studio with current provider access | Preview focus distinct from checked membership; batch actions preserve dependency closure. One approved placement, source version and receipt. See Studio adoption contract. |
| Secondary access and operator tools | OpenList / SurrealDB Studio | Preserve actual current access paths; no parallel external inventory or administrative DB interface as case graph. |

## 2. SBV and communication reconstruction

**Owner correction:** the existing engine is largely settled. The remaining donor integration is the complete relevant UI and its actual connection to the existing engine, native selection and Analysis readback. The backend rows are retained behavior/acceptance evidence, not a new engine redesign assignment. Fix demonstrated defects in existing lanes.

Canonical donor lowcarbdev/sbv, private Cursedpotential/sbv-forensic fork, P/modules/forks/sbv/UPSTREAM.md historical v0.1.11. Current fork tree 1309403b1e8dbe0b11574e5d15cb5fda1ad90c61. The old forensic hash/custody gate is superseded; mature native functionality is not. Original November 14 correction explicitly rejects copying only visual fragments.

| Capability | Current source / proof | Required acceptance |
|---|---|---|
| Native SMS/MMS/call/backup parsing | P/modules/forks/sbv; internal/sms_xml_importer.go, pkg/parseonly | Parse actual representative native file with every native attribute and nested part retained. No generic schema whitelist loss or invented defaults. |
| Import inspection, malformed records and counts | Native fork + W/components/sbv/proffer-operator-preview.tsx | Compare source record totals, rejects, unsupported values and reasons; never claim complete on partial input. |
| Participant, number, account and holder handling | W/components/identity/number-source-sheet.tsx; Reference identity tasks | Distinguish holder from participant, native identifier from resolved person; actual multi-number and third-party scope. |
| Whole-thread selection | W/components/conversations/selectable-conversations.tsx, W/components/sbv/source-message-preview.tsx | Real selected thread only, preserve source-native IDs and membership; no mandatory Brain. |
| Native thread and conversation browser | W/components/sbv/{message-browser,message-thread-view,message-bubble,message-browser-toolbar}.tsx | Existing production source imports from app/conversations, read and package paths; verify chronology, message detail and exact original return. |
| Source detail, raw/normalized compare | W/components/sbv/{message-source-panel,message-detail-panel}.tsx, W/components/read/record-inspection.tsx | All native fields inspectable, exact occurrence/version and read context; absence explicitly reported. |
| Attachments and media | W/components/sbv/{attachment-preview,media-only-grid,media-only-carousel}.tsx; Intake attachments router | Preserve original links, mime, versions, media and missing references; no destructive copy or duplicate extraction. |
| Call-log visibility | Native call parser, Analysis call-log contract | Verify duration, type, timestamps and independent source occurrences; expose meaningful calls in combined communications. |
| Search/filter and activity/analytics | Fork's mature behavior; browser toolbar and sms-summary source | Audit actual fork capabilities, current UI/API and missing views; no assumption search/analytics/print fully wired. |
| Cross-platform reconstruction | Normalized Analysis messages and original source maps | Preserve native threads and separate occurrences; link platform-hopped episodes only with supported identity/time/context. |
| Print/export and source preservation | Fork capability; current approved export/review boundary | Verify exact source content/media and scope, original/native fidelity, provenance and separate evidence/release state. |
| Import/repair and review actions | W/components/sbv/{repair-builder,review-actions-panel}.tsx | Preserve errors/retry and explicit owner corrections; do not rewrite original or add mandatory custody gate. |

TASK-18/19/21/23 cover native fidelity, fingerprint, schema and readback. Current source reuse is substantial but not full SBV parity; UI agent must compare the actual fork rather than assume generic chat widgets suffice.

## 3. RAGFlow, document and vector inspection

**Owner correction:** RAGFlow sits between Studio and Probata and contributes substantially to the Intake processing experience. Evaluate its full relevant source-processing, preview, parse/chunk configuration/results, correction, indexing/readback and retrieval functions in the adopted-package workflow, not solely as Probata result cards. The same source-pinned operations and results remain available from Probata; no duplicate processor, separate RAG service, automatic parsing during detection or mandatory RAG/chunk gate for every source.

**Owner correction:** document editors are shared core Analysis and Legal functionality. Retab/Extend integration includes full active authoring and editing in Analysis work products and investigations, as well as purpose-specific legal drafts. Reuse existing document/office editors and shared revision operations where equivalent; do not assign editing solely to Legal. Verify both normal-entrypoint journeys.

Retained RAGFlow UI pin bcbfc676f32168aa16ee9f25231231d31d70b69c in W/platform-ui/donors/ragflow/UPSTREAM.json. Old dataset register refers to upstream 94369fc289e61be2f7e43bd0c65862269207d9c4; separate dated observation, not the compiled preview pin. October audit inspected exact upstream files and Go architecture; do not run whole backend.

| Capability | Current source / proof | Required acceptance |
|---|---|---|
| Text preview and encoding | W/platform-ui/donors/ragflow/{txt-preview,decode-blob-text}; actual AI master reader import | Exact original and selected revision, cancellation, errors, known encoding. Do not claim full Markdown renderer from retained upstream file alone. |
| Chunk/result reading | W/platform-ui/donors/ragflow/chunk-results.tsx; imports in app/unit-workspace/chunk-reader.tsx, context-package-workspace.tsx, read-message-results.tsx | Real result list and exact item selection; verified source span and original reader. |
| Native document preview and alignment | Existing document readers + donor source behavior | Compare original/extracted view, page/block/table coordinates and chunk location; missing multi-format alignment explicit. |
| Chunk boundaries/adjacency/overlap | Existing Chonkie and P2 plan | Visualize real plan and source maps; no fabricated source chunks or new chunker. |
| Chunk correction/edit/reprocess | Existing package workspace owns mutations; donor chunk card delegates | Verify actual P2 decision/revision semantics, corrections and reprojection; no second editor store. |
| Parse/chunk configuration | RAGFlow reference; existing native registry | Expose useful parameters only where the workflow needs them; avoid user orchestration of internal engine defaults. |
| Retrieval testing and grounding | RAGFlow capability retained; actual query/retrieval contracts | Scope-pinned query, retrieved source/chunk, rank/basis, citations and exact return. Retired datasets route must not be resurrected to deliver this. |
| Retrieval/indexing coverage and errors | PG receipts, actual source/derived pins | Distinguish current processed coverage, stale/unavailable results, and actual errors. No fake metric or donor backend. |
| Property inspection | W/donors/turbopuffer-gui/property-inspector.tsx, UPSTREAM.json revision 395c98f3b435327cb99254aa164cc874650f6e23 | Actual adapted read-only JSON/filter/copy. Prior inventory af05c738 is not the retained component pin. Inspected imports outside donor implementation reached Storybook only; verify needed production placement. |
| Vector inspection | W/donors/weavit-ui/vector-view.tsx, revision 98eb44474fda494c9fb1ac595bc4113e74bfce39 | Named vectors, dimensions, preview/full copy and neighbor callback; Storybook-only imports observed. Do not restore Weaviate backend. |
| Neighborhood scatter | W/donors/regl-scatterplot/UPSTREAM.json, package 1.16.0 / release git head ad48bb5a75a0734e16d97e6a477ee60e79d1912a | Manifest describes neighborhood-plot.tsx adapter and PCA; current production caller/readback not established by manifest. Require source IDs, dimension/model and projection limits. |
| Document markup/correction | Retab UI (retab-dev/retab-ui observed HEAD 321b3eacce133228042265c499d399c960bc7f13) and Extend UI (extend-hq/ui observed HEAD 6bb24c13e497b7d6ed3a3b55a83848656f353003); public open-source React component registries | Actual reusable libraries identified; compare exact pinned component/dependency behavior and source/markup alignment. Hosted commercial processing engines remain separate; see adoption contract section 6. |
| Format and layout extraction | Docling, Unstructured, MarkItDown, html2text, xberg, existing DuckDB templates | Current P/server/tools/extractors contains docling, unstructured/markitdown HTML and native adapters. Verify each format through registry; full MIME/layout/tables/native metadata and errors. |

## 4. Timesketch and Geo

Timesketch retained fork P/modules/forks/timesketch, UPSTREAM.md tag 20260630 / 10dd077c6fe3b5e74fd9e28cd3ac1ef6c7c85849. Owner October 30 choice B: React timeline with as much actual Timesketch logic as possible, no separate OpenSearch service. Current W/app/unit-workspace/analysis-timeline.tsx is an Analysis API reader; package.json inspection does not establish vis-timeline dependency. No current first-party full analyzer adapter found in inspected path inventory. Do not equate this reader with fulfilled Timesketch adoption.

| Capability | Disposition / required proof |
|---|---|
| Event model and source linkage | Existing Analysis event/claim/place reader with explicit event, statement and discovery dates; preserve exact source anchors and unknown dates. Compare donor event model and source map. |
| Timeline navigation and filtering | Current date/filter URL state and bounded summary; validate interactive temporal investigation, selected scope and as-lived/hindsight across relevant records. |
| Analyzers | Original selected scope includes tagger, feature extraction, sessionizer, sequence sessionizer, chain, similarity, domain, GeoIP, browser timeframe, LLM log analyzer; reconcile exact fork interfaces and useful relevance before adapting to Surreal and existing Activities. No Lucene/OpenSearch fallback. Sigma was deferred pending appropriate query backend. |
| Annotations and tags | Preserve comments, labels, stars/tags and review provenance if retained; source and analytical meaning distinct. |
| Saved views | Reproducible selection/filter/snapshot; no duplicate factual store. |
| Stories / investigative scenarios (DFIQ) | Adapt useful investigation/story mechanics to typed issue, question, gap and report contracts; not another work-product authority. |
| Cross-lane temporal comparisons | Native communication events, recalled/believed timeline, Geo and discovery/known-at; explicit uncertainty and no overlap-to-causation inference. |
| Geography | Existing Vestigia and W/app/unit-workspace/geo; MapLibre, geocoder, spiderfy, export, temporal control, theme, ApexCharts and Glide. Confirm selected plugin actual usage and retained native provenance. |
| Known places, map paths/visits and playback | Reuse existing Geo controls, provider verification and source versions; scope exact geodata rules under TASK-29 rather than design premature Main/Geo merge. Dawarich deferred. |

## 5. Brain and potential donors Synapse / Taro

| Capability | Current source / proof | Required acceptance |
|---|---|---|
| INITE Brain native engine | P/modules/forks/inite-brain tree d1ddffd3fa5f0f80231f8c893f71b669e7fd0580, package 2.5.1 | Verify actual pack, indexer and model provenance, source map and native extraction. |
| Native identity/candidate matching | Existing Brain fork entity resolution; shared Reference registry | Reuse native merge/corroboration/conflict logic with shared identity lookup; no duplicate person registry. |
| Held review and correction | P/server/review, package_brain_activities.py and Brain held flow | Actual P3 Keep / Modify to keep / Not now / Drop; preserve original proposal, exact approved result and reasons. |
| Typed publication | P/server/context_chunks/brain_handoff.py and package_analysis_publish/projection | Retain exact pack/version and supported typed semantics; no fixed generic labels, old per-turn context persistence or unsupported mapping. TASK-22/23. |
| Knowledge exploration | W/app/knowledge/page.tsx and components/knowledge, activity review | Use approved Analysis and Reference pins; native held state distinct from reviewed knowledge. |
| Potential: Synapse retrieval-assisted extraction | I/investigation/{synapse,synapse_activity,synapse_api}.py; historical donor pin e0be1ca519c48cb294e6f62a4c11b69244d1c280 | Retain useful bounded retrieval and extraction algorithm, compare current native Brain flow; no second pipeline. |
| Potential: Synapse batch embeddings / identity / graph | Prior source audit reflect/graph_store.py, existing adapter | Adapt batched order and graph drilldown to shared registry and actual scoped relation contracts. Do not import name-only upsert, donor threshold or overwrite logic. |
| Potential: Synapse insight/progress | Prior reflection pipeline and UI review; existing API mounted | Distinguish context extraction from later multipass findings; expose meaningful progress and qualified observations, not new reflection app. |
| Potential: Taro browse (ls) | I/investigation/taro.py, historical pin 5dbe31de0419aae2692bc4a447fde9b7b45a607c | Reuse bounded selected scope listing; exact native/generation identities. |
| Potential: Taro record reading (cat) | inspect_generation and current context reader | Full exact record and source/provenance; old excerpt limit not complete reader. |
| Potential: Taro keyword search (grep) | Retained bounded inspection | Use scoped full-text or accurately labeled literal match; no SQL interpolation. |
| Potential: Taro hybrid retrieval (find) | Historical donor RRF and ranked search | Existing native retrieval indexes/embedding registry, scope before fusion; no separate vector DB. |
| Potential: Taro tree | Historical bounded path dispatcher | Use current logical containment and separate cross-reference edges; enforce bounds. |
| Potential: Taro schema view | Historical explore_schema tool | Allowlisted role-specific contract view only; no general DB introspection. |
| Potential: Taro graph traversal | Historical fixed graph_traverse patterns | Use typed approved edges and exact revision/scope; not text co-occurrence. |
| Potential: Taro structured query / raw query capability | Historical tools/raw_query.py: surrealql_query | Preserve useful ad hoc data exploration; current authorization, scope, query safety and execution limits govern. The historical agent proposal to omit the capability is not an owner decision. |
| Potential: Taro external web research | Historical tools/web_search.py, ninth registered tool | Reuse existing authorized research tooling and attribution; adapt unrelated ecommerce-specific search. |
| Potential: Taro tool orchestration and memory features | Historical graph.py, agent.py, judge.py and conversation routes | Inspect useful functionality and compare existing agent runtime. Earlier recommendations to defer or exclude capabilities were agent proposals, not owner-approved decisions. Retain applicable capabilities without a duplicate runtime or store. |

## 6. Existing supporting infrastructure/components and separate legal donor scope

| Capability | Current source / proof | Required acceptance |
|---|---|---|
| Workspace library | I/projections/{surrealfs_runtime,surrealfs_service,surrealfs_units}.py; historical pin 0b031af1d26248117a9776d37e0702f33fb61684 | Use supplied library as owner directed. Verify installed current version, caller-owned scoped connection and actual actor-workspace readback. |
| Text/binary content and exact reference | Existing SurrealFS runtime and Studio surrealfs_projection.py | Preserve exact content/version/reference without competing canonical copy; verify B2 backing and current Drive integration decision. |
| Hierarchy/stat/list/path | Existing SurrealFS and DAV interfaces | Bounded authorized roots, stable source refs and path semantics, no independent catalog identity. |
| Workspace read/write and DAV | I/surrealfs_webdav.py, recent existing Proffer actor workspace workflow | Actual authorized user/agent reads, writes and persisted workspace references; do not infer current provider binding from historical Superindex install. TASK-26/27. |
| Shared chat interface | W/components/agent-chat, package.json Ant Design X 2.10.0 and TanStack AI 1.4.0 | Preserve one session controller, streaming and actual tool actions. Distinguish historical source reader from live chat. CopilotKit remains a workflow-assistant capability to evaluate, not second runtime. |
| Shared controls | W/platform-ui/donors/{origin-ui,reui,shadcn,shadcnio}; installed Glide 6.0.4-alpha24, Router/Query/Table, react-resizable-panels | Use current tokens/state, verify component provenance, selection/focus distinction, accessibility, bulk actions and expert density; no duplicate framework. |
| Graph and charts | Existing d3-force, ApexCharts, regl-scatterplot packages | Verify reachable actual data and source-linked behavior; package presence not sufficient. |
| Legal terminal and legal MCP | modules/Legal-desktop/docs/planning/DONOR-ANALYSIS.md (historical), actual citation_routes.py, authority_library.py, citation_gate.py, office_editor.py | Recover exact selected shell/workbench/document/citation capabilities; preserve independent legal review and source revision pins. Old provider and custody assumptions superseded. TASK-38. |
| Custody-guide and legal process skills | Historical Legal donor plan and Family Court console content | Treat case-specific authority/issue/filing/strategy material as governed source/reference; do not expose private payloads or copy foreign law as current authority. Preserve actual selected functionality, not an independent facts store. |
| Additional document/diagram/table work | Ginexys Table IDE, Construct, Document Workbench | Deferred reference from workspace donor review; no install or claimed MCP bridge. Compare existing editor and actual needs first. |
| Other UI references | Cloudscape split/details hub, Carbon data table, BoardUI, Prompt Kit, assistant-ui, AI Elements and SDKs | Prior review references and candidates, not selected new stack. Evaluate exact need, current component and state contract before adopting. |

## 7. Implementation and UI review acceptance

For every selected capability, inventory actual upstream source/symbol, immutable revision and behavior; existing local port, imports, normal-entrypoint API and data authority; current owner/task; missing/disconnected/duplicated/superseded behavior; and actual test/receipt. Retain upstream reference and notices. No blanket install of historical entries. Check actual app UI and source, compare to donor behavior and existing mature comparable investigative applications; prioritize coherent user outcomes rather than copying screens. Use existing VPS and authorized synthetic/representative fixtures; no unapproved corpus analysis, source transfers or production mutations.

Minimum end-to-end slices: (1) Holdings locate exact original → Studio preview/adopt/place → original re-open; (2) selected native messages → complete native/normalized read → source and attachment return; (3) approved AI chunks → native Brain hold/review → typed Analysis and original source; (4) real document/chunk/vector inspection and scoped retrieval; (5) multiple timeline lanes, qualified events, donor investigation capabilities and source return; (6) selected workspace read/write and linked investigation/work-product use; (7) legal work product with revision/authority/source pins when separately designed. Verify error, partial coverage, correction, retry and scope for each.

Core donor capabilities remain subject to source-backed reconciliation and acceptance. Potential donor rows are evaluation questions, not implementation commitments. Supporting component rows describe existing owner lanes, not donor adoption. None authorizes new standalone apps. TASK-11 owns current documentation, TASK-20/21/22/23/24/26/27/29/30/31/32/38 and Holdings lane owners retain implementation. The UI audit supplies actual journey evidence and simplifies interactions. Final source-by-symbol and runtime parity remains open.
