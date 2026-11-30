# HANDOFF 2026-11-29 — Simplification items 2-7 (codebase review 2026-11-29)

Source: `docs/planning/codebase-review-20261129/` (README, 01, 03). Orchestrator: Claude Code · Opus 5.5, Sonnet workers.

## DEAD
- Python Temporal worker `server.temporal.worker` (queue `evidence-pipeline`): removed from code and from the live proffer-worker container.
- Neo4j runtime code (retained_graph, graphiti_case_client, Neo4j wiring, `DestinationNeo4jGraph`).
- Standalone Workbench profile `deploy/workbench.trial.yaml` (Coolify app `workbench` was already stopped).
- `superindex` and `evidence-pipeline` as Temporal queue names.
- `nvidia/nemotron-3-embed-1b` as a default in runtime code.

## PIVOTED
- proffer-worker image: no supervisord; the Go worker is the entrypoint and runs all 69 Python steps as child processes.
- Queue: one setting, `TEMPORAL_TASK_QUEUE` (live `proffer-desktop-v1`), required with no default in exec, proffer-starter and proffer-worker compose files.

## RULINGS applied
- One engine, Go wraps Python (owner 2026-11-16). Dead means removed now (2026-11-24). One source, no hardcoding (2026-11-24). Embedding model `nvidia/nemotron-3.5-embed-1b` defined once.

## UNCOMMITTED
- Not mine, left alone: Holdings agent files (`deploy/filestash/*`, `deploy/duckdb-elt/*`, `deploy/docker/contextforge/*`, its handoffs).
- Two files from a remote merge are absent from my working tree but present in HEAD: `docs/handoffs/HANDOFF-2026-11-29-holdings-integration-closeout.md`, `HANDOFF-2026-11-29-private-extraction-closeout.md`. Restore with `git checkout -- <path>`; do not commit their deletion.

## BLOCKED ON OWNER
1. Item 6: where shared values live (Coolify shared environment variables or one profile file). No existing single mechanism serves; item stopped per brief.
2. Item 4 remainder: about 20 Workbench write routes (case_management, flags, repairs, inspect entity/verify, evidence search, run review/continue/abort, health deps) still call the Platform API over HTTP through `spine_client`, looping back to the same process. Give them in-process paths, or keep?
3. Item 7 remainder: chat-model literals in `server/analysis/ai_content_provider.py` (PRIMARY_MODELS, BACKUP_MODEL, OPENROUTER_FREE_MODEL) and `DEFAULT_SEGMENT_MODEL`, `LITELLM_RERANK_MODEL`. No chat-model registry exists; move to LiteLLM aliases (`default`, `nemotron-fast`)?
4. Native ChatGPT export path: live UI and Intake routes call it (gated by `PROPRIA_NATIVE_CHATGPT_STUDIO_DISPATCH_ENABLED`), but its three Activities are unregistered on the Go worker. Register or delete?
5. Portkey: still deployed (`deploy/portkey.yaml`, LibreChat needs `PORTKEY_CHAT_CONFIG`); not deleted.
6. LiteLLM live DB still holds the dead-model route and `config.json` still bakes it; change only via `render_compose.py apply` plus redeploy.

## Per item

| # | Item | State | Commit | Stele |
|---|---|---|---|---|
| 2 | Delete Python Temporal worker | Done, deployed, verified | `720fce8ac` (+490/-2057) | TASK-259 |
| 3 | Remove Neo4j code | Done, deployed with Platform API | `f3a35a5c3` (+33/-1893) | TASK-260 |
| 4 | Drop standalone Workbench profile | Partly: profile + read fallbacks removed; write routes held | `7a91adb7e` (+97/-378) | TASK-261 |
| 5 | One queue | Done; deploys in flight at writing, see Stele | `5431e32dc` (+43/-50) | TASK-262 |
| 6 | Declare values once | Stopped: owner choice of mechanism | — | TASK-263 open |
| 7 | Models from registry | Embedding done; chat literals held | `860103b24` (+60/-43) | TASK-264 |

### Evidence
- Before item 2 (read-only, 2026-11-29): `temporal task-queue describe evidence-pipeline` showed one poller (python worker in proffer-worker); `temporal workflow count TaskQueue="evidence-pipeline"` = 0 and `="superindex"` = 0; superindex had no pollers.
- After item 2 deploy (`svbzxgzfsa25xmsnwpzfswqy` finished): proffer-worker log "step runner ready steps=69", "Started Worker TaskQueue proffer-desktop-v1", Python child `platform_schema_setup_activity` exit 0 at start; evidence-pipeline has no pollers; proffer-desktop-v1 polled by the new worker. Build ran `server.pystep --check` and the Go `superindex`/`profferworker` tests.
- Platform API deploy (`1y0szekgbmlrtkntcwjtrmtq`): container healthy, `/health` 200, Workbench routes 403 without credentials (authenticated Workbench reads not exercised).
- Item 5: live platform-api had `TEMPORAL_TASK_QUEUE=superindex` (a queue with no pollers); Coolify env set to `proffer-desktop-v1`. proffer-starter already had `proffer-desktop-v1`.
- Devbox tests: listed in each commit message.

### Risks to watch
- Item 2 moved activities off `evidence-pipeline` without `GetVersion`; no open executions existed on that queue, so replay exposure is low but not proven for workflows on other queues that once scheduled there.
- memory-mcp now requires `LITELLM_EMBED_MODEL`; no Coolify app exists for it today.
- Intake CLI now requires `NIM_EMBED_MODEL` and `TEMPORAL_TASK_QUEUE`.

## Resumption plan
Get owner answers 1-6, then: item 6 with the chosen mechanism; finish items 4 and 7. Delete devbox dirs `/home/kasm-user/work/simplify-20261129/item2*`, `item3`, `item4`, `item7` (about 0.6 GB) after review.
