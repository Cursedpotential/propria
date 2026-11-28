# Propria — major application donor adoption contract

**Working design, 2026-11-28.** Read with [owner-confirmed donor register](../../DONORS.md), [source/capability evidence](capability-reconciliation.md), [architecture](../PRP-002_System_Architecture.md), [storage authority](../PRP-003_Data_Knowledge_and_Storage.md), [Analysis storage mapping](../../../modules/Probata/probata/docs/contracts/analysis-storage-mapping.md) and [intermediate work products](../../../modules/Probata/probata/docs/specifications/intermediate-work-products.md). This document defines the proposed complete functional scope of the nine owner-selected donors and evaluation boundaries for two candidates. It is not a claim of implementation, an automatic dependency installation, or authorization to deploy, transfer private material, change live schemas, or remove original sources. Direct owner decisions are binding; additional detailed design choices are recommendations to reconcile, not fabricated owner rulings.

## 1. Adoption means functionality, not a copied component

The goal is to recover and reconstruct a fragmented physical corpus, reconstruct cross-platform interactions, recover years of accumulated thinking, and develop source-grounded investigations and living legal work products. Donor applications contribute mature capabilities toward these outcomes. They are not separate products the user must navigate between.

For each core donor, retain the **complete relevant functional subsystem** described below. A button, chart, card, reader fragment, proof-of-concept port, Storybook example or imported package is not an adopted subsystem. Preserve usable native algorithms, controls, data contracts, edge handling and workflows. Source code reuse is preferred to a shallow visual imitation. If a genuine architectural incompatibility requires recreation, use the actual pinned upstream implementation and behavior as the specification; show side-by-side results and account for every relevant function.

Adoption depth is measured by **functional scope and parity**, not percentage of files copied. Use these terms:

- **Whole engine + adapted full domain surface:** keep the actual mature engine/fork and the useful end-to-end functionality it enables; replace only obsolete integration/persistence/auth boundaries.
- **Substantial functional subsystem:** retain the relevant source components and underlying logic, adapted to a shared Propria contract. Preserve complete workflows; do not transplant the entire donor's application shell, database or unrelated business domain.
- **Combined subsystem:** two donors contribute complementary behaviors to a single Propria workspace and shared state, not two partial competing viewers.
- **Potential:** evaluate actual useful capabilities and existing code; no mandatory integration or implied removal.

Every capability of an agreed scope must be accounted for as retained, adapted, supplied by an equivalent existing shared implementation (demonstrate equivalence), incomplete, explicitly deferred, or demonstrably outside the stated functional purpose. A prior agent's "out of scope" label is not owner authorization to narrow an agreed capability. If a material reduction is proposed, document its reason and impact and carry it as a proposal for consolidated review; do not repeatedly interrupt the owner for mechanical choices. Keep a testable obligation rather than invent a percentage or mark a donor complete while its workflow is incomplete.

## 2. Functional ownership and user journeys

| User objective | Shared Propria operation | Contributing donor(s) | Reusable result |
|---|---|---|---|
| Organize recovered sources and inspect membership | Holdings discovery -> Studio preview/adopt -> selected container/package workspace | Dremio | Stable adopted membership, browsable source and revision context |
| Read and reconstruct communications | Native source preview -> selected whole thread -> native/normalized Analysis reader | SBV | Source-pinned message, call, attachment, participant and episode records |
| Understand document content | Open original -> inspect structure/OCR -> compare field or segment -> correct/review | Retab + Extend | Exact source/page/block coordinates, versioned document derivatives and validated extraction |
| Inspect chunks and diagnose missing retrieval | Open source -> inspect parse/chunk plan/results -> test retrieval -> resolve original location | RAGFlow | Versioned chunk and source maps, retrieval test evidence |
| Inspect embeddings and compare semantic neighbors | Open record -> structured/raw properties -> vectors -> scoped query -> results | turbopuffer-gui + Weavit UI | Model/version-pinned vector inspection and repeatable query/filter scope |
| Extract contextual knowledge | Approved AI source/chunk -> native Brain extraction -> held review -> reviewed typed publication | INITE Brain | Attributed, source-linked statements, recollections, events, theories, decisions and other typed knowledge |
| Investigate history | Select source/time/issue scope -> explore timelines -> annotate, compare, run analyzers -> save view/story | Timesketch | Source-grounded temporal findings, unresolved questions, reproducible views and report dependencies |
| Investigate with agents | Ask a scoped question -> use existing tools -> inspect linked results -> retain appropriate working knowledge | Potential Taro/Synapse | Bounded research results, source-linked leads/questions and later reviewed analytical outputs |

These are entry points into an iterative workflow, not required sequential pages. Any record can reopen the original source and its related context without resetting selection or copying data. The system exposes a coherent application, not nine donor dashboards.

## 3. SBV — whole native engine and complete communications subsystem

