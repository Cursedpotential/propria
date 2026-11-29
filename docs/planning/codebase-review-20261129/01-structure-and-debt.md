# 01 — Structure and technical debt (review of the modularity audit)

Baseline: `main` at `3fdbee305` on 2026-11-29. Original audit baseline: `c7c1ba5be`. Method: repository-analyzer
(structure → technologies → dependencies → patterns → debt), adapted to review-and-extend. Four read-only Sonnet
passes, one per region, supplied the file:line facts. Claude made the judgments. No code was run or changed.
Scope: first-party code under `modules/`, excluding `forks/`, `vendored/`, `node_modules/`, `to_be_deleted/`,
`docs/` and `archive/`. Paths are relative to `modules/` unless stated. `P/` = `Probata/probata/`.

## 1. Module map

| Module / package | Owns | Entry points | Calls |
|---|---|---|---|
| `P/server/api` | The one Platform FastAPI app | `main.py:32 create_app`. It mounts runs :68, inspect :69, knowledge :70, entity :71, case_management :72, reconcile :73, repair :74, studio :80, intermediate :84, unit purge :89, review :95/:104/:109, sbv :99, geo :114, intake :120, publication :124, search :136 and Workbench :137/:147 | PG, Surreal, Temporal, B2 |
| `P/server/studio` | Container Studio host routes (`/api/studio`) | `__init__.py:19 register_studio` | `propria_containerkit` and Workbench `app.service` in process; B2 over httpx (`filesystem.py:16`, `home.py:16`, `placement.py:18`) |
| `P/server/intake` | Mounts Intake routers (`/context`, `/surrealfs-dav`, `/workspaces`) | `mount.py` | Intake `casebible_index` in process |
| `P/server/analysis` | AI content/context, chunkers, Semantica/graph wiring | library | LiteLLM, NIM, **Neo4j** (`semantica_wiring.py:43-63`, `retained_graph.py:50,55`) |
| `P/server/temporal` | **A separate Python Temporal worker** on queue `evidence-pipeline` | `worker.py:63`; deployed by `P/deploy/temporal-worker.yaml:113` | Temporal |
| `P/server/pystep.py`, `workspace_step.py` | Python child steps run by the Go worker | `python -m server.pystep <name>` | — |
| `P/plugins/memory-mcp`, `P/scripts/docstore` | Optional memory MCP and CocoIndex writer | `server.py`, `cocoindex_surreal_memory.py` | Surreal `probata/docs`, LiteLLM |
| `P/modules/engine` (Go, ~65 packages) | Proffer/Temporal engine | 13 `cmd/` entries. Main one: `cmd/proffer-worker`; `profferworker/worker.go:238 RegisterAll` | PG, Temporal, Python child steps, B2 |
| `engine/superindex` (dead name, live code) | Workspace, IntakeUnit, NativeChatGPT, ContainerPlacement, SBV context workflows | Registered at `worker.go:294-298, :323, :339` | Temporal, Python steps |
| `engine/packageprocess` | Package intake pipeline | `workflow.go`; `routes_generated.go` (generated) | `superindex` package (`workflow.go:11,308,332-335,368`) |
| `P/modules/workbench/api` | Workbench API (about 58 routers, 100 services) | `app/assembly.py`; mounted into Platform | In process in the combined app. `service/runs.py:48-115` and `repo/spine_client.py` remain for the standalone profile |
| `P/modules/workbench/web` | React Workbench | `src/` with about 75 `lib/*-client.ts` | 91 files call `fetch(` directly |
| `Consignatio/Intake/backend` | `casebible_index` library and CLI | `cli:app` (pyproject :45); APIRouters only (`surrealfs_api.py:27`, `container_api.py:55`) | Temporal, Surreal, PG, B2, NIM (`config.py:120`) |
| `Consignatio/ContainerStudio` | `propria_containerkit` detectors, packages, placement | `api.py:463` FastAPI. Mounted through `P/server/studio` | Temporal, B2, Unity (`unity.py:36`) |
| `Consignatio/chat-rag-surreal` | Separate ingest with its own config and embedder | compose `ingest` | NIM, Surreal |
| `Consignatio/casebible` | Dated ops tooling (SQL, Go, Python) | scripts | Most of the literal and dead-name hits |
| `P/deploy/filestash`, `P/deploy/duckdb-elt` | **Holdings** broker | `run_broker.py` (two `rclone serve webdav`); `duckdb-elt/compose.yaml` (2 services) | B2, Drive |
| `tool-runner` | MCP tool runner | `app.py`, `domains.py`, `domain_registry.json` | ContextForge |
| `Legal-desktop` | Advocatio API and web | `api/legal_workspace/api/main.py` (port 8010); Next.js `web/` | Agno client (`services/agno_client.py`), Consignatio catalog |
| `family-court` (parked) | Tauri workbench plus MCP console | `workbench/sidecar/server.mjs`; `console/src/mcp-app/src/server.ts` | Hosted MCP, Surreal `127.0.0.1:8471` |
| `vestigia-geodata_processor` | Geo loaders (old app dead) | `vestigia/ops/*.py`, `*.sh` | Surreal `analysis/geo` at a literal `100.91.190.107:8479` |

