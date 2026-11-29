### SOURCE-MAP.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "Inspected against canonical main f21befb99c9eeccd8134066c1c609d6ab7ccb32b ... Recheck paths and drift before implementation. Runtime health was not inferred from these files." | source-map | n |
| 2 | 5-24 | 2026-11-04 | agent | Reuse/change table of existing seams (propria_containerkit models.py, detectors/ai_chat.py, grouping.py, catalog.py, reassembly.py, engine.py, api.py, server/studio/mount.py, studio-client.ts, intake-mode.tsx, catalog-mode.tsx, chatgpt_official.py parser wrappers, engine/placement/workflow.go OrdinarySourcePlacementWorkflow, ADR-0101 amendment). Key: "name-only matches remain candidates"; "/api/reassemble and /api/reassemble/ai-chat directly instantiate si readers; bounded call-site change required"; "Avoid a new relay/service." | code-map | partly Unity/si |
| 3 | 26 | 2026-11-04 | agent | "modules/Consignatio/chat-rag-surreal ... is historical integration material, not a deployment prerequisite or proof of ingest. Do not silently merge that runtime while publishing this kit." | chat-rag-surreal | n |

### SPLIT.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "No new standalone application is proposed." | scope | n |
| 2 | 11 | 2026-11-04 | agent | "No new database selection screen or owner-facing parser-selection form. Preserve the Unity web UI as a catalog administration interface if installed; it does not replace the Workbench export flow." | frontend | y: Unity UI |
| 3 | 13 | 2026-11-04 | agent | "The synthetic JSON is an explicit contract example, not a fake backend or production fallback. Follow the repository's no-mock live acceptance rule." | no-mocks | n |
| 4 | 17-20 | 2026-11-04 | agent | Synchronization points P0 / B1-F0 / B3-F1 / B4-F2 | sequencing | n |

### STACK.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7 | 2026-11-04 | owner (per doc: "Owner-selected replacement for si source catalog authority") | "Source catalog: Unity Catalog OSS ... cutover remains future work." | stack | y: Unity, si |
| 2 | 8 | 2026-11-04 | agent | "Original storage: Existing B2 objects exposed through external volumes. Preserve versions and exact locators; use separate non-overlapping table storage." | stack, b2 | partly Unity |
| 3 | 9 | 2026-11-04 | agent | "DuckDB 2.0 candidate ... Root instructions specify 2.0, but ContainerStudio analytics dependencies still specify duckdb>=1.2,<2." | stack, duckdb | n |
| 4 | 10 | 2026-11-04 | agent | "Versioned Delta tables registered in Unity. Prefer catalog-managed tables after real provider verification; externally registered Delta ... is the fallback, not an untested claim." | stack | y: Unity/Delta |
| 5 | 12 | 2026-11-04 | agent | "Parsing: Existing Probata server/tools/parsers/ai_chat. Audit fidelity and streaming; do not replace native parsing with an LLM." | stack, parsing | n |
| 6 | 14 | 2026-11-04 | agent | "Existing Go engine + Temporal. Checked go.mod declares Go 1.26.6 and Temporal SDK 1.48.0. These are source pins, not verified deployed versions." | stack | n |
| 7 | 16 | 2026-11-04 | agent | "UI: Existing React/TypeScript Workbench ... and the nine-card unit workspace. No standalone replacement UI." | stack | n (nine-card superseded by 12-card kit) |
| 8 | 17 | 2026-11-04 | agent | "Deployment: Existing Coolify VPS resources. Deploy from main only when runtime work is authorized. No desktop service installation." | stack, deploy | n |
| 9 | 25 | 2026-11-04 | agent | "No new memory framework is required for the first ingest. INITE Brain, Cognee, Semantica, and agent-state memory are later consumers or analyses, not prerequisites." | exclusions | n |
| 10 | 26 | 2026-11-04 | agent | "retained chat-rag-surreal scaffold ... declares langchain-surrealdb with surrealdb~=1.0.8, while Container Studio pins the embedded SDK at 3.0.0b10. Do not combine those environments blindly." | dependency | n |
| 11 | 27 | 2026-11-04 | agent | "Embedding provider/dimensions remain deferred. Exact message retrieval, source links, and full-text behavior must work without embeddings." | embeddings | n |
| 12 | 28 | 2026-11-04 | agent | "DuckDB is the query/transform engine. A worker-local .duckdb file is not the durable shared catalog authority." | stack, duckdb | n |
| 13 | 29 | 2026-11-04 | agent | "No Spark deployment is assumed for the first slice." | stack | n |

### TASKS.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "No deployment, corpus ingestion, catalog cutover, or physical relocation in this task." (task list for the scaffold deliverable; items checked complete) | scope, status | n |