**Owner-confirmed:** preserve the mature forensic fork and actual native backup functionality; not just message bubbles. Selected human conversations enter Analysis natively, without mandatory Brain. Native attributes must be retained; no blanket per-message crypto or custody-first gate. Current retained fork: modules/Probata/probata/modules/forks/sbv, private fork Cursedpotential/sbv-forensic, upstream lowcarbdev/sbv; historical tag v0.1.11 (UPSTREAM.md); current inspected tree 1309403b1e8dbe0b11574e5d15cb5fda1ad90c61. Upstream feature reference: https://github.com/lowcarbdev/sbv. Native parser and engine source, not just README, govern parity.

**Depth:** retain the whole native parsing/import engine and all useful communications-domain UI/logic. Reuse actual fork components and native models, adapting storage and host presentation. The fork contains internal/engine.go, importer.go, universal_handlers.go, sms_xml_importer.go, native ChatGPT/Facebook/Google Chat/Google Voice/email and CSV/HTML/TXT/NDJSON importers, attachment_references.go, attachment_conversion.go, intakeview, export.go, pkg/parseonly and frontend components for Activity, Calls, ConversationList, DateFilter, MediaCarousel/Grid, MessageThread, PrintView, Search, Summary, VCardPreview, AnalysisCopy, EvidenceImports and Upload. Inspect actual registry and supported native format versions rather than assume every importer is equally mature or routed.

| Scope | Required retained behavior |
|---|---|
| Native decoding | SMS, MMS, calls, nested address/part records, contacts, native provider attributes, metadata and supported format-specific fields. Preserve complete originals and distinguish unparsed data; use existing format registry. |
| Import/inspection | Streaming large files, bounded memory, actual record and media counts, malformed/rejected/unparsed rows, native source/member/version and processing errors; safe retry and independent occurrence preservation. |
| Conversation organization | Native threads, participants, multiple own-side numbers, source account and device-holder identity, chronology, contact/group handling and exact original message IDs. |
| Selection | Native preview, whole-thread selection, excluded unrelated conversations, selected membership/revision, independent source occurrences. No automatic whole-corpus analysis. |
| Reader | Full thread and message views, pagination/seek, surrounding context, date/search filters, attachments, original versus normalized record comparison, message detail and exact source return. |
| Media | Inline image, video, audio, contact card, thumbnails, media grid/carousel, source/derivative attachment relationship, unsupported/missing media and conversion state. |
| Calls and activity | Call logs, duration/type and timeline, activity summaries and temporal navigation, source-grounded communication analytics. |
| Search and export | Native text search/filtering, reproducible selection, print/export and useful analytical summary behavior; preserve original references and review scope. |
| Reconstruction | Reassemble related interactions across source platforms while retaining independent native threads and occurrences; distinguish duplicates, forwarded content and incomplete coverage. |
| Corrections | Preserve original data, reviewed corrections and readback; reprocess affected projections, retain review history. |

**Boundary:** Studio owns physical package adoption; SBV consumes approved original/native source references. Existing Go/Temporal owns durable processing, PG operational receipts, Reference identity, Analysis selected native and normalized communication records. SBV's standalone SQLite/user-auth/deployment plumbing is not canonical Propria infrastructure; its useful algorithms and reader functions are. Old forensic H1/H2/H3 implementation does not create an automatic custody gate; file/attachment integrity stays distinct from per-record identity. AI-chat native decoder reuse does not make the human conversation viewer the AI historical master reader or bypass P1/P2/P3.

**Completion:** compare actual full fork parser outputs and useful UX against Propria on representative large SMS/MMS, call and applicable non-SMS exports. Demonstrate source counts/fields and attachment fidelity; threaded selection; native and normalized readback; search/activity/calls/media/print; original re-open; retry/failure and corrections. A parser-only test or generic chat screen is insufficient. TASK-18/19/21/23.

## 4. Timesketch — substantial temporal investigation application

**Owner-confirmed:** October 30 option B: React timeline, pull as much actual Timesketch logic as possible. No separate OpenSearch/Timesketch backend. Current fork modules/Probata/probata/modules/forks/timesketch, tag 20260630 / 10dd077c6fe3b5e74fd9e28cd3ac1ef6c7c85849. Primary docs: https://timesketch.org/guides/user/basic-concepts/ and https://timesketch.org/developers/analyzer-development/; current fork is authority for port source. Current Analysis timeline reader is an existing foundation, not completed Timesketch adoption.

**Depth:** complete relevant temporal investigation subsystem, not a calendar or event bar chart. Preserve actual event interaction, query and investigation behavior and reusable analyzer implementations. Adapt donor storage/search interface to Analysis Main and current Geo read boundary, using the existing workflow runtime. React rendering does not require recreating all algorithmic logic.

