# Deploy plan: Workbench and its backend from the consolidated main

> _Byline: Claude Code · Sonnet 5.5 · 2026-10-26. A plan only: nothing in it has been run. Every fact below was read on 2026-10-26 from Coolify (through the hosted coolify-write server), `git` and the compose/SQL files at `origin/main` 2fbee16a7._
> _Verified 2026-10-26 against propria:modules/Probata/probata/deploy/workbench.yaml#6bb9a11d3d_

## 1. What is running now

| Coolify app | Branch it builds from | Branch on GitHub? | Last good deploy | State |
|---|---|---|---|---|
| workbench | `codex/wb-activity-availability-release-7f6bb49-20261026` | yes | 2026-10-26 09:17 `c85bb4350` | healthy |
| propria-platform-api | `codex/ai-search-live-baseline-20261015` | **no, deleted** | 2026-10-15 `ceb779408` | running, health unknown |
| proffer-starter | `codex/operator-repair-integration-20261015` | **no, deleted** | 2026-10-16 `a3b5453f3` | healthy |
| proffer-worker | `codex/proffer-superindex-runtime-20261014` | **no, deleted** | 2026-10-16 `b9ec9c613` | **exited, unhealthy** |
| propria-tool-runner | `codex/mcp-corrections-20261018` | **no, deleted** | 2026-10-21 `5985ab2bf` | healthy |
| propria-portal | `codex/portal-health-repair-20261011` | **no, deleted** | 2026-10-11 `37151cc89` | healthy |

All six deployed commits are contained in `main`, so a rollback to any of them is possible. The five apps on deleted branches keep running their built images, but **any rebuild or redeploy of them fails until they are repointed to `main`**.

## 2. How far main is ahead of what is deployed

| App | Files changed | Size |
|---|---|---|
| workbench (`modules/workbench`, `deploy/workbench.yaml`) | 290 | +31,345 / -461 |
| platform-api (`server/`, Dockerfile, pyproject, entrypoint) | 65 | +16,874 / -458 |
| proffer-starter (Go engine, its Dockerfile and compose) | 358 | +44,458 / -527 |
| proffer-worker (same engine) | 270 | +32,638 / -490 |

`deploy/workbench.yaml` is unchanged since the deployed commit. The starter compose gains 62 lines and the worker compose 55.

## 3. What has to exist before any deploy

**A. Database changes** (apply as `platform_dba`, each inside a transaction, check, roll back once as a dry run, then apply; additive only):
1. `sql/bootstrap/handler_imessage_html_20261011.sql`: adds `imessage_html` to a CHECK constraint; it refuses to run if the constraint has drifted.
2. `sql/bootstrap/workbench_reader_package_inspection_20261024.sql`: SELECT grants for `workbench_reader` (the reader package inspection).
3. Engine DDL embedded in `modules/engine/postgres/`: `context_collection_native.sql`, `context_collection_registry.sql`, `context_collection_units.sql`, `native_review.sql`, `source_package_review.sql` (and the ELT template `plain_text_document_v1.sql`). The U01 handoff says the parent applies this DDL and grants the exact existing application principal after checking it.
4. `sql/grants/2026-10-16-platform-runtime-duckdb-local-files.sql`: owner decision of 2026-10-16. **Unknown whether it was already applied.** Check first.
5. Not applied: `sql/drafts/0101_knowledge_reconciliation_review.sql` (a draft).

**B. Host preparation on ovh-files.** The new starter compose uses bind mounts with `create_host_path: false`, so the container will not start unless these exist:
- `/data/probata/volumes/proffer/derive-scratch/ai-content` (read-only mount)
- `/data/probata/secrets/analysis-graph/analysis-surreal-user` and `.../analysis-surreal-password`
- the SurrealDB database `fct` / `analysis` on `surreal-case` (port 8471) with a matching user.

**C. Coolify configuration.**
- Repoint the five apps on deleted branches to `main`, pinned to one chosen commit SHA.
- New environment values are mostly defaulted off (`ADAPTIVE_DISCOVERY_ENABLED=false`). The starter needs the `ANALYSIS_SURREAL_*` values, which the compose now sets itself.
- The Workbench API reads new optional settings (`KNOWLEDGE_REVIEW_DECISION_TOKEN_FILE`, `KNOWLEDGE_REVIEW_OWNER_UIDS`, `CONTEXT_SEARCH_DOCUMENT_COLLECTION`, `PLACEMENT_GO_SERVICE_SOURCE`) and the engine reads many more (`DOCUMENT_UPLOAD_PYTHON_RUNNER`, `SOURCE_PLACEMENT_*`, `OBJECT_STORES_JSON`, `AI_CONTEXT_ROOT`, `NARRATIVE_STAGE_RUNNER` and others). **I have not yet checked which of these have defaults and which must be set.** That check comes before step C is final.

## 4. Order

0. **Coordinate.** The parent Codex chat owns release and redeployed the Workbench at 09:17 today. One release writer at a time: either it runs this plan or it stands down first.
1. Pick the commit to deploy (the current `origin/main` tip at that moment) and record it.
2. Database changes (3A), verified by reading back the constraint, grants and new tables.
3. Host preparation (3B).
4. Repoint and deploy, one app at a time, checking each before the next:
   1. `propria-platform-api` (additive API; the Workbench depends on it).
   2. `proffer-starter`.
   3. `proffer-worker` (currently down; confirm why before restarting it).
   4. `workbench`.
5. After each deploy: confirm the deployment finished, the container is healthy, then read container logs from its own start time (not a time window) and load the real user-facing URL.

## 5. Live verification (no mocks, test data purged afterwards)

- Workbench opens, Sources navigation works, the Activity ledger loads.
- A small marked test file goes through Sources into context, is read back through the reader, then removed.
- Imported messages, package inspection, and the document-upload path each get one real call.
- Python tests for the lanes cannot run on the desktop (missing packages). They were run on the VPS by the lanes; run the same suites on the VPS against the chosen commit before deploying.

## 6. Rollback

- Redeploy each app pinned to its previous commit from section 1; all are in `main`.
- Database changes are additive; leave them in place. The duckdb grant has revoke lines in its file.
- Keep the old Workbench branch (`codex/wb-activity-availability-release-7f6bb49-20261026`) on GitHub until the new deploy is accepted.

## 7. Risks found while writing this

- A second release writer (the Codex parent) is active; collision is the main operational risk.
- The worker being down means imports started now would not process; find out whether that is deliberate.
- The Coolify coolify-write connection in this session was rejected; the plan's facts came through the same hosted server by direct request, which is read-only.
