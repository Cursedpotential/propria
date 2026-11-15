# E1: one engine workflow (design for Matt's sign-off)

_Byline: Claude Code · Opus · 2026-11-15 (E1 design, for Matt's sign-off)_

> **Status:** design only. No engine code has changed and nothing is committed by this file. Nothing listed as "park" is removed, moved or switched off without Matt's yes.
>
> **Labels.** **[owner]** = Matt's words or ruling, with date. **[code]** = checked in the repository on 2026-11-15, with `path:line`. **[Claude]** = my proposal; Matt can veto it. "Not checked" means I did not verify it either way.
>
> Paths: `ENG` = `modules/Probata/probata/modules/engine`. `PY` = `modules/Probata/probata/server/temporal`. `INTAKE` = `modules/Consignatio/Intake/backend/src/casebible_index`. `SBV` = `modules/Probata/probata/modules/forks/sbv`. `CS` = `modules/Consignatio/ContainerStudio/src/propria_containerkit`.

## Answer first

- **One workflow from adopted package to committed Brain facts.**
  - It starts when Matt has adopted a package into a container. Creating the container, adding the package and the one move into B2 stay upstream in Container Studio and the existing container workflows **[owner 2026-11-14 13:43, 14:58; review H]**.
  - Order inside it: resolve members from the catalog → detect → parse (SBV or DuckDB reading B2 directly) → verify → labels → **pause 1: metadata approval per file** → segment and chunk (Chonkie) → **pause 2: chunk preview** → Brain documents → multipass extraction, held → **pause 3: candidate review** → commit → outputs.
  - Each pause is a Temporal wait. Matt's decision arrives as a Temporal Update (a signal that answers back, so a stale decision is refused at once), and the workflow resumes.
- **The pauses never time out.** A reminder fires every 24 hours. The run waits until Matt decides or cancels **[code: the engine already did this, `ENG/proffer/workflow.go:1147-1178`]**.
- **langchaingo is the front door, not the orchestrator.** Its tools start a package workflow, read its progress, list what is waiting on Matt, and read the Brain. It never loops over files and never approves anything for Matt.
- **One format and schema registry, as data** **[owner 2026-11-15 15:44]**. Container Studio detectors, DuckDB templates, SBV adapters, engine routes and extractors all read it. Adding a format means editing the registry.
- **Chonkie stays a Python Activity.** No Go port exists (section 3). Its splitting core is already Rust. Chonkie is already wired as Activities on the Python worker.
- **Inventory:** 61 workflows on four workers, and 14 binaries.
  - Workflows: **28 keep, 6 fold, 27 park**.
  - Binaries: **9 keep, 1 fold, 4 park**.
  - Activities follow their workflow.
- **The brief was off on two points; checked against the code:**
  - **There are two Python workers, not one.** `PackageProcessWorkflow`'s Python steps run on Intake's `superindex` queue (`ENG/packageprocess/types.go:41`, `INTAKE/temporal_worker.py:76`). Chonkie, LangExtract and the walk step run on Probata's `evidence-pipeline` queue (`PY/worker.py:70`).
  - **The plan files now agree with "E1 first."** They were corrected in commit `a2a2d8ae2`, which this design's first draft predated. One point is left for Matt: whether the metadata pause releases each file as it is approved (section 6c).

## 0. Deliverables **[Matt 15:42: "the full deliverables of the Go engine and the SBV fork"]**

### 0a. The Go engine

**What it is for.** It is the one place where a package becomes searchable context and then Brain knowledge. Parse, extract and ingest are one Temporal-wrapped path **[owner 2026-11-15 14:41–14:43 "We have one."]**.

| Capability | What it does | Status today | Where it shows |
|---|---|---|---|
| Format detection from bytes | Reads a bounded prefix through the pinned B2 version and names the format. A name or declared format never decides | built: `ENG/packageprocess/activities.go:83`, `ENG/sourceformat/detect.go:44` | Activity card per member |
| Routing from the registry | Format → route → parser or template → output schema | built as a Go table (`ENG/packageprocess/routes.go:89-122`). Becomes registry data (section 2g) | progress query |
| Streaming parse | SBV adapters (SMS and calls XML, and the other SBV formats once routed); DuckDB templates reading B2 directly | SBV built; DuckDB locator mode on `main`, not verified deployed (commit `9921c8b84`) | Context card, reader |
| Independent verify | Re-reads the stored rows and compares count and SHA-256 | built (`ENG/packageprocess/workflow.go:403-456`) | per-member result |
| Publish a generation | Makes a verified generation readable in the catalog | built (`context_enrich_unit_metadata_activity`) | "Open in reader" |
| Labels (B4) | Three clocks, named people, device holder, parties | not built | Metadata card |
| Three pauses | Metadata approval, chunk preview, candidate review | not built; the signal and wait pattern exists in `ENG/proffer/preview.go`, `ENG/proffer/workflow.go:999-1178` | Metadata, Chunks, Claims & Knowledge cards |
| Brain documents and commit | One Brain document per chunk; submits held candidates; commits approved ones | not built (B3/B7/B9) | Claims & Knowledge, Timeline, Graph |
| Receipts | One PostgreSQL journal row per run; target is per stage, with `container_id` | per run only (`ENG/packageprocess/receipt.go:80`) | Activity card |
| Progress and pending reviews | Temporal queries `progress` and `pending_reviews` | `progress` built; `pending_reviews` not built | Context card, agent |
| Agent front door | langchaingo agent with tools | not built | ContextForge (below) |

**Where it is surfaced.**

- **The Workbench Context card's Process button.**
  - It starts the workflow through the Intake backend (`INTAKE/investigation/package_process.py:34-59`). The workflow ID is `package-process-` plus a hash of package and request key, which is the run's idempotency key.
  - That the button sits on the Context card comes from the parent's brief. I found package-process calls in `workbench/web/src/components/intake/*` but did not trace the button itself.
- **The langchaingo agent endpoint.**
  - It is registered in ContextForge as an OpenAPI-described agent endpoint **[owner 2026-11-11, `docs/OWNER-RULES.md:102`: "its processing and Container Studio's are exposed as OpenAPI-described agent endpoints registered in ContextForge"]**.
  - **[Claude]** Default host: the existing `proffer-starter` binary (`ENG/temporal/cmd/starter`, built by `deploy/docker/proffer-starter/Dockerfile:15-19`). It already holds the authenticated start, decision and preview HTTP surface, so no new container is needed.

**How it becomes an agent [Claude, to Matt's 14:39 ruling "langchaingo"].**

| Tool | Does | Calls |
|---|---|---|
| `start_package` | Starts the package workflow for one adopted package | Temporal `ExecuteWorkflow`, same ID scheme as today |
| `package_progress` | Reads stage, per-file state and errors | Temporal query `progress` |
| `pending_reviews` | Lists what is waiting on Matt, and where | Temporal query `pending_reviews` |
| `request_cancel` | Asks to cancel a run, with the reason recorded in history | the existing `cancel_request` signal (`ENG/proffer/preview.go:36`) |
| `brain_facts`, `brain_competing_facts`, `brain_provenance`, `brain_timeline`, `brain_search` | Read-only Brain reads | Brain HTTP reads (`/v1/facts/:id/provenance`, `/v1/entities/:id/timeline` and the others in REEVALUATION §F4) |

- **Used from langchaingo:**
  - the agent with native tool calling: the "OpenAI Functions Agent" type, run by `agents.NewExecutor` with `agents.WithMaxIterations`. Context7 `/tmc/langchaingo` documents the agent type, the executor, the `tools.Tool` interface (`Name`, `Description`, `Call`) and a fix for multiple tool calls (#1192). **Not confirmed:** the exact constructor name for the functions agent; Context7 showed the type, not its constructor.
  - the OpenAI-compatible client pointed at LiteLLM (`openai.New(openai.WithBaseURL(<LiteLLM>), openai.WithModel("default"))`).
  - document loaders only for formats no decoder covers.
- **Loader coverage.** Context7's parity matrix lists CSV, HTML, Markdown, Notion, PDF and Text. DuckDB already covers CSV, HTML and text (`routes.go:93-102`), so in practice only PDF, Markdown and Notion would use a loader. Word, email, WhatsApp and images have no loader.
- **Not used:**
  - no batch orchestration (no looping over files, chunks or extractors);
  - no LangGraph-style orchestrator;
  - no direct calls to the extractors or Brain writes;
  - no approvals for Matt. Approve, correct and commit come only from Matt's authenticated action on a card **[owner 2026-11-13 02:17 "the point in the check boxes is to be able to modify and approve"]**.
- **Fits** the split design's front-door option (a) + (b) (`docs/planning/unity-conversion-20261109/SPLIT-EXTRACTION-DESIGN.md:134-156`).

### 0b. The SBV fork, in two parts

| Part | What it is | Used for | Where it shows |
|---|---|---|---|
| **Parse library** (`SBV/pkg/parseonly`, `SBV/pkg/custodyhash`) | The only SBV code the engine links. go.mod `replace github.com/lowcarbdev/sbv => ../forks/sbv` (`ENG/go.mod:24`). **[code]** 13 import sites of `pkg/parseonly` and 5 of `pkg/custodyhash` in non-test engine files. API: `Formats()`, `DetectFormat(head, filename)`, `New(format)` (`SBV/pkg/parseonly/parseonly.go:66,84,168`) | Streaming SMS and calls XML parse in `sbv_extract_context_activity` (`ENG/superindex/sbv_context.go:23`); the 11 adapters in `ENG/adapters/sbv/sbv.go:98-103` (SMS XML, NDJSON, CSV, transcript, iMessage TXT/HTML, Facebook HTML/JSON, Google Voice, Google Chat, ChatGPT JSON) | The canonical rows behind the reader; the `parser-activity-runtime` binary for n8n |
| **Standalone app** (`SBV/internal/`, `SBV/main.go`, `SBV/frontend/`) | Go backend with importers (`sms_xml_importer.go`, calls in the same file, `chatgpt_json_importer.go`, `facebook_json_importer.go`, `google_chat_importer.go`, `google_voice_html_importer.go`, `email_importers.go`, `messaging_csv_importer.go`, `messaging_html_importers.go`, `messaging_txt_importers.go`, `ndjson_importer.go`); SQLite database (`database.go`); custody (`custody.go`); handlers and API (`handlers.go`, `universal_handlers.go`, `auth_handlers.go`); export (`export.go`); automation (`automation.go`, `autoimport.go`). Frontend React `^19.1.1` (`SBV/frontend/package.json:16`), a conversation viewer | The donor for the Workbench conversation reader. The parent's brief says the Workbench Conversation/Viewer card reader is SBV-derived; I did not trace it. The message data editor beside it (`conv_GRzCzTMBMHEj0ReRLRUF4`) is uncommitted; `INTAKE/investigation/message_review.py` is untracked | **Deployment not found.** No standalone-app service exists under `modules/Probata/probata/deploy/`; the only SBV mentions are watch paths in `proffer-worker.yaml:14-23` and `parser-activity-runtime.yaml:4-6`. The fork carries its own `compose.yaml` and `Dockerfile`. Live hosts not checked |

### 0c. Tiers: where each kind of work runs

**Decided [owner 2026-11-15 15:45]:** Tier 0 rules and libraries first, then Tier 1 small ML models, then Tier 2 fast LLM, then Tier 3 heavy reasoning. The tier boundaries come from `SPLIT-EXTRACTION-DESIGN.md:41-49`. The tool names in that file are Claude's proposals (its §10).

LiteLLM routes as given by the parent session: `default` = `nvidia/nemotron-3-ultra-550b-a55b`; the Brain uses `brain-extract`. Embeddings use `nvidia/nemotron-3-embed-1b`, with a re-embed pending (GAPS Q15). I did not re-probe these routes.

| Work | Tier | Runs where (worker / Activity) | Model or library | Status |
|---|---|---|---|---|
| Parse, normalize, dates, phones, URLs, code detection, message metrics | 0 | Go `proffer-v1` (SBV) and the DuckDB-ELT server (templates); new metrics Activities in Go | SBV, DuckDB, regex | parse decided **[owner 2026-11-14 11:26 "duckdb handles all text based extraction"; 12:28 SBV "Keep it"]**; metrics proposed |
| Chunking (Sentence or Recursive, through the Rust core) | 0 | Python `evidence-pipeline`: `document_context_chunk_activity` (`PY/document_context_activities.py:77`), `chunk_context_threads_activity` (`PY/chunk_activities.py:115`) | Chonkie 1.7.0 | Chonkie in the workflow decided **[owner 15:39]**; settings open (B6) |
| Neural chunking | 1 | same queue, only where B6 justifies it | Chonkie `NeuralChunker` (the `neural` extra is **not** installed: `pyproject.toml:62` pins `chonkie[semantic,code,table]`) | open: task-specific, not default **[owner 2026-10-21]** |
| Topic router | 1 | Python `evidence-pipeline`, new Activity | zero-shot router, retrained as SetFit from Matt's corrections | proposed (SPLIT §10); B8 measures |
| NER (people, places, dates) | 1 | Python, new Activity; GLiNER as a Brain external indexer | GLiNER | external indexer decided **[owner 14:17]**; model proposed |
| Quick sentiment | 1 | Python, new Activity | small sentiment model | proposed; mood is undefined (GAPS Q9) |
| Decision models (gate for overt hostility) | 1 | Python, new Activity through LiteLLM | not chosen. The 2026-10-26 run had Clef and Mercury best on Matt's calls (review E A2) | open |
| Segmentation by subject (messaging) | 2 | Python, new Activity wrapping the block reviewer | Gemini 3.8 Flash was best in the 2026-09-24 prototype; billing is GAPS Q7 | by subject decided **[owner 2026-09-24]**; model open |
| LangExtract extraction, multipass | 2 | Python `evidence-pipeline`: today `extract_entities_events_langextract_activity` (`PY/entity_event_activities.py:123`); becomes a Brain external indexer | LiteLLM; model per task measured in B8 | decided **[owner 14:17]** |
| Brain ai_chat extractor (`scPasses`) | 2 | Inside the Brain (TypeScript); the engine starts it and polls it, and its workers are wrapped by Temporal **[owner 2026-11-09]** | `brain-extract` route | decided **[owner 14:17]** |
| Behaviour labels `ep_*`, whole episodes | 3 | Python, new Activity | Ultra or Super through LiteLLM; Opus for reference labels | episode level decided (pack v0.2.0 approved **[owner 2026-11-12 13:37]**); model open |
| Support and contradiction, episode summaries | 3 | Analysis stage (B12), after the relevance flag | reasoning model | open (B12) |
| Embeddings | beside the tiers | existing embed Activities | `nemotron-3-embed-1b` | in use; re-embed pending |

## 1. Inventory: what the engine runs today

**How I counted [code].**

- Every `RegisterWorkflow*` call reached from `ENG/profferworker/worker.go:223-411` (`RegisterAll`) and `:557-565` (`Run`), plus the other binaries' registrations and both Python workers.
- Activities are listed by group: 27 `Register*Activit*` functions in `ENG/activities/`, plus the named ones in `RegisterAll`. Each group follows its workflow's disposition.
- **keep** = stays as it is. **fold** = becomes a stage of the new workflow. **park** = left registered and working until Matt says yes.

### 1a. Workflows on the Go `proffer-v1` worker (`cmd/proffer-worker`)

| # | Workflow (registered name) | Registered at | What it does | Disposition |
|---|---|---|---|---|
| 1 | `sourcepreview.Workflow` | `worker.go:230` | Reads a source preview page | keep |
| 2 | `PreviewAdmissionRepairWorkflow` | `worker.go:239` | Repairs a legacy preview admission | park |
| 3 | `OrdinarySourcePlacementWorkflow` | `worker.go:243` → `placement/workflow.go:75` | Copies and places members (older placement) | park |
| 4 | `ProfferWorkflow` | `worker.go:244`; `proffer/workflow.go:113` | Context-first branch (`context_first.go:240`: AI `context_atomic_ai.go:15`, document `context_document.go:132`, human `context_human.go:34`) plus the historical 26-stage graph | **fold**: the AI, document and human branches become stages; the 26-stage branch stays only for replay |
| 5 | `document_context_resume_workflow_v1` | `worker.go:245`; `context_document_resume.go:122` | Resumes a document generation | **fold** (resume = re-run from the stage receipt) |
| 6 | `AIContentResumeWorkflow` | `worker.go:256`; `ai_content_resume.go:34` | Reruns the six AI content Activities on a verified generation | **fold** |
| 7 | `ContextGraphWorkflow` | `worker.go:258` | Engine-side graph projection | park (the Brain is the graph; GAPS E15) |
| 8 | `proffer_batch_workflow` | `worker.go:261`; `batch.go:303` | Folder batch import | park (Container Studio is intake) |
| 9 | `atomictool.Workflow` | `worker.go:265` | Operator-started read-only tool | keep |
| 10 | `proffer_call_log_backfill_workflow` | `worker.go:270` | One-off call-log backfill | park |
| 11 | `proffer_source_integrity_workflow` | `worker.go:273` | One integrity check on a retained source | keep (a tool, not a working step) |
| 12 | `proffer_conversation_chunks_backfill_workflow` | `worker.go:276`; `context_chunks_backfill.go:97` | Re-chunks committed data | park |
| 13 | `proffer_conversation_chunks_removal_workflow` | `worker.go:277`; `context_chunks_backfill.go:249` | Removes per-message objects | park |
| 14 | `MessageDedupeWorkflow` | `worker.go:280` | Removes same-device duplicates | park |
| 15 | `superindex.CycleWorkflow` | `worker.go:281`; `superindex/workflow.go:280` | Super Index cycle (writes Weaviate) | park (Superindex and Weaviate retired; removal is Matt's call) |
| 16 | `PrepareUnitWorkspaceWorkflow` | `worker.go:283` | Actor workspace preparation | park |
| 17 | `SynapseContextWorkflow` | `worker.go:284`; `superindex/synapse.go:35` | Older per-source context projection | park |
| 18 | `IntakeUnitWorkflow` | `worker.go:285` | Older unit intake | park |
| 19 | `NativeChatGPTExportWorkflow` | `worker.go:286` | Older ChatGPT export projection | park |
| 20 | `ContainerPlacementWorkflow` | `worker.go:287` | Places a container's members | keep (upstream: consolidate) |
| 21 | `ContainerWorkflow` | `worker.go:289` | Pin members, inventory, manifest, mark | keep (upstream: create and add) |
| 22 | `ContainerAcceptWorkflow` | `worker.go:291` | Accept, first version | park (V2 is used for new calls) |
| 23 | `ContainerAcceptV2Workflow` | `worker.go:292` | Move-first accept | keep (upstream: the one move home) |
| 24 | `PackageProcessWorkflow` | `worker.go:294` → `packageprocess/activities.go:46`; `workflow.go:72` | Resolve, detect, route and extract per member, with a `progress` query | **fold**: the base of the new workflow |
| 25 | `MemberExtractWorkflow` | same; `workflow.go:236` | One member: detect, register, extract, verify, publish | **fold** |
| 26 | `RepairPlanWorkflow` | `worker.go:297` | Repair tool plans | keep ("repair is just repair") |
| 27 | `ContactsImportWorkflow` | `worker.go:329` | Contacts → people and placeholders | keep (feeds naming in B4) |
| 28–41 | 14 toolkit and AI-workproduct workflows: inventory, selected text, ledger comparison, content placement, AI-workproduct placement and catalog, preservation, catalog registration, library validation, library sync cycle and write, library binding, working catalog, conditional-write probe | `worker.go:335-408`, `toolkit_working.go:114`, `libraryvalidation/workflow.go:131`, `librarysync/workflow.go:310` | The family-court toolkit lane; AI-workproduct placement copies created files | keep (outside E1; AI-workproduct placement can later be a child for "created files to the case vault") |
| 42 | `portable_master_transport_workflow_v1` | `portable_transport.go:63` | Transport of an available source in pages | keep (not traced further) |
| 43 | `native_extraction_workflow_v1` | `native_extraction.go:85` | Native AI candidate association | park |
| 44 | `entity_extraction_workflow` | `extraction.go:29` → `extraction/flow/workflows.go:31,54` | Go entity extraction (default extractor ID `go-kimi-k3`, `extraction/flow/conversation.go:96`; Kimi K3 was retired on NIM) | park |
| 45 | `extraction_commit_workflow` | `workflows.go:32,145` | Commits entity extraction | park |
| 46 | `portable_ai_context_workflow_v1` | `conversation_workflows.go:22`; `portable_ai.go:148` | Portable AI context | park |
| 47 | `extraction_request_workflow` | `conversation_workflows.go:23,58` | Per-conversation extraction request | park |
| 48 | `external_extraction_workflow` | `conversation_workflows.go:24,303` | Runs an external extractor (LangExtract or Semantica Python Activity) and stages pages | **fold**: its pattern becomes the S4 external-indexer stage, writing to the Brain |
| 49 | `send_to_surreal_workflow` | `conversation_workflows.go:25,404` | Sends conversations to surreal-case | park (retired by Matt in words **[2026-11-15 14:30]**; removal still needs his yes) |
| 50 | approved graph projection | `approved_graph.go:108` | Graph projection | park |
| 51 | approved graph query | `approved_graph.go:110` | Graph query | park |
| 52 | `approved_context_walk_workflow` | `approved_graph.go:112`; `approvedwalkflow/workflow.go:38` | Walks | park (no walks **[owner 2026-11-15 14:26–14:28]**) |
| 53 | approved AI graph projection | `approved_ai_graph.go:38` | AI graph projection | park |
| 54 | `adaptive_discovery` | `profferworker/discovery.go:49` | Discovery before intake | keep |
| 55 | `ContextExtractionRetryWorkflow` | **not registered** (defined at `proffer/context_extraction_retry.go:32`) | Re-extraction retry | park (orphan; no worker serves it) |

### 1b. Other workers and binaries

| # | Item | Where | What | Disposition |
|---|---|---|---|---|
| 56–58 | `SniffFormats`, `ListZipMembers`, `BackfillB2Hashes` workflows | `cfjobs/register.go:16-18`, own queue (`cmd/cf-jobs-worker`) | Bulk-read jobs | keep |
| 59 | `CaseBibleLakePublication` | `cmd/casebible-lake-publish/main.go:82` | Case Bible lake publication | park |
| 60 | `P0DurabilityProbe` (Python) | `PY/worker.py:97` | Durability probe | keep |
| 61 | `ClassificationBatchPipeline` (Python) | `PY/classification_workflow.py:164` | A **Python-side workflow** with its own review gates: a second orchestrator | park (Temporal wraps everything, but Go owns ingestion orchestration) |

Binaries (`ENG/cmd/` plus `ENG/temporal/cmd/starter`):

| Binary | What | Disposition |
|---|---|---|
| `proffer-worker` | The production Go worker | keep (hosts the new workflow) |
| `proffer-starter` (`temporal/cmd/starter`) | Authenticated start, decision and preview HTTP | keep (default host of the agent endpoint) |
| `parser-activity-runtime` | Parser Activities for n8n | keep |
| `tool-gateway` | Front end for the Python tool runtime | keep |
| `tsnet-front` | Tailnet identity for a service | keep |
| `derive-sms` | SMS XML → per-thread NDJSON | keep |
| `proposal-bundle` | Freezes DuckDB proposal manifests | keep |
| `cf-jobs-worker` | Cloudflare bulk-read worker | keep |
| `toolkit-currency-review` | Toolkit currency review | keep |
| `duckdb-elt-templates` | Exports the template SQL | **fold** (becomes the registry export, section 2c) |
| `entity-dryrun` | Preview for the old entity extractor | park |
| `context-graph` | Engine graph projection | park |
| `superindex-schedule` | Super Index schedule | park |
| `casebible-lake-publish` | Lake publication | park |

### 1c. Python Activities the new workflow uses

| Queue (worker) | Activities | Source |
|---|---|---|
| `superindex` (Intake, `INTAKE/temporal_worker.py`) | `package_resolve_members_activity`, `package_register_member_source_activity`, `sbv_verify_context_activity`, `duckdb_extract_context_activity`, `duckdb_verify_context_activity`, `package_materialize_archive_activity`, `context_enrich_unit_metadata_activity`, `package_recover_context_products_activity` | `INTAKE/investigation/package_process.py:205`, `duckdb_context.py:400`, `context_products.py:15` and siblings |
| `evidence-pipeline` (Probata, `PY/worker.py`) | `document_context_scan_tag/split/chunk_activity`, `chunk_context_threads_activity`, `extract_entities_events_langextract_activity`, the AI content and AI context sets | `PY/document_context_activities.py:65-115`, `PY/chunk_activities.py:115`, `PY/entity_event_activities.py:123`, `PY/ai_content_activities.py:131-322` |
| `evidence-pipeline`, **uncommitted** | `intermediate_chunk_conversation_activity` (`PY/intermediate_chunk_activities.py:90`, untracked), and the two-line `PY/worker.py` diff that registers it | Another session's parked work (GAPS Q10). The design does not rest on it |

### 1d. Activity groups and their disposition

Activities are listed by registration group. Every Activity name inside a group is in the cited file. Each group takes its workflow's disposition.

| Group | Registered at | Disposition |
|---|---|---|
| Package process: detect, receipt | `ENG/packageprocess/activities.go:46-53` | **fold** (S2a, S7) |
| `sbv_extract_context_activity` | `ENG/profferworker/worker.go:295` | **fold** (S2c) |
| Structured ELT (`select/execute_structured_elt_activity`) | `ENG/activities/register.go:274` | **fold** (the Go DuckDB call, later) |
| Derive SMS threads | `ENG/activities/register.go:282` | keep |
| Context source register, AI context package retain and catalog | `worker.go:249-253` | **fold** (S2b; AI branch) |
| Human context frame and extract | `worker.go:235-236` | **fold** (human branch) |
| First-party context | `ENG/activities/first_party_context.go:170` | **fold** (human branch) |
| Handler selection (recommend, validate, recover) | `worker.go:313-316` | park (the owner never picks a parser; the registry does) |
| Raw and normalized pipeline, parser (N8N select and execute), source lifecycle, observation (filesystem, inventory, embedded), hash, preview projection, auto approval, repair | `ENG/activities/register.go:89-206`, `auto_approval.go:37`; `worker.go:298-327` | park, with the 26-stage `ProfferWorkflow` branch they serve |
| Repair plan | `ENG/activities/repair_plan_support.go:117` | keep |
| Source integrity | `ENG/activities/source_integrity.go:81` | keep |
| Batch import | `ENG/activities/register.go:262` | park |
| Call log, message match, message dedupe | `call_log.go:60`, `message_match.go:66`, `message_dedupe.go:45` | park |
| Contacts | `contacts_import.go:106` | keep |
| Context graph | `context_graph.go:92` | park |
| Entity extraction, conversation (incl. send to Surreal) | `entity_extraction.go:64`, `conversation_extraction.go:61` | park, except the external-run Activities (`begin/stage/finish_external_extraction_*`), which **fold** into S4 |
| AI candidate staging (`stage_ai_candidate_bundle_activity`) | `worker.go:267` | park (Brain candidates replace it) |
| Atomic tool; n8n `RunFlow` | `worker.go:266, 319` | keep (`RunFlow` sends the 24-hour reminders) |
| Toolkit groups (inventory, selected text, ledger, placement, AI workproduct, preservation, catalog, validation, sync, bindings, probe) | `worker.go:336-408`; `toolkit_library_sync.go:20`, `toolkit_library_validation.go:21` | keep |
| Python `superindex`: package resolve, register, materialize, verify, enrich, context products, DuckDB extract and verify | `INTAKE/investigation/*.py` (`package_process.py:205`, `duckdb_context.py:400`, `context_products.py:15`) | **fold** |
| Python `superindex`: container accept, mark, members, manifest, placement | same folder | keep (upstream) |
| Python `superindex`: Super Index cycle and image stages, synapse, native ChatGPT delta, unit registration | `INTAKE/temporal_worker.py:41-74`; `investigation/*.py` | park |
| Python `evidence-pipeline`: document context, AI content and AI context sets, chunk threads and publish, LangExtract and Semantica extractors | `PY/document_context_activities.py:65-115`, `PY/ai_content_activities.py:131-322`, `PY/chunk_activities.py:115-196`, `PY/entity_event_activities.py:38-123` | **fold** |
| Python `evidence-pipeline`: chunk backfill (list, estimate, verify, remove) | `PY/chunk_backfill_activities.py` | park |
| Python `evidence-pipeline`: `plan_intermediate_context_activity` | `PY/intermediate_activities.py:9` | park (the earlier intermediate plan; GAPS Q13 covers the planner behind it) |
| Python `evidence-pipeline`: approved walk step, AI context graph, timeline generation, HTML tools, portable AI, n8n webhook | `PY/approved_walk_activities.py:23`, `PY/worker.py:104-127` | park, except HTML tools (keep, tools) and timeline generation (park until GAPS Q5) |

## 2. Target: one package workflow

### 2a. Where it sits in Matt's order **[owner 2026-11-14, review H §E]**

| # | Matt's step | In E1? | Who runs it |
|---|---|---|---|
| 1 | Create the container (SurrealDB document; B2/SurrealFS view; Unity registration; PG told) | upstream | Container Studio + `ContainerWorkflow` |
| 2 | Add the package (row = package; own subfolder; pointer file; metadata in `.propria/`) | upstream | Container Studio |
| 3 | Consolidate to B2 (the one move home) | upstream | `ContainerAcceptV2Workflow`, `ContainerPlacementWorkflow` |
| 4 | B2 is the connector: the Activity passes a B2 locator; DuckDB reads B2 directly, no staging | **yes**, stage S2 | Target: Go Activity → DuckDB-ELT locator mode (`9921c8b84`, `dedicatedelt/client.go` `ExtractLocator`). For E1 parity, the current Python Activity stays (2b S2c) |
| 5 | Process from the catalog (pointers), at package level | **yes**, S1 | resolve-members Activity |
| 6 | DuckDB for all text-based extraction | **yes**, S2 | DuckDB route |
| 7 | SBV for SMS Backup & Restore and its formats | **yes**, S2 | SBV route |
| 8 | Brain after preprocessing (AI chats; conflict detection) | **yes**, S3b–S5 | Brain |
| 9 | Derived data to Surreal; derived docs to the container store; created files to the case vault | **yes**, S6 | output Activities |
| 10 | Relevance flag, then analysis | after the run | Workbench cards → API → Brain flag |

Consolidation and processing stay independent **[owner 2026-11-13 14:32]**. E1 starts from an adopted package and never waits for the move.

**Open for Matt (review H §F):** for the 2 GB SMS XML, does SBV keep streaming it, with DuckDB only for text formats, or does DuckDB reading B2 replace SBV for SMS? At 12:28 he said "Keep it" (SBV streaming); at 13:00 he said DuckDB reads B2 natively. **Default:** SBV keeps SMS and calls XML, since it already streams from a B2 range reader; DuckDB reading B2 is the connector for every DuckDB-routed format.

### 2b. Stages

The workflow type is `PackageWorkflow`, a new registered name (see 2e). One parent per package; one child per member for parsing only.

| Stage | Work | Activity (language, queue) | Retries and idempotency key | Output |
|---|---|---|---|---|
| S1 resolve | Members from the catalog pointers. Store binding from **one config point** (`PLATFORM_STORE`, see 2d) | `package_resolve_members_activity` (Python, `superindex`) | 3 tries. Key: package ID + membership revision | member pins |
| S2a detect | Bounded prefix read through the pinned B2 version; registry lookup returns format, route, parser and schema IDs, **and the registry version** | `detect_member_format_activity` (Go, `proffer-v1`) | 3 tries; read-only | detection plus registry version |
| S2b register | Register an unregistered container member as a source | `package_register_member_source_activity` (Python, `superindex`) | 3 tries. Key: package + path + B2 version | occurrence and version IDs |
| S2c parse | SBV route: `sbv_extract_context_activity` (Go). DuckDB route: `duckdb_extract_context_activity` (Python) **kept as it is for E1**, so the parity digest is produced by the same code. ChatGPT goes through `native_elt.extract_native` (`INTAKE/investigation/duckdb_context.py:433-444`). Other templates stream a pinned B2 GET into a DuckDB-ELT POST and spool rows to local temp files (`:445-460`). That is byte mode, not the locator mode of `9921c8b84`, which review G places in the Go `StructuredELTRepository` (not checked) | Python, `superindex`. **[Claude] After E1:** a Go Activity calls DuckDB-ELT with a B2 locator, and the rows are published without a temp-file spool | heartbeat 10 minutes; 30 tries with long backoff for HTTP 429. Key: **generation ID** (`types.go:290`, deterministic). `extract_native` reuses an existing generation and does not reparse it (`native_elt.py:157-174`) | one generation |
| S2d verify | Independent readback: count and SHA-256 | `sbv_verify_context_activity` / `duckdb_verify_context_activity` (Python, `superindex`) | 30 tries; read-only | verify result |
| S2e publish | Catalog entry pinned to the generation | `context_enrich_unit_metadata_activity` (Python, `superindex`) | 3 tries; upsert | readable generation |
| S2f created works | Recover created works and their exact revisions from a verified AI-chat generation | `package_recover_context_products_activity` (Python, `superindex`, `INTAKE/investigation/context_products.py:15`). It POSTs to the Probata API `/v1/intermediate/context-products`. Per `IMPLEMENTATION.md` and GAPS Q13, that path still calls the LangGraph planner (`agent.py`); not re-verified here. Today it sits behind the `retained-context-products-v1` marker (`packageprocess/workflow.go:364`) | Key: generation + products version | 61 exact revisions for `chatgpt`; each later becomes a Brain document in S3c |
| S2g labels (B4) | Three clocks, holder, named people, parties, `unresolved: <raw id>` | new Go Activity | Key: generation + label-rule version | proposed labels, never final |
| **P1 metadata approval** | Per file. Shows each proposed value and where it came from; Matt approves, corrects or changes it **[owner 14:21]** | wait in the **parent** (2c) | decision ID from the API | approved labels; no file goes on without them |
| S3a segment | By subject (messaging); conversation boundaries already exist for AI chats | new Python Activity (`evidence-pipeline`) | Key: generation + segmenter version | segment ranges |
| S3b chunk | Chonkie inside segments; chunks of 16,000 characters or fewer; headers `[#n · date · role · speaker]` | Python Activity (`evidence-pipeline`), extending `document_context_chunk_activity` / `chunk_context_threads_activity` | Key: chunk ID = hash(generation, segment, chunker recipe, turn range) | chunk plan |
| **P2 chunk preview** | Matt previews and corrects segment and chunk boundaries **[owner 2026-11-14 11:22]** | wait in the parent | a correction reruns S3a/S3b with the correction, then waits again | approved chunk plan |
| S3c Brain documents | One Brain document per chunk and per created work, tenant `context`, `meta` per `IDENTITY.md` | new Go Activity (HTTP to the Brain) | **10 per minute** throttle (GOTCHAS A-5); rate-limited queue; key: chunk ID in `meta`; look up before create | Brain document IDs |
| S4 extract, multipass | (1) router and deterministic facts; (2) GLiNER external indexer; (3) LangExtract external indexer **and** the Brain's ai_chat extractor; (4) episode `ep_*` pass. All candidates **held** | Python Activities (`evidence-pipeline`) for 1, 2, 3a and 4; the Brain itself for 3b (the engine starts it and polls the run ledger) | Brain `indexer_run` is unique per (document, pack, version); at most 200 items per batch | held candidates per extractor |
| **P3 candidate review** | Tick to approve, correct, reject; the Conflicts queue; flags | wait in the parent | decision ID | approved set |
| S5 commit | Commit only the ticked items; corrections saved as Matt's (Brain change 4) | new Go Activity → Brain commit route | Key: decision ID | committed facts |
| S6 outputs | Derived data to SurrealDB; derived docs to the container store, linked in Surreal; created files to the case vault (AI-workproduct placement as a child) | Go Activities; existing placement workflow | Keys: generation + output kind | outputs + JSONL copies (GAPS E25) |
| S7 receipt | One PostgreSQL journal row **per stage**, with `container_id` and `package_id` (review G §E4) | Go `package_process_receipt_activity`, extended | 5 tries | journal rows |

The relevance flag, analysis and evidence come after the run, through the cards and the API. They are not stages of this workflow **[owner 2026-11-14 15:02: "really probably just a database flag"]**.

### 2c. The three pauses

**Why the waits live in the parent.** Today each member child holds one of two concurrency slots (`packageprocess/workflow.go:143-170`, `memberConcurrency = 2` in `types.go`). A wait inside a child would block other files for as long as Matt takes. So children only parse, and each pause is a per-file state in the parent. When a file is approved, its next stage starts at once; other files carry on.

| Pause | Update name (what the UI sends) | Payload | Validator refuses (→ HTTP 409 at the API) | Resumes with |
|---|---|---|---|---|
| P1 metadata | `metadata_decision` | `{decision_id, file_key, revision, approved_fields[], corrections[{field, value, note}], decided_by}` | stale `revision`; unknown `file_key`; a field not in the proposal (narrow, never widen **[owner 2026-11-13 02:17]**) | that file's S3 |
| P2 chunk preview | `chunk_decision` | `{decision_id, file_key, plan_revision, approve | corrections[{boundary edits}]}` | stale `plan_revision` | approve → S3c; corrections → rerun S3a/S3b, wait again |
| P3 candidates | `candidate_decision` | `{decision_id, batch_key, revision, ticked[], corrections[], rejected[], flags{}}` | stale revision; an item not in the batch | S5 for the ticked items; unticked items stay held |

- **The decision is saved first, then sent.** The API stores Matt's actor-bound decision, then sends its reference. That is the engine's existing pattern (`RepairDecision{DecisionRef}`, `ENG/proffer/preview.go:100-101`), so the decision record outlives the run.
- **Update or signal.**
  - The Temporal Go SDK is v1.48.0 (`ENG/go.mod:17`) and the server is `temporalio/auto-setup:1.29.7` (`deploy/temporal/compose.temporal.yaml:48`).
  - Updates with validators come from current docs: `workflow.SetUpdateHandlerWithOptions` with a `Validator`, `client.UpdateWorkflow` with `WaitForStage`, and `workflow.Await(... AllHandlersFinished)` before completion.
  - **Not checked:** that Updates are enabled on this server's dynamic config. **Fallback:** a signal carrying the decision reference, with the 409 check done by the API against the stored revision.
- **Reminders, never a terminal timeout.**
  - A loop of `workflow.AwaitWithTimeout(24h)`. Each expiry runs a reminder Activity (the existing n8n `RunFlow` Activity, `worker.go:319`) and keeps waiting.
  - The engine's own history: a 24-hour fail-closed timer was replaced by a durable wait (`proffer/workflow.go:1147-1153`).
  - The run ends only through Matt's decision or a `cancel_request` signal (`proffer/preview.go:36`).
- **Queries.** `progress`, which exists today. `pending_reviews` (new) lists each file's pause, what is waiting and since when. The cards and the agent read these.
- **What each pause can show at E1's exit.**
  - P1 waits on real proposed labels only after B4. Until then it shows the values the parser already has: the B2 object time, archive member times, conversation times and the ADR-0101 fields that exist.
  - P2 shows real Chonkie plans; Chonkie already runs.
  - P3 needs held Brain candidates, which need B3 (hold-for-review) and B9.
  - Stubs are not allowed. **Question for Matt** (section 6b, Q1).

### 2d. Store binding: one config point

- **[code / B1]** Three homes are in play:
  - Container Studio's live store is `container_studio.workspace` (93 containers, 1,618 packages; B1, commit `e45db2642`);
  - Container Studio's `PLAN.html` puts the platform catalog in `intake/context`;
  - the Go engine and the chatgpt readback use `propria/platform`.
- **[Claude]** The workflow never names a namespace. One setting, `PLATFORM_STORE` (namespace/database), is read once by the resolve and publish Activities and reported in the `progress` query. Changing the canonical home is a config change plus a data move that Matt approves. **Open question Q2.**

### 2e. Versioning and in-flight histories

- **[Claude] A new registered type, `PackageWorkflow`, for new starts.**
  - `PackageProcessWorkflow` and `MemberExtractWorkflow` stay registered unchanged (parked). That keeps replay of closed and running histories safe.
  - The `progress` query and `server/catalog/purge.py:337` read closed `PackageProcessWorkflow` runs.
  - The Intake starter (`INTAKE/investigation/package_process.py:35`) switches to the new name behind one setting.
- **Inside the new type:**
  - every later change is a `workflow.GetVersion` marker, as the engine already does (`proffer/workflow.go:94-180`);
  - the registry version and the store binding are **inputs** pinned at start, so a replay never reads changed data.
- **Gate before any old type is touched:**
  - list open executions by type (`temporal workflow list --query 'WorkflowType="PackageProcessWorkflow" AND ExecutionStatus="Running"'`);
  - run `worker.NewWorkflowReplayer` on the devbox against the two recorded runs `package-process-a3f6fb14…` and `package-process-6150a1df…` (`LIVE-READBACK-20261114.md:28-30`);
  - retention: a comment in `compose.temporal.yaml:36` shows the command that sets 720 hours. The live namespace setting is not checked.
- **Worker Versioning (worker deployments) was not looked up in current docs.** This design relies only on `GetVersion` markers and a new type name, which the engine already uses.
- **Long packages.** A 1-million-message package would overflow a single history. Stages work in batch Activities (one Activity per batch of chunks, not per chunk). The parent continues-as-new between stages, carrying only references.

### 2f. Where langchaingo sits, and what it must not do

- **Sits:** in front. It turns "process this package", "what is waiting on me", "what does the Brain say about X" into tool calls (section 0a).
- **Must not:**
  - loop over files or chunks;
  - call extractors;
  - write to the Brain;
  - retry Activities;
  - hold state between turns that the workflow does not hold;
  - send P1–P3 decisions.

  Everything long-running is a Temporal workflow it starts and then watches.

## 2g. One format and schema registry **[owner 2026-11-15 15:44]**

**Shape [Claude].** Data files, not code:

- one entry per format;
- one file per output schema;
- each version immutable once published.

| Field | Example (`chatgpt_official_json`) |
|---|---|
| `format_id` | `chatgpt_official_json` |
| `aliases` | `chatgpt_native_json` (Container Studio) |
| `source_kind`, `package_kind` | `ai_conversation`, `ai_conversation` |
| `detect` | byte signatures, JSON pointers or XML roots (today `chatgpt_official_conversations_array_v1`) |
| `route` | `duckdb` / `sbv` / `loader` / `deferred` / `needs_parser` |
| `parser` | `{kind: duckdb_template, id: chatgpt_json_array, version: 2}` or `{kind: sbv_adapter, id: …}` |
| `output_schema` | `canonical_message.v1` |
| `field_map` | template field → schema field (`source_role` → `speaker_role`, `source_created_at` → `occurred_at`) |
| `time_rule` | encoding (`epoch_s`, `epoch_ms`, local string) and timezone source (`device_timezone`, never a hard-coded zone) |
| `stream` | `streaming` or `bounded`, with its memory ceiling |

**Where it lives [Claude, default].**

- **Source:** tracked files under `modules/Probata/probata/registry/` (formats and schemas). This is inside the engine's Docker build context (`context: .` is the Probata module root, `deploy/docker/proffer-starter/Dockerfile:10`).
- **Published copy:** a versioned copy goes into the platform store on release, at the `PLATFORM_STORE` binding. Container Studio and the DuckDB-ELT server read that copy at runtime. They are built from other module folders, so they cannot read the files directly.

**Who reads it.**

| Reader | Uses |
|---|---|
| Container Studio detectors (`CS/detectors/*.py`) | Emit the registry `format_id` (or an alias) on each package |
| Engine detect Activity (`packageprocess/activities.go:83`) | Signatures → `format_id`; route; parser; schema |
| DuckDB-ELT server (`deploy/duckdb-elt/templates.json`, exported by `cmd/duckdb-elt-templates`) | Template SQL keyed by parser ID and version |
| SBV adapters (`adapters/sbv/sbv.go:98-103`) | Adapter ID per format |
| Extractors and Brain packs | Output schema field names, so extraction and vocabulary share them (B2 crosswalk) |

**Collapsing the mismatched names (review A §4).** Old names become **aliases, never renames**. Template and parser strings feed `GenerationID` (`packageprocess/types.go:290`), so renaming one would make old generations unreachable.

| Container Studio | Go engine | Registry |
|---|---|---|
| `chatgpt_native_json` | `chatgpt_official_json` | `chatgpt_official_json`, alias `chatgpt_native_json` |
| `claude_conversations_json` | `claude_ai_export_json` | `claude_ai_export_json`, alias `claude_conversations_json` |
| `ai_markdown_transcript` | `chatgpt_markdown`, `claude_markdown`, `gemini_markdown` | three entries; `ai_markdown_transcript` is an alias resolved by the `platform` field |
| `gemini_activity_json`, `gemini_ai_studio_json`, `gemini_json`, `perplexity_gdpr_json`, `ai_generic_json` | none | new entries, route `needs_parser` until a parser exists |
| SMS XML (package kind only) | `smsbackuprestore_xml`, `callsbackuprestore_xml` | entries; packages carry the `format_id` |
| Facebook (no format on the package) | `facebook_messenger_json` / `_html` | entries; the HTML entry's `time_rule` replaces the hard-coded `America/Detroit` |

**Determinism.** The workflow code never reads the registry. Today `MemberExtractWorkflow` maps formats inside workflow code (`SourceKindFor`/`ApplySourceKind`, `packageprocess/workflow.go:264-265`; a template string check at `:364`). In the new type, the detect Activity returns the resolved entry and the registry version, and the workflow only branches on what was returned.

**Unrouted SBV formats.** `imessage_html`, `imessage_txt`, `google_voice_html` and `google_chat_json` get `route: sbv` (today `routes.go:106-109` sends them to `needs_parser`). Each needs a streaming SBV Activity like the SMS one.

## 2h. Memory and streaming, per step **[owner 2026-11-15 15:44]**

| Step | Language | Streams? | Memory bound | Check to run on the devbox |
|---|---|---|---|---|
| Detect | Go | yes: bounded prefix, ranged B2 GET | `PrefixBytes`; ZIP via a pinned `ReaderAt` (`native_archive.go:31-118`) | peak RSS on the largest package |
| SBV parse | Go | yes: streaming XML | constant per record | peak RSS on a 2 GB SMS XML |
| DuckDB parse | DuckDB (C++), called from Python today | the Activity streams B2 into the server (no size cap), but it spools result rows to local temp files (`INTAKE/investigation/duckdb_context.py:445-460`); the server's own locator mode (`9921c8b84`) and temp-file mode (`c5824c81d`) are both on `main` | DuckDB `memory_limit` per slot; 2 slots; temp-file disk | find which mode the deployed server runs; after E1, publish rows without a spool |
| Verify | Python | yes: paged reads, running digest (`duckdb_context.py:68-80`) | one batch | already constant-memory by design |
| Publish rows | Python | yes: batches (`publish_spool`, `duckdb_context.py:371`) | `BATCH_RECORDS` / `BATCH_BYTES` | measure |
| Labels | Go | yes: per record | constant | — |
| Segment | Python + model | per window of about 100 messages | one window | cap window bytes |
| Chunk (Chonkie) | Python, Rust core | **no**: `chunk()` takes the whole text | one conversation or segment at a time; cap input size per call; heartbeat | measure RSS on the longest conversation; refuse above the cap with a visible error. Go alternative for non-neural splitting: a Go recursive splitter or the Rust `chunk` crate through cgo |
| Brain documents | Go | per chunk | one chunk (≤ 16K characters) | — |
| GLiNER | Python, local model | per chunk batch | model resident (hundreds of MB) plus one batch; one per worker | measure RSS, set the worker's concurrency to 1 |
| LangExtract | Python, remote model | per chunk; `extraction_passes` re-reads | one chunk plus responses | measure; cap passes |
| Router, sentiment, decision models | Python, remote or small local | per chunk batch | one batch | measure |
| Episode pass (Tier 3) | Python, remote | per episode | one episode (bounded by segment cap) | cap episode size |
| Commit, outputs | Go | per batch | one batch | — |

- **Python steps must be reproducible before any memory check means anything.** No `uv.lock` is tracked in `modules/Probata/probata` (B0), although one exists in the working tree.
- **[Claude]** Track the lock first, then measure each Python Activity's peak RSS on the devbox. Each Python worker runs with a bounded thread pool (`TEMPORAL_ACTIVITY_THREADS`, `PY/worker.py:87`).

## 3. Chonkie: Go port or Python Activity

- **Answer: a Python Activity.** This is already how the engine runs it.
- **Evidence [code]:**
  - Chonkie runs today as Python Activities called by the Go workflows: `document_context_chunk_activity` (`PY/document_context_activities.py:77`, recipe `document-scan-split-chonkie/v2`, `ENG/proffer/context_document.go:15`) and `chunk_context_threads_activity` (`PY/chunk_activities.py:115`).
  - The pin is `chonkie[semantic,code,table]==1.7.0` (`pyproject.toml:62`) with `chonkie-core 0.10.2` (`uv.lock:638`).
  - The code uses `SentenceChunker` and `RecursiveChunker` (`server/analysis/ai_context_segments.py:394-405`), not `NeuralChunker`. The `neural` extra is not installed.
- **Evidence [web, 2026-11-15, two searches; a third errored]:**
  - Chonkie is Python with the full feature set.
  - There is a TypeScript port (`@chonkiejs/core`, no local Neural chunker; Neural only through their cloud API) and a third-party .NET port (Chonkie.Net).
  - `chonkie-core` is Rust: crate `chunk`, formerly `memchunk`, covering byte splitting, merging and similarity windows.
  - **No Go port was found.** The nearest Go library (`go-chunker`) is a LangChain-style recursive splitter with no Chonkie parity.
- **What follows [Claude]:**
  - Chonkie stays a Python Activity on `evidence-pipeline`, with an input-size cap and a heartbeat.
  - If Matt wants Go for the non-neural splits, the Rust core through cgo or a Go recursive splitter can replace Sentence and Recursive later. Neural chunking needs a model, so it stays Python either way.
  - **Flag:** B7 says "neural chunks"; the code and pin do not do neural chunking; Matt's 2026-10-21 ruling makes neural chunking task-specific. B6 decides.

## 4. Migration

| Old path | How it folds in | Replay safety |
|---|---|---|
| `PackageProcessWorkflow` / `MemberExtractWorkflow` | The new `PackageWorkflow` reuses their Activities (detect, register, extract, verify, publish) under the same Activity names. Old types stay registered | Old histories replay against unchanged code; the gate in 2e runs first |
| `ProfferWorkflow` context-first AI, document and human branches | Their Activities (`ai_context_*`, `document_context_*`, `chunk_context_threads`, `publish_context_chunks`) become stage choices by source kind in the new workflow. The legacy 26-stage branch is not used for new starts | `ProfferWorkflow` stays registered; its GetVersion markers are untouched |
| `AIContentResumeWorkflow`, `document_context_resume_workflow_v1` | Become "resume from stage N": the new workflow skips stages whose receipt exists for the same key | Old types stay registered |
| `external_extraction_workflow` | Its LangExtract and Semantica Activities become S4 external-indexer Activities writing to the Brain | Old type stays registered |
| `send_to_surreal_workflow`, walks, the approved-graph workflows, Superindex workflows, `ClassificationBatchPipeline` and the rest marked park | Not used by the new workflow; left registered | Removing any of them is Matt's yes, one by one (GAPS Q11) |

**Parked list for Matt's yes.** The 27 workflows marked park in 1a and 1b, and the four parked binaries in 1b.

## 5. Exit test on the devbox

Run on the existing VPS devbox, from a copy of the exact source, against the live services. Nothing runs on the workstation.

1. **Replay gate.**
   - List open `PackageProcessWorkflow` runs.
   - Replay the two recorded histories against the new worker build.
   - Both must pass before the new type is deployed.
2. **Parity without touching the baseline.**
   - `GenerationID` is deterministic (`types.go:290`). For ChatGPT, `extract_native` finds the existing generation and reuses it without reparsing (`native_elt.py:157-174`). A plain re-run would prove nothing, and a purge of "the run's rows" would delete the kept 225.
   - So the parity run uses a **separate parity generation**: the parser identity gets an `e1-parity` suffix, which forces a real reparse. It skips the catalog publish step, so the reader never points at it.
   - **Pass:**
     - 225 canonical rows;
     - the 4 conversations and 217 messages;
     - `records_sha256` equal to the receipt's.
   - **Pre-label field set.** The digest covers each context-record envelope (`context_record`, `duckdb_context.py:314-354`): native ID, ordinal, locator (with `template_sha256` and native metadata), kind, content, role, raw and parsed time, and the native row. The envelope carries **no generation ID**, so two generations from the same bytes and template should digest the same.
   - **Not checked:** that the receipt's `retained generation digest d339685b…` (`LIVE-READBACK-20261114.md:35`) is that same `records_sha256`. If it is not, both generations are re-digested with the same rule.
   - The B4 labels are added only after parity passes (PHASES B4 exit 1).
3. **Each pause waits and resumes.** For one file of `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`:
   - start the run and confirm `pending_reviews` shows P1;
   - wait past one reminder with a short reminder interval set for the test only, and confirm the run is still waiting;
   - send a stale-revision decision and confirm it is refused;
   - send the real decision and confirm the next stage starts;
   - repeat for P2;
   - P3 depends on Q1.
4. **Routing and registry.**
   - `imessage_*`, `google_voice_html` and `google_chat_json` route to SBV, proved on real files if any are adopted, otherwise recorded as not run.
   - Container Studio and the engine resolve the same `format_id` for the `chatgpt` package.
5. **Agent.** The langchaingo endpoint starts the run and reads `progress` and `pending_reviews`. ContextForge lists it.
6. **Purge.**
   - Delete only the parity generation's rows, any Brain documents and candidates the run created, and the test decisions.
   - Read back that the kept 225 rows and the four publications still match the receipt.
7. **Nothing removed.** Every parked workflow is still registered.

## 6. Risks, questions, and what I decided

### 6a. Risks, tied to files

| # | Risk | Files | Mitigation |
|---|---|---|---|
| R1 | **The parity test proves nothing or destroys the baseline.** A same-generation re-run reuses the kept generation without reparsing, and a purge would remove it | `packageprocess/types.go:290`, `INTAKE/investigation/native_elt.py:157-174`, `duckdb_context.py:371-397` | Separate parity generation, no catalog publish, purge only that generation (step 2) |
| R2 | **Two Python queues.** A stage sent to the wrong queue waits forever (schedule-to-start) | `packageprocess/types.go:41`, `INTAKE/temporal_worker.py:76`, `PY/worker.py:70`, `approvedwalkflow/action.go:29` | Name the queue per stage in code; B0 found "platform worker supervisor no longer runs the Go worker and the Python worker" (`TestToolkitValidationDeploymentContract`), so confirm which container runs which queue before E1 |
| R3 | **A registry read inside workflow code breaks replay** | `packageprocess/workflow.go:261-263, 367` | Lookups only in Activities; registry version pinned in the input |
| R4 | **A pause inside a member child blocks other files** | `packageprocess/workflow.go:131-160` | Pauses in the parent, per file (2c) |
| R5 | **P3 cannot be shown on real data without B3.** The Brain has ingest off, no `indexer:write` key and paused workers; it allows 10 calls per minute; its tests need Node 24.9+ while the devbox has 22.23.5; it still points at the 8473 alias | GOTCHAS A-1–A-5; TASKS "B0 baseline" | Run B3 beside E1 (PHASES allows); Q1 |
| R6 | **Retired model in a kept path.** The default extractor ID is `go-kimi-k3` | `extraction/flow/conversation.go:96` | That path is parked; new extraction uses LiteLLM routes |
| R7 | **Uncommitted work under the design** | `PY/worker.py` (2-line diff), `PY/intermediate_chunk_activities.py` (untracked), `deploy/duckdb-elt/server.py` (modified), `INTAKE/investigation/message_review.py` (untracked) | Don't build on them until Matt rules (GAPS Q10) |
| R8 | **Staging on server disk**, against "no staging": the server's temp-file mode is still on `main`, and the Python Activity spools rows to temp files | commit `c5824c81d`; review G §E3; `INTAKE/investigation/duckdb_context.py:445-460` | Find which mode runs; remove byte mode and the spool only with Matt's yes, after parity |
| R9 | **Python steps are not reproducible.** No tracked `uv.lock`; pytest baseline 92 failed and 108 errors | TASKS "B0 baseline" | Track the lock before any memory check |
| R10 | **History growth on big packages** | — | Batch Activities and continue-as-new (2e) |
| R11 | **Update support** on server 1.29.7 not confirmed | `deploy/temporal/compose.temporal.yaml:48` | Signal-plus-reference fallback (2c) |
| R12 | **Agent drift**: the agent becomes an orchestrator or approves for Matt | — | Tool list is fixed (0a); no decision tool |
| R13 | **An orphan workflow** that no worker serves | `proffer/context_extraction_retry.go:32` | Parked; Matt decides |

### 6b. Open questions for Matt (default in brackets)

Matt answered on 2026-11-15, 16:46–16:53. His words are quoted. Decisions he handed back to me are marked **[Claude, delegated]**.

1. **Pauses (and the old Q10).** **[owner 16:46]** "Need to pause at the chunking to make sure the chunks are right. Make sure that it's associated the right person. That the dates are correct. Entities are correct. And then… before it being committed… it just needs to pause at some point before committing everything so I can validate it." **[owner 16:50]** "You have to figure that out based on the proper workflow. I want to see it before it's committed, that's all… What I should be able to adjust. Make it work."
   - **[Claude, delegated]** The order:
     - **P1 (per file):** the file's metadata, settled first because holder, timezone and dates feed every later step.
     - **P2 (per file):** chunk boundaries, plus the speaker and dates on each chunk (from parse and labels).
     - **P3 (before commit):** the entities, claims, events and behaviour labels. These are extraction output, so they sit there as held Brain candidates.
     - Each file is released as soon as it is approved.
     - Nothing commits until P3. The fields Matt can adjust at each pause come from the per-source-type table in `WORK-PRODUCTS.md`.
   - **P3 is not optional.** The workflow does not create Brain documents or start extraction until B3's hold-for-review is live. No run ever auto-commits. So at E1's exit, P1 and P2 are proven on `chatgpt`, and the stages after P2 are built but switched off until B3.
2. **Platform store.** **[owner 16:47]** "I thought that was retired and this is something that you should know. Or be able to find out."
   - **The newest written ruling found:** `docs/OWNER-RULES.md:85` (owner 2026-11-09 14:49–14:54) puts namespace `propria` with database `platform` (containers, packages, working data, derived works) beside `index`, `brain` and `evidence`. Engram (2026-11-14) still calls it "owner current layout."
   - **What that layout retired:** the 2026-10-26 `intake`/`analysis` namespaces and `fct`. So `intake/context`, where Container Studio's plan puts the catalog, is in the retired layout.
   - **Searched without finding a later retirement:** OWNER-RULES, the planning folder, the reviews, Engram, and the Claude logs (10 days). The Codex search returned nothing, which may be a failed search. The OpenCode database was not searched directly; review G covers 11-14/15. **Open: Matt to say where the newer ruling is.**
   - The single `PLATFORM_STORE` setting keeps the engine independent of the answer.
3. **SMS XML.** **[owner 16:47]** "As of now, yes": SBV for SMS and calls; DuckDB for every other text format.
4. **New workflow or evolve the old one.** **[owner 16:50]** "Whatever would be best, I don't program."
   - **[Claude, delegated]** Evolve `PackageProcessWorkflow` in place, under its current name. `workflow.GetVersion` markers let any open run replay on the old path.
   - No second workflow type beside it, which fits "reusing and rebuilding the current go worker" and no parallel stacks. Section 2's `PackageWorkflow` name is replaced by this.
5. **Where the registry lives.** **[owner 16:50]** "You have to fucking figure out where it should live."
   - **[Claude, delegated]** A tracked data file under `modules/Probata/probata/registry/`, with a versioned published copy in the platform store for running code. The canon doc points to it; there is no second copy.
6. **Agent host.** **[owner 16:50]** "Definitely no new container. Like we're just reusing and rebuilding the fucking current go worker. As an agent." The langchaingo agent runs inside the rebuilt `proffer-worker`. This replaces the `proffer-starter` default.
7. **Review decisions.** **[owner 16:50]** "There's an approval page that it can use."
   - **[Claude]** I read this as the Workbench `/proposals` page. It follows "agents propose, Matt approves" (owner 2026-11-11 23:31), and the server refuses anyone but Matt (403).
   - The agent posts each pause's items there as proposals. Matt's approval sends the decision to the waiting run, and the agent never approves.
   - **Not checked:** that the committed page works today; Container Studio's working tree is broken (review A2).
8. **Chunking.** **[owner 16:50]** Dictation read as: "It was never sentence and recursive. It was neural from the beginning. That was my decision."
   - Neural chunking for this workflow's AI-chat chunking. It does not change root `AGENTS.md`, which says neural chunking is chosen per task (2026-10-21).
   - Installing Chonkie's `neural` extra on the Python worker is now E1 scope. B6 tunes its settings.
9. **Parked workflows.** **[owner 16:53]** "Why are we discussing those works? What's wrong with them? Why are they up for removal?"
   - None is up for removal, and nothing is switched off. "Parked" only means the new workflow does not call it.
   - This is not a decision for Matt, and the question is withdrawn.

### 6c. Plan files against "E1 first"

- Checked again on 2026-11-15 at 16:40. GOTCHAS A-6, INTEGRATION-DELTA, PROMPTS.backend (E1 block), PIPELINE, the PHASES B5 and B7 exits, RECONCILIATION, GAPS Q22 and the TASKS E1 row all put E1 first, with B4–B13 inside it. They were corrected in `a2a2d8ae2`.
- **Still open (question 10 below):** `PHASES.backend.md` B5 says the metadata pause "waits until every file is approved." This design releases each file as soon as it is approved (2c), which follows "no file goes to extraction without that approval" **[owner 14:21]** without holding back files that are already approved.

### 6d. What I decided (not Matt)

- The new type name `PackageWorkflow`, and keeping the old types registered.
- Pauses held in the parent, per file, with no terminal timeout and a 24-hour reminder.
- Updates with validators for decisions; the save-then-send-a-reference rule; the payload fields.
- Keeping the Python DuckDB Activity through E1 parity, then moving the call into a Go Activity in locator mode with no row spool.
- Adding created-work recovery (S2f) as its own stage.
- The `PLATFORM_STORE` single setting.
- The registry's shape, location, reader list and alias rule.
- The agent tool list, its host, and "no decision tool".
- The per-step memory checks, the Chonkie input cap and the Go alternative.
- The keep, fold and park call for every row in section 1.
- The exit test's parity generation, the pre-label digest definition and the purge scope.
- Default answers to every question in 6b.