| Scope | Required retained behavior |
|---|---|
| Investigation scopes | Sketch-like named working scopes containing multiple selected timelines, source and knowledge-snapshot pins; use existing investigation/issue/collection semantics, not separate factual databases. |
| Explore | Dense event rows, configurable columns, time-window control, search, filters, sort, source toggles, context queries, related events, copy attributes and original source return. |
| Timeline lanes | Compare native communications, documented events, recollections/believed dates, location observations, discovery/knowledge time and later interpretation. Undated/uncertain items remain explicit; as-lived/hindsight query filters. |
| Search history | Branching/reusable query history, saved views, selected filters, time scope and reproducible aggregation; keep exact snapshot and result basis. |
| Annotations | Tags, labels, stars, comments and source-linked annotations; preserve author, scope, review and original event identity. Do not convert an annotation to a factual finding. |
| Visualization | Interactive timeline zoom/range, meaningful chart/aggregation and synchronized event list/selected details; not limited to one histogram or force time onto undated events. |
| Analyzers | Actual analyzer manager/interface, selected run parameters, source/event stream, tags/annotations, result receipts and error/cancellation behavior. Reuse relevant tagger, feature extraction, sessionizer, sequence sessionizer, chain, similarity scorer, browser/timeframe, domain, GeoIP and other applicable pinned implementations. |
| Investigative stories | Saved view and event references, explanatory narrative and aggregate results; map into existing issue/gap/report/work revision contracts. Preserve exact dependencies, source basis and contrary material. |
| Investigative questions | DFIQ-like structured questions, required inputs, analysis approaches and findings; map to existing investigation and gap records, not another work-product authority. See https://dfiq.org/contributing/specification/. |
| Export and sharing | Export reproducible scoped findings and views, with original reference and permission handling; no implicit public disclosure. |

The inspected fork also contains account_finder, browser_search, Chrome-download, regex/winevt feature extraction, expert/EVTX/login/SSH/PsExec sessionizers, GCP/key, hashlookup/hashr/MISP/Yeti, threat/domain, Sigma, prefetch/timestomp/crash/EVTX-gap, and log-analyzer modules. **Evaluate each against the actual corpus and useful future source types.** Retain relevant behavior; cybersecurity-specific modules are conditional by input applicability rather than silently deleted or made mandatory for family-case sources. No generic analyzer must invent findings where its required data is absent. The prior agent's deferred Sigma or external AI log service proposal is not blanket permission to discard their useful capability; source scope, provider and backend compatibility determine fit.

**Boundary:** source storage and typed facts stay in current owners. Timesketch-like analyzers consume exact selected revision/snapshot records and produce attributable proposals, annotations, associations or findings through current analytical contracts. No OpenSearch, donor-specific duplicate event store, automatic AI submission of private timelines, mandatory walk workflow or unsupported causal inference. Substantive behavioral/forensic analytical design remains TASK-30; retaining analyzer capabilities does not authorize premature execution.

**Completion:** demonstrate a multi-source investigative scope with saved filters, adjustable window, context query, annotations, a representative compatible analyzer with actual run receipt, saved view/story, source return and as-lived/hindsight comparisons. Compare real donor behavior and adapted code. A chart/claims list alone fails acceptance. TASK-23/29/30.

## 5. RAGFlow — substantial parsing-result and retrieval workbench

**Owner-confirmed:** actual RAGFlow code/capabilities retained; not a decorative chunk card. Current retained UI pin bcbfc676f32168aa16ee9f25231231d31d70b69c; later dated upstream observation 94369fc289e61be2f7e43bd0c65862269207d9c4 is not the compiled pin. Current code imports ChunkResults and TxtPreviewer from W/platform-ui/donors/ragflow in real source paths. Earlier adopted approach was part of the web UI rather than donor server. Primary documented workflows: https://ragflow.io/docs/v1.0.0/dataset_overview, https://ragflow.io/docs/v1.0.0/retrieval_testing, https://ragflow.io/docs/v1.0.0-rc2/chunk_parsing_results_and_knowledge_fragment_management and https://ragflow.io/docs/v1.0.0/dataset_configuration.

**Depth:** complete relevant dataset/document/chunk inspection, configuration, review and retrieval-debugging workflow. Reuse actual UI components and associated useful logic, and assess applicable mature backend algorithms against existing parser/Chonkie/retrieval implementations rather than rule them out by name.

| Scope | Required retained behavior |
|---|---|
| Document inventory and progress | Exact adopted selected files, document/processing state, chunk counts, metadata, logs and error detail; batch operations only when useful. |
| Preview and alignment | Original/extracted text, page/structure/table/image and chunk position; source-to-chunk and chunk-to-source navigation; coordinate-system-aware highlights. Use common Retab/Extend document viewer, not a second PDF reader. |
| Chunk inspection | Search/filter/paginate, full or compact text, position/order/adjacency, source spans, chunk size and token information, overlap/parent-child and relevant metadata; actual plan versus completed results. |
| Review and editing | View and correct derived text, boundary choices and metadata; add/manual annotation where appropriate; include/exclude from retrieval without erasing original, preserve version/decision and reprocessing impact. No silent original edit or destructive chunk history deletion. |
| Chunk strategy | Native structure-aware options, relevant general/title/table/image/parent-child behavior, target size/overlap/delimiters; map to current registry and Chonkie. Expose settings in context rather than requiring user to operate engine internals. |
| Retrieval testing | Lexical, vector and hybrid settings supported by current backend, query text, scope/metadata filters, top results, ranking/weights/threshold and reranking options where supported, actual source/result scores, repeatable comparisons. |
| Retrieval diagnostics | Determine missing-source versus parse/chunk/index/filter/rank failure, latency, model/version and coverage; compare expected results and actual returned sources. |
| Grounding | Link every retrieved result/citation to exact source revision and original coordinates; distinguish extracted text, manual corrections, annotation and generated response. |
| Knowledge artifacts | Useful navigation, source grouping and linked graphs/reports use current Propria typed intelligence; no second artifact or graph authority. |