The call shape is one Platform process. It hosts Workbench, Studio, Intake and Geo in process. It dispatches to
Temporal, where **two** workers poll: the Go Proffer worker (`proffer-desktop-v1` live) and the Python
`server.temporal.worker` (`evidence-pipeline`). The Go worker spawns Python child steps. Holdings runs as its own
broker with two file servers.

## 2. The 22 audit rows against current code

The tally is **4 confirmed done, 7 partly, 11 open, 0 regressed**. "Done" includes rows the audit itself found
needed no change beyond verification (19, 22).

| # | Finding | Status | Current evidence |
|---|---|---|---|
| 1 | Chat provider/failover | OPEN | `P/server/analysis/ai_content_provider.py:30-36` literals; equality checks :179, :366, :367, :397; LiteLLM tailnet fallback :33/:157 |
| 2 | Embedding model | OPEN | `P/plugins/memory-mcp/server.py:36` and `P/scripts/docstore/cocoindex_surreal_memory.py:35` still default to the **dead** `nemotron-3-embed-1b` |
| 3 | Vector store settings | OPEN | `memory-mcp/server.py:27-31` (`ws://100.91.190.107:8471`, root/root) duplicated in `cocoindex_surreal_memory.py:104-106` and `plugins/memory-mcp/deploy/memory-mcp.yaml:18-27` |
| 4 | Brain NVIDIA origin | OPEN | `P/deploy/brain.yaml:61` plus Surreal literal :40 and LiteLLM tailnet :49 |
| 5 | Format IDs/routes | PARTLY | Routes generated (`engine/packageprocess/routes_generated.go:1`, `routes.go:89` go:generate). The alias map is still hand-written (`engine/sourceformat/format_ids.go:21`). Python/TS repeat IDs (`workbench/api/app/types/proffer_content.py`, `web/src/lib/shared/types.ts`) |
| 6 | Message contract | PARTLY | The schema now permits `version_id`. `engine/packageprocess/message_record.go` is still hand-authored with no generation or check |
| 7 | API types | PARTLY | One generated file, `web/src/lib/shared/proffer-parser.generated.ts`. `types.ts` is 2,148 hand-written lines |
| 8 | Workspace queue | PARTLY | Workspace moved (`Intake/.../surrealfs_api.py:43` now requires the env var). **Still on `superindex`:** `native_chatgpt_api.py:201` literal; `container_api.py:319,482,552,647`, `package_process.py:535`, `unit_catalog.py:446` default to it; `engine/superindex/workflow.go:15`, `native_chatgpt.go:92-93` reject any other queue; `runtimeapi/datasets.go:94`; `temporal/cmd/starter/datasets_composition.go:19`; `P/deploy/exec.yaml:340` |
| 9 | Host defaults | OPEN | `exec.yaml:282,287,337`; `workbench/api/app/config/settings.py:46,103,176` tailnet IPs |
| 10 | Proffer storage settings | OPEN | `proffer-starter.yaml:43,47,64` vs `proffer-worker.yaml:120,278,279` carry the same literals, with "must match" comments (starter :45, worker :195) |
| 11 | Worker deployments | OPEN | `P/deploy/temporal-worker.yaml` still launches the Python worker (:113). Queue default `proffer-v1` (starter :59, worker :115) vs live `proffer-desktop-v1` (exec :339) |
| 12 | Family Court port | OPEN | `family-court/workbench/sidecar/server.mjs:31` and `src/lib/sidecar.ts:32` both have 4177. Module is parked |
| 13 | Legal HTTP helpers | PARTLY | Laws and Evidence use the client (`laws/page.tsx:1`, `evidence/page.tsx:3`). Evidence-catalog, requests, missing-evidence and `EvidenceRequestForm.tsx:6` still use raw `fetch(legalApiBase()…)` |
| 14 | Vestigia settings | OPEN | `vestigia/ops/load_timeline_surreal.py:303-305` vs `build_graph.py:27` and `radar_dedupe.py:28`, with the literal `100.91.190.107:8479` in 10 files |
| 15 | Workbench runs/reports | CONFIRMED-DONE | Combined app reads in process (handoff 2026-11-28). `service/runs.py:48-115` httpx remains for the stopped standalone profile only |
| 16 | Promotion/ingest relay | CONFIRMED-DONE | `workbench/api/app/service/promote.py` is absent; `/v1/ingest` removed (`016f0c006`) |
| 17 | Studio clients/search | PARTLY | Search is in process. Prefix still spelled twice (`web/src/lib/studio-client.ts:11`, `upload-client.ts:1/:101`). The route is still named `/api/studio/api/superindex` |
| 18 | Intake composition | PARTLY | Stale relay comments at `P/server/intake/mount.py:17,21-23`. `container_api.py` has test-only importers |
| 19 | Placement callbacks | CONFIRMED-DONE | The two operations are genuinely distinct; the shared digest exists. No change was needed |
| 20 | Legal Agno | OPEN | `Legal-desktop/api/legal_workspace/api/main.py:68,279-280`; `web/src/components/TerminalShell.tsx:13,316`; `lib/api/client.ts:73`; 22 Legal files mention Agno |
| 21 | Search registrars | OPEN | `tool-runner/register_superindex_search.py:12` (`100.91.190.107:8765`), `register_unity_search.py:26`; `domain_registry.json:163` "superindex" |
| 22 | Geo/Family Court boundaries | CONFIRMED-DONE | Geo is mounted (`main.py:114`). No change was required |

