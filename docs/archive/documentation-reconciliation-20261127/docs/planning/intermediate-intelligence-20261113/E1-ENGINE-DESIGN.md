# E1: one engine workflow (design for Matt's sign-off)

_Byline: Claude Code · Opus · 2026-11-15 (E1 design, for Matt's sign-off)_
_Byline: Claude Code · Opus 5.5 · 2026-11-15 (body conformed to Matt's §6b answers of 16:46–16:53 and his rulings of 16:59, 17:00 and 17:04)_
_Byline: Claude Code · Opus 5.5 · 2026-11-16 (S6: the neural stack was already in the worker image; pins and the chunk-plan Activity corrected in §0c, §2b, §3, §5, R9 and §6b)_
_Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates: commit pause, held drafts, reject and restart; S2e/S2f behind the commit)_
_Byline: Claude Code · Opus 5.5 · 2026-11-16 (messaging route per Matt's 2026-11-16 answers, `ANALYSIS-DISCUSSION.md` M1–M4: answer first, §0c, §2a, §2b, §2f, §2h, §2i)_

> **Status:** design only. No engine code has changed and nothing is committed by this file. What happens to each old workflow follows Matt's 16:59 ruling (`REEVALUATION-20261115.md` §5d): sections 1 and 4.
>
> **Labels.** **[owner]** = Matt's words or ruling, with date. **[code]** = checked in the repository on 2026-11-15, with `path:line`. **[Claude]** = my proposal; Matt can veto it. "Not checked" means I did not verify it either way.
>
> Paths: `ENG` = `modules/Probata/probata/modules/engine`. `PY` = `modules/Probata/probata/server/temporal`. `INTAKE` = `modules/Consignatio/Intake/backend/src/casebible_index`. `SBV` = `modules/Probata/probata/modules/forks/sbv`. `CS` = `modules/Consignatio/ContainerStudio/src/propria_containerkit`.

## Answer first

- **One workflow from adopted package to committed Brain facts (AI chats and documents) or to the analysis tables (messages).**
  - It starts when Matt has adopted a package into a container. Creating the container, adding the package and the one move into B2 stay upstream in Container Studio and the existing container workflows **[owner 2026-11-14 13:43, 14:58; review H]**.
  - It is `PackageProcessWorkflow`, evolved in place under its current name **[Claude, delegated by Matt 16:50]**. `workflow.GetVersion` markers keep open runs replaying on the old path (2e).
  - Order inside it: resolve members from the catalog → detect → parse (SBV or DuckDB reading B2 directly) → verify → labels → **P1: file metadata, per file** → segment and neural chunking (Chonkie) → **P2: chunk boundaries, with the speaker and dates on each chunk, per file** → Brain documents → multipass extraction, held → **P3: entities, claims, events and behaviour labels as held Brain candidates** → commit → outputs.
  - **Messaging files (SMS/MMS XML) take a shorter route** **[owner 2026-11-16 13:46: "we're just going to normalize messages straight into the analysis side … all of that bypasses the brain system anyways"; 15:54: "I don't want to make the brain all noisy"]**: resolve → detect → parse (SBV) → verify → labels → **P1** → message index (stage S2h in §2b, filled only after P1 approves the device, S8 §D) → **conversation selection** → the selected conversations go whole into the analysis tables. No chunking, no Brain documents, no P2 and no P3 for messages. Conversation selection, Matt 16:33: "while it's an sbv being previewed I need to be able to select the individual conversations to export to analysis" (§2i).
  - Each file is released to its next stage as soon as Matt approves it.
  - Nothing ever commits automatically.
- **Each pause is a Temporal wait.**
  - Matt's decision is an authenticated Platform API call that only his identity may send **[owner 17:04]**.
  - The API stores the decision, then sends it to the waiting run as a Temporal Update. An Update is a signal that answers back, so a stale decision is refused at once. The workflow then resumes.
  - The `/proposals` page and the review cards come later.
- **The pauses never time out.** A reminder fires every 24 hours. The run waits until Matt decides or cancels **[code: the engine already did this, `ENG/proffer/workflow.go:1147-1178`]**.
- **The Brain stages stay switched off until B3's hold-for-review is live.** At E1's exit, P1 and P2 are proven on `chatgpt`, and the stages after P2 are built but switched off.
- **The Go engine is a langchaingo agent, and the agent runs the whole process** **[owner 2026-11-16 10:35: "I want that agent to run the whole process. Remember the Go engine was basically supposed to be merged with a langchain agent, so that the whole SBV intake process workflow melded and formed into a langchain agent instead." 10:34: "I never said no. Loops. That was your rule."]**.
  - It runs inside the rebuilt `proffer-worker`, the one engine **[owner 16:50; 2026-11-16 09:32 "I WANT ONE ENGINE"]**.
  - It drives the work: it loops over a container's packages in order and over each package's files, picks and calls the tools, and starts, watches and resumes the Temporal workflows that make each step durable **[owner 2026-11-16 10:25: "I will have containers that have a bunch of packages. I want to run every single package in an order."]**.
  - Every tool is callable by it as an Activity, whatever language the tool is written in (Go natively; Python, JavaScript/TypeScript and command-line tools as memory-capped child processes) **[owner 2026-11-16 10:33–10:35]**.
  - Matt's review decisions at P1, P2 and P3 still come only from Matt's authenticated call **[owner 17:04]**; the agent lists what waits on him and never sends a decision for him.
  - **Our logic and processes become features of the engine, each built once** **[owner 2026-11-16 10:44: "Incorporate our logic and processes. We need to keep stuff separate. That's fine, but we don't need to have overlapping functionality. Basically, most of that functionality can be built [as] features."]**. Modules stay separate; no capability exists twice. Overlaps found while wiring (for example three truncated-XML repairers, `REPAIR-TOOLS-INVENTORY.md`) are consolidated to one feature.
- **One format and schema registry, as data** **[owner 2026-11-15 15:44]**. Container Studio detectors, DuckDB templates, SBV adapters, engine routes and extractors all read it. Adding a format means editing the registry.
- **Chonkie stays Python, run by the Go engine as a memory-capped child process** **[owner 2026-11-16 09:33: "Go is supposed to work in concert and wrap the Python processes to keep it memory safe."]**.
  - No Go port exists (section 3). Its splitting core is already Rust.
  - This workflow's AI-chat chunking is neural **[owner 16:50]**. The neural stack (torch CPU, transformers, the baked distilbert model) was already in the platform worker image; E1 S6 pinned it to what ships and serves `package_chunk_plan_activity` on it.
- **Inventory:** 61 workflows on four workers, and 14 binaries.
  - Workflows: **28 keep, 6 fold**. The other 27 follow Matt's 16:59 ruling: **9 remove (old ingest), 3 remove (retired), 7 Brain failover, 4 tool or remove (1 tool, 3 remove), 4 for Matt to place** (section 4).
  - Binaries: **9 keep, 1 fold, 2 Brain failover, 1 remove (retired), 1 for Matt to place**.
  - Activities follow their workflow.
- **One engine** **[owner 2026-11-16 09:32]**. The Superindex app and its Intake worker (queue `superindex`) were killed on 2026-11-16 09:19; `PackageProcessWorkflow`'s Python steps, container placement and the S4 approval steps move onto the Go engine. The Python program on `evidence-pipeline` inside `proffer-worker` is legacy, to be retired; Python steps run as child processes of Go Activities.
  - Built by task pymove: `PackageProcessWorkflow`'s eight Intake steps, the S6 chunk plan and container placement's four steps run inside the Go worker's own Activities as memory-capped child processes (`ENG/steprunner`; step table `ENG/profferworker/steps.go`; Python entrypoint `PY/pystep.py`).
  - Built by task steps (Claude Code · Opus 5.5 · 2026-11-16; on main, not deployed): the platform store's schema DDL runs once per schema version (step `platform_schema_setup_activity`, at worker start; child steps get `PROPRIA_SCHEMA_READY` and run no DDL; Matt 11:15 "Stop."); the S4 approval Activities run Container Studio's own proposal runner as child steps, no HTTP hop (Matt 10:27–10:32, option B); every Python repair tool is an Activity named by its tool id, and `assess_source_repair_activity` runs detect and preview as child steps (`ENG/repairsteps`, `REPAIR-TOOLS-INVENTORY.md`).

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
| Three pauses | P1 file metadata; P2 chunk boundaries, with the speaker and dates on each chunk; P3 held Brain candidates before commit | built by S1 (`8eeb35a5a`, `dcdae93e5`) as Updates `metadata_decision`, `chunk_decision`, `candidate_decision`; the P1/P2 exit test passes on the devbox; not deployed; P3 refuses until B3 is live | MVP: authenticated Platform API calls, no front end **[owner 17:04]**. Later: the Metadata, Chunks and Claims & Knowledge cards |
| Brain documents and commit | One Brain document per chunk; submits held candidates; commits approved ones | not built (B3/B7/B9). Switched off until B3's hold-for-review is live | Claims & Knowledge, Timeline, Graph (later) |
| Receipts | One PostgreSQL journal row per run; target is per stage, with `container_id` | per run only (`ENG/packageprocess/receipt.go:80`) | Activity card |
| Progress and pending reviews | Temporal queries `progress` and `pending_reviews` | both built (S1); not deployed | Context card, agent |
| The engine as an agent | langchaingo agent that runs the whole process: loops over containers, packages and files, calls every tool as an Activity | not built; next build after the one-engine moves (2026-11-16) | ContextForge (below) |

**Where it is surfaced.**

- **The Workbench Context card's Process button.**
  - It starts the workflow through the Intake backend (`INTAKE/investigation/package_process.py:34-59`). The workflow ID is `package-process-` plus a hash of package and request key, which is the run's idempotency key.
  - That the button sits on the Context card comes from the parent's brief. I found package-process calls in `workbench/web/src/components/intake/*` but did not trace the button itself.
- **The langchaingo agent endpoint.**
  - It is registered in ContextForge as an OpenAPI-described agent endpoint **[owner 2026-11-11, `docs/OWNER-RULES.md:102`: "its processing and Container Studio's are exposed as OpenAPI-described agent endpoints registered in ContextForge"]**.
  - **Host [owner 16:50]:** "Definitely no new container. Like we're just reusing and rebuilding the fucking current go worker. As an agent." The agent runs inside the rebuilt `proffer-worker` (`ENG/cmd/proffer-worker`).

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
- **Loops and tools [owner 2026-11-16 10:25–10:35]:** the agent loops over containers, packages and files in order and calls every tool as an Activity on the one engine; this table is the starting set, not a limit.
- **Not used:**
  - no approvals for Matt. Approve, correct and commit come only from Matt's authenticated Platform API call. In the MVP that call is made programmatically **[owner 17:04]**; the cards come later **[owner 2026-11-13 02:17 "the point in the check boxes is to be able to modify and approve"]**.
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
| Chunking: today's code (Sentence or Recursive, through the Rust core) | 0 | Python `evidence-pipeline`: `document_context_chunk_activity` (`PY/document_context_activities.py:77`), `chunk_context_threads_activity` (`PY/chunk_activities.py:115`) | Chonkie 1.7.0 | Chonkie in the workflow decided **[owner 15:39]**. Not this workflow's AI-chat chunker (next row) |
| Neural chunking for this workflow's AI-chat chunking | 1 | same queue | Chonkie `NeuralChunker` on `mirth/chonky_distilbert_base_uncased_1`. The platform worker image installs the neural stack from `deploy/docker/temporal-worker/requirements-chunking.txt` (torch 2.14.1+cpu, transformers 4.57.6) and bakes the model in; `pyproject.toml` lists the same pins as its `neural` extra (S6, 2026-11-16) | decided **[owner 16:50]**; settings tuned in B6. Root `AGENTS.md` "The current workflow" records neural chunking for AI chats (2026-11-16); chunking for other sources is an open discussion (Consignatio `URGENT-TODO.md`, 2026-11-16) |
| Topic router | 1 | Python `evidence-pipeline`, new Activity | zero-shot router, retrained as SetFit from Matt's corrections | proposed (SPLIT §10); B8 measures |
| NER (people, places, dates) | 1 | Python, new Activity; GLiNER as a Brain external indexer | GLiNER | external indexer decided **[owner 14:17]**; model proposed |
| Quick sentiment | 1 | Python, new Activity | small sentiment model | proposed; mood is undefined (GAPS Q9) |
| Decision models (gate for overt hostility) | 1 | Python, new Activity through LiteLLM | not chosen. The 2026-10-26 run had Clef and Mercury best on Matt's calls (review E A2) | open |
| Segmentation by subject (messaging) | 2 | Analysis side, not this workflow: messages do not go through the Brain **[owner 2026-11-16 15:54]**; the message-analysis design is stage 2 **[owner 13:52]** | Gemini 3.8 Flash was best in the 2026-09-24 prototype; billing is GAPS Q7 | by subject decided **[owner 2026-09-24]**; model open |
| LangExtract extraction, multipass | 2 | Python `evidence-pipeline`: today `extract_entities_events_langextract_activity` (`PY/entity_event_activities.py:123`); becomes a Brain external indexer | LiteLLM; model per task measured in B8 | decided **[owner 14:17]** |
| Brain ai_chat extractor (`scPasses`) | 2 | Inside the Brain (TypeScript); the engine starts it and polls it, and its workers are wrapped by Temporal **[owner 2026-11-09]** | `brain-extract` route | decided **[owner 14:17]** |
| Behaviour labels `ep_*`, whole episodes | 3 | Python, new Activity | Ultra or Super through LiteLLM; Opus for reference labels | episode level decided (pack v0.2.0 approved **[owner 2026-11-12 13:37]**); model open |
| Support and contradiction, episode summaries | 3 | Analysis stage (B12), after the relevance flag | reasoning model | open (B12) |
| Embeddings | beside the tiers | existing embed Activities | `nemotron-3-embed-1b` | in use; re-embed pending |

## 1. Inventory: what the engine runs today

**How I counted [code].**

- Every `RegisterWorkflow*` call reached from `ENG/profferworker/worker.go:223-411` (`RegisterAll`) and `:557-565` (`Run`), plus the other binaries' registrations and both Python workers.
- Activities are listed by group: 27 `Register*Activit*` functions in `ENG/activities/`, plus the named ones in `RegisterAll`. Each group follows its workflow's disposition.
- **keep** = stays as it is.
- **fold** = becomes a stage of the evolved `PackageProcessWorkflow`.
- The four groups below are Matt's ruling of 16:59 (`REEVALUATION-20261115.md` §5d). The call for each row is mine **[Claude]**; the reason is given in the row.
  - **remove (old ingest):** an older version of the same ingest job. Matt: "These don't stay. These get removed."
  - **remove (retired):** tied to something retired: the Superindex/Weaviate cycle, Send to Surreal, walks, the Kimi K3 extractor. Matt: "These as well."
  - **Brain failover:** work the Brain now does. Kept, and labelled in code and in the registry as a Brain failover. Matt: "Archive or at least label these. As like backups or fault fillovers… In case brain fails us."
  - **tool or remove:** a one-off maintenance job. It is either registered as a maintenance tool or removed. Matt: "It either becomes a maintenance task and gets registered as a tool. Or it goes the fuck away."
  - **Matt to place:** a row that fits none of the four groups. Listed in section 4.

### 1a. Workflows on the Go `proffer-v1` worker (`cmd/proffer-worker`)

| # | Workflow (registered name) | Registered at | What it does | Disposition |
|---|---|---|---|---|
| 1 | `sourcepreview.Workflow` | `worker.go:230` | Reads a source preview page | keep |
| 2 | `PreviewAdmissionRepairWorkflow` | `worker.go:239` | Repairs a legacy preview admission | **Matt to place**: a repair, and "repair is just repair", but it repairs admissions of the older ingest |
| 3 | `OrdinarySourcePlacementWorkflow` | `worker.go:243` → `placement/workflow.go:75` | Copies and places members (older placement) | **remove (old ingest)**: older placement; `ContainerPlacementWorkflow` does this job |
| 4 | `ProfferWorkflow` | `worker.go:244`; `proffer/workflow.go:113` | Context-first branch (`context_first.go:240`: AI `context_atomic_ai.go:15`, document `context_document.go:132`, human `context_human.go:34`) plus the historical 26-stage graph | **fold**: the AI, document and human branches become stages. What happens to the type afterwards, and to the 26-stage branch, is in section 4 |
| 5 | `document_context_resume_workflow_v1` | `worker.go:245`; `context_document_resume.go:122` | Resumes a document generation | **fold** (resume = re-run from the stage receipt) |
| 6 | `AIContentResumeWorkflow` | `worker.go:256`; `ai_content_resume.go:34` | Reruns the six AI content Activities on a verified generation | **fold** |
| 7 | `ContextGraphWorkflow` | `worker.go:258` | Engine-side graph projection | **Brain failover**: the Brain is the graph now (GAPS E15); this is the engine-side backup |
| 8 | `proffer_batch_workflow` | `worker.go:261`; `batch.go:303` | Folder batch import | **remove (old ingest)**: folder batch import; Container Studio is intake |
| 9 | `atomictool.Workflow` | `worker.go:265` | Operator-started read-only tool | keep |
| 10 | `proffer_call_log_backfill_workflow` | `worker.go:270` | One-off call-log backfill | **tool or remove → remove**: a one-off; calls XML now goes through the SBV route in S2c |
| 11 | `proffer_source_integrity_workflow` | `worker.go:273` | One integrity check on a retained source | keep (a tool, not a working step) |
| 12 | `proffer_conversation_chunks_backfill_workflow` | `worker.go:276`; `context_chunks_backfill.go:97` | Re-chunks committed data | **tool or remove → remove**: re-chunking is now a rerun of S3 in the evolved workflow, from the stage receipt |
| 13 | `proffer_conversation_chunks_removal_workflow` | `worker.go:277`; `context_chunks_backfill.go:249` | Removes per-message objects | **tool or remove → remove**: a one-off clean-up of the old per-message object model |
| 14 | `MessageDedupeWorkflow` | `worker.go:280` | Removes same-device duplicates | **tool or remove → tool**: each new backup of the same device repeats earlier messages, so the job recurs. Registered as a maintenance tool that Matt starts. It never merges copies across different sources (ADR-0101 §6) |
| 15 | `superindex.CycleWorkflow` | `worker.go:281`; `superindex/workflow.go:280` | Super Index cycle (writes Weaviate) | **remove (retired)**: the Superindex and Weaviate are retired |
| 16 | `PrepareUnitWorkspaceWorkflow` | `worker.go:283` | Actor workspace preparation | **remove (old ingest)**: the older unit model; containers and packages replace it ("unit" is a retired word) |
| 17 | `SynapseContextWorkflow` | `worker.go:284`; `superindex/synapse.go:35` | Older per-source context projection | **remove (old ingest)**: an older per-source context projection |
| 18 | `IntakeUnitWorkflow` | `worker.go:285` | Older unit intake | **remove (old ingest)**: the older unit intake, named in Matt's ruling |
| 19 | `NativeChatGPTExportWorkflow` | `worker.go:286` | Older ChatGPT export projection | **remove (old ingest)**: the old ChatGPT importer, named in Matt's ruling |
| 20 | `ContainerPlacementWorkflow` | `worker.go:287` | Places a container's members | keep (upstream: consolidate) |
| 21 | `ContainerWorkflow` | `worker.go:289` | Pin members, inventory, manifest, mark | keep (upstream: create and add) |
| 22 | `ContainerAcceptWorkflow` | `worker.go:291` | Accept, first version | **Matt to place**: an older version of a container job, not of ingest; V2 is used for new calls |
| 23 | `ContainerAcceptV2Workflow` | `worker.go:292` | Move-first accept | keep (upstream: the one move home) |
| 24 | `PackageProcessWorkflow` | `worker.go:294` → `packageprocess/activities.go:46`; `workflow.go:72` | Resolve, detect, route and extract per member, with a `progress` query | **fold**: this is the E1 workflow, evolved in place under the same name (2e) |
| 25 | `MemberExtractWorkflow` | same; `workflow.go:236` | One member: detect, register, extract, verify, publish | **fold**: stays the per-member parse child, evolved in place |
| 26 | `RepairPlanWorkflow` | `worker.go:297` | Repair tool plans | keep ("repair is just repair") |
| 27 | `ContactsImportWorkflow` | `worker.go:329` | Contacts → people and placeholders | keep (feeds naming in B4) |
| 28–41 | 14 toolkit and AI-workproduct workflows: inventory, selected text, ledger comparison, content placement, AI-workproduct placement and catalog, preservation, catalog registration, library validation, library sync cycle and write, library binding, working catalog, conditional-write probe | `worker.go:335-408`, `toolkit_working.go:114`, `libraryvalidation/workflow.go:131`, `librarysync/workflow.go:310` | The family-court toolkit lane; AI-workproduct placement copies created files | keep (outside E1; AI-workproduct placement can later be a child for "created files to the case vault") |
| 42 | `portable_master_transport_workflow_v1` | `portable_transport.go:63` | Transport of an available source in pages | keep (not traced further) |
| 43 | `native_extraction_workflow_v1` | `native_extraction.go:85` | Native AI candidate association | **remove (old ingest)**: an optional, reference-only AI candidate path (`profferworker/native_extraction.go:79`); Brain candidates in S4 replace it |
| 44 | `entity_extraction_workflow` | `extraction.go:29` → `extraction/flow/workflows.go:31,54` | Go entity extraction (default extractor ID `go-kimi-k3`, `extraction/flow/conversation.go:96`; Kimi K3 was retired on NIM) | **Brain failover**: the old entity extraction. Before it can serve, it moves off the retired Kimi K3 onto a LiteLLM route. Matt's ruling also lists "the Kimi K3 extractor" as retired; I read that as the model, not this workflow (section 4) |
| 45 | `extraction_commit_workflow` | `workflows.go:32,145` | Commits entity extraction | **Brain failover**: the commit half of row 44 |
| 46 | `portable_ai_context_workflow_v1` | `conversation_workflows.go:22`; `portable_ai.go:148` | Portable AI context | **remove (old ingest)**: an older AI-context path; the evolved workflow's AI branch replaces it |
| 47 | `extraction_request_workflow` | `conversation_workflows.go:23,58` | Per-conversation extraction request | **Brain failover**: the entry point that starts row 44 per conversation; it goes with it |
| 48 | `external_extraction_workflow` | `conversation_workflows.go:24,303` | Runs an external extractor (LangExtract or Semantica Python Activity) and stages pages | **fold**: its pattern becomes the S4 external-indexer stage, writing to the Brain |
| 49 | `send_to_surreal_workflow` | `conversation_workflows.go:25,404` | Sends conversations to surreal-case | **remove (retired)**: Send to Surreal is retired **[owner 2026-11-15 14:30]** |
| 50 | approved graph projection | `approved_graph.go:108` | Graph projection | **Brain failover**: an engine graph projection |
| 51 | approved graph query | `approved_graph.go:110` | Graph query | **Brain failover**: reads the row 50 projection |
| 52 | `approved_context_walk_workflow` | `approved_graph.go:112`; `approvedwalkflow/workflow.go:38` | Walks | **remove (retired)**: no walks **[owner 2026-11-15 14:26–14:28]** |
| 53 | approved AI graph projection | `approved_ai_graph.go:38` | AI graph projection | **Brain failover**: an engine graph projection |
| 54 | `adaptive_discovery` | `profferworker/discovery.go:49` | Discovery before intake | keep |
| 55 | `ContextExtractionRetryWorkflow` | **not registered** (defined at `proffer/context_extraction_retry.go:32`) | Re-extraction retry | **remove (old ingest)**: an orphan retry of the old context extraction; no worker serves it |

### 1b. Other workers and binaries

| # | Item | Where | What | Disposition |
|---|---|---|---|---|
| 56–58 | `SniffFormats`, `ListZipMembers`, `BackfillB2Hashes` workflows | `cfjobs/register.go:16-18`, own queue (`cmd/cf-jobs-worker`) | Bulk-read jobs | keep |
| 59 | `CaseBibleLakePublication` | `cmd/casebible-lake-publish/main.go:82` | Case Bible lake publication | **Matt to place**: a publication job for the catalog side, not ingest, and not clearly retired |
| 60 | `P0DurabilityProbe` (Python) | `PY/worker.py:97` | Durability probe | keep |
| 61 | `ClassificationBatchPipeline` (Python) | `PY/classification_workflow.py:164` | A **Python-side workflow** with its own review gates: a second orchestrator | **Matt to place**: Go owns ingestion orchestration, but this is classification with review gates, not an older version of the same ingest job |

Binaries (`ENG/cmd/` plus `ENG/temporal/cmd/starter`):

| Binary | What | Disposition |
|---|---|---|
| `proffer-worker` | The production Go worker | keep (hosts the evolved workflow and, rebuilt, the langchaingo agent **[owner 16:50]**) |
| `proffer-starter` (`temporal/cmd/starter`) | Authenticated start, decision and preview HTTP | keep |
| `parser-activity-runtime` | Parser Activities for n8n | keep |
| `tool-gateway` | Front end for the Python tool runtime | keep |
| `tsnet-front` | Tailnet identity for a service | keep |
| `derive-sms` | SMS XML → per-thread NDJSON | keep |
| `proposal-bundle` | Freezes DuckDB proposal manifests | keep |
| `cf-jobs-worker` | Cloudflare bulk-read worker | keep |
| `toolkit-currency-review` | Toolkit currency review | keep |
| `duckdb-elt-templates` | Exports the template SQL | **fold** (becomes the registry export, section 2g) |
| `entity-dryrun` | Preview for the old entity extractor | **Brain failover**: goes with workflow row 44 |
| `context-graph` | Engine graph projection | **Brain failover**: goes with workflow row 7 |
| `superindex-schedule` | Super Index schedule | **remove (retired)**: the Superindex is retired |
| `casebible-lake-publish` | Lake publication | **Matt to place**: goes with workflow row 59 |

### 1c. Python Activities the evolved workflow uses

| Queue (worker) | Activities | Source |
|---|---|---|
| `superindex` (Intake, `INTAKE/temporal_worker.py`) | `package_resolve_members_activity`, `package_register_member_source_activity`, `sbv_verify_context_activity`, `duckdb_extract_context_activity`, `duckdb_verify_context_activity`, `package_materialize_archive_activity`, `context_enrich_unit_metadata_activity`, `package_recover_context_products_activity` | `INTAKE/investigation/package_process.py:205`, `duckdb_context.py:400`, `context_products.py:15` and siblings |
| `evidence-pipeline` (Probata, `PY/worker.py`) | `document_context_scan_tag/split/chunk_activity`, `chunk_context_threads_activity`, `extract_entities_events_langextract_activity`, the AI content and AI context sets | `PY/document_context_activities.py:65-115`, `PY/chunk_activities.py:115`, `PY/entity_event_activities.py:123`, `PY/ai_content_activities.py:131-322` |
| `evidence-pipeline`, **uncommitted** | `intermediate_chunk_conversation_activity` (`PY/intermediate_chunk_activities.py:90`, untracked), and the two-line `PY/worker.py` diff that registers it | Another session's unfinished work (GAPS Q10). The design does not rest on it |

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
| Handler selection (recommend, validate, recover) | `worker.go:313-316` | **Matt to place**: the owner never picks a parser and the registry does, but these may serve the repair path |
| Raw and normalized pipeline, parser (N8N select and execute), source lifecycle, observation (filesystem, inventory, embedded), hash, preview projection, auto approval | `ENG/activities/register.go:89-206`, `auto_approval.go:37`; `worker.go:298-327` | **remove (old ingest)**, together with the 26-stage `ProfferWorkflow` branch they serve. The branch goes in the same change, or `go build` fails (section 4) |
| The repair Activities in that same block | `worker.go:298-327` | **Matt to place**, with workflow row 2 |
| Repair plan | `ENG/activities/repair_plan_support.go:117` | keep |
| Source integrity | `ENG/activities/source_integrity.go:81` | keep |
| Batch import | `ENG/activities/register.go:262` | **remove (old ingest)**, with workflow row 8 |
| Call log | `call_log.go:60` | **tool or remove → remove**, with workflow row 10 |
| Message match, message dedupe | `message_match.go:66`, `message_dedupe.go:45` | **tool or remove → tool**, with workflow row 14 |
| Contacts | `contacts_import.go:106` | keep |
| Context graph | `context_graph.go:92` | **Brain failover**, with workflow row 7 |
| Entity extraction, conversation extraction | `entity_extraction.go:64`, `conversation_extraction.go:61` | **Brain failover**, with workflow rows 44, 45 and 47 |
| Send to Surreal Activities (inside `conversation_extraction.go`) | `conversation_extraction.go:61` | **remove (retired)**, with workflow row 49 |
| External-run Activities (`begin/stage/finish_external_extraction_*`) | same file | **fold** into S4 |
| AI candidate staging (`stage_ai_candidate_bundle_activity`) | `worker.go:267` | **remove (old ingest)**: Brain candidates replace it |
| Atomic tool; n8n `RunFlow` | `worker.go:266, 319` | keep (`RunFlow` sends the 24-hour reminders) |
| Toolkit groups (inventory, selected text, ledger, placement, AI workproduct, preservation, catalog, validation, sync, bindings, probe) | `worker.go:336-408`; `toolkit_library_sync.go:20`, `toolkit_library_validation.go:21` | keep |
| Python `superindex`: package resolve, register, materialize, verify, enrich, context products, DuckDB extract and verify | `INTAKE/investigation/*.py` (`package_process.py:205`, `duckdb_context.py:400`, `context_products.py:15`) | **fold** |
| Python `superindex`: container accept, mark, members, manifest, placement | same folder | keep (upstream) |
| Python `superindex`: Super Index cycle and image stages | `INTAKE/temporal_worker.py:41-74`; `investigation/*.py` | **remove (retired)**, with workflow row 15 |
| Python `superindex`: synapse, native ChatGPT delta, unit registration | same | **remove (old ingest)**, with workflow rows 17–19 |
| Python `evidence-pipeline`: document context, AI content and AI context sets, chunk threads and publish, LangExtract and Semantica extractors | `PY/document_context_activities.py:65-115`, `PY/ai_content_activities.py:131-322`, `PY/chunk_activities.py:115-196`, `PY/entity_event_activities.py:38-123` | **fold** |
| Python `evidence-pipeline`: chunk backfill (list, estimate, verify, remove) | `PY/chunk_backfill_activities.py` | **tool or remove → remove**, with workflow rows 12 and 13 |
| Python `evidence-pipeline`: `plan_intermediate_context_activity` | `PY/intermediate_activities.py:9` | **Matt to place**: the earlier intermediate plan; the LangGraph planner behind it is an open question (GAPS Q13, REEVALUATION §6 Q7) |
| Python `evidence-pipeline`: approved walk step | `PY/approved_walk_activities.py:23` | **remove (retired)**: no walks |
| Python `evidence-pipeline`: AI context graph | `PY/worker.py:104-127` | **Brain failover**: a graph projection |
| Python `evidence-pipeline`: portable AI | same | **remove (old ingest)**, with workflow row 46 |
| Python `evidence-pipeline`: timeline generation, n8n webhook | same | **Matt to place**: timeline generation waits on GAPS Q5 (Timesketch); the webhook may serve n8n's peripheral notification work |
| Python `evidence-pipeline`: HTML tools | same | keep (tools) |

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
| 10 | Relevance flag, then analysis | after the run for AI-chat context; for messages, conversation selection inside the run **[owner 2026-11-16 16:33]** | Workbench cards → API → Brain flag; messages: SBV preview → analysis tables |

Consolidation and processing stay independent **[owner 2026-11-13 14:32]**. E1 starts from an adopted package and never waits for the move.

**SMS XML, decided [owner 16:47 "As of now, yes"]:** SBV keeps streaming SMS and calls XML from a B2 range reader. DuckDB reading B2 is the connector for every other text format (6b Q3).

### 2b. Stages

The workflow is `PackageProcessWorkflow`, evolved in place under its current name (see 2e). One parent per package; one child per member (`MemberExtractWorkflow`) for parsing only.

| Stage | Work | Activity (language, queue) | Retries and idempotency key | Output |
|---|---|---|---|---|
| S1 resolve | Members from the catalog pointers. Store binding from **one config point** (`PLATFORM_STORE`, see 2d) | `package_resolve_members_activity` (Python, `superindex`) | 3 tries. Key: package ID + membership revision | member pins |
| S2a detect | Bounded prefix read through the pinned B2 version; registry lookup returns format, route, parser and schema IDs, **and the registry version** | `detect_member_format_activity` (Go, `proffer-v1`) | 3 tries; read-only | detection plus registry version |
| S2b register | Register an unregistered container member as a source | `package_register_member_source_activity` (Python, `superindex`) | 3 tries. Key: package + path + B2 version | occurrence and version IDs |
| S2c parse | SBV route: `sbv_extract_context_activity` (Go). DuckDB route: `duckdb_extract_context_activity` (Python) **kept as it is for E1**, so the parity digest is produced by the same code. ChatGPT goes through `native_elt.extract_native` (`INTAKE/investigation/duckdb_context.py:433-444`). Other templates stream a pinned B2 GET into a DuckDB-ELT POST and spool rows to local temp files (`:445-460`). That is byte mode, not the locator mode of `9921c8b84`, which review G places in the Go `StructuredELTRepository` (not checked) | Python, `superindex`. **[Claude] After E1:** a Go Activity calls DuckDB-ELT with a B2 locator, and the rows are published without a temp-file spool | heartbeat 10 minutes; 30 tries with long backoff for HTTP 429. Key: **generation ID** (`types.go:290`, deterministic). `extract_native` reuses an existing generation and does not reparse it (`native_elt.py:157-174`) | one generation |
| S2d verify | Independent readback: count and SHA-256 | `sbv_verify_context_activity` / `duckdb_verify_context_activity` (Python, `superindex`) | 30 tries; read-only | verify result |
| S2e publish | Catalog entry pinned to the generation. **Since task gates (2026-11-16) it runs only after Matt's commit decision** (the commit pause below), and the Python step refuses a publish without his stored commit for that run and file | `context_enrich_unit_metadata_activity` (a Python step of the Go worker), called by the parent with the commit decision ID | 3 tries; upsert | current generation |
| S2f created works | Recover created works and their exact revisions from a verified AI-chat generation. **Since task gates (2026-11-16) it runs after Matt's commit decision, right after S2e**, because it needs a published generation and publishes its works | `package_recover_context_products_activity` (a Python step of the Go worker since pymove; was on `superindex`; `INTAKE/investigation/context_products.py:15`). It POSTs to the Probata API `/v1/intermediate/context-products`. Per `IMPLEMENTATION.md` and GAPS Q13, that path still calls the LangGraph planner (`agent.py`); not re-verified here. Today it sits behind the `retained-context-products-v1` marker (`packageprocess/workflow.go:364`) | Key: generation + products version | 61 exact revisions for `chatgpt`; each later becomes a Brain document in S3c |
| S2g labels (B4) | Three clocks, holder, named people, parties, `unresolved: <raw id>` | new Go Activity | Key: generation + label-rule version | proposed labels, never final |
| **P1 file metadata** | Per file. Shows each proposed value and where it came from; Matt approves, corrects or changes it **[owner 14:21]**. The fields are the P1 list in `WORK-PRODUCTS.md` ("What Matt can adjust at each pause"), plus the relevance checkbox. **AI chats [owner 2026-11-16 22:15–22:19, `docs/OWNER-RULES.md`]:** the file date is provenance only (`file_created_at`), never when anything happened; `content_dates` carries each conversation's create and update times and first and last message times from the parsed records, each with its source; `discovered_at` is proposed provisionally from the chats' own first and last message times; an event keeps its own time apart from the message that mentions it (`told_at` against `refers_to_time`, P3). Built by task datesfix (`content_dates.go`), not deployed | wait in the **parent** (2c) | decision ID from the API | approved labels; no file goes on without them; each file goes on as soon as it is approved |
| S2h message index (messaging) | After P1 has approved the device (S8 §D). Every record of an SMS/MMS backup into the per-device index (receiver, record hash, timestamp); only records not yet in it go on. A backup of Matt's device fully covered by a later one becomes a removal proposal to Matt; her backups are single copies, always kept **[owner 2026-11-16 15:58, 16:29–16:31; OWNER-RULES "Cumulative SMS backups"]** | task S8 (design input `S8-SURREAL-MESSAGE-INDEX-ADVICE.md`); not built. **[Claude]** One capability with `MessageDedupeWorkflow` (§1a row 14): S8 replaces or absorbs it | Keys per S8 Q5 | index rows; supersession proposals |
| **Conversation selection (messaging)** | Per messaging file, after P1. In the SBV preview Matt selects which conversations export to analysis, mostly whole conversations **[owner 2026-11-16 16:33]**; partners he marked relevant are selected automatically in later backups **[owner 16:34]**. The selected conversations are written whole into the analysis tables; the file then skips S3–S5 and goes to S6 outputs and the S7 journal row | **[Claude]** a wait in the parent, like P1, with an Update sent only by Matt's call; not designed (TASKS S1-fix) | decision ID | selected conversations in the analysis tables |
| S3a segment | AI chats and documents: by subject inside a conversation; conversation boundaries already exist for AI chats | new Python step on the Go worker (`ENG/steprunner`) | Key: generation + segmenter version | segment ranges |
| S3b chunk | Chonkie `NeuralChunker` inside segments for AI chats **[owner 16:50]**; chunks of 16,000 characters or fewer; headers `[#n · date · role · speaker]`. Runs on the neural stack the platform worker image already installs | Python step `package_chunk_plan_activity` (a capped child of the Go worker since pymove, `PY/package_chunk_plan_activities.py`, S6); it reuses `server/context_chunks/chunker.py`'s windowed `neural_text_spans` | Key: chunk ID = hash(generation, segment, chunker recipe, turn range) | chunk plan |
| **P2 chunks** | Per file. Matt checks and corrects the chunk and segment boundaries, plus the speaker and dates on each chunk **[owner 2026-11-14 11:22; 2026-11-15 16:46]**. The fields are the P2 list in `WORK-PRODUCTS.md`, plus the relevance checkbox | wait in the parent | a boundary correction reruns S3a/S3b, then waits again | approved chunk plan |
| S3c Brain documents | One Brain document per chunk and per created work, tenant `context`, `meta` per `IDENTITY.md`. **Switched off until B3's hold-for-review is live** | new Go Activity (HTTP to the Brain) | **10 per minute** throttle (GOTCHAS A-5); rate-limited queue; key: chunk ID in `meta`; look up before create | Brain document IDs |
| S4 extract, multipass | (1) router and deterministic facts; (2) GLiNER external indexer; (3) LangExtract external indexer **and** the Brain's ai_chat extractor; (4) episode `ep_*` pass. All candidates **held**. Switched off until B3, like S3c | Python Activities (`evidence-pipeline`) for 1, 2, 3a and 4; the Brain itself for 3b (the engine starts it and polls the run ledger) | Brain `indexer_run` is unique per (document, pack, version); at most 200 items per batch | held candidates per extractor |
| **P3 held candidates** | Before anything commits **[owner 16:46]**: the entities, claims, events and behaviour labels as held Brain candidates. Tick to approve, correct, reject; the Conflicts queue; flags. The fields are the P3 list in `WORK-PRODUCTS.md`, plus the relevance checkbox | wait in the parent | decision ID | approved set |
| S5 commit | Commit only the ticked items; corrections saved as Matt's (Brain change 4) | new Go Activity → Brain commit route | Key: decision ID | committed facts |
| S6 outputs | Derived data to SurrealDB; derived docs to the container store, linked in Surreal; created files to the case vault (AI-workproduct placement as a child) | Go Activities; existing placement workflow | Keys: generation + output kind | outputs + JSONL copies (GAPS E25) |
| S7 receipt | One PostgreSQL journal row **per stage**, with `container_id` and `package_id` (review G §E4) | Go `package_process_receipt_activity`, extended | 5 tries | journal rows |

For AI-chat context, the relevance flag, analysis and evidence come after the run, through the cards and the API. They are not stages of this workflow **[owner 2026-11-14 15:02: "really probably just a database flag"]**. For messages, Matt's relevance decision is the conversation selection above: "The noise filter is me deciding what is actually relevant and leaving the rest behind when we move into analysis" **[owner 2026-11-16 16:30]**.

**Final commit, reject and restart (task gates, built 2026-11-16, not deployed) [owner 2026-11-16 11:13–11:16: "final commit to stores stops at me"; "Everything is viewable as it processes"; "reject should be restartable if its conditions are corrected"].**
- Children parse and verify with `hold_drafts`: nothing is published by the child. The parsed generation, the P1 proposal and the chunk plan are drafts, readable while the run goes on (`progress` gives each file's `stage`, `output_state` and generation pins; `/context/generation` and `/context/records` read the draft rows).
- **[Claude] A per-file commit pause (Update `commit_decision`, route `POST /api/review/runs/{id}/commit-decision`) is the final commit to the context stores.** Every parse-verified file reaches it after its last runnable stage: after P2 for a chunked AI chat, straight after P1 for a source type the chunk plan does not chunk (SMS and Facebook today), so those files can be committed too. Only Matt's stored commit publishes the generation (S2e) and recovers created works (S2f moved behind it, because it needs a published generation and publishes itself). P3 stays the Brain's own commit. A test-client commit publishes nothing.
- Reject is a field on P1, P2 and the commit decision. The drafts stay unpublished, nothing is deleted, and the file waits (`pending_reviews.restartable`). The Update `restart_stage` (route `POST /api/review/runs/{id}/restart`, any signed-in caller, agent or Matt; not stored, never a commit) re-runs the metadata proposal or the chunk plan, reusing everything upstream, and the file pauses for Matt again. Revisions only rise, so a decision made before the restart is stale (409). Parse itself is not restartable this way (the generation ID is deterministic).
- Agents start runs and read progress with their own verified Keycloak token at `/api/intake/packages/...`; header identity is refused on the start and progress routes. Agents never send decisions (S2's 403).

### 2c. The three pauses

**Why the waits live in the parent.**
- Today each member child holds one of two concurrency slots (`packageprocess/workflow.go:143-170`, `memberConcurrency = 2` in `types.go`). A wait inside a child would block other files for as long as Matt takes.
- So children only parse, and each pause is a per-file state in the parent.
- **Per-file release [Claude, delegated by Matt 16:46–16:50].** When a file is approved, its next stage starts at once; other files carry on.

**How Matt's decision reaches the run [owner 17:04].** "We will wire shit later as long as I can … do it programmatically."
- **MVP: no front end and no donor UI.** Each pause decision is an authenticated Platform API call.
  - Only Matt's identity may send it. Anyone else gets HTTP 403.
  - The API stores the decision, then sends it to the waiting run as a Temporal Update.
- **Later:** the Workbench `/proposals` page (`modules/Probata/probata/modules/workbench/web/src/router.tsx:128-129`) and the review cards call the same API.
  - Its approve step already refuses anyone but Matt with a 403 (`CS/membership_api.py:222` at `HEAD`).
  - It handles only Container Studio proposals today, so pause decisions would be a new proposal kind.
  - Not checked that the committed page works today. Container Studio's working tree is broken (review A2), and `membership_api.py` and `proposals.py` carry uncommitted changes.
- **Delegated agents** may send test decisions only on the throwaway parity generation (section 5, step 2). That generation is purged afterwards.
  - **Open:** which identity those test decisions use, since the API refuses anyone but Matt. **[Claude]** Default: a separate test identity that the API accepts only for the parity generation's run ID.
- **The agent never decides.** The langchaingo agent can list what is waiting (`pending_reviews`). It never sends a decision.

**Payloads [Claude].** Each payload carries only the fields in that pause's list in `WORK-PRODUCTS.md` ("What Matt can adjust at each pause"), plus the relevance checkbox.

| Pause | Update name (what the API sends) | Payload | Validator refuses (→ HTTP 409 at the API) | Resumes with |
|---|---|---|---|---|
| P1 file metadata | `metadata_decision` | `{decision_id, file_key, revision, approved_fields[], corrections[{field, value, note}], relevance, decided_by}`. `field` is one of the P1 list: file creation date, `device_timezone` and `tz_source`, `discovered_at`, source type, `source_party`, `device_holder`, `device_id`, `platform`, `export_tool`, `acquired_at`, `acquisition_method`, person per raw identifier, the document fields, and `content_dates` for AI chats (task datesfix) | stale `revision`; unknown `file_key`; a field not in the proposal (narrow, never widen **[owner 2026-11-13 02:17]**); a format, parser or route field | that file's S3 |
| P2 chunks | `chunk_decision` | `{decision_id, file_key, plan_revision, approve | corrections[{kind: segment_boundary | chunk_boundary | speaker | occurred_at | route_label | created_work, target, value, scope: item | identifier | file, note}], relevance[], decided_by}` | stale `plan_revision`; a target not in the plan; a `scope` the field does not allow | approve → S3c; boundary corrections → rerun S3a/S3b, wait again; speaker or date corrections with scope `identifier` or `file` also update that file's P1 labels |
| P3 held candidates | `candidate_decision` | `{decision_id, batch_key, revision, ticked[], rejected[], corrections[{candidate, field: kind | said_by | span | stance | hedge | knowledge_basis | certainty | occurred_at | told_at | refers_to_time | entity | event_link | ep_parties | scope | order_term | corroborates, value}], flags{known_original, evidence_candidate, hindsight, note}, relevance{}, conflicts[], decided_by}` | stale revision; an item not in the batch; `evidence_candidate` on an AI-chat item; a `span` that is not an exact span of the source | S5 for the ticked items; unticked items stay held |

- **The decision is saved first, then sent.** The API stores Matt's actor-bound decision, then sends its reference. That is the engine's existing pattern (`RepairDecision{DecisionRef}`, `ENG/proffer/preview.go:100-101`), so the decision record outlives the run.
- **Update or signal.**
  - The Temporal Go SDK is v1.48.0 (`ENG/go.mod:17`) and the server is `temporalio/auto-setup:1.29.7` (`deploy/temporal/compose.temporal.yaml:48`).
  - Updates with validators come from current docs: `workflow.SetUpdateHandlerWithOptions` with a `Validator`, `client.UpdateWorkflow` with `WaitForStage`, and `workflow.Await(... AllHandlersFinished)` before completion.
  - **Not checked:** that Updates are enabled on this server's dynamic config. **Fallback:** a signal carrying the decision reference, with the 409 check done by the API against the stored revision.
- **Reminders, never a terminal timeout.**
  - A loop of `workflow.AwaitWithTimeout(24h)`. Each expiry runs a reminder Activity (the existing n8n `RunFlow` Activity, `worker.go:319`) and keeps waiting.
  - The engine's own history: a 24-hour fail-closed timer was replaced by a durable wait (`proffer/workflow.go:1147-1153`).
  - The run ends only through Matt's decision or a `cancel_request` signal (`proffer/preview.go:36`).
- **Queries.** `progress`, which exists today. `pending_reviews` (new) lists each file's pause, what is waiting and since when. The API, the agent and (later) the cards read these.
- **What each pause shows at E1's exit [owner 16:46–16:50; Claude, delegated].**
  - **P1 is proven on `chatgpt`.** It waits on real proposed labels only after B4. Until then it shows the values the parser already has: the B2 object time (provenance only for AI chats), archive member times, the conversation and message times (`content_dates`, task datesfix) and the ADR-0101 fields that exist.
  - **P2 is proven on `chatgpt`,** with real neural Chonkie plans and the speaker and dates on each chunk.
  - **The stages after P2 are built but switched off.** No Brain document is created and no extraction starts until B3's hold-for-review is live.
  - Nothing ever commits automatically. P3 is not optional, so it is proven once B3 and B9 are live.

### 2d. Store binding: one config point

- **[code / B1]** Three homes are in play:
  - Container Studio's live store is `container_studio.workspace` (93 containers, 1,618 packages; B1, commit `e45db2642`);
  - Container Studio's `PLAN.html` puts the platform catalog in `intake/context`;
  - the Go engine and the chatgpt readback use `propria/platform`.
- **[Claude]** The workflow never names a namespace. One setting, `PLATFORM_STORE` (namespace/database), is read once by the resolve and publish Activities and reported in the `progress` query. Changing the canonical home is a config change plus a data move that Matt approves. **Open question Q2.**

### 2e. Versioning and in-flight histories

- **[Claude, delegated by Matt 16:50] Evolve `PackageProcessWorkflow` in place, under its current name.**
  - There is no second workflow type beside it. That fits "reusing and rebuilding the current go worker" and no parallel stacks.
  - `MemberExtractWorkflow` evolves the same way, as the per-member parse child.
  - The Intake starter (`INTAKE/investigation/package_process.py:35`) keeps calling the same name.
  - The `progress` query and `server/catalog/purge.py:337` keep reading closed runs of the same type.
- **How in-place change stays replay-safe:**
  - every change to the workflow code is a `workflow.GetVersion` marker, as the engine already does (`proffer/workflow.go:94-180`). An open run replays on the old path; new runs take the new one;
  - the registry version and the store binding are **inputs** pinned at start, so a replay never reads changed data.
- **Gate before the evolved code is deployed.** This gate proves the markers are right:
  - list open executions by type (`temporal workflow list --query 'WorkflowType="PackageProcessWorkflow" AND ExecutionStatus="Running"'`);
  - run `worker.NewWorkflowReplayer` on the devbox against the two recorded runs `package-process-a3f6fb14…` and `package-process-6150a1df…` (`LIVE-READBACK-20261114.md:28-30`). Both must replay without a non-determinism error;
  - retention: a comment in `compose.temporal.yaml:36` shows the command that sets 720 hours. The live namespace setting is not checked.
- **Worker Versioning (worker deployments) was not looked up in current docs.** This design relies only on `GetVersion` markers, which the engine already uses.
- **Long packages.** A 1-million-message package would overflow a single history. Stages work in batch Activities (one Activity per batch of chunks, not per chunk). The parent continues-as-new between stages, carrying only references.

### 2f. Where langchaingo sits, and what it must not do

- **Sits:** inside the rebuilt `proffer-worker` **[owner 16:50]**, and runs the whole process (answer first): it loops over a container's packages and each package's files and calls every tool as an Activity **[owner 2026-11-16 10:34–10:35: "I never said no. Loops. That was your rule." "I want that agent to run the whole process"]**. It also answers "what is waiting on me" and "what does the Brain say about X" (section 0a).
- **Must not** (**[Claude]** wording, from the owner rules cited):
  - call a tool except as an Activity, so every step stays durable and traced;
  - hold state between turns that the workflow does not hold;
  - send a P1–P3 or conversation-selection decision. Only Matt's authenticated Platform API call does that (2c);
  - create a container, change package membership or make the final commit to the stores; those stop at Matt **[owner 2026-11-16 11:13]**.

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

**Where it lives [Claude, delegated by Matt 16:50, 6b Q5].**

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

**Determinism.** The workflow code never reads the registry. Today `MemberExtractWorkflow` maps formats inside workflow code (`SourceKindFor`/`ApplySourceKind`, `packageprocess/workflow.go:264-265`; a template string check at `:364`). In the evolved workflow (behind a `GetVersion` marker), the detect Activity returns the resolved entry and the registry version, and the workflow only branches on what was returned.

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
| Segment | Python + model | per window of about 100 turns (AI chats; messages are segmented on the analysis side, stage 2) | one window | cap window bytes |
| Message index | Go | yes: per record hash, batches of 1,000 (S8 Q1) | one batch | records seen = parser count = root `count` (S8 Q1 step 4) |
| Chunk (Chonkie `NeuralChunker`) | Python, local model | **no**: `chunk()` takes the whole text | model resident, plus one conversation or segment at a time; cap input size per call; heartbeat; one per worker, like GLiNER | measure RSS on the longest conversation with the model loaded; refuse above the cap with a visible error; set the worker's concurrency to match |
| Brain documents | Go | per chunk | one chunk (≤ 16K characters) | — |
| GLiNER | Python, local model | per chunk batch | model resident (hundreds of MB) plus one batch; one per worker | measure RSS, set the worker's concurrency to 1 |
| LangExtract | Python, remote model | per chunk; `extraction_passes` re-reads | one chunk plus responses | measure; cap passes |
| Router, sentiment, decision models | Python, remote or small local | per chunk batch | one batch | measure |
| Episode pass (Tier 3) | Python, remote | per episode | one episode (bounded by segment cap) | cap episode size |
| Commit, outputs | Go | per batch | one batch | — |

- **Python steps must be reproducible before any memory check means anything.** No `uv.lock` is tracked in `modules/Probata/probata` (B0), although one exists in the working tree.
- **[Claude]** Track the lock first, then measure each Python Activity's peak RSS on the devbox. Each Python worker runs with a bounded thread pool (`TEMPORAL_ACTIVITY_THREADS`, `PY/worker.py:87`).

## 2i. MMS attachments and the SBV viewer **[owner 2026-11-15 23:52–23:54]**

_Byline: Claude Code · Opus 5.5 · 2026-11-15._

**Matt, 23:52:** "mms will go next to the binary after indexing, Make sure there's a relative link. That is stored in line with where the attachments get extracted."

- **[Claude, my reading]** The extracted files land next to the source file they came from, inside the container. Each message record keeps a relative link to its extracted file, and that link sits on the attachment entry at the point where it was extracted.
- **Placement [Matt, 2026-11-16 02:02 and 02:08: an `attachments` folder "right next to" the XML, "part of the package ... because it is dependent"; "Do not want to be duplicating shit"]:**
  - Attachments for every XML in a package folder go to one shared folder, `<pkg folder>/attachments/<part file name>`, in the container's B2 home (`vault/propria-containers/<ctr_id>/`). There is no per-record or per-XML folder level.
  - Each file is stored once. Bytes already stored (same SHA-256) are not written again; a second XML that carries the same image points to the existing file. Writes are create-only, with a verified hash on an identical replay.
  - A part keeps its original name. A different file under a name already taken gets the first 8 hex of its SHA-256 as a prefix (`3fa91c07-photo.png`).
  - Each attachment entry on the record carries `relative_path` (relative to the XML's own folder, e.g. `attachments/photo.png`), `sha256` and the B2 `version_id` the sink wrote, beside its size and content type. That entry is the link between a record and its file; Intake verifies the stored version and the hash and checks `relative_path` equals `attachments/<name>`.
  - Hard rules: never split a file; never rip apart a dependent file structure. The attachments belong to the package of the XMLs that reference them.
  - Known limit: identical bytes under two different names, written by two different XMLs, are stored twice, because that needs a listing of the folder. Identical bytes inside one XML are always stored once.
- **How it's built:** SBV hands each decoded MMS part to an artifact sink. Without one, parsing stops at the first MMS (D3 receipt, `docs/receipts/2026-11-15-mvp-wave1-D3.md` §6). The engine passes the sink through `adapters/sbv.NewAllWithArtifactSink`. The E1 sink writes each part to the placement above and returns its `relative_path`. No part is staged on server disk.
- **Size:** the largest SMS file has 941 attachments totalling 1,314,043,936 bytes (D3). That's one server-side write per part into the same bucket.

**Matt, 23:54:** "I still want the … SBV Viewer to be the primary preview surface. Even if we have to use a different parsing engine or … parsing library to get it out."

- The SBV viewer is the primary preview for every messaging source, whichever parser produced the rows.
- Facebook stays on the DuckDB route, because SBV loses the 2025 HTML layout (D2). The viewer must read the common message record, not only SBV's own output.
- **[Claude]** Feeding DuckDB-parsed rows into the viewer is an S1 interface item: one record shape for both parsers.

**Matt, 2026-11-16 16:33 (conversation selection):** "the xmls are full phone dumps and I don't need to put everything in it there's personal things work things there is junk there so we're going to have to do an intermediary step to filter noise but that doesn't necessarily go through the brain it's just that while it's an sbv being previewed I need to be able to select the individual conversations to export to analysis but like for the most part it'll be whole conversations and just excluding certain conversations that won't be relevant". **16:34:** "conversation partners that have been identified as relevant should be automatically selected the next round hopefully as we go there will be less and less human involvement".

- The SBV preview is where Matt selects conversations; a selected conversation goes into the analysis tables whole, and excluded ones stay in the package untouched.
- **[Claude]** The preview reads the parsed generation of the whole file, so every conversation can be shown. The message index covers every record (it proves backup coverage, S2h). The analysis tables get only the selected conversations' messages that are not already there. Which store holds the analysis tables follows open question Q2 (`PLATFORM_STORE`, §2d); Geo already sits in `analysis/geo` on surreal-analysis (`modules/vestigia-geodata_processor/README.md:19`).
- **[Claude]** A selection is keyed on the conversation partner (a named person, or the raw identifier until P1 names it), so the next backup can apply it. Open design items are in TASKS S1-fix.

## 2j. Container Studio approvals move into Temporal **[owner 2026-11-15 23:58]**

_Byline: Claude Code · Opus 5.5 · 2026-11-15._

**Matt:** "to the container Studio process. Probably not as in depth, but at least that part. Needs to be a temporal activity. That way it can be paused, it can wait, it can wait for me for three days. And then it's tracked and traced and everything else. So just adopt the process that we have. But in temporal."

- **Built (task S4, 2026-11-16; devbox-tested, not deployed, not run against the live Temporal server).** A proposal is still a `cs_proposal` row in SurrealDB `container_studio.workspace`, and it is now carried out by Temporal.
  - **Lane:** the Go workflow `ContainerStudioProposalWorkflow` (`ENG/studioproposal`) and its two Go Activities, `execute_container_studio_proposal` and `remind_container_studio_proposal` (`ENG/studioproposal/activities.go`), run on the proffer worker, on the workflow's own task queue (`PROPRIA_WORKSPACE_WORKFLOW_QUEUE`). Each Activity runs one child step of the worker (`modules/Probata/probata/server/studio/steps.py`) that builds Container Studio's own `ProposalRunner`, the code that owns the create and adopt, and calls it: no HTTP hop (owner, 2026-11-16 10:27–10:32, option B; task steps). The Platform API's private routes `/v1/studio/proposals/...` stay only so a worker on the older build can finish. Container Studio does the work and Proffer orchestrates (owner, 2026-11-16 09:20). The proffer worker needs the kit's working-database settings and password (`deploy/proffer-worker.yaml`). The Activities were first written in Python for the Intake `superindex` worker; that worker was retired with the Superindex (owner, 2026-11-16 09:18, "Kill the Super index. It needs to just go."), so they were moved to Go with the same names, inputs, outputs, validation and retry rules (task s4move, Claude Code · Opus 5.5 · 2026-11-16).
  - **Order:** proposing starts the workflow. It waits with no timeout and runs a reminder every 24 hours. The approve route stores Matt's decision on the row first (state `approving`), then sends it as the Update `proposal_decision`. The Activity runs the same `run_command` code, and the outcome is recorded on the row. A failed run goes back to waiting. A rejection ends the run.
  - **Blocks [owner C1, 2026-11-16 00:22]:** kind `blocks` is one container block (create, with its name, or existing) plus any number of package blocks. One approval covers all of them. The names Matt types are the ones committed. Unticked packages and files are left out. The schema is in `CS/proposals.py` (`validate_blocks`, `approve_blocks`).
  - **Reshaping [owner 2026-11-16 02:05]:** detector output is only candidates. At approval Matt can take files out, split a candidate (a `compose` block: a new named package from some of its files), merge candidates, make the whole export one package, or add every file under a higher folder. The two hard rules are refused on the page and again on the server: never split a file; never rip apart a dependent file structure (`CS/membership.py` `dependency_groups`, `check_package_boundaries`). Only files the proposal names can be used; a higher folder brings in no file the agent did not propose.
  - The `/proposals` page draws every proposal, the older kinds too, with one block template (`proposal-blocks.tsx`).
- A host without Temporal (the desktop's embedded store, the tests) runs the same function inside the request.

## 3. Chonkie: Go port or Python Activity

- **Answer: a Python Activity.** This is already how the engine runs it.
- **Evidence [code]:**
  - Chonkie runs today as Python Activities called by the Go workflows: `document_context_chunk_activity` (`PY/document_context_activities.py:77`, recipe `document-scan-split-chonkie/v2`, `ENG/proffer/context_document.go:15`) and `chunk_context_threads_activity` (`PY/chunk_activities.py:115`).
  - The pin is `chonkie[semantic,code,table]==1.7.0` (`pyproject.toml:62`) with `chonkie-core 0.10.2` (`uv.lock:638`).
  - `server/analysis/ai_context_segments.py:394-405` uses `SentenceChunker` and `RecursiveChunker`. `NeuralChunker` is used by `server/context_chunks/chunker.py` (windowed, `mirth/chonky_distilbert_base_uncased_1`), and the platform worker image installs its stack from `deploy/docker/temporal-worker/requirements-chunking.txt` with the model baked in (checked by S6, 2026-11-16).
- **Evidence [web, 2026-11-15, two searches; a third errored]:**
  - Chonkie is Python with the full feature set.
  - There is a TypeScript port (`@chonkiejs/core`, no local Neural chunker; Neural only through their cloud API) and a third-party .NET port (Chonkie.Net).
  - `chonkie-core` is Rust: crate `chunk`, formerly `memchunk`, covering byte splitting, merging and similarity windows.
  - **No Go port was found.** The nearest Go library (`go-chunker`) is a LangChain-style recursive splitter with no Chonkie parity.
- **Decided [owner 16:50]**, dictation read as: "It was never sentence and recursive. It was neural from the beginning. That was my decision."
  - This workflow's AI-chat chunking is neural. Root `AGENTS.md` (neural chunking chosen per task, 2026-10-21) is unchanged.
  - The neural stack was already on the Python worker; S6 pinned it to what ships. B6 tunes the chunker's settings.
- **What follows [Claude]:**
  - Chonkie stays Python (`package_chunk_plan_activity`, S6), with an input-size cap. Neural chunking needs a model, so it stays Python. Since task pymove (owner 2026-11-16 09:32, "I WANT ONE ENGINE") it runs as a Python step of the Go worker: a memory-capped child process per call (`ENG/steprunner`, `PY/pystep.py`), with Go heartbeating, not as an Activity of the Python worker.
  - The neural pins live in `deploy/docker/temporal-worker/requirements-chunking.txt`, the lockfile of record for that stack (Probata's lockfile of record is `requirements.txt`, the file the images build from); `pyproject.toml`'s `neural` extra repeats them. The worker Dockerfile fails the build when an installed version drifts from that file.

## 4. Migration

| Old path | How it folds in | Replay safety |
|---|---|---|
| `PackageProcessWorkflow` / `MemberExtractWorkflow` | Evolved in place under the same names. They keep their Activities (detect, register, extract, verify, publish) under the same Activity names and gain the new stages | `GetVersion` markers; the replay gate in 2e runs first |
| `ProfferWorkflow` context-first AI, document and human branches | Their Activities (`ai_context_*`, `document_context_*`, `chunk_context_threads`, `publish_context_chunks`) become stage choices by source kind in the evolved workflow | `ProfferWorkflow` stays registered until the fold is proven; then see "Matt to place" below |
| `ProfferWorkflow` legacy 26-stage branch | Not used for new starts. It is an older version of the same ingest job, so it is **remove (old ingest)**, together with its Activity block (1d) | Removed only after the open-run check below. The branch and its Activities go in one change, or `go build` fails |
| `AIContentResumeWorkflow`, `document_context_resume_workflow_v1` | Become "resume from stage N": the evolved workflow skips stages whose receipt exists for the same key | Stay registered until the fold is proven; then see "Matt to place" |
| `external_extraction_workflow` | Its LangExtract and Semantica Activities become S4 external-indexer Activities writing to the Brain | Stays registered until the fold is proven; then see "Matt to place" |

### 4a. The old workflows, by Matt's ruling of 16:59

_Byline: Claude Code · Opus 5.5 · 2026-11-15_

The groups are Matt's (`REEVALUATION-20261115.md` §5d). The call for each row is mine **[Claude]**; the reason is in sections 1a, 1b and 1d.

| Group | Workflows (61 total) | Binaries (14 total) | Rows |
|---|---|---|---|
| keep | 28 | 9 | as in section 1 |
| fold | 6 | 1 | 4, 5, 6, 24, 25, 48; `duckdb-elt-templates` |
| remove (old ingest) | 9 | 0 | 3, 8, 16, 17, 18, 19, 43, 46, 55 |
| remove (retired) | 3 | 1 | 15, 49, 52; `superindex-schedule` |
| Brain failover | 7 | 2 | 7, 44, 45, 47, 50, 51, 53; `entity-dryrun`, `context-graph` |
| tool or remove | 4 (1 tool, 3 remove) | 0 | tool: 14. Remove: 10, 12, 13 |
| Matt to place | 4 | 1 | 2, 22, 59, 61; `casebible-lake-publish` |

**Brain failovers.**
- They stay registered, labelled as Brain failovers in their docstrings and in the registry, and are not called by the E1 workflow.
- The Go entity extractor (rows 44, 45, 47, `entity-dryrun`) moves off the retired Kimi K3 (`extraction/flow/conversation.go:96`) onto a LiteLLM route before it can serve as a failover.
- `extraction_request_workflow` (row 47) dispatches every non-default extractor to `external_extraction_workflow` (row 48; `extraction/flow/conversation_workflows.go:49-54`). So the failover depends on row 48 staying registered, even after its fold.
- **Tension to confirm:** Matt's 16:59 list puts "the Kimi K3 extractor" under retired, and "old entity extraction" under failover. Rows 44/45 are both. I followed the failover reading: the model is retired, the workflow is kept.

**How removals happen [owner 16:59, 17:00; Claude for the order].**
- Removals happen in the E1 build, on the devbox.
- **Before a workflow type is removed,** check that no run of it is open in Temporal (`temporal workflow list --query 'WorkflowType="<name>" AND ExecutionStatus="Running"'`). An open run is finished or cancelled first.
- **Before any code is removed,** copy it into `docs/archive/ARCHIVED-CODE-SNIPPETS.md`, using that file's entry format, and only then delete it **[owner 17:00]**. One entry per removed workflow, Activity group, binary or file.
- **After the removals,** `go build ./...` and `go test ./...` in `modules/engine`, and the Python worker tests, must pass on the devbox.
- Git history keeps the code as well.
- A removal deregisters the type from the worker and deletes its code, and the Activities that only it uses (section 1d).

**Matt to place.** Rows that fit none of the four groups:
- `PreviewAdmissionRepairWorkflow` (row 2) and the repair Activities in the 26-stage block: "repair is just repair", but these repair admissions of the older ingest.
- `ContainerAcceptWorkflow` v1 (row 22): an older version of a container job, not of ingest. V2 is used for new calls.
- `CaseBibleLakePublication` (row 59) and its binary `casebible-lake-publish`: catalog-side publication, not ingest, and not clearly retired.
- `ClassificationBatchPipeline` (row 61): a Python-side orchestrator with review gates.
- The handler-selection Activities (recommend, validate, recover): the registry replaces the choice, but they may serve the repair path.
- `plan_intermediate_context_activity`: waits on the LangGraph planner question (REEVALUATION §6 Q7).
- Timeline generation (waits on GAPS Q5) and the n8n webhook Activities.
- **To confirm:** once the fold of `ProfferWorkflow`'s context-first branches, the two resume workflows and `external_extraction_workflow` is proven, they are older versions of the same ingest job. **[Claude]** By the same ruling they would be removed, but Matt has not ruled on folded rows. `external_extraction_workflow` stays while the entity-extraction failover needs it.

## 5. Exit test on the devbox

Run on the existing VPS devbox, from a copy of the exact source, against the live services. Nothing runs on the workstation.

1. **Replay gate.** This proves the `GetVersion` markers of the in-place change.
   - List open `PackageProcessWorkflow` runs.
   - Replay the two recorded histories against the new worker build.
   - Both must pass before the evolved workflow is deployed.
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
3. **P1 and P2 wait and resume.** On the parity generation, for one file of `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`:
   - start the run and confirm `pending_reviews` shows P1;
   - wait past one reminder with a short reminder interval set for the test only, and confirm the run is still waiting;
   - send a decision from an identity other than Matt's and confirm the API refuses it (403);
   - send a stale-revision decision and confirm it is refused (409);
   - send the real decision through the authenticated Platform API and confirm that file's next stage starts while other files keep waiting;
   - repeat for P2, with a speaker and a date correction on one chunk;
   - confirm the run stops before S3c: no Brain document is created while the Brain stages are switched off.
   - Delegated agents send these test decisions only on this throwaway generation **[owner 17:04]**.
   - P3 is proven after B3 and B9.
4. **Routing and registry.**
   - `imessage_*`, `google_voice_html` and `google_chat_json` route to SBV, proved on real files if any are adopted, otherwise recorded as not run.
   - Container Studio and the engine resolve the same `format_id` for the `chatgpt` package.
5. **Agent.** The langchaingo agent inside `proffer-worker` starts the run and reads `progress` and `pending_reviews`. ContextForge lists it.
6. **Neural chunking.** The Python worker image has the neural stack pinned in `requirements-chunking.txt` (its build check passes after the last install), and P2 shows neural chunk plans.
7. **Purge.**
   - Delete only the parity generation's rows and the test decisions.
   - Read back that the kept 225 rows and the four publications still match the receipt.
8. **Removals done, failovers kept.**
   - Every remove row in 4a is gone from the worker's registration and from the code, and each has an entry in `docs/archive/ARCHIVED-CODE-SNIPPETS.md`.
   - Every Brain failover is still registered and labelled.
   - `go build ./...` and `go test ./...` pass on the devbox.

## 6. Risks, questions, and what I decided

### 6a. Risks, tied to files

| # | Risk | Files | Mitigation |
|---|---|---|---|
| R1 | **The parity test proves nothing or destroys the baseline.** A same-generation re-run reuses the kept generation without reparsing, and a purge would remove it | `packageprocess/types.go:290`, `INTAKE/investigation/native_elt.py:157-174`, `duckdb_context.py:371-397` | Separate parity generation, no catalog publish, purge only that generation (step 2) |
| R2 | **Two Python queues.** A stage sent to the wrong queue waits forever (schedule-to-start) | `packageprocess/types.go:41`, `INTAKE/temporal_worker.py:76`, `PY/worker.py:70`, `approvedwalkflow/action.go:29` | Name the queue per stage in code; B0 found "platform worker supervisor no longer runs the Go worker and the Python worker" (`TestToolkitValidationDeploymentContract`), so confirm which container runs which queue before E1 |
| R3 | **A registry read inside workflow code breaks replay** | `packageprocess/workflow.go:261-263, 367` | Lookups only in Activities; registry version pinned in the input |
| R4 | **A pause inside a member child blocks other files** | `packageprocess/workflow.go:131-160` | Pauses in the parent, per file (2c) |
| R5 | **P3 cannot be shown on real data without B3.** The Brain has ingest off, no `indexer:write` key and paused workers; it allows 10 calls per minute; its tests need Node 24.9+ while the devbox has 22.23.5; it still points at the 8473 alias | GOTCHAS A-1–A-5; TASKS "B0 baseline" | The Brain stages stay switched off until B3 is live (6b Q1); B3 runs beside E1 and is a hard prerequisite for B7 and B9 |
| R6 | **Retired model in a kept path.** The default extractor ID is `go-kimi-k3` | `extraction/flow/conversation.go:96` | The path is a Brain failover (4a). It moves onto a LiteLLM route before it can serve |
| R7 | **Uncommitted work under the design** | `PY/worker.py` (2-line diff), `PY/intermediate_chunk_activities.py` (untracked), `deploy/duckdb-elt/server.py` (modified), `INTAKE/investigation/message_review.py` (untracked) | Don't build on them until Matt rules (GAPS Q10) |
| R8 | **Staging on server disk**, against "no staging": the server's temp-file mode is still on `main`, and the Python Activity spools rows to temp files | commit `c5824c81d`; review G §E3; `INTAKE/investigation/duckdb_context.py:445-460` | Find which mode runs; remove byte mode and the spool only with Matt's yes, after parity |
| R9 | **Python steps are not reproducible.** No tracked `uv.lock`; pytest baseline 92 failed and 108 errors. Until S6, a later install in the worker image silently downgraded the neural stack below its pins | TASKS "B0 baseline"; `deploy/docker/proffer-worker/Dockerfile` | `requirements.txt` stays the lockfile of record (owner E3, 2026-11-16, Claude's call); S6 pinned `requirements-chunking.txt` to what ships and moved the build check after the last install. The memory check ran on that stack |
| R10 | **History growth on big packages** | — | Batch Activities and continue-as-new (2e) |
| R11 | **Update support** on server 1.29.7 not confirmed | `deploy/temporal/compose.temporal.yaml:48` | Signal-plus-reference fallback (2c) |
| R12 | **Agent drift**: the agent becomes an orchestrator or approves for Matt | — | Tool list is fixed (0a); no decision tool |
| R13 | **An orphan workflow** that no worker serves | `proffer/context_extraction_retry.go:32` | Remove (old ingest), with the archive copy first (4a) |
| R14 | **A removal breaks the build or an open run.** Removed Activities may still be called by a kept branch; a removed type may have an open run | sections 1d and 4a | Open-run check per type; the 26-stage branch and its Activities go in one change; `go build` and `go test` green after |
| R15 | **No decision path exists yet.** The MVP needs an authenticated Platform API call per pause; the `/proposals` page handles only Container Studio proposals | `modules/Probata/probata/modules/workbench/web/src/router.tsx:128-129`; `CS/membership_api.py:222` | Build the API route in E1, with the 403 for anyone but Matt; the page comes later |

### 6b. Matt's answers to the open questions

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
   - No second workflow type beside it, which fits "reusing and rebuilding the current go worker" and no parallel stacks (2e).
5. **Where the registry lives.** **[owner 16:50]** "You have to fucking figure out where it should live."
   - **[Claude, delegated]** A tracked data file under `modules/Probata/probata/registry/`, with a versioned published copy in the platform store for running code. The canon doc points to it; there is no second copy.
6. **Agent host.** **[owner 16:50]** "Definitely no new container. Like we're just reusing and rebuilding the fucking current go worker. As an agent." The langchaingo agent runs inside the rebuilt `proffer-worker`.
7. **Review decisions.** **[owner 16:50]** "There's an approval page that it can use." **[owner 17:04, correcting]** "We will wire shit later as long as I can … do it programmatically."
   - **MVP:** no front end and no donor UI. Each pause decision is an authenticated Platform API call that only Matt's identity may send (403 for anyone else). The API stores the decision, then sends it to the waiting run as an Update (2c).
   - Delegated agents may send test decisions only on the throwaway parity generation, which is purged afterwards.
   - **Later:** the Workbench `/proposals` page and the review cards call the same API. That follows "agents propose, Matt approves" (owner 2026-11-11 23:31). Not checked that the committed page works today; Container Studio's working tree is broken (review A2).
8. **Chunking.** **[owner 16:50]** Dictation read as: "It was never sentence and recursive. It was neural from the beginning. That was my decision."
   - Neural chunking for this workflow's AI-chat chunking. It does not change root `AGENTS.md`, which says neural chunking is chosen per task (2026-10-21).
   - The neural stack on the Python worker is E1 scope; S6 found it already installed and pinned it to what ships. B6 tunes its settings.
9. **The old workflows.** **[owner 16:53]** "Why are we discussing those works? What's wrong with them? Why are they up for removal?" Then **[owner 16:59]** he ruled on them by group (`REEVALUATION-20261115.md` §5d):
   - older versions of the same ingest job: "These don't stay. These get removed.";
   - tied to retired things: "These as well.";
   - work the Brain now does: "Archive or at least label these. As like backups or fault fillovers… In case brain fails us.";
   - one-off maintenance jobs: "It either becomes a maintenance task and gets registered as a tool. Or it goes the fuck away."
   - **[owner 17:00]** Removed code is copied into `docs/archive/ARCHIVED-CODE-SNIPPETS.md` first, and only then deleted.
   - Each row's group is in sections 1a, 1b and 1d; the counts, the removal rules and the "Matt to place" list are in 4a.

### 6c. Plan files against "E1 first"

- Checked again on 2026-11-15 at 16:40. GOTCHAS A-6, INTEGRATION-DELTA, PROMPTS.backend (E1 block), PIPELINE, the PHASES B5 and B7 exits, RECONCILIATION, GAPS Q22 and the TASKS E1 row all put E1 first, with B4–B13 inside it. They were corrected in `a2a2d8ae2`.
- Per-file release is decided (6b Q1). `PIPELINE.md` and the `PHASES.backend.md` B5, B7 and E1 exits now say the same.

### 6d. What I decided (not Matt)

- Evolving `PackageProcessWorkflow` in place, under `GetVersion` markers (delegated, 6b Q4).
- The pause order and per-file release (delegated, 6b Q1).
- Pauses held in the parent, per file, with no terminal timeout and a 24-hour reminder.
- Updates with validators for decisions; the save-then-send-a-reference rule; the payload fields, built from the adjustable-field lists in `WORK-PRODUCTS.md`.
- Keeping the Python DuckDB Activity through E1 parity, then moving the call into a Go Activity in locator mode with no row spool.
- Adding created-work recovery (S2f) as its own stage.
- The `PLATFORM_STORE` single setting.
- The registry's shape, location, reader list and alias rule.
- The agent tool list and "no decision tool". The host is Matt's (6b Q6).
- The per-step memory checks and the Chonkie input cap.
- The keep and fold calls, and which of Matt's four groups each other row falls in (4a), including the "Matt to place" list and the Kimi K3 reading.
- The order of the removal steps (open-run check, archive copy, delete, build and test).
- The exit test's parity generation, the pre-label digest definition and the purge scope.