**Boundary:** RAGFlow contributes the inspection and retrieval workflow, not a separate dataset registry, object bucket, RAG server, vector store, model gateway or workflow engine. Container/package/collection semantics follow Studio and current catalog. Current format registry/Chonkie and Surreal native retrieval are the owning backend. P2 approvals and source maps govern AI chat chunks; no durable per-turn AI Analysis table. Retab/Extend document inspection and vector workspace share one source/selection context. RAGFlow retrieval testing handles relevance and grounding, vector tools handle deeper object/vector/schema/ranking inspection; use shared query results and one history.

**Completion:** real source with known expected content -> parse/chunk preview -> inspect/correct a derived result -> exact source highlight -> reproducible retrieval comparison -> reopen matching original and review revision. Show actual failure/partial coverage and cancel/retry. Chunk cards and a text preview are necessary but not sufficient. TASK-19/22/23.

## 6. Retab and Extend — one full document processing and review subsystem

**Owner-confirmed:** both are intended document extraction, markup and review donors. Newly verified public source identities:
- Retab UI https://github.com/retab-dev/retab-ui, observed HEAD 321b3eacce133228042265c499d399c960bc7f13 (git ls-remote); MIT per public repository README. Actual component documentation: https://ui.retab.com/docs/components, https://ui.retab.com/files, https://ui.retab.com/examples. Retab SDK https://github.com/retab-dev/retab observed HEAD 8867f3bc1ee58a7a28eeb1aca7ab710e065dfdff; README blob a3ae873404e331d220bce71bacb38876af55970c read at that commit. Product workflow reference https://www.retab.com/product/workflows.
- Extend UI https://github.com/extend-hq/ui, observed HEAD 6bb24c13e497b7d6ed3a3b55a83848656f353003 (git ls-remote); MIT per public upstream repository and June 9 release article https://www.extend.ai/resources/extend-ui-kit. Components https://ui.extend.ai/ui/docs/components, examples https://ui.extend.ai/ui/blocks, SDK/platform capability docs https://docs.extend.ai/overview (v2026-02-09), https://docs.extend.ai/extraction/overview.
The observed heads are investigation pins, not approved dependency versions. Retab UI pinned registry/license connector reads failed; public docs and README established the source/library identity, not complete file-level compatibility. Extend UI component inventory includes experimental editors and planned-release items; verify exact code maturity and licenses of dependencies before porting. No assumption the entire commercial processing engine is open source.

**Depth:** substantial combined subsystem built from actual Retab and Extend React source and useful SDK/processor/review patterns. Do not select one generic viewer or force two document applications. Both libraries offer overlapping viewers, schema builders, citations, intake and review controls. Compare same-source fixtures and reuse the stronger implementation for each role, preserving the other donor's complementary behavior. Proposed default (not an owner ruling): Retab's compound multi-format viewer and source-backed data review as shared viewer baseline, Extend's document editing/markup and missing format-specific or layout capabilities as complementary implementation; choose actual component by measured fit, not brand. Preserve existing good document/office-editor implementations when demonstrably equivalent. The following obligations are shared product scope, not two copies of each feature.

