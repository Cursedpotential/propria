# Normative items extracted: docs/planning (batch D)
Paths relative to E:\AI_Workspace\Projects\Propria\docs\planning\. HTML line numbers are source-file lines. "who": owner only where the text quotes/attributes Matt/the owner. Columns: file:line | date | who | quote | kind

## context-card-20261113/PLAN.md
| file:line | date | who | quote | kind |
|---|---|---|---|---|
| PLAN.md:7 | 2026-11-13 | owner (Matt, 11:5x-12:08 EST) | "The processing station. Containers are made and packages adopted. Here a package is processed, previewed, checked, corrected, and its workflows verified." | ruling |
| PLAN.md:8 | 2026-11-13 | owner (Matt) | "What it derives fills the other cards: Timeline, Derived knowledge and Knowledge base." | ruling |
| PLAN.md:9 | 2026-11-13 | owner (Matt) | "Packages get processed, not files. A package may be just one file. A run, a trigger, a status and a stamp all belong to a package." | ruling |
| PLAN.md:10 | 2026-11-13 | owner (Matt) | "A run is started by an agent or a Process button." | ruling |
| PLAN.md:11-15 | 2026-11-13 | owner (Matt) | "The order is ETL first: extract and normalize; chunk; ingest; then extract through the Brain, which only takes small chunks." | ruling |
| PLAN.md:19 | 2026-11-13 12:15-12:34 | owner | "LangChain in front, for its document loaders: "make the Go engine into a LangChain agent."" | ruling |
| PLAN.md:20 | 2026-11-13 | owner | "Neural chunking: "I want to stick with neural." Semantic chunks let the Brain's domain packs point at the type of content being processed." | ruling |
| PLAN.md:21 | 2026-11-13 | owner | "AI chats still process as a batch." | ruling |
| PLAN.md:22 | 2026-11-13 | owner | "Validate first: check the plan against the Brain's official documentation, the past extractor tests (LangExtract and others) and the decision-model tests, and consult the advisor, the other sessions and Codex before the phases are final." | ruling |
| PLAN.md:24 | 2026-11-13 | agent | "The phases below predate these rulings and will be rewritten when they report." | open-decision |
| PLAN.md:28-33 | 2026-11-13 | agent (proposal) | Goal: on `chatgpt` container (`ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`) pick ZIP package, start processing, see per stage: normalized conversations+turns; chunks linked to turns; ingest state; Brain extractions (recollections, events) each linked to chunk, turn, package, container; package state waiting/done/failed | acceptance |
| PLAN.md:35 | 2026-11-13 | agent | "Created works come later (phase 6). The pipeline for them does not exist yet." | open-decision |
| PLAN.md:42 | 2026-11-13 | agent (state) | Swap proposal `prop_7489948e28cbe7244b0fcb3f5dbd3cfa` (ZIP as one package at container root) "waits for Matt" | open-decision |
| PLAN.md:43 | 2026-11-13 | agent | Contract: turns route `GET /api/documents/packages/{id}/turns?record_pointer=…` | contract |
| PLAN.md:55-57 | 2026-11-13 | owner (Matt, 12:08 EST) | "0a. The ZIP swap: Matt approves `prop_7489948e…` himself. 0b. The trigger: an agent or a Process button, per package. 0c. The first run: one package, the ChatGPT ZIP." | ruling |
| PLAN.md:60-63 | 2026-11-13 | agent (proposal) | Phase 1: decode via Studio turns route per conversation member with `record_pointer`; write normalized conversations+turns into SurrealDB inside container with provenance (package, record pointer, turn id). Done when counts match ZIP and card can preview | requirement/acceptance |
| PLAN.md:66-68 | 2026-11-13 | agent (proposal) | Phase 2: Chonkie chunks under Brain's 12,000-char limit, header per turn `[#n · date · role]`, thinking left out; each chunk stored and linked to turns | requirement |
| PLAN.md:71-72 | 2026-11-13 | agent (proposal) | Phase 3: embed with `nemotron-3.5-embed-1b`, `input_type="passage"` into SurrealDB `propria.index`; done when search by meaning finds chunks with provenance | requirement/acceptance |
| PLAN.md:75-78 | 2026-11-13 | agent (proposal) | Phase 4: Brain `brain-extract` `mode:'sync'`, at most 8 calls at a time; store recollections+events with provenance to chunk, turn, package, container; "Stamp the package through a Container Studio route, not a direct database write"; Matt reviews/approves/corrects; checks: "no assistant turn credited to Matt, and every extraction points back to its chunk and turn" | requirement/acceptance |
| PLAN.md:82-84 | 2026-11-13 | agent (proposal) | Phase 5 trigger: Temporal workflow, one Activity per stage (normalize, chunk, ingest, Brain, stamp); stage state on Context card and Activity & Workflow; failed stage rerunnable alone | requirement |
| PLAN.md:87-92 | 2026-11-13 | agent (proposal) | Read API keyed by container and package: conversations (title,date,turn count,processing state); turns (existing route); facts (from Brain, with provenance) | contract |
| PLAN.md:95-99 | 2026-11-13 | agent (proposal) | Card UI: compact (conversation count, processed, facts); expanded (list then reader; tabs Conversations, Created works "not built", References); follow `docs/design/workspace-system/` | requirement |
| PLAN.md:102 | 2026-11-13 | agent | "Needs Matt's definition of a "created work". Not part of this card's first version." | open-decision |
| PLAN.md:112-114 | 2026-11-13 | agent | Risks: Brain shared by tenants, keep concurrency <= 8; SurrealDB 4: "bounded reads only, never open-ended range scans on `chunk`" | requirement |
| PLAN.md:117-120 | 2026-11-13 | agent | "Claude's choices in this plan (veto any)": Context card chosen; phase order; Process button; split fork session vs new session | open-decision |

