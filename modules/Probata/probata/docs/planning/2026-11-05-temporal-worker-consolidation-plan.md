# Temporal worker consolidation: inventory and proposal (2026-11-05)

> _Byline: Claude Code · Opus 5.5 · 2026-11-05 (ops-sweep lane). Read-only inventory; nothing changed._
> Owner ask (22:17 EST): one worker container for all the Temporal workers; remove what already runs elsewhere.

## 1. Inventory (live, 2026-11-06 ~03:30Z)

All on ovh-files. Temporal server 1.29.7, namespace `default`, retention 30 days. ion-control and ovh-app run no Temporal workers.

| Container (Coolify app) | State | Language | Task queue (pollers) | Registers |
|---|---|---|---|---|
| `proffer-worker` (`d24bb9eoo47qtw9eq1xc6u64`, from main) | Up, 0 restarts, 32 MiB | Go | `proffer-desktop-v1` (workflow + activity pollers) | The Go engine registry: 39 workflows, incl. `ProfferWorkflow`, `SourceReadPreviewWorkflow`, `SuperIndexCycleWorkflow`, `extraction_request_workflow`, `context_graph_workflow`, Toolkit workflows; live log `activity_count=26` (optional groups unconfigured are skipped) |
| `superindex-worker` (inside app `superindex`, `f12skzwshwp85b1k4lbgm0pp`, from main) | Up 13 h, 125 MiB, limit 4 GiB | Python (Intake backend, `casebible_index.temporal_worker`) | `superindex` (activity poller only) | Activities only: `superindex_discover/extract/summarize/embed/publish/graph/commit`, the image activities, `prepare_unit_workspace_activity`, `project_context`, `verify_context` |
| `casebible-inventory-refresh` (`5kwlmmqairdvimt0f6j8omqr`) | Up 3 weeks, 16 MiB | Python (`inventory_refresh_20261006.py`, image `platform-temporal-worker`) | `casebible-inventory-refresh-v1` (workflow poller) | `CaseBibleInventoryRefreshV1`. Runs as root with the docker socket (host inventory). Its schedule is paused by the owner (2026-10-28: "stop daily full snapshot duplication") |
| `proffer-evidence` (`temporal-workers-consolidated`, `f6kiic6d1upammgioqqz2q3h`) | **Stopped** (Exited 2) | Go + Python, two processes under `supervise.py` | `proffer-v1` (Go) and `evidence-pipeline` (Python) | Go: the 2026-10-20 build of the same engine. Python: `server/temporal/worker.py`, workflows `P0DurabilityProbe`, `ClassificationBatchPipeline`, and the Python Activities the Go workflows call (below) |
| `temporal-worker` (`deploy/temporal-worker.yaml`, app `zjutdbcnru2waxu9uiyptqjb`) | No container | Python | `evidence-pipeline` | Same Python worker as above; was folded into the consolidated service on 2026-10-21 |
| `proffer-worker-trial` (`deploy/proffer-worker-trial.yaml`) | No container | Go | `proffer-v1` | Trial copy of the Go worker |

Not workers: `proffer-starter` (HTTP API that starts workflows, `TEMPORAL_TASK_QUEUE=proffer-desktop-v1`), `temporal-server`, `temporal-ui`, `temporal-archive-sync`.

Schedules (both paused): `superindex-cycle` → `SuperIndexCycleWorkflow` on **`proffer-v1`**; `casebible-inventory-refresh-daily-v1` → `casebible-inventory-refresh-v1`.

## 2. The consolidated service's queues

- **`proffer-v1`: served elsewhere.** Its code is the same Go engine that `proffer-worker` runs on `proffer-desktop-v1` (newer build). No workflow started on it in 30 days; its last ones are `SuperIndexCycleWorkflow` runs from 2026-10-15. One catch: the paused `superindex-cycle` schedule still targets `proffer-v1`, so it must be pointed at `proffer-desktop-v1` before it is unpaused.
- **`evidence-pipeline`: NOT served anywhere, and still needed.** The name is legacy; the work is context work. Go code hard-codes it as the queue for its Python Activities: `proffer/context_chunks.go` (`ContextChunksTaskQueue`, the chunking step `ProfferWorkflow` runs before the preview), `extraction/flow/types.go` (timeline projection), `discoveryflow`, `contextgraphflow`, and `approvedwalkflow` (to be retired, not served: owner rule 2026-11-15, no walks). Nothing has polled it since 2026-11-02 01:26Z. Any Go workflow that reaches one of those steps now waits forever (none is running right now; the 25 recent runs were `SourceReadPreviewWorkflow`, which needs no Python).

## 3. Proposal

Go and Python cannot share a process, and they must keep separate task queues (a worker that polls a queue must register every Activity sent there; `profferworker/config.go` refuses `evidence-pipeline` for Go). They can share one container as separate processes; the existing `worker-consolidation/supervise.py` already does this.

**A (default): one `temporal-workers` container, built from main, three processes under `supervise.py`:**
1. Go `proffer-worker` on `proffer-desktop-v1`.
2. Python platform worker (`server/temporal/worker.py`) on `evidence-pipeline`.
3. Python Superindex activity worker on `superindex` (its own venv; the Intake backend has its own lockfile).

One multi-stage Dockerfile (Go build stage plus two Python venvs), one Coolify app, the union of today's binds and secrets, watch paths covering the engine, `server/` and the Intake backend.

Removed after the new container's pollers are up on all three queues: `temporal-workers-consolidated` (stale hand-built image), the `proffer-worker` app, the `superindex-worker` service in the `superindex` app (the API stays), the Coolify records for `temporal-worker` and `proffer-worker-trial`, and `deploy/temporal-worker.yaml`, `deploy/proffer-worker-trial.yaml` (to `to_be_deleted/`). Also: point the `superindex-cycle` schedule at `proffer-desktop-v1`.

Inventory refresh, sub-choice:
- **(i) default:** leave it out. It runs as root with the host docker socket, and its schedule is paused for a redesign; folding it in would give every worker root and the socket. Retire it when the additive inventory replaces it.
- **(ii)** fold it in as a fourth process; the whole container then runs as root with the socket.

**B:** two containers, one Go and one Python (both Python workers in it). Smaller blast radius, still fewer containers than today.

Risks of A:
- One failure restarts all three (the supervisor exits when any child exits). Temporal retries in-flight Activities, but a crash loop in one codebase takes the others down.
- One memory limit for all three; an OOM in the heavy Python worker (semantica, LangExtract, Chonkie) kills the Go worker too.
- Any change to the engine, `server/` or the Intake backend rebuilds and restarts the whole container.
- The Python platform worker has not run since 2026-11-02, and its image was last built 2026-10-20; the first build from main may surface drift (the consolidated Go image already failed on the `raw_duck` → `si` merge).
- Union of secrets: each process sees every mount unless the supervisor's per-process environment keeps them scoped.

Order: build and start the new container → confirm pollers on all three queues and run one real chunking step end to end → stop and remove the old ones → repoint the schedule.