| Capability | Retab contribution | Extend contribution / shared outcome |
|---|---|---|
| Multi-format source viewer | Compound FileViewer resource, header/sidebar, renderer routing, stable navigation and virtualized content | PDF/DOCX/XLSX/CSV/PPTX viewer implementations; compare actual supported formats, performance and missing renderers. One original reader contract. |
| Native source navigation | Page/sheet/line/segment/attachment navigation, zoom, thumbnail, fallback and bounded resource loading | Viewer sidebar and document layout/controls, linked exact location; preserve MIME metadata and original bytes. |
| OCR and layout review | OCR block with source image, text regions, confidence and provider-output normalization | Layout block and bounding-box citation UI; inspect embedded and OCR text, reading order, tables, figures, forms, positions and uncertainty. |
| Parsed representation | Parse viewer with page-preserving text and source synchronization | Structured block/Markdown parse patterns, configuration, errors and reusable cached derivatives; never substitute parsing summary for native originals. |
| Structured extraction schema | Actual Schema Builder, JSON Form, JSON Table, Data Cell; schema generation/testing concepts | JSON Schema and nested fields, arrays, field instructions, confidence and source citations; use current format/schema owners and extraction tools, not independent registries. |
| Source-linked field review | Sources Viewer, source indicator, field/region/line/cell/span focusing | Bounding-box citations, source text and review agent patterns; select field -> locate original -> inspect context -> correct derived field. Preserve exact cited position and attribution. |
| Classification | Classification and consensus views | Configurable classification, uncertainty and routing behavior; native format registry remains authoritative for technical parsing route; document type is not a separate pipeline. |
| Logical splits and partitions | Split, partition, Excel/text split and consensus viewers | Document splits and classification across page ranges; retain logical subdocument ranges or authorized derived works, never split/rewrite original physical package at detection. |
| Extraction review | Structured result editing, conflicting/uncertain values, sources, form/table review | Field confidence, review/validation and operator patterns; no AI confidence treated as proof; human decisions and revised values pinned to source and schema. |
| Editing and annotation | Edit viewer and field mapping | Real PDF form/editor, DOCX editor and spreadsheet editing where mature, tracked changes/redlines, fillable fields and document output. Edit immutable derived revision, not the original. |
| Evaluation | Schema/prompt/model comparison against known fixtures and examples | Evaluation sets, field/array accuracy and version comparison, batch/async run results, per-field failed or unsupported values; integrate with existing receipt/benchmark discipline. |
| Workflow and processing history | Configurable parse/extract/classify/split/edit blocks, run inputs/outputs, human review | Versioned processor configurations, validation/routing/conditional steps and run history; reuse existing Proffer/Temporal, PG receipts and model routing; no second workflow engine. |
| Document browser and intake | File thumbnails, file-system view, dropzone, lazy list/grid/column | Finder-style browsing and file upload controls; reuse needed components in Holdings/Studio, not independent source registration or file store. |
| Form completion/release | Form/schema and editor capabilities | PDF fill and optional signature workflow patterns, exact output revision; official legal release/signature requirements remain separate. No automatic signing/filing. |
| Document verification | Source/field reconciliation and consensus | Document verification/forgery signals are a product capability to evaluate when relevant; do not assert authenticity from confidence or fabricate an implemented detector. Evidence design remains separate. |

**Backend division:** existing native parsers/extraction tools, layout/OCR and format registry supply full source fidelity. The document workflow provides inspectable parsed derivatives, selected structured field extraction, revisioned corrections and actual processing results. RAGFlow consumes those derivatives for chunk/source mapping and retrieval; Brain consumes approved contextual inputs where appropriate, not every document by default. Reference owns shared reference documents and created work revisions; Platform owns adopted source metadata; Analysis owns reviewed relevant case knowledge. PG/Temporal own operation execution. Document UI cannot create a competing authoritative file copy or mutate source content.

**Commercial provider boundary:** copying open-source UI/SDK code does not provide the hosted Retab or Extend inference service. Their platform behavior and public templates/skills/benchmarks inform the local implementation; provider calls, credentials, private data transmission, paid usage and separate service adoption are distinct decisions. Use existing configured providers and local tools where sufficient. Do not add a duplicate hosted pipeline merely to mimic a product's marketing page.

**Completion:** real or synthetic representative scanned PDF, multi-page document, structured table, Office/text source and mixed-document packet. Demonstrate original navigation, OCR/layout, source-aligned parse, schema-driven field/table extraction, cited value and correction, logical split/classification without modifying original, exact output revision, actual run state and evaluation. Compare both donors' actual source/examples and component coverage. A PDF preview or one schema form does not count as either donor's completion. TASK-19/23/32/38; later Evidence and legal release separately governed.

## 7. turbopuffer-gui and Weavit UI — combined advanced vector inspection workspace

**Owner-confirmed:** features from both; prior request contemplated embedded inspection and/or a standalone advanced vector management surface. November 23 original feature inventory (docs/planning/vector-viewer-donors-20261123/INVENTORY.md) records explicit owner selections: Weavit object browser with drawer; turbopuffer container/package tree and chunk table with filters (changed to now); semantic search, BM25/ranking builder and history; source words, raw record under More, tokenizer preview; command palette, field list and raw query bar hidden by default; grouped counts later. Preserve this exact scope, adapting obsolete field labels to current contracts. The two retained ports alone do not fulfill it.

**Depth:** substantial combined renderer and query/inspection subsystem, not two vector apps and not a pair of read-only panels. Public upstream references https://github.com/MrPeker/turbopuffer-gui and https://github.com/XenoraAI/weavit-ui; historical turbopuffer feature pin af05c738f01982e86a43cb34027f54982eff3394, retained PropertyInspector pin 395c98f3b435327cb99254aa164cc874650f6e23; Weavit pin 98eb44474fda494c9fb1ac595bc4113e74bfce39. Actual current ports W/donors/{turbopuffer-gui,weavit-ui}; inspected consumers were Storybook only. Source inventory and local manifests govern exact code reuse. Do not confuse Weavit UI with the retired Weaviate backend.

