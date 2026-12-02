# Platform API: the one contract

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C).

**Live contract:** the platform API's own OpenAPI, `GET /openapi.json` on `propria-platform-api` (tailnet port 8000, and
the Workbench door). This page states the rules and the current state. Where the two differ, the served OpenAPI wins.

Matt, 2026-12-02: "it all needs to be a single api callable from work bench or agent or mcp" / "claude is backend codex
front" / "accept is just another api rest command upon my approval". PRP-002 §1 (November 29) says one API surface
controls the platform, with MCP tools generated from it.

## Rules

1. **One surface.** Every operation is a route under `/v1` on `propria-platform-api` (FastAPI, `server/api/main.py`).
   - The Workbench, agents, the CLI and, later, MCP all call the same routes.
   - Every screen reads its data from those routes.
2. **No starter hop.** The platform API calls Temporal itself, through `server/temporal_bridge.py`, the one Temporal client.
   - It starts, signals, updates, queries, describes and lists workflows there.
   - Go-only work (SBV, parsing, the engine) runs as workflows and Activities on `proffer-worker`, on the shared
     `TEMPORAL_TASK_QUEUE`.
   - The Proffer starter is deleted.
3. **Every decision is one POST, made only on Matt's approval.**
   - The route checks the caller with `server/decider.py`. This is the review rule as it stood:
     - Matt, including tailnet callers on his direction, decides.
     - An agent listed in `REVIEW_AGENT_PRINCIPALS` may submit a decision for him. Its principal is stored as `acted_by`.
     - The test client may decide only on runs listed in `REVIEW_TEST_WORKFLOW_IDS`.
     - Anyone else gets 403.
   - The route stores the decision, with its actor, before it signals the workflow.
   - `server.decider.IDENTITY_PATHS` lists the `/v1` paths that carry a decision. Only those paths go through the
     Workbench identity middleware. Every other `/v1` path is open on the tailnet.
4. **One error shape.** Every `/v1` error is JSON `{error, detail}` with the HTTP status:
   - `error` is one of `bad_request`, `forbidden`, `not_found`, `conflict`, `invalid`, `upstream_failed`, `unavailable`.
   - The code comes from `server/api/errors.py`.
   - The UI shows errors loudly.
5. **Lists.** A list answers `{items: [...]}`. A paged list takes `?cursor=&limit=` and answers `next_cursor`, which is
   null on the last page.
6. **Values come from Coolify shared variables.** The values on this page are names of shared variables:
   - `TEMPORAL_ADDRESS`, `TEMPORAL_TASK_QUEUE` (bound as `PROPRIA_WORKSPACE_WORKFLOW_QUEUE`)
   - `SURREAL_ANALYSIS_URL`, `SURREAL_ANALYSIS_USER`, `SURREAL_ANALYSIS_PASSWORD`
   - `SOURCE_BUCKET`, `SMSRAW_SOURCE_PREFIX`, `SMSRAW_COPY_SECONDS`, `B2_S3_ENDPOINT`, `B2_REGION`, `B2_KEY_ID`, `B2_APPLICATION_KEY`
   - `REVIEW_AGENT_PRINCIPALS`
7. **MCP is deferred.** Matt said at 12:16: "LEAVE IT DEAD WE WILL REBUILD IT LATER WHEN WE REFACTOR THE CUSTOM PLUG INS".
   - The tool-runner MCP hub stays dead.
   - Keep the OpenAPI clean so the tools can be generated from it later:
     - one operation per route
     - a tag and summary on each
     - request and response bodies that are typed or documented in the docstring
8. **Workflow names** are defined once, in the Go package that registers them (for SMS, `modules/engine/smsraw/flow.go`).
   The Python route module that starts a workflow carries the same string beside a pointer to that file.

## Operations served now