## 3. New debt the audit missed

1. **Second worker, against "one engine".** `P/server/temporal/worker.py:63` (`evidence-pipeline`) plus
   `deploy/temporal-worker.yaml`. Go still names that queue in five places
   (`contextgraphflow/contracts.go:13`, `discoveryflow/workflow.go:19`, `extraction/flow/types.go:45`,
   `proffer/context_chunks.go:25`, `profferworker/config.go:21`, where the last one rejects it).
2. **Neo4j is live code** in `P/server/analysis/semantica_wiring.py:43-63` (`bolt://100.91.190.107:7687`),
   `retained_graph.py:50,55`, `graphiti_case_client.py`. It is also in `engine/proposal/model.go:39,50`
   (`DestinationNeo4jGraph`) and `workbench/api/app/types/proffer_resources.py:69`. There are four Neo4j
   migration scripts in `P/scripts/`.
3. **Superindex is a live Go package name and route name.** `engine/superindex/` (10 source files) is
   imported by `packageprocess`. `ContainerStudio/src/propria_containerkit/api.py:94-105,516`
   (`CS_SUPERINDEX_PREFIXES_JSON`, 26 hits); `P/server/pystep.py:41`; `P/server/studio/steps.py:216,224`.
4. **Bucket constant `salem-data` hand-copied in nine source modules.** ContainerStudio `documents.py:30`,
   `listing.py:20`, `locations.py:44`, `mount_listing.py:39`, `placement.py:23`, `uploads.py:37`,
   `catalog.py:118`; Intake `container_move.py:25`, `attachments.py:198`. It is also in Go activities
   (`toolkit_content_placement.go`, `ai_workproduct_placement.go`) and `web/src/lib/search-model.ts`.
5. **Dead embed model as a default outside the registry.** It appears in 49 files (excluded scope).
   Source defaults: `Intake/backend/src/casebible_index/embedders.py`, `config.py`, `search.py`,
   `pg_search.py`, `datasets/providers.py`; `chat-rag-surreal/src/chat_rag/embeddings.py`;
   `P/server/core/model_catalog.py`; `ai_context_segments.py`; `deploy/litellm-model-gateway/db_models.json`;
   `family-court/console/src/mcp-app/src/store.ts`.