| Capability | Primary donor / shared implementation |
|---|---|
| Workspace tree | turbopuffer namespace tree, recent/pinned scopes and history adapted to current container/package/collection and retrieval scope. |
| Chunk/object browser | turbopuffer DocumentsPage/Table and filter bar + Weavit DataBrowser/ObjectDrawer; bounded pagination, column selection, sorting, selected object drawer and persistent context. |
| Filter construction | turbopuffer filter chips/builder and Weavit query filters; typed valid operators/fields, multi-value filters, source/time/scope predicates and consistent query state. |
| Record details | turbopuffer DocumentDetailsPanel/Viewer and Weavit InspectPanel/JsonView; full source words, metadata, property search, formatted/raw JSON, copy and exact original/chunk return. |
| Vector inspector | Weavit VectorView and turbopuffer metric/schema context; named vectors, dimensions, values, model/version, vector preview/copy, selected comparison and meaningful absence/errors. |
| Search | Semantic query from text/object/vector where supported, lexical search and hybrid; source scope and exact result identity. Reuse existing retrieval/model routes; no external vector database. |
| Ranking diagnostics | turbopuffer VectorSearchInput, BM25ConfigPanel, RankingExpressionBuilder and Weavit QueryPanel/AdvancedOptions; inspect actual weights, thresholds, result rank/score, reranker and timing; never invent backend capability or equate unlike scores. |
| Query history | Both history patterns; replay exact scope, query, filters, supported options and result generation; one shared history with RAGFlow retrieval testing. |
| Tokenizer preview | Weavit TokenizerPreview adapted to the actual tokenizer/index path; report what is really being tokenized, not a vendor-specific imitation. |
| Field/schema inspection | turbopuffer SchemaPage/SchemaAttributeCard and Weavit CollectionDetail/PropertyFields; read supported schema/index and fields/model metadata through appropriate scoped operation. |
| Advanced query | RawQueryBar hidden by default, mapped to actual authorized query capabilities and scope; clear errors, bounds, no privileged direct database credential in ordinary browser. |
| Keyboard and navigation | Weavit command palette, quick jump, context inspector and source return. |
| Aggregations | Grouped counts and query aggregation from turbopuffer; explicitly later per Nov23 owner selection, preserve obligation rather than silently remove. |
| Neighborhood visualization | Existing regl-scatterplot is supporting component, not another donor; meaningful source-linked neighbor results, explicit dimensionality reduction and exact record IDs where useful. |
| Advanced administration | Vendor connection/schema editing, import/export, tenancy, role, backup/cluster/replication and raw admin tools are not the confirmed ordinary inspection workflow. Assess relevant advanced operator capabilities against existing SurrealDB Studio/management rather than silently reintroduce vendor admin services or delete data. A standalone deployment is unselected, not forbidden or required. |

**Boundary:** one shared SurrealDB-backed vector/retrieval authority and existing configured embedding/reranking provider. User-facing vector exploration is separate from source parsing, document markup, Brain review and system database administration. No direct Electron vendor credentials, no Weaviate/Turbopuffer service, no competing search index or automatic vector/document destructive mutation. Preserve explicit authorized corrections through owning contracts. Proposed UI shape: accessible within chunk/record inspection and a full expert exploration view using the same state and operations, without a new app or repeated selection; owner has not finalized independent deployment shape.

**Completion:** open exact chunk from selected source, inspect raw properties and named vector/model, run semantic/lexical/hybrid test with actual filter/ranking settings and metrics, compare results, inspect tokenizer and fields, replay query history, open related record and original source. Include no-vector/mismatched-dimension and unavailable-backend cases, plus deferred grouped counts status. Side-by-side compare the originally selected components and useful interactions. Two Storybook panels do not constitute integration.

## 8. Dremio — substantial catalog and dataset exploration subsystem

**Owner-confirmed:** rebuild relevant parts from the actual application, not a cheap lookalike; container is the full dataset in the approved analogy. Existing part port dremio/dremio-oss 26.0.5 / 799ccbda47e6f2e1bfacf1ccbded174e00d4150a, W/donors/dremio/{UPSTREAM.json,CAPABILITIES.md}; current tree/listing/adapters and source imports exist. Official catalog concepts: https://docs.dremio.com/current/reference/api/catalog/. Prior checklist has a substantial source-based component/behavior audit; reconcile its old source assumptions and per-feature out-of-scope proposals with current architecture.

**Depth:** preserve complete relevant catalog and dataset navigation, organization, detail and exploration functionality. Actual Dremio components and logic form the donor reference; no Dremio engine. Use existing port instead of another app. Old Sources/Datasets routes are not necessary to preserve their useful functionality.