## intake-to-view-20261031/INTAKE-JOURNEY-MAP.html
| file:line | date | who | quote | kind |
|---|---|---|---|---|
| INTAKE-JOURNEY-MAP.html:21 | 2026-10-31 | agent | Authority: ADR-0101, docs/DONORS.md, PLAN.html, SELECTION-INTERACTION-SPEC.html; P0 = built now, P1+ later | contract |
| INTAKE-JOURNEY-MAP.html:25-27 | 2026-10-31 | agent | Persona: sole operator; job = raw export into context as normalized, named, viewable messages "without losing or altering the original"; trust test "does it look and behave like the real donor? Is every number real? Can he see where each record came from?" | requirement |
| INTAKE-JOURNEY-MAP.html:32-37 | 2026-10-31 | agent | Entry points: Sources sidebar, Source Package card Open, deep link `/workspace?container=…\|package=…`, Activity/Workflow run, search hit "show in original"; reload resumes from stored `workflow_id` (nothing re-posted) | contract |
| INTAKE-JOURNEY-MAP.html:46 | 2026-10-31 | agent | Mark container submits with idempotency key; B2 versions pinned; "nothing moved" | requirement |
| INTAKE-JOURNEY-MAP.html:47 | 2026-10-31 | agent | Manifest writing blocked until B2 write credential exists (E3) | open-decision |
| INTAKE-JOURNEY-MAP.html:49 | 2026-10-31 | agent | "Device holder, party and timezone are not asked here; they are resolved downstream." | requirement |
| INTAKE-JOURNEY-MAP.html:50 | 2026-10-31 | agent | "No format picker; the orchestrator routes." Member rows show detected format, route (SBV stream / DuckDB template), step, live counts | requirement |
| INTAKE-JOURNEY-MAP.html:52 | 2026-10-31 | agent | P0 examine endpoint = existing reader with "Open exact original"; split pane P1+ | requirement |
| INTAKE-JOURNEY-MAP.html:53-55 | 2026-10-31 | agent | Extract view shows device holder (named person), device, platform, source party, timezone, acquisition; messages show named sender/recipients, communication party, `unresolved: <raw id>`; corrections are append-only overlay (who, when, why), originals untouched; duplicates across sources become linked occurrences of one origin | requirement |
| INTAKE-JOURNEY-MAP.html:56 | 2026-10-31 | agent | View: threaded bubbles, media grid, filters (person,date,platform,type,package), one search; "AI hits are labelled "context, not evidence"" | requirement |
| INTAKE-JOURNEY-MAP.html:62 | 2026-10-31 | agent | Empty state text: "No containers yet. Check a folder or archive in the tree and Mark container." | requirement |
| INTAKE-JOURNEY-MAP.html:64-66 | 2026-10-31 | agent | Power use: Shift+Space range checks; packages may overlap without copying; huge container: paged virtualised tree, no total count, "processing streams with no caps"; archive-only: container workflow streams extract, archive becomes immutable | requirement |
| INTAKE-JOURNEY-MAP.html:67 | 2026-10-31 | agent | Second-party source: device holder resolved by "the Oct 15 rule"; conflicts escalate; "The UI never shows "me" or "them"." | requirement |
| INTAKE-JOURNEY-MAP.html:68 | 2026-10-31 | agent | AI chat export: context layer, lands in AI conversation layer, searchable per turn, labelled context | requirement |
| INTAKE-JOURNEY-MAP.html:69 | 2026-10-31 | agent (cites AGENTS.md 2026-10-05) | "Dev operating mode is on: Mark and Process must fail before persistence with the blocker stated" | requirement |
| INTAKE-JOURNEY-MAP.html:70 | 2026-10-31 | owner (attributed) | "Mobile: Stopped (owner, 2026-10-28). Not designed. Narrow widths must not break, and no action is reachable by hover only." | ruling |
| INTAKE-JOURNEY-MAP.html:76-86 | 2026-10-31 | agent | Error paths E1-E11: E4 archive/extracted mismatch "Shown, never auto-fixed. Processing still allowed; mismatches recorded as context metadata"; E5 changed/vanished member "Flagged, never silently re-pinned. Re-marking is an explicit action (new revision)"; E7 no parser route "No picker. Recorded as context metadata; the source stays in context"; E8 "Process again (idempotent; finished members are not duplicated)"; E9 "Queued: no worker polling <queue>"; E10 resume from stored workflow_id, retries reuse request_key; E11 identity unresolved "Never guessed" | requirement |
| INTAKE-JOURNEY-MAP.html:91-102 | 2026-10-31 | agent | Friction mitigations F1-F6 (lead with "Mark saved"; inline "Mark <folder> as container"; per-member native counts e.g. SMS XML `count=`; P0 states "Normalized view: next phase", "No fake thread view"; holder shown first with rule; breadcrumbs, remembered prefix, scoped search) | requirement |
| INTAKE-JOURNEY-MAP.html:115-119 | 2026-10-31 | agent | G1: PLAN.html contradicts ADR-0101 §10 ("Override the format if detection is wrong", "Add a source-type selector"); "Recommend striking both lines" | open-decision |
| INTAKE-JOURNEY-MAP.html:120-123 | 2026-10-31 | agent (proposal) | G2 default: Dev-mode mutation response `409 {"blocker":"dev_mode_canonical_mutation", "detail": …}` rendered `role=alert` | contract |
| INTAKE-JOURNEY-MAP.html:124-127 | 2026-10-31 | agent (proposal) | G3 default: BFF adds `pollers: n` from Temporal DescribeTaskQueue to workflow/process status; UI shows "No worker polling <queue>" when 0 | contract |
| INTAKE-JOURNEY-MAP.html:128 | 2026-10-31 | agent (proposal) | G4: add optional `native_count?` per member in process response | contract |
| INTAKE-JOURNEY-MAP.html:129 | 2026-10-31 | agent | G5 owner action: B2 write credential for manifests | open-decision |