### TOOL-CATALOG.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "This is a handoff dependency inventory, not a generated runtime API registry. Actual tool/Activity catalogs continue to be generated from docstrings under repository rules." | tool-catalog, docstrings | n |
| 2 | 20 | 2026-11-04 | agent | "Do not put secrets in this kit, workflow inputs, fixtures, command history, receipts, or Git. The deployment contract requires VPS/Coolify; the local machine is for development and bounded checks. Respect existing E: cache/temp routing." | secrets, deploy | n |
| 3 | 7-18 | 2026-11-04 | agent | Dependency inventory: B2 source reads; Unity Catalog OSS metadata; DuckDB + Unity/Delta extensions; Delta writer ("single writer and publication receipts"); Go/Temporal; PostgreSQL process journal ("no second canonical message store"); Surreal; Workbench/Platform API; Coolify; LiteLLM deferred; Docstore related-update query; Prompt Perfect not exposed | inventory | partly Unity/Delta |

### VERIFICATION.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5 | 2026-11-04 | agent | "The validation scope is local build-kit integrity and actual detector reuse on synthetic files. It is not production ingest, real storage compatibility, parser completeness, or runtime acceptance." | acceptance-limits | n |
| 2 | 11-16 | 2026-11-04 | agent | Checks: validate_kit.py (24 md, 8 py, 3 json, 1 toml, 37 links); preview_existing_detector.py read 3 synthetic files, emitted 2 conversation packages with json:/[0] and json:/[1]; unresolved output ai_work_product_not_transcript; TS --noEmit --strict; gofmt | receipt | n |
| 3 | 22-24 | 2026-11-04 | agent | "The 41-file kit was copied into ... docs/planning/unity-duckdb-surreal-buildkit-20261104 ... Every copied file matched its authoring SHA-256. ... No remote push, Coolify deployment, or hosted Docstore indexing is claimed." | receipt | n |
| 4 | 30 | 2026-11-04 | agent | "Do not convert these unchecked runtime phases into completed work because the scaffold exists." | acceptance | n |

### WALKTHROUGH.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "All names, content, IDs and counts in this example are synthetic. ... The full scattered archive/duplicate/placement scenario below is the future acceptance specification, not a claim it has already run." | acceptance-scenario | n |
| 2 | 21 | 2026-11-04 | agent | "Discovery in place ... persist every occurrence with original locator, storage version/observation and checksum status. Register appropriate existing source roots as external volumes; put detailed file records in Unity-registered inventory tables. Do not rename or move anything during discovery. No checksum prerequisite blocks initial context." | acceptance, discovery | partly Unity |
| 3 | 27 | 2026-11-04 | agent | "Preserve the whole JSON and ZIP. The current detector emits record pointers rather than splitting JSON files." | detector | n |
| 4 | 33 | 2026-11-04 | agent | "Hash verification proves identical JSON/note bytes; native-reference matching establishes which message uses the note. Names alone remain candidates. Missing.txt is recorded as missing with searched scope, not invented or dropped." | attachments | n |
| 5 | 39-41 | 2026-11-04 | agent | "preserve all five message nodes including the alternate branch ... A four-message output that silently dropped the alternate branch fails acceptance." | acceptance | n |
| 6 | 45-47 | 2026-11-04 | agent | "Semantic domains may overlap without splitting the original container. ... AI-generated statements remain attributed context rather than established facts/evidence." | surreal, ai-chats | n |
| 7 | 51-63 | 2026-11-04 | agent | Container home layout: casevault/containers/ai-chats/chatgpt/<container-folder>/ {compressed/chatgpt-export.zip; uncompressed/conversations.json, chat.html, note.txt; .propria/container.yaml, manifest.json, inventory.parquet, verification.json, transfer-receipt.json, packages/<package-id>/} | path-layout | n |
| 8 | 65 | 2026-11-04 | agent | "Each duplicate occurrence gets an explicit destination/retention disposition. ... The table-storage root is outside this source volume. A graph association is not a physical destination." | placement | n |
| 9 | 69-71 | 2026-11-04 | agent | "Existing paths remain recorded. Stable IDs and source navigation survive. Source retirement/quarantine is explicitly separate; no deletion behavior is supplied here. ... Placement is not evidence promotion and does not manufacture completeness." | placement | n |
| 10 | 75 | 2026-11-04 | agent | "Interrupt after normalized-table commit, during Surreal projection, and after destination copy. ... Change a source version after planning and require a stale-plan result. Seed a different-byte destination collision and require preservation of both existing source and destination." | failure-exercises | n |