| Scope | Required retained behavior |
|---|---|
| Catalog/tree | Lazy hierarchical browsing, expansion, source/collection type, search, sort, selected node, per-node loading/error, path breadcrumbs and navigation; external Holdings versus adopted Studio context clearly identified. |
| Listing | Dense sortable/filterable file/package/collection table, visible types/status, labels, paging, keyboard/selection, bulk contextual actions and detail inspector. Preview focus separate from approved membership selection. |
| Details | Container/package/source metadata, original locator/version and membership, processing status, field/record counts and source completeness; useful searchable field list, overview, tags and wiki-like descriptive metadata. |
| Logical views | Virtual organization, saved filtered collections and useful dataset exploration over existing stable IDs, without copying source bytes or inventing a second catalog. |
| Relationships/lineage | Navigate source, occurrence, dependencies, derived representation and processing lineage; distinguish physical containment, logical collection and candidate relationship. |
| Preview/explore | Original and derivative preview, data sample and relevant fields, selected query results and scope; use actual existing DuckDB/Surreal query/inspection interface where useful. |
| Contextual operations | Search, compare, annotate and organize; route detection/adoption/placement to Studio and file/provider ops to Holdings, not Dremio-specific mutation endpoints. |
| Favorites and navigation history | Useful Dremio starred/recent/shortcut interaction should be assessed against current saved-view and preference support, not dismissed solely because the old port lacked a store. |
| Administration/query jobs | Dremio SQL editor, engine jobs, reflections, acceleration and lakehouse-specific branches/privileges do not become required Dremio infrastructure. Preserve analogous useful data exploration/metadata/status through existing authorized query and workflow interfaces where relevant. |

**Boundary:** Dremio contributes catalog UX and applicable exploration logic; Holdings owns external inventory and provider access, Studio owns candidate/approved membership, Platform index adopted sources, current query engines own actual query execution. Container is dataset analogy; package/source/collection remain their own existing concepts. No Dremio engine, REST impersonation layer as a public contract, duplicate dataset registration, old Unity/Delta authority or separate selection state.

**Completion:** browse actual Holdings external source -> choose candidate/preview -> adopt/inspect registered container and packages -> select source and open its exact viewer -> inspect metadata, labels/details, related source/lineage and useful logical scope. Demonstrate paging/empty/partial states and source return. Reconcile all existing source checklist rows and actual reachable port behavior, including previously deferred wiki/labels and selection. TASK-20/24/69 and UI review.

## 9. INITE Brain — whole actual context engine and reviewed knowledge workflow

**Owner-confirmed:** actual Brain fork, native entity matching, merging/conflicts, corroboration, packs and hold review; shared Reference identity. AI P1 metadata and P2 Chonkie input, native P3 decisions; reviewed typed publication. Existing fork modules/Probata/probata/modules/forks/inite-brain, package 2.5.1, inspected tree d1ddffd3fa5f0f80231f8c893f71b669e7fd0580. Use actual fork's domain pack registry and review/commit services, not a replacement generic LLM extraction. Source includes src/admin/domain-pack-install.service.ts, pack-eval.service.ts, belief-revision.ts, ai/domain-packs manifest/validation/version, entity/candidate and conflict/corroboration implementation. Existing publisher must be reconciled with exact native output.

**Depth:** whole existing context engine and its relevant operational/extraction/review functionality; integrate complete actual review and knowledge exploration experience into Propria. Keep underlying native algorithms and contracts rather than using Brain as an opaque extraction endpoint and losing meaning.

| Scope | Required retained behavior |
|---|---|
| Source input and routing | Exact approved original/version/chunk, actual selected pack/version/indexer, source and role/temporal coordinates. Native source map from P1/P2; no permanent per-turn AI Analysis store. |
| Domain packs | Existing manifest, namespaced predicate, versioning, fold semantics, validation and evaluation mechanisms. Review actual appropriate packs and ontology coverage; do not invent generic hard-coded labels or assume all bundled domains are case-useful. |
| Extraction | Native candidate generation, exact original payload and extraction provenance, supported text/source grounding, actual model/version/route and structured output; errors/timeout/cancellation and retry. |
| Entity resolution | Native matching, alias/external ID/identity hints and conflict/ambiguity handling; consult authoritative shared Reference registry first without removing existing useful native matching. |
| Claim semantics | Preserve competing statements, source attribution, temporal/uncertainty and context; native corroboration/repetition, conflict and supersession history, not last-write-wins factual truth. |
| Held review | Native candidate preview, comparison, edit/correct, Keep, Modify to keep, Not now and Drop; exact original/modified candidate, reasons, actual user decision, selected native commit result. |
| Typed publication | Match actual pack+predicate+version to existing typed records and scoped references. Preserve review and source provenance; hold unknown/unmapped/invalid outputs; route created works/reference records to Reference, reviewed case knowledge to Analysis. |
| Knowledge and history exploration | Relevant native entities, statements, relations, uncertainty, revisions/conflict/corroboration and related-source readback; actual reviewed state distinct from held queue. |
| Operational diagnostics | Actual run progress, provider/model/pack/errors and results, evaluation of recall/accuracy and output contract; reuse existing model gateway and task receipts. |
| Retrieval and tool access | Useful native scoped knowledge search/context retrieval where it applies; preserve source links and shared authorization rather than another primary user-facing search silo. |

**Boundary:** Brain is the native context extraction and held-candidate layer, not a second authoritative identity registry, a permanent store of the entire raw chat or selected human communications, an automatic evidence-admission engine, or the later substantive forensic analysis layer. Native reviewed extraction and publication are distinct from deriving new theories/behavioral assessments; AI chats do not automatically generate formal evidence relationships or evidence assessments. Existing Go/Temporal executes, PG stores operational state/receipts; Reference and Analysis own their actual reviewed data and analytical provenance. Use actual native review decisions, no second approval gate for the same action.