## intake-to-view-20261031/PLAN.html
| file:line | date | who | quote | kind |
|---|---|---|---|---|
| PLAN.html:28 | 2026-10-31 | agent | "Read-only mapping; nothing below is built yet. Mark it up; building starts when you say so." | requirement |
| PLAN.html:42 | 2026-10-30/31 | owner (anti-knockoff rule, owner 2026-10-30) | "Prefer PART: transplant the donor's real code with an UPSTREAM.json pin. If a UI must be rebuilt, the donor's source is the spec: a capability checklist from that source, plus a side-by-side review against the real donor before acceptance. Never ship a reduced imitation under the donor's name." | ruling |
| PLAN.html:42 | 2026-10-31 | agent | Definitions in `docs/decisions/2026-10-30-adr-0101-containers-packages-conversations.md`; donors in `docs/DONORS.md` mandatory; donor plan of record Docstore `document:l1mydjz1b6oqysu7pwnp` / Engram `conv_ijQJ3txhfp5dMcu3t5Sov` | contract |
| PLAN.html:46-48 | 2026-10-31 | agent (proposal) | Screen: one unit workspace with stage rail Intake, Parse, Examine, Extract, Correct/Fill, Import, View; "charcoal and blue/slate theme from workspace.css, with no yellow, no light panels and no browser-default tables" | requirement |
| PLAN.html:56-57 | 2026-10-30/31 | owner (attributed) | Intake: Dremio PART transplant (`dremio/dremio-oss` Apache-2.0, `dac/ui`) behind adapter serving Dremio REST shapes from SurrealDB package catalog; "The Dremio engine is not run (owner, 2026-10-30)"; "Not Xplorer: that is a separate AI-assisted file-management project (owner, 2026-10-31)"; "Datasets are composed from packages, never created name-first." | ruling |
| PLAN.html:56 | 2026-10-31 | agent | Mark container/package pins exact B2 versions, writes manifest, "nothing is copied" (ADR-0101) | contract |
| PLAN.html:59 | 2026-10-31 | agent | Build: pin dremio-oss in UPSTREAM.json; Go `ContainerWorkflow`, manifest writer, archive inventory; "The source type is detected per member, not selected (ADR-0101 §10)" | requirement |
| PLAN.html:62 | 2026-10-31 | agent | Parse: "no format choice for the owner (ADR-0101 §10). A member with no route is shown as "No route for <format>" and stays in context." | requirement |
| PLAN.html:64-65 | 2026-10-31 | agent | Open up format list (sms_xml, Messenger, iMessage, CSV/NDJSON, HTML/text); dry-run preview route; route SMS through SBV streaming (D1) | requirement |
| PLAN.html:68 | 2026-10-31 | agent | Examine: split pane, click row scrolls/highlights original; add char/byte position per row; SMS uses SBV raw locator | requirement |
| PLAN.html:74,77 | 2026-10-31 | agent | Extract: unresolved items listed `unresolved: <raw id>` "never guessed (ADR-0101 §7-9)"; native sent/received converted using device holder | requirement |
| PLAN.html:80-83 | 2026-10-31 | agent | Correct/Fill: person per number, device holder, source/communication party, device timezone and clock ("conflicts are escalated, otherwise inferred"), missing dates; "Every edit is append-only with who, when and why. Originals are never changed."; add correction-layer tables in SurrealDB (participant map, time, thread, metadata) | requirement |
| PLAN.html:86 | 2026-10-31 | agent | Import: human conversation layer - same message in two sources = "two linked occurrences of one origin, never merged"; "a single source's thread is not a conversation"; AI conversation layer normalized once per conversation, "no per-turn relational rows", created works and topic chunks (scan/tag -> split -> Chonkie); every record traces to package, member, native record | requirement |
| PLAN.html:89 | 2026-10-31 | agent | New step after verify in `ProcessUnitWorkflow`; "Re-running it is safe and gives the same result." | requirement |
| PLAN.html:92 | 2026-10-31 | agent | View: one search across SMS, Messenger, AI messages, whole chats, created works, chunks; "Source type is a label and a filter, never an exclusion. AI hits are labelled "context, not evidence"."; every hit opens at that message with "show in original" | requirement |
| PLAN.html:105 | 2026-10-31 | agent | RAGFlow Chunks PART (preview, chunk list/editing, retrieval testing, parse config) plus turbopuffer-gui and Weavit UI chunk/vector viewing | requirement |
| PLAN.html:107 | 2026-10-30 | owner (attributed) | Timeline: "Timesketch option B (owner, 2026-10-30): a React vis-timeline over SurrealDB, with the fork's analyzers run as Activities through a SurrealDataStore adapter. No OpenSearch." | ruling |
| PLAN.html:108 | 2026-10-31 | agent | Claims/Graph: model extraction plus Synapse/Brain "later phase, after the context-first path works" | open-decision |
| PLAN.html:114 | 2026-10-31 | owner (owner GO, 2026-10-31) | P0 scope: dark theme incl. embedded dataset panels; ContainerWorkflow, manifests next to files, archive inventory; Dremio transplant with Mark container/package; auto per-member format detection+routing (SBV streaming for SMS, DuckDB templates), "streaming with no caps"; "no owner-facing format or source-type choice (ADR-0101 §10)" | ruling |
| PLAN.html:115-120 | 2026-10-31 | agent (proposal) | Phases P1 dry-run+split pane; P2 normalized SurrealDB schema+projection; P3 Extract view+Correct/Fill; P4 SBV threaded viewer+one search; P5 real Metadata/Provenance, Chunks re-pointed; P6 Timeline then model extraction | requirement |
| PLAN.html:122 | 2026-10-31 | agent | "Each phase ships, gets deployed and gets clicked through by you before the next one starts. I'll check every phase in a real browser against the deployed app" | requirement |
| PLAN.html:126 | 2026-10-31 | agent (cites ADR-0101 §10) | D1 SMS parser: streaming SBV | ruling (ADR) |
| PLAN.html:128 | 2026-10-30/31 | owner | D2 Dremio PART transplant "(owner, 2026-10-30), not Xplorer (owner, 2026-10-31)" | ruling |
| PLAN.html:129 | 2026-10-31 | agent (ADR-0101 §10) | D3: "no arbitrary caps, and files stream." | ruling (ADR) |
| PLAN.html:130 | 2026-10-30 | owner | D4: "all data, identities included, goes in SurrealDB. PostgreSQL holds catalog metadata, membership, receipts and status only." (NB partly superseded by SIMPLIFY-CUT-SHEET data boundary 2026-10-31: catalogs move to PostgreSQL) | ruling |
| PLAN.html:131 | 2026-10-27 | agent (cites 10-27 plan) | D5: SurrealDB `intake` namespace for normalized records and corrections, `analysis` for model output; "exactly these two namespaces" | contract |
| PLAN.html:132 | 2026-10-31 | agent (ADR-0101 §9) | D6: "keep each device's timezone and clock per package. Conflicts are escalated; otherwise values are inferred. No blanket default." | ruling (ADR) |
| PLAN.html:137-141 | 2026-10-31 | agent | Out of scope: "Evidence promotion: it stays a separate step you take yourself. Nothing here promotes anything."; PDF/image/geodata intake; Xplorer; re-enabling old PostgreSQL placement lane; 81 old Probata pytest failures in own PR "as you decided" | requirement |