### scaffold/MAP.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-04 | agent | "All production-facing functions here are inert stubs. ... do not install this kit as another runtime." | scaffold | n |
| 2 | 5-15 | 2026-11-04 | agent | Destination map: contracts.py -> server/intake/catalog_ingest/contracts.py; catalog.py -> ContainerStudio/.../catalog_unity.py; normalization.py -> server/intake/catalog_ingest/{normalization,publication}.py; projection.py; placement.py -> placement_plan.py; temporal/workflow.go -> modules/Probata/probata/modules/engine/catalogingest/workflow.go; frontend contracts.ts/client.ts -> src/lib/catalog-ingest-client.ts | destinations | partly Unity |
| 3 | 17 | 2026-11-04 | agent | "Deployment compose files are deliberately absent: actual existing Coolify resource and worker composition must be verified in P0 rather than invented here." | scaffold | n |

### scaffold/backend/AGENTS.md and scaffold/frontend/AGENTS.md (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | backend 9 | 2026-11-04 | agent | "No evidence processing, new global context gate, silent dependency downgrade, permanent deletion, or host lifecycle action." | rules | n |
| 2 | backend 10 | 2026-11-04 | agent | "New APIs/Activities/workflows need docstrings/comments describing inputs, outputs, side effects, and selection purpose." | docstrings | n |
| 3 | backend 11 | 2026-11-04 | agent | "E: is the development/cache/temp location. No silent C: dependency cache fallback." | environment | n |
| 4 | frontend 6-10 | 2026-11-04 | agent | "Show run, projection, and placement state separately; never fabricate a success state. ... no file move is a side effect of browsing. ... Do not add a new database/graph service, token layer, standalone app, or parser-selection form." | rules | n |

### contracts/run-status.schema.json (2026-11-04) - contract, "Proposed RunStatus v0.1"

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7 | 2026-11-04 | agent | Required: contract_version, run_id, state, stage, source_scope, membership_revision, batch_id, projection_state, placement_state, counts, findings_count, updated_at, error; additionalProperties false | contract | n |
| 2 | 10-17 | 2026-11-04 | agent | Enums: contract_version const "0.1"; state queued/running/completed/failed; stage discovery/normalization/projection/readback; projection_state pending/running/completed/failed; placement_state unplanned/planned/running/verified/failed; source_scope {root_id, subpath} | contract, enums | n |
| 3 | 18-28 | 2026-11-04 | agent | counts object: source_occurrences, conversation_packages, logical_messages, message_occurrences (integers >= 0) | contract | n |
| 4 | 30-41 | 2026-11-04 | agent | error object or null: code, message, retryable, stage, run_id, source_occurrence_id, expected_revision, observed_revision | contract | n |

### scaffold/temporal/workflow.go and scaffold/backend/src/propria_catalog_ingest/contracts.py (2026-11-04)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | workflow.go 10-31 | 2026-11-04 | agent | Inert Temporal stub: RunRef{RunID, MembershipRevision}, Completion{BatchID, ProjectionReceiptRef}; "Inputs: durable run/membership refs. Outputs: verified completion refs. Effects: none in this scaffold"; returns error "scaffold only: catalog ingest Activities are not registered" | scaffold | n |
| 2 | contracts.py 6-39 | 2026-11-04 | agent | Reference dataclasses: SourceScope(root_id, subpath, provider="auto"), BatchRef(batch_id, container_id, membership_revision, manifest_ref), ProjectionReceiptRef(batch_id, receipt_ref), PlacementPlanRef(plan_id, plan_revision, container_id, membership_revision); "never a credential or arbitrary server path" | scaffold, contract | n |

## Files with no normative content

(none; every .md file contained at least one normative or acceptance item)

## Artifacts, no requirements

- examples/run-status.json (synthetic RunStatus example, run_id "synthetic-example-not-a-live-run")
- examples/native-export/conversations.json
- examples/native-export/note.txt
- examples/native-export/unrelated-invoice.txt
- scaffold/backend/preview_existing_detector.py
- scaffold/backend/pyproject.toml
- scaffold/backend/src/propria_catalog_ingest/__init__.py
- scaffold/backend/src/propria_catalog_ingest/catalog.py
- scaffold/backend/src/propria_catalog_ingest/normalization.py
- scaffold/backend/src/propria_catalog_ingest/placement.py
- scaffold/backend/src/propria_catalog_ingest/projection.py
- scaffold/frontend/client.ts
- scaffold/frontend/contracts.ts
- scripts/validate_kit.py

## Not read / partially read

- The 14 artifact files listed above were classified from SOURCE-MAP.md, scaffold/MAP.md, VERIFICATION.md and the sizes/paths only; not opened individually (scaffold stubs are described as inert; examples are described as synthetic). contracts.py, workflow.go, contracts/run-status.schema.json and examples/run-status.json were opened and are extracted above.
- All 41 .md files were read in full (MEMBERSHIP-API-CONTRACT, COORDINATION-ACCEPTANCE and SOURCES-WORKFLOW-PLAN in parts).
- Rows quoting long tables abbreviate with "..." where lines were elided; line numbers point to where the quote starts.