**Completion:** representative approved AI conversation -> P1/P2 with exact source map -> actual selected native pack extraction -> identity ambiguity/corroboration/conflict -> held review including all four choices -> exact native applied result and reviewed typed record readback -> original source return. Show invalid/unmapped hold, rejection/defer, retry/cancellation and preservation of prior review. Validate actual pack coverage against 31 typed forms and related obligations; not merely schema acceptance or one generic claim. TASK-17/22/23/37.

## 10. Potential donors — Taro and Synapse

Owner explicitly identified these as potential, not mandatory. Existing useful code remains available. Evaluate capabilities against actual missing functionality rather than decide to adopt or delete everything.

| Candidate | Existing investment and fit | Evaluation boundary |
|---|---|---|
| Taro | Scoped browse/ls, exact cat, keyword grep, semantic/hybrid find/RRF, tree, schema exploration, graph traversal, raw query and web research; agent orchestration, tool traces, session and memory/judge functions. Historical pin j-d0g/taro 5dbe31de0419aae2692bc4a447fde9b7b45a607c; I/investigation/taro.py and tests. | Compare against existing ContextForge/tool-runner/Workbench agent and shared retrieval/graph operations; preserve actual useful tools with current permissions and scope. Ecommerce domain and standalone duplicate app/store are unrelated; earlier agent recommendations to exclude agent/judge/memory/query capabilities are not owner rulings. Evaluate functional need, cost and overlap, then decide depth. |
| Synapse | Reflection/context retrieval, extraction, batched embedding, graph entity/edge queries, pattern/theme/insight and follow-up mechanics, progress and drilldowns. Historical pin jawciu/synapse e0be1ca519c48cb294e6f62a4c11b69244d1c280; I/investigation/{synapse,synapse_activity,synapse_api}.py. | Compare actual code against native Brain and later substantive multipass Analysis; assess unique useful logic rather than create second extraction/graph/memory application. Do not infer diagnoses or promote unreviewed model conclusions. Existing adapter presence is not proof of complete or required adoption. |

Potential decisions are reported as retain existing, adapt additional capability if justified, reference, or unnecessary overlap. Do not convert them to mandatory new implementation tasks. Owner review only if a material new choice remains.

## 11. Enforcing a meaningful completion standard

The capability evidence register is the starting source map, not the full feature inventory. For each confirmed donor, inspect the exact retained or proposed pin and actual source, runnable reference UI, configuration/extension hooks, tests, examples and current Propria callers. Use the following acceptance record per substantive capability group, not a new executable registry or an unnecessary approval subsystem:

- Upstream repo/revision, source file/symbol and original behavior; the actual selected scope and decision source.
- Propria consuming operation, current owning module/store and source/record/revision input/output.
- Existing equivalent implementation, reused code or precise adaptation; actual gap and reason for any proposed exclusion.
- Normal-entrypoint UI and backend operation, source-return and state/error path; sample/fixture, version and acceptance evidence.
- Status and remaining gap, including incomplete/deferred versus tested/accepted. Source-only, mock/Storybook, passing unit tests and real end-to-end behavior are distinct.

Test the complete named user journey; compare a mature donor feature to the Propria equivalent with the same representative source fixture. Avoid per-donor redundant UIs and engines. Prefer existing code and current domain operations; do not generate adapter layers solely to reproduce a donor API shape. Retain precise source and revision context across all operations, with legitimate auth/permission and review safeguards. UI review researches documented best practices and real-world applications, measures actual workflow steps, and recommends simplification without discarding functionality.

A major donor is complete only when all in-scope capabilities have evidence of working behavior, all material omissions are resolved or explicitly tracked for owner decision, and the subsystem participates in the unified user journey. No broad completion label for a superficial port. Implementation owners use existing Stele tasks; coordinate source and deployment ownership. This contract does not itself authorize runtime changes or settle the later Evidence/Geo/substantive forensic designs.

## 12. Known remaining design and verification issues

- The exact component-level pin/file/dependency review of Retab UI and Extend UI is outstanding. Both open-source projects are now identified; hosted engine adoption has not been decided. Compare actual document rendering, source mapping, editing and accessibility on representative fixtures before choosing the shared viewer's component implementation. No new install made.
- Vector selections were explicitly recovered; the advanced standalone-versus-embedded deployment shape is still unselected. Preserve an advanced full view in the shared design without assuming an additional runtime.
- Exact source-by-symbol and live parity across the existing SBV, Timesketch, RAGFlow, Dremio and Brain implementations remains to be verified. The user-facing functional scope above is the target; historical exclusions do not close it.
- Candidate Taro/Synapse fit and final adoption depth remain open. No independent design/deployment decision made.
- Spacedrive and Filestash are integrated Holdings component applications/infrastructure, SurrealFS existing workspace integration, and legal donor families separately scoped. They are not added to the nine core application donor list.
- Current storage and source authority stays unchanged. This is a documentation reconciliation, not proof of deployment or authorization for a new service, migration, data transfer, paid provider or legal release.