6. **NVIDIA origin outside one owner.** Six Intake files; `P/server/core/model_catalog.py`; Portkey gateway
   configs `P/deploy/docker/gateway/portkey/configs/*.json` (62 hits). Portkey looks like a second gateway
   beside LiteLLM, which is unverified.
7. **Holdings has two file servers.** `P/deploy/filestash/run_broker.py:79-83` (read-only, 8315) and
   ~:90 (writable, 8316). `duckdb-elt/compose.yaml:68-69` publishes both ports. `-write.json` secrets are at
   :72-81. `provider_dav_auth.py:32,35-40,66-67` hold the delete grant and full Drive scope. This contradicts
   the owner's 2026-11-29 ruling.
8. **Stale stand-alone Workbench profile.** About 40 files keep a Platform HTTP client (`repo/spine_client.py`,
   `service/runs.py`, `knowledge.py:22`, `case_management.py:10`, `flags.py:19`) only for a deployment that is
   stopped.
9. **Hand-duplicated run/stage enums.** Go `packageprocess/types.go:54-59`, TS `types.ts:24,121,129`, Python
   `workbench/api/app/types/runs.py`.
10. **Python activity-name table** `P/server/pystep.py:38-41,148` duplicates the Go tables. It is guarded by a
    Go test rather than generated.
11. **Weaviate change-ID string** `engine/proffer/workflow.go:46`. This one is a Temporal replay marker and must
    stay until those histories drain.
12. **Stale instruction files.** `P/server/AGENTS.md` lists `ingest/`, `app/` and `db/`, which do not exist,
    and calls `api/main.py` an AgentOS entrypoint.

### Literal counts (files, excluded scope / whole repo)

| Pattern | Excluded scope | Whole repo | Owner-stated 11-29 | Non-test (excl.) |
|---|---|---|---|---|
| `salem-data` | 303 | 716 | 314 | 201 |
| tailnet `100.x.x.x` | 349 | 1,037 | 391 | 284 |
| NVIDIA hosts | 66 | 135 | 45 | — |
| `nemotron-3-embed-1b` | 49 | 188 | 30 | — |
| `superindex` | 152 | 657 | 113 | — |
| `neo4j` | 94 | 930 | — | — |
| `\bagno\b` | 196 | 1,064 | — | — |

The stated counts used a different scope. Every count here is higher than or about equal to the stated one,
so nothing has improved since. The tailnet regex also matches non-IP strings, so 349 is an upper bound.

## Stele cross-reference (read-only, project `propria-bhian`, fetched 2026-11-29)

| Debt | Owning task | Status / claim | Note |
|---|---|---|---|
| Rows 8, 9, 10, 11, 15–18; second Python worker; stale standalone profile | TASK-27 | in_progress, codex | Its success criterion is "no retired production caller". The `superindex` queue in 14 places contradicts any closure, and it is not closed |
| Rows 5, 6; alias map; enums | TASK-19 (format registry), TASK-21 (messaging) | in_progress, codex | Consistent with the code |
| Rows 2, 3; memory-MCP store | TASK-16 (Surreal ownership), TASK-35 | open / in_progress | Consistent |
| Rows 1, 4; Portkey | TASK-37 | open, unclaimed | Nobody is working the chat-literal removal |
| Rows 12, 13, 20, 22 | TASK-38, TASK-35 | in_progress | Agno removal is not named in the TASK-38 title |
| Row 14 | TASK-29 | open | Consistent |
| Row 21; Holdings two file servers | TASK-68 (Filestash), TASK-69 (integration) | in_progress, codex | **TASK-68 is still implementing the two-server split that the owner rejected on 2026-11-29** |
| Neo4j live code; dead embed defaults; `salem-data` constants; stale AGENTS | **none** (TASK-28 covers AGENTS only) | — | **Not covered:** Neo4j removal, the dead-model sweep and the bucket-constant consolidation have no task |

No task marked done contradicts the code. The done tasks (TASK-4, 73, 74) are documentation and git only.
