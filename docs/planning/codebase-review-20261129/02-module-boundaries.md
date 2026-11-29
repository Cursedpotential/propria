# 02 — Module boundaries (codebase-design vocabulary)

This review is built on the module map in `01-structure-and-debt.md`. It uses the codebase-design terms:
**module**, **interface**, **depth**, **seam**, **adapter**, **leverage** and **locality**. The deletion test is
"does deleting it concentrate complexity, or only move it?" Every replacement below reuses an existing owner
from the audit's *Proposed ownership* table. No new layer is proposed.

| # | Current seam | Problem | Deeper module that replaces it (existing owner) |
|---|---|---|---|
| B1 | **Temporal queue names**. Literals live in Go (`superindex/workflow.go:15`, `runtimeapi/datasets.go:94`, `starter/datasets_composition.go:19`, five `evidence-pipeline` sites), Python (`container_api.py:319…`, `native_chatgpt_api.py:201`, `server/temporal/worker.py:63`) and deploy YAML (`exec.yaml:339-340`, starter :59, worker :115) | No locality: one queue change touches about 15 files across 3 languages, and the defaults disagree today (`proffer-v1`, `proffer-desktop-v1`, `superindex`) | **The one Go worker as the only queue owner.** Use one queue (`TEMPORAL_TASK_QUEUE`, required, no default; `profferworker/config.go:159` already does this). Python producers read the same env var and carry no fallback. Delete the `superindex` and `evidence-pipeline` queues once histories drain |
| B2 | **Two engines**: the Go Proffer worker plus the Python `server.temporal.worker` | Breaks "one engine". Two adapters for one seam, and only one of them is wanted | Go worker plus Python child steps (`server/pystep.py`), which already exist. Move any live `evidence-pipeline` activity into a pystep and delete `server/temporal/` and `deploy/temporal-worker.yaml` |
| B3 | **`engine/superindex` package** owns workspace, intake-unit, native ChatGPT and placement workflows under a dead name, and `packageprocess` imports it | Its name hides what it owns. Callers must know a dead system's name | Rename/move into `packageprocess` and `proffer` (the owners already called). Keep the registered type names only where replay needs them |
| B4 | **Settings per deployment**: `exec.yaml`, `workbench.trial.yaml`, `proffer-starter*.yaml`, `proffer-worker*.yaml`, `brain.yaml`, `memory-mcp.yaml`, plus `settings.py:46-176` code defaults with tailnet IPs | Shallow: each manifest re-declares the same hosts, bucket, roots and queue, with "must match" comments instead of one source | **One shared deployment env set** (the audit's "deployment-owned mapping"). Each value is declared once (Coolify shared env, or one rendered profile) and the manifests reference it. Code defaults become empty and the value is required. No new service |
| B5 | **Bucket and storage identity** in nine Python constants plus Go activities plus TS `search-model.ts` | No locality | ContainerStudio `locations.py:44/:144` already reads `CS_SOURCE_BUCKET`. Make it the single reader in Python and import it everywhere. Go reads `SOURCE_PLACEMENT_BUCKET` |
| B6 | **Model selection**: `ai_content_provider.py` literals and equality checks, `model_catalog.py`, memory-mcp, CocoIndex, Intake `embedders.py`/`config.py`, chat-rag-surreal, Portkey JSON, Brain | Several adapters, and they disagree (the dead model is still a default) | **Existing `registry/embedding.yaml` plus the LiteLLM aliases.** Callers pass an alias only. Delete the equality checks. Portkey configs are deleted if unused (needs verification) |
| B7 | **Holdings access**: one broker process with two rclone file servers (8315 read-only, 8316 writable), two credential sets and two config examples | Splits at the infrastructure level. The owner rejected this on 2026-11-29 (Engram `conv_0vJmrj0toHs9M5QK5e0ic`) | **One storage deployment, one file server** with one credential set. Separation happens at the **tool server**: the existing read MCP tool server is the default, and a separate read-write tool server is the deliberate switch. Delete the 8316 server, the `-write.json` mounts and `INTERNAL_OWNER_DAV_ADDR`. No added guards |
| B8 | **Workbench web transport**: 91 files call `fetch(` directly beside about 75 `*-client.ts` modules | Shallow and duplicated: auth, error, base-URL and abort handling are repeated per call site | **The existing `lib/api-client.ts`** becomes the one transport module. Page code calls typed domain functions. Streaming, range and upload stay as their own functions inside it |
| B9 | **Workbench API → Platform**: in process in the combined app, with an HTTP adapter (`spine_client.py`, `runs.py`) kept for the stopped standalone profile | One adapter in real use. The second is a hypothetical seam ("one adapter = hypothetical seam") | Keep the in-process adapter. Delete the standalone profile and its HTTP adapters unless the owner wants it kept (open decision) |
| B10 | **Contracts in Go, Python and TS**: format aliases (`format_ids.go:21`), message record (`message_record.go`), run/stage enums, pystep table, `types.ts` (2,148 lines) | Each change needs 2–3 hand edits plus a parity test | **Generate from the existing owners**, as was already done for routes: `formats.yaml` → Go/TS IDs; `canonical_message.v1.schema.json` → Go struct; OpenAPI → TS types (extend the existing generator) |
| B11 | **Studio browser prefix** `/api/studio/api` spelled in `studio-client.ts:11` and `upload-client.ts` | Duplicated literal | One exported constant in `studio-client.ts`; `upload-client` imports it. Rename the `/superindex` route to `/search` |
| B12 | **Legal web**: typed client for two pages, raw `fetch(legalApiBase())` in four more | Same as B8, smaller | Extend `lib/api/client.ts`. Delete the Agno client, route and status caller in the same change |
| B13 | **Dead adapters still wired**: Neo4j (`semantica_wiring.py`, `retained_graph.py`, `proposal/model.go:39`), registrars (`tool-runner/register_*_search.py`), stale `intake/mount.py` comments, `container_api.py` (test-only) | Passes the deletion test: removing them concentrates nothing, it only removes code | Delete them. SurrealDB graph is the owner |

Not proposed: a shared "config service", a gateway wrapper, an extra guard on Holdings, or a new client
library. Each fix deletes code or points callers at an owner that already exists.

## Stele cross-reference

- B1, B2, B3, B4, B9 → **TASK-27** (in_progress, codex). Its scope ("remove redundant active paths, no retired
  production caller") already covers them, and the code shows they are not finished.
- B5 → **TASK-27** and **TASK-25** (Drive/dedup migration, open). The bucket may change if adopted packages
  move to Drive, so do B5 before that move.
- B6 → **TASK-37** (open, unclaimed) and TASK-16. **No task owns** the sweep of the dead model.
- B7 → **TASK-68** and **TASK-69** (in_progress, codex). **Status contradicts the ruling:** these lanes built
  the two-server split. They need re-scoping to the 11-29 ruling.
- B8, B11 → **TASK-72** (in_progress, UI prototypes) partly. **No task owns** consolidating web transport in
  the current Workbench (UX-002 points to "existing Workbench/modularity lanes", meaning TASK-27).
- B10 → **TASK-19** (in_progress) and TASK-21.
- B12 → **TASK-38**, TASK-35.
- B13 → Neo4j: **no task**. Registrars: TASK-69.

## Engram cross-reference (read-only, project Propria)

- B7: owner ruling 2026-11-29, `conv_0vJmrj0toHs9M5QK5e0ic`. The earlier 2026-11-28 instruction "scoped
  read-only access for B2 and Drive" (`conv_ayPdHbHNI9mT7LfI6rqG1`) is superseded by it.
- B4/B5/B6: owner 2026-11-24, "no patching, no hardcoding, one source" (project memory
  `no-patching-no-hardcoding-one-source.md`).
- B2: owner 2026-11-16, "ONE engine: Go wraps Python; no Python worker" (memory `one-engine-per-language.md`).
- B3/B13: owner 2026-11-24, "dead means removed now" (memory `dead-means-removed-now.md`). Neo4j is dead
  as of 2026-11-09 (DEAD-PIVOTED).
- No recommendation here contradicts a recorded ruling. One caution: the Temporal replay marker
  (`proffer/workflow.go:46`) and registered type names must survive until histories drain. That is a
  technical constraint, not a guard.
