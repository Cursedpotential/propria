# Propria codebase analysis

Snapshot: November 4, 2026, America/New_York. GitHub `Cursedpotential/propria` and local `main` both pointed to [cac7ee3eeb458a7f770190e8f3afc25f85a31ab1](https://github.com/Cursedpotential/propria/commit/cac7ee3eeb458a7f770190e8f3afc25f85a31ab1) at inspection. The source map uses committed files. The runtime section records direct HTTP responses. Existing unpublished AI changes are discussed separately.

## What the code and live services show

- **The main Workbench now has the intended nine-card desktop shell in source.** The Source Package card has native Intake and Dremio-derived Catalog views. The Viewer and Chunks have reader paths, and Activity uses the process progress component. Metadata, Provenance, Timeline, Claims, and Graph still reach the generic empty-state branch in the workspace page. Review and Export are disabled there. The desktop workflow is therefore only partly assembled.
- **The combined Platform API responds, but its embedded intake is down.** The hosted Workbench returned 200 for `/health`, 503 for `/api/studio/api/health`, and 200 with both feeds down for `/api/live/status`. The last commit adds the mounts and password-file settings that address the reported omissions. The hosted responses still exhibit the failure and the exact deployed SHA could not be independently retrieved.
- **Standalone Container Studio is connected and reports SurrealDB 3.3.4.** Its health and OpenAPI endpoints responded directly. The live contract includes reassembly, package tree and preview, triage, staging and Accept. It does not expose the local manual AI route. Preserve this working inspection surface while fixing the combined app.
- **There is a real sequencing mismatch for the requested AI run.** The current Accept workflow writes platform catalog rows and then marks the Superindex. The owner asked to journal the intended unit and destination in PostgreSQL, process, verify the move of the entire container into its canonical B2 home, and publish to the SurrealDB platform catalog afterward. A live C4 Accept alone cannot prove that sequence.

## Repository and stack

This is a private case-context platform with a React/Vite/TypeScript Workbench, a FastAPI HTTP boundary, Go Temporal workflows, Python processing Activities, and several adjacent products. The Git snapshot contains about 21,200 tracked paths, including imported forks, vendored dependencies, test fixtures and historical records. The active application is much smaller. There is no root build manifest.

| Area | Ownership and starting points |
|---|---|
| [Probata](modules/Probata/probata/) | Main case application. `server/api/main.py` composes the Platform API, Studio and Workbench. `modules/workbench/api/app/assembly.py` mounts the web API and SPA. `modules/workbench/web` holds React screens and donor ports. |
| [Go engine](modules/Probata/probata/modules/engine/) | Workflow orchestration, Activities and service contracts. `cmd/proffer-worker/main.go`, `profferworker/worker.go`, `temporal/cmd/starter/main.go` and `superindex/` are the useful entry points. The Go module pins 1.26.6. |
| [Intake](modules/Consignatio/Intake/) | Intake desktop lineage and Python `backend/src/casebible_index`. Context stores, source readers, routing, extraction, projection and Python Temporal Activities live here. The separate Xplorer fork is the filesystem organizer, outside the Workbench intake-picker path. |
| [Container Studio](modules/Consignatio/ContainerStudio/) | Shared Python kit and a React/TanStack desktop front end. Standalone and embedded deployments reuse the kit. `api.py` defines its HTTP interface, `engine.py` and `grouping.py` find export boundaries, `detectors/` identifies packages, and `workspace.py` holds working scan/triage/outbox state. |
| [Consignatio Case Bible](modules/Consignatio/casebible/) | Vault catalog, source-placement SQL, object/version lineage and lake utilities. Contains historical layers as well as active tooling. `si` is a separate pre-intake catalog. |
| [Advocatio](modules/Legal-desktop/) | Legal workdesk, private working material and versioned legal source consumption. Python API, separate web build, SQL, deploy configuration and tests. |
| [Vestigia](modules/vestigia-geodata_processor/) | Geodata processing and review, including the nested Vestigia app, database migrations, ops and visit analysis. Do not equate a location assertion with a person's proven location. |
| [Family Court Workbench](modules/family-court/workbench/) | Separate Vite/Tauri surface, a sidecar and a toolkit/reference UI. See its README and architecture docs before reusing pieces. |
| [Tool runner](modules/tool-runner/) | `app.py`, `domains.py` and registries expose operations and discovery. ContextForge handles MCP federation. Docstore and development search remain separate from case data. |
| [Deployment and validation](modules/Probata/probata/deploy/) | Compose files, Docker image inputs and service routing. Root `.github/workflows/` includes Workbench, Probata, Docstore helper, domain runner and knowledge reconciler checks. |

Python is managed per module with uv and lockfiles. Probata and Advocatio target Python 3.12 or later. Intake targets 3.11 or later. Workbench CI uses Node 22, TypeScript, ESLint, Vite and Storybook. React Query owns request caching and refresh in the workspace. The project uses pytest, Go tests, Vitest, Node smoke tests and direct live checks. The separate DuckDB server is the intended extraction runtime. The latest owner contract and `server/core/llm.py` point platform model calls to the OpenAI-compatible LiteLLM proxy. Portkey references in older pivot documents describe the earlier direction.

## Desktop data flow

```mermaid
flowchart LR
  U["Desktop Workbench"] -->|"Same-origin routes"| API["Probata Platform API"]
  API --> CS["Embedded Container Studio kit"]
  CS --> SI["Superindex si · PostgreSQL"]
  CS --> VB["Vault discovery / B2 originals"]
  CS --> CSDB["Studio working state · SurrealDB"]
  API -->|"Start and check workflow"| T["Go / Temporal"]
  T --> W["Python Activities and SBV"]
  W --> D["DuckDB extraction"]
  W --> S["SurrealDB intake/context"]
  W --> A["SurrealDB analysis"]
  W --> F["SurrealFS derived files"]
  API -->|"Current compatibility routes"| I["Intake / Superindex runtime"]
  I --> S
  I --> F
  T --> J["PostgreSQL process journals"]
```

The diagram shows source boundaries, including remaining compatibility calls. It does not assert that every connection passed a live check.

1. **Discover and preview.** Start from `app/unit-workspace/page.tsx`, then `components/studio/intake-mode.tsx` or `components/catalog/catalog-mode.tsx`. `lib/studio-client.ts` reaches the mounted kit. The kit uses configured scan roots and can read the Superindex to avoid recursively listing remote storage. Package APIs provide member trees, previews, bytes and manifests. A container is the whole export. A package is the processing unit and can select a record range within a shared file. Membership can overlap while retaining one original.
2. **Stage and accept.** `server/studio/__init__.py` registers the Studio mount and event feed before the SPA. `server/studio/accept.py` validates `container-studio.unit/v1`, a deterministic bundle digest and outbox ID. It stages a `context_container_import` record in `intake/context` and starts or reuses `ContainerAcceptWorkflow`. The Go workflow calls the catalog-write Activity and then the PostgreSQL `si_intake_mark` Activity. Its receipt acknowledges the Studio outbox. This sequence is separate from canonical move verification and full package processing.
3. **Process and reopen.** Intake `investigation/package_process.py` selects the parser route and exposes start/progress. `duckdb_context.py` handles extraction, `sbv_context.py` handles source-bound message publication, and `context_reader.py` reads the generation, native records and original locators. `container_catalog.py` and `unit_catalog.py` hold catalog operations. SurrealFS integration is split across `projections/surrealfs_*`, `surrealfs_activity.py`, `surrealfs_api.py` and the WebDAV adapter. A release check must tie the exact source version and processing generation to the reopened reader and derived files. A workspace database connection alone does not show this.
4. **Investigate and produce.** Intake carries Synapse projection and readback code, Brain and Taro adapters, and bounded Temporal integration. Workbench and Advocatio still need a demonstrated selected-source investigation and adoption/edit journey. Keep claims distinct from support and keep conversation provenance through legal adoption.

## Data ownership and invariants

| Layer | Governing behavior |
|---|---|
| B2 originals | Preserve exact versions, bytes, archive entries, uncompressed files and sidecars. For owner-directed moves, verify the complete copy before source removal. Keep each container together in its canonical home. |
| Superindex `si` | PostgreSQL `casebible` on the existing Case Bible database. It tracks copies across storage before and after intake. The current Workbench Catalog refers to the separate platform catalog. |
| Studio working state | Hosted `container_studio/workspace` for scan observations, grouping, triage and the outbox. A detected or staged package does not prove successful platform processing. |
| Platform data | `intake/context` for the current catalog and normalized records, with governed analysis in SurrealDB. Carry unit, source version, processing generation and original locator. Stay within `intake-probata-rebuild-20261029`. Historical processing output is reference. |
| Derived files | SurrealFS for persistent files and workspace artifacts. Parquet in B2 is a published inventory/snapshot for DuckDB and recovery. |
| Process history | PostgreSQL journals runs, statuses and move or verification receipts. Temporal histories provide orchestration and retry state. |
| Evidence | Only explicitly promoted primary material can enter the separate evidence phase. All AI conversations remain context. Individual turns are searchable and must reopen inside the complete conversation at their native locators. |

Keep source ownership and communication-party labels independent. A device's sent/received flags are relative to its holder. Record repeated occurrences separately, retain exact timestamps and their interpretation, and use the one approved matter. Do not infer an alternate identity or carry Dev/Live mode into new code. See [ADR-0101](docs/decisions/2026-10-30-adr-0101-containers-packages-conversations.md) and its November 4 amendment.

## HTTP, identity and deployment

| Route family | Inputs, outputs and identity |
|---|---|
| `GET /health` | Liveness only. Does not query Studio, catalogs or workers. |
| `/v1/*` | Internal platform routes use the private tailnet boundary. `POST /v1/units/import` accepts the bundle, digest, idempotency key and caller subject, returning submitted or accepted with workflow identity and receipt as available. Evidence search returns 501 by design. |
| `/api/studio/api/*` | Embedded kit. GET routes include scan roots, tree, containers, packages, member preview/raw and manifest. POST routes include scan/reassembly, triage, stage and Accept. Standalone kit serves the inner paths directly. |
| `GET /api/live`, `GET /api/live/status` | Event stream and source-status readout. Inspect both source states, then observe a real update through the client. |
| `/api/unit-catalog`, `/api/context-reader/*`, intake package routes | Current Workbench API entry points for selected packages, source versions, generations and process status. Assembly plus the runtime route files determine the public prefix and compatibility behavior. |
| Intake `/workspaces/units/{unit_id}/revisions/{revision}` and WebDAV | JSON revision GET/POST and derived file operations in the Intake runtime. Verify both caller identity and exact unit/revision scope before treating them as the desktop workspace path. |

The Workbench boundary uses Authentik or Tailscale identity on its established doors. Review header provenance through the actual proxy and private ingress before widening any route. Internal Propria calls use the tailnet and the owner has ruled out adding service-to-service tokens. Database passwords and external-provider credentials still belong in mounted files or governed deployment configuration.

`deploy/exec.yaml` builds the combined image from `main`, with the Container Studio kit as a named build context. It serves `server.api.main:app` and the baked Workbench web assets. The hosted environment needs the existing vault mount, the `CS_DB_*` settings, the scan-root and Superindex prefix/connection configuration, the `PROPRIA_CONTEXT_SURREAL_*` settings, `TEMPORAL_ADDRESS`, the registered workflow and Activity queues, and the approved matter identity. Read the owning compose and settings classes for file-based inputs and supported defaults. No secret values are included here.

### Direct runtime readback

| Check | Result |
|---|---|
| Workbench `/health` | HTTP 200, `status=ok`. |
| Workbench `/api/studio/api/health` | HTTP 503, hosted username/password must be supplied together. |
| Workbench `/api/live/status` | HTTP 200, `studio=down` and `catalog=down`. Both report configuration issues. |
| Standalone Studio `/api/health` | HTTP 200, Studio 0.3.2a1, hosted SurrealDB 3.3.4, Python SDK 3.0.0-beta.10. |
| Standalone Studio `/openapi.json` | Published route list contains `/api/reassemble` and `/api/platform/accept/{container_id}`. It lacks `/api/reassemble/ai-chat`. |
| Coolify deployment lookup | The connector returned HTTP 401. Running image/commit attribution was unavailable from that connector. |

## Implementation priorities and acceptance checks

1. **Close the embedded Studio configuration gap.** Verify that the running Platform API contains the mounts from `cac7ee3ee` and can read its password files and the vault. Check scan roots and one bounded catalog query in addition to health. The one-backend source still contains compatibility routes. Retire only after the replacement passes readback.
2. **Make one AI intake obey the owner's sequence.** The existing detector in `detectors/ai_chat.py` is unregistered. The local manual route and `manual_ai.py` only accept native ChatGPT conversation-array JSON. They cannot process the 13 Markdown files from the stopped run. Verify available original formats and exact catalog versions first. Reuse the matching native or Markdown parser, preserve complete branches/tools/attachments where available in the original format, and report fidelity limits for a rendered export. Verify journal → processing → canonical B2 transfer receipt → catalog publication. The current catalog-first C4 path needs reconciliation before applying it to the private files. Keep unchanged source occurrences and make retries idempotent.
3. **Prove normalization and SurrealFS together.** Use one supported input to confirm source version/occurrence, generation, native and normalized rows, retained attachments or created works, search, exact original return and reopen after reload. Verify the worker's current queue and use existing infrastructure. Source code already implements substantial portions of both layers. No end-to-end desktop run was performed for this report.
4. **Close the donor and desktop seams.** `docs/DONORS.md` records Synapse projection and Brain deployment, with Brain search timeouts. Code contains a Taro adapter. Test the same source-bound investigation through the app and confirm the production graph and model routes. Use the completed components to finish the full desktop workflow. Wire the remaining five dashboard surfaces and exercise package selection, expansion and return, processing, investigation, adoption and retry. The shell alone is insufficient.
5. **Check failure behavior where it matters.** Accept currently performs a read-before-create for its import record and relies on a process-local waiter to acknowledge the outbox. Check concurrent submissions and a restart between completion and acknowledgement. Exercise a failed or interrupted copy before catalog publication. Measure memory use on real export sizes: the local manual JSON prototype holds parsed JSON and raw bytes in memory and applies a bounded catalog scan, so it does not establish streaming behavior.

## Development and verification

Run from the relevant module. Use `go test ./...` and `go vet ./...` in the Go engine, `npm run build` and `npm run smoke` in Workbench web, and `python -m pytest -q -o addopts="" tests` in Workbench API. Container Studio supports focused tests through its pinned SDK and embedded extra. Use existing authorized hosted services for live acceptance. No application build, deployment, data move, grant or write was performed for this analysis. The report distinguishes runtime readback from source and historical records.

Only committed and pushed files are available to a hosted GitHub reader. The hosted app also needs access to the private repository. A commit linked by SHA is reproducible. Propria application releases now build from `main`. Uncommitted changes, local assets, ignored originals and runtime data require their respective authorized access paths.

## Reading references

- [Donor decisions and source pins](docs/DONORS.md)
- [Container Studio plan](docs/planning/container-studio-20261104/PLAN.html)
- [Intake to view plan](docs/planning/intake-to-view-20261031/PLAN.html)
- [November 4 orchestration handoff](memory/HANDOVER-2026-11-04-propria-5c-to-local.md)
- [One backend source and deploy receipt](memory/STATE-BE-2026-11-04.md)
- [Studio mount receipt](memory/STATE-D9-2026-11-04.md)
- [Workbench dependency and build manifest](modules/Probata/probata/modules/workbench/web/package.json)

The active checkout also has unrelated recovered patches, untracked reader work, and five modified tracked files for a manual AI path. They were kept out of the committed-source inventory. Docstore related-update lookup succeeded. The hosted Memsearch connector returned 401. The structural index did not attest freshness, so source locations were verified against Git.

## Appendix: route declaration index

The entries below are static declaration sites from the active Platform API, Workbench API, Container Studio and Intake package at the pinned commit. Apply each router's prefixes and mounting rules before calling it. The list also contains compatibility routes and omits routes built dynamically. Use the live service's OpenAPI or a direct request for runtime verification.

### [propria_containerkit/api.py](modules/Consignatio/ContainerStudio/src/propria_containerkit/api.py#L276)

```python
@app.get("/api/health")  # L276
@app.get("/api/settings")  # L282
@app.get("/api/scan-roots")  # L289
@app.get("/api/tree")  # L294
@app.post("/api/scans")  # L312
@app.get("/api/superindex")  # L337
@app.post("/api/reassemble")  # L343
@app.get("/api/containers")  # L397
@app.get("/api/containers/{container_id}")  # L401
@app.get("/api/containers/{container_id}/view")  # L408
@app.get("/api/packages")  # L416
@app.get("/api/packages/{package_id}")  # L424
@app.get("/api/packages/{package_id}/tree")  # L437
@app.get("/api/packages/{package_id}/preview")  # L447
@app.get("/api/packages/{package_id}/raw")  # L465
@app.get("/api/packages/{package_id}/manifest")  # L490
@app.get("/api/packages/{package_id}/manifest.yaml")  # L499
@app.get("/api/containers/{container_id}/manifest")  # L509
@app.get("/api/containers/{container_id}/sidecars.zip")  # L516
@app.get("/api/roster")  # L542
@app.get("/api/findings")  # L546
@app.post("/api/triage")  # L550
@app.get("/api/units/{container_id}/bundle")  # L559
@app.post("/api/platform/stage/{container_id}")  # L566
@app.get("/api/platform/outbox")  # L573
@app.post("/api/platform/accept/{container_id}")  # L577
@app.get("/{path:path}")  # L611
@app.get("/")  # L617
```

### [context/api.py](modules/Consignatio/Intake/backend/src/casebible_index/context/api.py#L53)

```python
@router.post("/batches")  # L53
@router.get("/source")  # L62
@router.get("/sources")  # L76
@router.get("/generation")  # L96
@router.get("/records")  # L110
@router.post("/imports")  # L152
@router.get("/original")  # L167
```

### [datasets/api.py](modules/Consignatio/Intake/backend/src/casebible_index/datasets/api.py#L81)

```python
@router.get("/capabilities")  # L81
@router.get("")  # L157
@router.post("", status_code=201)  # L166
@router.get("/{dataset_id}")  # L176
@router.patch("/{dataset_id}")  # L185
@router.delete("/{dataset_id}")  # L195
@router.get("/{dataset_id}/documents")  # L207
@router.post("/{dataset_id}/documents", status_code=201)  # L218
@router.get("/{dataset_id}/documents/{document_id}")  # L236
@router.patch("/{dataset_id}/documents/{document_id}")  # L249
@router.get("/{dataset_id}/documents/{document_id}/original")  # L261
@router.delete("/{dataset_id}/documents/{document_id}")  # L318
@router.get("/{dataset_id}/chunks")  # L334
@router.post("/{dataset_id}/chunks", status_code=201)  # L351
@router.get("/{dataset_id}/chunks/{chunk_id}")  # L361
@router.patch("/{dataset_id}/chunks/{chunk_id}")  # L385
@router.delete("/{dataset_id}/chunks/{chunk_id}")  # L397
@router.get("/{dataset_id}/metadata")  # L414
@router.put("/{dataset_id}/metadata")  # L423
@router.post("/{dataset_id}/retrieval")  # L433
@router.get("/{dataset_id}/artifacts")  # L442
@router.post("/{dataset_id}/artifacts", status_code=201)  # L459
@router.get("/{dataset_id}/artifacts/{artifact_id}")  # L469
@router.get("/{dataset_id}/logs")  # L478
@router.post("/{dataset_id}/documents/{document_id}/process", status_code=202)  # L527
@router.post("/{dataset_id}/compile", status_code=202)  # L568
@router.get("/{dataset_id}/compilations/{workflow_id}")  # L599
@router.get("/{dataset_id}/documents/{document_id}/processing")  # L617
@router.post("/{dataset_id}/documents/{document_id}/cancel", status_code=202)  # L652
```

### [investigation/attachments.py](modules/Consignatio/Intake/backend/src/casebible_index/investigation/attachments.py#L114)

```python
@router.post("/begin")  # L114
@router.put("/{attachment_id}/chunks/{index}")  # L137
@router.post("/{attachment_id}/complete")  # L222
@router.get("/{attachment_id}")  # L255
@router.get("/{attachment_id}/content")  # L266
```

### [investigation/container_api.py](modules/Consignatio/Intake/backend/src/casebible_index/investigation/container_api.py#L79)

```python
@router.get("/roots")  # L79
@router.get("/tree")  # L126
@router.get("/search")  # L185
@router.post("", status_code=202)  # L284
@router.get("")  # L340
@router.get("/{container_id}")  # L376
@router.post("/{container_id}/packages", status_code=202)  # L432
@router.post("/{container_id}/packages/{package_id}/manifest")  # L504
@router.get("/{container_id}/workflow/{workflow_id}")  # L599
@router.post("/guard")  # L652
```

### [investigation/context_reader.py](modules/Consignatio/Intake/backend/src/casebible_index/investigation/context_reader.py#L233)

```python
@router.get("/source")  # L233
@router.get("/generation")  # L245
@router.get("/records")  # L257
@router.get("/original")  # L284
```

### [investigation/duckdb_api.py](modules/Consignatio/Intake/backend/src/casebible_index/investigation/duckdb_api.py#L42)

```python
@router.post("/read")  # L42
```

### [investigation/package_process.py](modules/Consignatio/Intake/backend/src/casebible_index/investigation/package_process.py#L290)

```python
@router.post("/{package_id}/process", status_code=202)  # L290
@router.get("/{package_id}/process/{workflow_id}")  # L333
```

### [investigation/sbv_context.py](modules/Consignatio/Intake/backend/src/casebible_index/investigation/sbv_context.py#L216)

```python
@router.post("/batches")  # L216
@router.post("/complete")  # L316
```

### [investigation/synapse_api.py](modules/Consignatio/Intake/backend/src/casebible_index/investigation/synapse_api.py#L49)

```python
@router.post("/project")  # L49
@router.post("/read")  # L90
```

### [investigation/unit_catalog.py](modules/Consignatio/Intake/backend/src/casebible_index/investigation/unit_catalog.py#L333)

```python
@router.post("/commands/register", status_code=202)  # L333
@router.get("/resolve-source")  # L418
@router.get("")  # L465
@router.get("/{unit_id}")  # L517
```

### [casebible_index/shared_placement.py](modules/Consignatio/Intake/backend/src/casebible_index/shared_placement.py#L64)

```python
@router.api_route("/{resource_path:path}", methods=["GET", "POST", "PATCH"])  # L64
```

### [casebible_index/surrealfs_api.py](modules/Consignatio/Intake/backend/src/casebible_index/surrealfs_api.py#L128)

```python
@router.api_route("/units/{unit_id}/revisions/{revision}", methods=["GET", "POST"])  # L128
```

### [casebible_index/surrealfs_webdav.py](modules/Consignatio/Intake/backend/src/casebible_index/surrealfs_webdav.py#L163)

```python
@router.api_route(PREFIX, methods=["OPTIONS", "PROPFIND", "GET", "HEAD", "PUT", "DELETE", "MOVE", "COPY", "MKCOL", "PROPPATCH", "LOCK", "UNLOCK"])  # L163
@router.api_route(PREFIX + "/{relative:path}", methods=["OPTIONS", "PROPFIND", "GET", "HEAD", "PUT", "DELETE", "MOVE", "COPY", "MKCOL", "PROPPATCH", "LOCK", "UNLOCK"])  # L164
```

### [runtime/analysis.py](modules/Probata/probata/modules/workbench/api/app/runtime/analysis.py#L23)

```python
@router.post("/walks", status_code=202)  # L23
@router.get("/walk-workflows/{workflow_id}")  # L60
@router.get("/walk-workflows/{workflow_id}/content")  # L69
@router.get("/walk-workflows/{workflow_id}/steps/{index}/content")  # L86
@router.get("/projections")  # L118
@router.post("/queries", status_code=202)  # L143
@router.get("/workflows/{workflow_id}")  # L178
@router.get("/workflows/{workflow_id}/content", response_model=AnalysisContent)  # L191
```

### [runtime/atomic_tool_actions.py](modules/Probata/probata/modules/workbench/api/app/runtime/atomic_tool_actions.py#L48)

```python
@router.post("", status_code=202)  # L48
@router.get("/{workflow_id}")  # L74
```

### [runtime/bulk_review.py](modules/Probata/probata/modules/workbench/api/app/runtime/bulk_review.py#L45)

```python
@router.post("/selections", response_model=SavedSelection)  # L45
@router.get("/selections/{anchor}/{selection_id}", response_model=SavedSelection)  # L54
@router.get("/sources/{version}", response_model=ReviewState)  # L60
@router.post("/commands", response_model=CommandOutcome)  # L66
```

### [runtime/case_identity.py](modules/Probata/probata/modules/workbench/api/app/runtime/case_identity.py#L55)

```python
@router.get("")  # L55
@router.get("/lookup")  # L63
@router.get("/catalog-events")  # L71
@router.get("/identifiers/{alias_id}/impact")  # L87
@router.post("/identifiers", status_code=201)  # L100
@router.post("/identifiers/{alias_id}", status_code=201)  # L109
@router.post("/identifiers/{alias_id}/delete", status_code=201)  # L118
@router.post("/header", status_code=201)  # L127
@router.post("/people", status_code=201)  # L136
@router.post("/people/{person_id}", status_code=201)  # L145
@router.post("/triage", status_code=201)  # L154
@router.post("/placeholders", status_code=201)  # L163
@router.post("/contact-people", status_code=201)  # L172
@router.post("/people/{person_id}/merge", status_code=201)  # L181
```

### [runtime/case_management.py](modules/Probata/probata/modules/workbench/api/app/runtime/case_management.py#L44)

```python
@router.get("/case-management/capabilities", response_model=CaseManagementCapabilities)  # L44
@router.get("/matters", response_model=ModeBoundMatterList)  # L80
@router.post("/matters", response_model=Matter, status_code=201)  # L99
@router.get("/matters/{matter_id}", response_model=ModeBoundMatterDetail)  # L114
@router.post("/matters/{matter_id}/court-cases", response_model=CourtCase, status_code=201)  # L126
@router.post(  # L138
@router.post(  # L153
@router.get("/matters/{matter_id}/evidence-items", response_model=EvidenceItemList)  # L169
@router.get(  # L182
@router.get(  # L197
@router.get(  # L215
@router.get(  # L230
@router.post(  # L252
@router.get(  # L268
```

### [runtime/chat.py](modules/Probata/probata/modules/workbench/api/app/runtime/chat.py#L17)

```python
@router.post("/v1/chat")  # L17
```

### [runtime/classification.py](modules/Probata/probata/modules/workbench/api/app/runtime/classification.py#L24)

```python
@router.post(  # L24
@router.post(  # L51
@router.get(  # L76
@router.get(  # L94
```

### [runtime/compare.py](modules/Probata/probata/modules/workbench/api/app/runtime/compare.py#L25)

```python
@router.post(  # L25
@router.get(  # L59
@router.post(  # L79
@router.get(  # L173
@router.get(  # L184
```

### [runtime/context_packages.py](modules/Probata/probata/modules/workbench/api/app/runtime/context_packages.py#L18)

```python
@router.get("/packages/{handle}/attempts/{workflow_id}")  # L18
@router.post("/packages/{handle}/retry", status_code=202)  # L31
@router.get("/categories")  # L55
@router.get("/packages")  # L67
@router.get("/packages/{handle}")  # L81
@router.post("/packages/{handle}/review", status_code=201)  # L95
@router.patch("/packages/{handle}/review", status_code=201)  # L96
```

### [runtime/context_reader.py](modules/Probata/probata/modules/workbench/api/app/runtime/context_reader.py#L20)

```python
@router.get("/{operation}")  # L20
```

### [runtime/context_sources.py](modules/Probata/probata/modules/workbench/api/app/runtime/context_sources.py#L33)

```python
@router.post("/sources", status_code=202)  # L33
@router.get("/sources/workflows/{workflow_id}")  # L59
@router.get("/sources/workflows/{workflow_id}/candidates")  # L81
@router.get("/sources/workflows/{workflow_id}/document")  # L96
@router.post("/sources/workflows/{workflow_id}/candidates/decision")  # L115
@router.get("/previews/{handle}")  # L130
@router.get("/previews/{handle}/content")  # L140
@router.post("/sources/workflows/{workflow_id}/document/resume", status_code=202)  # L196
```

### [runtime/conversation_actions.py](modules/Probata/probata/modules/workbench/api/app/runtime/conversation_actions.py#L54)

```python
@router.get("/extractors")  # L54
@router.post("/imported/threads/extract", response_model=WorkflowStarted, status_code=202)  # L63
@router.post("/imported/threads/extraction-preflight")  # L73
@router.post("/imported/threads/send-to-surreal", response_model=WorkflowStarted, status_code=202)  # L86
@router.get("/imported/workflows/{workflow_id}", response_model=WorkflowStatus)  # L96
@router.get("/imported/threads/{thread_id}/extractions")  # L105
```

### [runtime/conversations.py](modules/Probata/probata/modules/workbench/api/app/runtime/conversations.py#L12)

```python
@router.get("")  # L12
@router.get("/{conv_key}/bouts")  # L21
@router.get("/{conv_key}/days/{day_value}")  # L31
```

### [runtime/copilot.py](modules/Probata/probata/modules/workbench/api/app/runtime/copilot.py#L26)

```python
@router.post("/ask")  # L26
@router.post("/continue")  # L35
@router.get("/health")  # L43
@router.get("/models")  # L48
@router.get("/presets")  # L56
```

### [runtime/datasets.py](modules/Probata/probata/modules/workbench/api/app/runtime/datasets.py#L65)

```python
@router.post("/{dataset_id}/documents/link", status_code=201)  # L65
@router.post("/{dataset_id}/documents/upload", status_code=201)  # L158
@router.api_route("", methods=["GET", "POST"])  # L214
@router.api_route("/{dataset_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])  # L215
```

### [runtime/discovery.py](modules/Probata/probata/modules/workbench/api/app/runtime/discovery.py#L58)

```python
@router.get("/datasets")  # L58
@router.post("/runs")  # L66
@router.get("/runs/{run_id}")  # L76
@router.get("/runs/{run_id}/candidates")  # L85
@router.get("/runs/{run_id}/context/{candidate_id}")  # L102
@router.post("/runs/{run_id}/feedback")  # L119
```

### [runtime/documents.py](modules/Probata/probata/modules/workbench/api/app/runtime/documents.py#L23)

```python
@router.get("/stats")  # L23
```

### [runtime/entity_extraction.py](modules/Probata/probata/modules/workbench/api/app/runtime/entity_extraction.py#L75)

```python
@router.post("/entities/extract", response_model=ExtractionStarted, status_code=202)  # L75
@router.get("/entities/extractions/{workflow_id}", response_model=WorkflowProgress)  # L86
@router.get("/entities/proposals", response_model=ProposalsResponse)  # L96
@router.post("/entities/corrections", response_model=CorrectionApplied)  # L104
@router.get("/entities/records/{record_id}", response_model=RecordView)  # L115
@router.get("/entities/registry", response_model=RegistrySearchResponse)  # L126
@router.post("/entities/validate", response_model=ValidationReport)  # L136
@router.post("/entities/commit", response_model=CommitStarted, status_code=202)  # L144
@router.get("/entities/commits/{workflow_id}", response_model=WorkflowProgress)  # L155
@router.post("/events/from-record", response_model=MarkedEvent, status_code=201)  # L165
@router.get("/ai-candidates", response_model=AIReviewCandidatesResponse)  # L176
@router.post("/ai-candidates/decision", response_model=AIReviewDecisionApplied)  # L203
```

### [runtime/files.py](modules/Probata/probata/modules/workbench/api/app/runtime/files.py#L31)

```python
@router.get("/files")  # L31
@router.get("/files/{file_id}")  # L44
@router.get("/files/{file_id}/text")  # L52
@router.post("/files/{file_id}/analyze")  # L60
@router.patch("/files/{file_id}")  # L68
```

### [runtime/health.py](modules/Probata/probata/modules/workbench/api/app/runtime/health.py#L31)

```python
@router.get("/health")  # L31
@router.get("/api/health/deps")  # L66
```

### [runtime/imported.py](modules/Probata/probata/modules/workbench/api/app/runtime/imported.py#L39)

```python
@router.get("/summary")  # L39
@router.get("/sources")  # L47
@router.get("/sources/{source_id}/history")  # L68
@router.get("/sources/{source_id}/threads")  # L84
@router.get("/threads/{thread_id}/messages")  # L96
@router.get("/calls")  # L110
@router.get("/review-queue")  # L121
@router.get("/identity")  # L129
@router.get("/unknown-numbers")  # L137
@router.get("/number-records")  # L150
@router.get("/number-status")  # L162
```

### [runtime/imported_unit_assets.py](modules/Probata/probata/modules/workbench/api/app/runtime/imported_unit_assets.py#L18)

```python
@router.get("/sources/{source_id}/unit/files")  # L18
@router.get("/sources/{source_id}/unit/file-preview")  # L31
@router.get("/sources/{source_id}/unit/attachments")  # L44
@router.get("/sources/{source_id}/unit/records/{record_id}/attachments/{attachment_id}")  # L57
```

### [runtime/imported_units.py](modules/Probata/probata/modules/workbench/api/app/runtime/imported_units.py#L21)

```python
@router.get("/sources/{source_id}/unit")  # L21
@router.get("/sources/{source_id}/unit/messages")  # L34
@router.get("/sources/{source_id}/unit/records/{record_id}")  # L52
```

### [runtime/inspect.py](modules/Probata/probata/modules/workbench/api/app/runtime/inspect.py#L47)

```python
@router.get("/records")  # L47
@router.patch("/records/{record_id}/meta")  # L61
@router.post("/third-party-conversations/{conversation_id}/approve")  # L69
@router.get("/entities")  # L84
@router.post("/entities", status_code=201)  # L92
@router.get("/schemas")  # L109
@router.get("/schemas/postgresql/{schema}/{table_name}")  # L117
@router.post("/verify/{sha256}")  # L130
@router.post("/flags")  # L143
@router.get("/flags")  # L151
@router.patch("/flags/{flag_id}")  # L159
```

### [runtime/intake_containers.py](modules/Probata/probata/modules/workbench/api/app/runtime/intake_containers.py#L70)

```python
@router.get("/roots")  # L70
@router.get("/tree")  # L80
@router.get("/search")  # L90
@router.get("/containers")  # L100
@router.post("/containers", status_code=202)  # L110
@router.post("/containers/guard")  # L121
@router.get("/containers/{container_id}")  # L131
@router.post("/containers/{container_id}/packages", status_code=202)  # L141
@router.post("/containers/{container_id}/packages/{package_id}/manifest")  # L153
@router.get("/containers/{container_id}/workflow/{workflow_id}")  # L167
```

### [runtime/intake_discovery.py](modules/Probata/probata/modules/workbench/api/app/runtime/intake_discovery.py#L32)

```python
@router.post("/unit-lookup")  # L32
@router.get("/units/under-prefix")  # L45
@router.get("/catalog/by-vault-key")  # L54
@router.get("/units")  # L63
@router.get("/units/{unit_id}")  # L71
@router.get("/units/{unit_id}/members")  # L87
@router.get("/capabilities")  # L97
@router.get("/tree")  # L105
@router.get("/search")  # L113
@router.get("/neighbors/{table}/{key}")  # L129
```

### [runtime/intake_packages.py](modules/Probata/probata/modules/workbench/api/app/runtime/intake_packages.py#L63)

```python
@router.post("/{package_id}/process")  # L63
@router.get("/{package_id}/process/{workflow_id}")  # L80
```

### [runtime/knowledge.py](modules/Probata/probata/modules/workbench/api/app/runtime/knowledge.py#L32)

```python
@router.get("/knowledge/search")  # L32
@router.get("/knowledge/contents")  # L54
@router.get("/knowledge/contents/{artifact_id}")  # L69
```

### [runtime/knowledge_review.py](modules/Probata/probata/modules/workbench/api/app/runtime/knowledge_review.py#L141)

```python
@router.get("/inbox")  # L141
@router.get("/{review_ref}")  # L148
@router.post("/{review_ref}/decision")  # L162
```

### [runtime/metrics.py](modules/Probata/probata/modules/workbench/api/app/runtime/metrics.py#L47)

```python
@router.get("/metrics")  # L47
```

### [runtime/placement.py](modules/Probata/probata/modules/workbench/api/app/runtime/placement.py#L32)

```python
@router.post("/units", status_code=201)  # L32
@router.get("/units/{unit_id}")  # L38
@router.patch("/units/{unit_id}")  # L44
@router.post("/plans", status_code=201)  # L52
@router.get("/operations/{operation_id}")  # L58
@router.post("/operations/{operation_id}/execute")  # L64
@router.post("/operations/{operation_id}/recover")  # L70
@router.get("/receipts/{receipt_id}")  # L76
@router.post("/admission")  # L82
```

### [runtime/proffer.py](modules/Probata/probata/modules/workbench/api/app/runtime/proffer.py#L85)

```python
@router.get("/sources", response_model=ProfferSourceBrowserResponse)  # L85
@router.post("/start", response_model=ProfferStartResponse, status_code=201)  # L116
@router.post("/previews/{preview_handle}/decision", response_model=ProfferDecisionResponse)  # L130
@router.post(  # L145
@router.post(  # L161
@router.get("/previews/{preview_handle}", response_model=ProfferPreviewResponse)  # L177
@router.get("/operations", response_model=ProfferOperationListResponse)  # L185
@router.get("/operations/{preview_handle}", response_model=ProfferOperationDetail)  # L197
@router.get("/previews/{preview_handle}/operator", response_model=ProfferOperatorSnapshot)  # L205
@router.get("/previews/{preview_handle}/messages", response_model=ProfferPreviewMessagesResponse)  # L213
@router.get("/previews/{preview_handle}/content", response_model=ProfferContentResponse)  # L226
@router.get(  # L245
@router.post(  # L265
```

### [runtime/proffer_admission_repair.py](modules/Probata/probata/modules/workbench/api/app/runtime/proffer_admission_repair.py#L27)

```python
@router.post("/previews/{preview_handle}/admission-repair", status_code=202)  # L27
@router.get("/admission-repairs/{workflow_id}")  # L42
```

### [runtime/proffer_batch.py](modules/Probata/probata/modules/workbench/api/app/runtime/proffer_batch.py#L26)

```python
@router.post("/start-batch", response_model=ProfferBatchStartResponse, status_code=201)  # L26
@router.get("/batches/{batch_id}", response_model=ProfferBatchStatus)  # L41
```

### [runtime/proffer_cancel.py](modules/Probata/probata/modules/workbench/api/app/runtime/proffer_cancel.py#L34)

```python
@router.post("/previews/{preview_handle}/cancel", response_model=ProfferCancelResponse, status_code=202)  # L34
```

### [runtime/proffer_decoded.py](modules/Probata/probata/modules/workbench/api/app/runtime/proffer_decoded.py#L32)

```python
@router.get("/manifest", response_model=DecodedManifest)  # L32
@router.post("/exists", response_model=DecodedExistsResponse)  # L40
@router.get("/thread", response_model=DecodedThreadPage)  # L49
@router.get("/media/{sha256}")  # L62
```

### [runtime/proffer_events.py](modules/Probata/probata/modules/workbench/api/app/runtime/proffer_events.py#L26)

```python
@router.get("/previews/{preview_handle}/events")  # L26
```

### [runtime/proffer_media.py](modules/Probata/probata/modules/workbench/api/app/runtime/proffer_media.py#L27)

```python
@router.get("/previews/{preview_handle}/media/{sha256}")  # L27
```

### [runtime/proffer_repair_plan.py](modules/Probata/probata/modules/workbench/api/app/runtime/proffer_repair_plan.py#L49)

```python
@router.get("/tools", response_model=RepairToolsResponse)  # L49
@router.post("/propose", response_model=RepairProposeResponse)  # L57
@router.post("/validate", response_model=RepairValidateResponse)  # L65
@router.post(  # L73
@router.get("/runs/{workflow_id}", response_model=RepairRunStatus)  # L88
```

### [runtime/proffer_resources.py](modules/Probata/probata/modules/workbench/api/app/runtime/proffer_resources.py#L17)

```python
@router.get("/proposal-resources", response_model=ProfferProposalResourceCatalog)  # L17
```

### [runtime/proffer_upload.py](modules/Probata/probata/modules/workbench/api/app/runtime/proffer_upload.py#L25)

```python
@router.post("/upload", response_model=ProfferUploadResponse, response_model_exclude_none=True, status_code=201)  # L25
@router.get("/upload-inspection")  # L40
@router.get("/upload-content")  # L61
@router.post("/staged/{staged_id}/acquisition", response_model=ProfferUploadResponse, response_model_exclude_none=True, status_code=201)  # L111
```

### [runtime/promote.py](modules/Probata/probata/modules/workbench/api/app/runtime/promote.py#L17)

```python
@router.post("/promote/{file_id}")  # L17
@router.post("/promote-all")  # L25
```

### [runtime/record_inspection.py](modules/Probata/probata/modules/workbench/api/app/runtime/record_inspection.py#L16)

```python
@router.get("/sources/{source_id}/unit/records/{record_id}/lineage")  # L16
@router.get("/sources/{source_id}/unit/records/{record_id}/context")  # L33
```

### [runtime/repairs.py](modules/Probata/probata/modules/workbench/api/app/runtime/repairs.py#L16)

```python
@router.get("/tools")  # L16
@router.get("/tools/{tool_id}")  # L24
@router.post("/execute")  # L32
@router.post("/automatic-assessment")  # L40
@router.get("/participants")  # L48
@router.post("/agent-review")  # L56
```

### [runtime/retrieval.py](modules/Probata/probata/modules/workbench/api/app/runtime/retrieval.py#L18)

```python
@router.post("/relationships")  # L18
@router.post("/search")  # L31
@router.get("/capabilities")  # L44
```

### [runtime/review_overlays.py](modules/Probata/probata/modules/workbench/api/app/runtime/review_overlays.py#L56)

```python
@router.get("/previews/{preview_handle}/metadata", response_model=MetadataScreenResponse)  # L56
@router.post(  # L68
@router.get("/previews/{preview_handle}/messages/{message_id}/context-review")  # L85
@router.post(  # L102
@router.post(  # L120
```

### [runtime/run_events.py](modules/Probata/probata/modules/workbench/api/app/runtime/run_events.py#L19)

```python
@router.get("/runs/{run_id}/events")  # L19
```

### [runtime/runs.py](modules/Probata/probata/modules/workbench/api/app/runtime/runs.py#L123)

```python
@router.post("/runs")  # L123
@router.get("/runs")  # L128
@router.get("/runs/{run_id}")  # L136
@router.get("/runs/{run_id}/report")  # L144
@router.post("/runs/{run_id}/review-actions", status_code=201)  # L152
@router.post("/runs/{run_id}/continue")  # L160
@router.post("/runs/{run_id}/abort")  # L169
@router.post("/runs/{run_id}/retry")  # L178
@router.post("/runs/parse-dryrun")  # L183
```

### [runtime/sentiment.py](modules/Probata/probata/modules/workbench/api/app/runtime/sentiment.py#L23)

```python
@router.post(  # L23
@router.post(  # L49
```

### [runtime/source_inspection.py](modules/Probata/probata/modules/workbench/api/app/runtime/source_inspection.py#L43)

```python
@router.post("/source-version", response_model=SourceVersionResponse)  # L43
@router.get("/source-inspection", response_model=SourcePreviewResponse)  # L69
@router.post("/source-inspection", response_model=SourceInspectionResponse)  # L94
@router.post("/source-contexts", response_model=SourceContextReceipt, status_code=201)  # L109
@router.get("/previews/{preview_handle}/source-context", response_model=ProfferRunSourceContext)  # L120
@router.get("/source-content")  # L131
```

### [runtime/source_message_preview.py](modules/Probata/probata/modules/workbench/api/app/runtime/source_message_preview.py#L55)

```python
@router.post("", response_model=SourceMessagePreviewResponse)  # L55
@router.get("/{page_id}", response_model=SourceMessagePreviewResponse)  # L66
```

### [runtime/source_unit_marks.py](modules/Probata/probata/modules/workbench/api/app/runtime/source_unit_marks.py#L31)

```python
@router.get("/unit-marks", response_model=SourceUnitMarkList)  # L31
@router.post("/unit-marks", response_model=SourceUnitMark, status_code=201)  # L39
@router.post("/unit-proposal", response_model=SourceUnitProposal)  # L47
```

### [runtime/tools.py](modules/Probata/probata/modules/workbench/api/app/runtime/tools.py#L23)

```python
@router.get("/tools")  # L23
@router.post("/tools/call")  # L28
```

### [runtime/unit_catalog.py](modules/Probata/probata/modules/workbench/api/app/runtime/unit_catalog.py#L19)

```python
@router.get("")  # L19
@router.post("/commands/register")  # L73
@router.get("/{unit_id}")  # L85
@router.post("/{unit_id}/process")  # L94
@router.get("/{unit_id}/process/{workflow_id}")  # L106
```

### [runtime/unit_workspace.py](modules/Probata/probata/modules/workbench/api/app/runtime/unit_workspace.py#L31)

```python
@router.post("/selection")  # L31
@router.api_route("/units/{unit_id}/revisions/{revision}", methods=["GET", "POST"])  # L48
@router.get("/units/{unit_id}/revisions/{revision}/original")  # L73
```

### [runtime/upload.py](modules/Probata/probata/modules/workbench/api/app/runtime/upload.py#L11)

```python
@router.post("/upload")  # L11
```

### [runtime/workspace_units.py](modules/Probata/probata/modules/workbench/api/app/runtime/workspace_units.py#L20)

```python
@router.get("/units")  # L20
```

### [api/case_management_routes.py](modules/Probata/probata/server/api/case_management_routes.py#L64)

```python
@app.get("/v1/matters", response_model=MatterList, tags=["case-management"])  # L64
@app.post(  # L71
@app.get("/v1/matters/{matter_id}", response_model=MatterDetail, tags=["case-management"])  # L80
@app.post(  # L84
@app.post(  # L93
@app.post(  # L104
@app.get(  # L115
@app.get(  # L126
@app.post(  # L137
@app.get(  # L149
@app.get(  # L160
@app.get(  # L180
@app.get(  # L191
@app.get(  # L211
```

### [api/context_retrieval_routes.py](modules/Probata/probata/server/api/context_retrieval_routes.py#L106)

```python
@app.post("/v1/context/retrieve")  # L106
@app.get("/v1/context/retrieval-capabilities")  # L120
@app.post("/v1/context/retrieve-flow")  # L134
```

### [api/entity_routes.py](modules/Probata/probata/server/api/entity_routes.py#L114)

```python
@app.get("/v1/entities")  # L114
@app.post("/v1/entities", status_code=201)  # L118
```

### [api/ingest_routes.py](modules/Probata/probata/server/api/ingest_routes.py#L81)

```python
@app.post("/v1/ingest", status_code=202)  # L81
@app.get("/v1/knowledge/items")  # L123
@app.get("/v1/knowledge/items/{artifact_id}")  # L133
```

### [api/inspect_routes.py](modules/Probata/probata/server/api/inspect_routes.py#L249)

```python
@app.get("/v1/records")  # L249
@app.get("/v1/inspect/schemas")  # L483
@app.get("/v1/inspect/tables/{schema}/{table_name}")  # L487
@app.post("/v1/verify/{sha256}")  # L548
@app.post("/v1/runs/{run_id}/parse-dryrun")  # L646
@app.patch("/v1/records/{record_id}/meta")  # L755
@app.post("/v1/flags", status_code=201)  # L891
@app.post("/v1/flags/proffer-potential-promotion", status_code=201)  # L930
@app.get("/v1/flags/proffer-potential-promotion")  # L1071
@app.get("/v1/flags")  # L1090
@app.patch("/v1/flags/{flag_id}")  # L1133
```

### [api/knowledge_reconcile_routes.py](modules/Probata/probata/server/api/knowledge_reconcile_routes.py#L522)

```python
@app.post("/v1/knowledge-reconcile/snapshot")  # L522
@app.post("/v1/knowledge-reconcile/reviews")  # L533
@app.get("/v1/knowledge-reconcile/reviews")  # L542
@app.get("/v1/knowledge-reconcile/reviews/{review_ref}")  # L546
@app.post("/v1/knowledge-reconcile/reviews/{review_ref}/decision")  # L550
```

### [api/main.py](modules/Probata/probata/server/api/main.py#L43)

```python
@app.get("/health")  # L43
@app.post("/v1/evidence/search")  # L48
@app.post("/v1/operator/evidence/search")  # L49
```

### [api/repair_routes.py](modules/Probata/probata/server/api/repair_routes.py#L33)

```python
@router.post("/execute")  # L33
```

### [api/run_routes.py](modules/Probata/probata/server/api/run_routes.py#L104)

```python
@app.get("/v1/health/deps")  # L104
@app.get("/v1/runs")  # L109
@app.get("/v1/runs/{run_id}")  # L119
@app.get("/v1/runs/{run_id}/report")  # L129
@app.post("/v1/runs/{run_id}/review-actions", status_code=201)  # L139
@app.post("/v1/runs/{run_id}/continue")  # L157
@app.post("/v1/runs/{run_id}/abort")  # L177
```

### [studio/accept.py](modules/Probata/probata/server/studio/accept.py#L246)

```python
@app.post("/v1/units/import", status_code=202, tags=["container-studio"])  # L246
```

### [studio/live.py](modules/Probata/probata/server/studio/live.py#L393)

```python
@app.get("/api/live")  # L393
@app.get("/api/live/status")  # L421
```