| Area | Method and path | What it does | Built in |
|---|---|---|---|
| Activity | `GET /v1/activity?status=running\|failed\|open_or_failed&workflow_type=&limit=` | Workflows on the worker queue, newest first: `{items:[{workflow_id, run_id, workflow_type, status, task_queue, started_at, closed_at}], truncated}` | slice 1 |
| Activity | `GET /v1/activity/{workflow_id}` | One workflow's state plus `pending_activities:[{activity_type, attempt, last_failure}]`; 404 when unknown | slice 1 |
| SMS | `/v1/sms/*` (8 operations) | Contract: [sms-raw-copy.md](sms-raw-copy.md). Reads are lookups in SurrealDB and B2, and attachment files stream from B2. Only the thread parse and the copy are worker workflows. | slice 2 |
| Review | `/v1/review/*` | Matt's P1/P2/P3 decisions, commit, restart, resend, sbv-analysis/selection, clear, clean slate, pending, chunk plan, held batch and decision read. These are the former `/api/review/*` operations with the same handlers and bodies. `/api/review/*` answers as a hidden alias until the web build moves. | slice 3 |
| Review lookup | `GET /v1/reviews/decisions/{decision_id}` | The workflow's read-only decision lookup (unchanged) | before |
| Run gates | `POST /v1/runs/{run_id}/continue`, `/abort`, `/review-actions` | The decider checks the caller; the recorded actor is the decider's principal | slice 3 |
| Other `/v1` | matters, knowledge, knowledge-reconcile, entities, flags, inspect, records, repairs, runs, search, studio, intermediate, verify | Unchanged. The knowledge-reconcile decision and the evidence-item review POSTs now check the decider. | before |

## Inventory: what the deleted apps served

The apps deleted at 12:13 were proffer-starter, tool-gateway, probata-tool-runtime, propria-mcp-runtime,
propria-tool-runner, brain, workbench (old), intake-engine and parser-activity-runtime. Their live callers were the
Workbench API (`/api/*`, through `PROFFER_STARTER_URL`), the worker, and agents through MCP.

| Former surface | Live caller | Disposition |
|---|---|---|
| Starter `POST /reference-import/start`, `/{id}/decision`, `GET /{id}/preview` (Temporal bridge) | Workbench Proffer screens | `server/temporal_bridge.py` replaces it (slice 1). The Proffer preview and decision routes become `/v1` operations in slice 4. |
| Starter `/reference-import/sms/*` | `/v1/sms/*` | Done: worker workflows (slice 2) |
| Starter `/reference-import/previews/*` (preview, messages, content, events, source-context, context-review, admission-repair) | `/api/proffer/*` | Slice 4. Postgres reads move into Python, and Temporal signals go through the bridge. |
| Starter `/reference-import/repair/*` (tools, propose, validate, run, runs/{id}) | `/api/repairs/*` | Slice 4 |
| Starter `/reference-import/context/*` (sources, workflows, documents, packages/review, previews) | `/api/context/*` | Slice 4 |
| Starter `/reference-import/conversations/*`, `/entities/*`, `/analysis/*`, `/ai-candidates*`, `/atomic-tools/*`, `/batches/*`, `/start-batch`, `/operations*`, `/extractors` | `/api/proffer`, `/api/entities`, `/api/analysis`, `/api/ai-candidates`, `/api/atomic-tool-actions` | Slice 4: each one gets a direct read or a bridge start, or it is dropped when nothing calls it any more |
| Starter `/case-identity*`, `/discovery/datasets`, `/acquisition/upload*`, `/units` | `/api/case-identity`, `/api/discovery`, `/api/files`, Workbench uploads | Slice 4 |
| Tool gateway, tool runtime, MCP runtime, tool-runner | Agents through ContextForge | Deferred with MCP (Matt 12:16) |
| Brain | AI-chat S5 publish, agent Brain reads | Being removed (backend review §5). It is not rebuilt as a route. |

Until slice 4 lands, the Workbench `/api/*` routes that forwarded to the starter answer 503
("Proffer starter is not configured").

## Planned operations (Codex builds against these)

These shapes are fixed. Paths may still shift slightly before they are served.

| Method | Path | Body / query | Returns |
|---|---|---|---|
| POST | `/v1/extraction/runs` | `{sms_run_id, thread_key}` | `{extraction_run_id}` |
| GET | `/v1/extraction/runs/{id}` | — | Status by stage, counts, cost and time, and a loud error when one occurred |
| GET | `/v1/review/queue` | — | Everything waiting on Matt, across flows. Today `GET /v1/review/pending` covers package runs. |
| GET | `/v1/review/candidates` | `?extraction_run_id=&status=&type=` | Typed objects |
| GET | `/v1/review/candidates/{id}` | — | The candidate, its exact source span, the surrounding conversation, the source run and row indexes |
| POST | `/v1/review/candidates/{id}/decision` | `{action: accept\|reject\|edit, edited?, note?}` | The stored decision. Only on Matt's click. |
| POST | `/v1/activity/{workflow_id}/cancel` | `{reason}` | The cancelled run, with the decider as actor. A failed run is cleared and restarted, never patched. |
| PUT | `/v1/sms/runs/{run_id}/holder` | `{device_owner, backup_holder}` | Later |
