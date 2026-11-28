# Live Workbench test findings — 2026-11-05 20:30 EST

> _Byline: Claude Code · Opus 5.5 · 2026-11-05. Read-only pass against the live Workbench (`https://workbench.tilapia-skilift.ts.net`), no Stage/Accept/Process clicks, no data writes._

## What is live versus main

| App | Live commit | origin/main ahead by |
|---|---|---|
| propria-platform-api (rz41, serves the Workbench UI and API) | `5c2db1612` (deployed 15:44 EST) | 56 commits; 64 files, +7,488 lines in server/workbench/ContainerStudio |
| superindex (Python worker) | `8a34435d3` (14:52) | 63 commits; 17 files, +1,850 lines in Intake backend + engine |
| proffer-worker (Go) | `8a34435d3` (14:47) | same |

Nothing from the afternoon's Codex lanes or the overview rebuild (`7ab80cc27`, `de33f9fda`) is live. Every "done" claim today stops at commit or VPS-snapshot level.

## Breakages found on the live site

1. **`/knowledge` renders a blank light-colored page.** All APIs it calls answer 200 (`/api/matters` in ~470 ms), so this is a front-end crash, and it ignores the dark theme.
2. **`/case` stays on "Reading the registry…".** `/api/case-identity` answers 200 in ~1 s with the right matter (Salem v. Kinzel, 2025-53985-DC), so the page never consumes the response. It also still sends `mode=LIVE`, although Dev/Live mode was removed 2026-10-31.
3. **Search & Read in the workspace rail drops you into the old Probata shell** (`/read`, blue-gray, different sidebar: Workspace / Sources / Activity / Library & Review / Case). It shows "No ingested category placements are available", while `/api/context/categories` returns an empty list even though one ChatGPT export was processed and is cataloged.
4. **Activity shows "No imports".** `/api/proffer/operations` returns `items: []`, but the native ChatGPT export (23 conversations, 658 nodes) was run today. Either that run is not recorded as an operation or the list reads a different store.
5. **Knowledge review is down:** `/api/knowledge-review/inbox` → 503 "knowledge review owner identity is not configured" (missing env setting on rz41).
6. **The native ChatGPT reader API is not live:** `/api/context/native-chatgpt/{unit}/conversations` → 404; without `/api`, 403 "Send the X-Propria-Subject header". The Context reader work (Codex S02) needs the 56-commit deploy.
7. **Container Studio live stream is not live:** `/api/studio/api/live` → 404 (the reconnect/refresh work is undeployed).
8. **`/api/proffer/workspace/units` → 405** on GET; something in the old UI still calls it.
9. **The workspace rail does not change the URL** on the live build (every module stays at `/workspace`), so refresh and the back button lose the place. Fixed on main by the Codex shell work; not deployed.
10. **Expanded Sources layout (Matt's 19:57 screenshot):** the Organize pane on the right overflows: long names wrap with large vertical gaps, a horizontal scrollbar appears, and the kind labels (`human_conversation`, `ai_conversation`) wrap across lines. The listing columns (Select / Name / Kind / Bytes) leave Name centered in a very wide column, and Bytes shows only dashes for folders. The pane is still unstyled to the reference.

## Catalog reality check

- `/api/unit-catalog` total is **1** (the ChatGPT export, category `ai-chats`); `/api/studio/api/containers` lists 58 working containers. Everything else is pre-intake.

## Not yet tested

- Sources Stage → Accept → reload (writes; needs Matt's say-so).
- Timeline, Graph, Claims modules beyond their headings (they render placeholders).

## Domain review: SI (Superindex search), reported by its session ~20:40 EST

- **Done and live:** Postgres full-text + pgvector search (482,261 chunks, 447,730 vectors, 28,733 image patches); the superindex container runs `8a34435d3`, and its search files match main. 9/9 live probes 200; MCP `superindex_chunks_search` / `superindex_messages_search` return Postgres results; the Workbench casebible leg returns citations.
- **Not done:** LOG.md entry and TODO items 599/585 (close) and 584 (update); no tests on the Postgres path (`pg_search`, `search_messages_pg`); image search and the filesystem MCP lane still on Weaviate; plugin 1.4.0 `superindex_content_search` / `catalog_search` not verified live.
- **Broken / risk:**
  - Keyword ranking re-computes `to_tsvector` on ~3.5k matches (5.7 of 5.85 s). "parenting time" through the Workbench leg took 13–22 s against a 10 s timeout, so it can time out.
  - A scrambled binary chunk ranks #2 for "Katrina Kinzel" (1,901 chunks are >20% non-text). The fix must be content-based: no path/folder filtering (owner, 11:41 EST).
  - `/messages` "Katrina Kinzel" ranks long AI-chat documents above her actual texts.

## Domain review: CC (Catalog / Dremio mode of Sources), reported by its session ~20:45 EST

- **Verdict:** code works and tests pass on main (catalog-mode + studio-intake contracts 21/21, `tsc` clean); not finished.
- **Live:** `/api/unit-catalog` 200 (total 1), `/api/live/status` studio + catalog "live", `/api/studio/api/health` ready; Catalog mode renders the tree and lists the one ChatGPT unit. The earlier register → appears without reload → open → purge proof (receipt 4) stands.
- **Not deployed:** 23 web commits after the live `5c2db1612`, including 51af561a3 (open package → Process card), 11fd9e0a7, a87fd00b0 and 7ab80cc27. The live page still says "Back to workspace".
- **Not built:**
  - Type folder and container are guessed from the declaration's home key. An accepted but unplaced package shows "Not in the Case Vault yet / No container recorded" even when it has a type and a container (the live ChatGPT unit is an example). The plan says to read the C4 accepted-container record.
  - Lineage is incomplete: the original vault/v1 path and version use field names no code writes, there are no processing-run IDs, and wiki/label writes have no routes.
- **Broken next door:** preview and raw for `b2://` member URIs return 403 (Intake / Container Studio side).

## Domain review: CS (Container Studio detection, file tree, C2–C4), reported by its session ~20:40 EST

- **Verdict (Matt, 22:15 EST, overrides the session's own read):** detection and containerization are **still very broken**. The endpoints below answer, but answering is not working detection; the session's "done" claim does not stand. Everything added after 15:44 is also undeployed.
- **Endpoints that answer live (not proof of correct detection):** SMS Backup detector (`/containers/ctr_3be472f4…/view` and `/tree` 200, 298 packages); detector fixes 4f433e45, 3d6003be4; test-Accept purge confirmed (404); Takeout part sets C2 (`/takeout/sets` 200: 65 sets, 606 parts); file tree and view; `/health` ready; Stage 2 Sources browsing b55c6a965.
- **On main, not deployed (live 404):** membership commands and manifests 2df9a8a7f (`/membership/proposals/{pkg}`, `/containers/{id}/membership`); rescan proposals 70379e122; placement 8609bac11 + dd8673657 (`/placement/volume`; only the Unity volume registration is live). The Sources UI and membership client (11fd9e0a7, 6237d412d, 2612d71b1, b20546862, a87fd00b0) are held for the owner's design decision; the final candidate 203eb9923 has no pass receipt.
- **Waiting on Matt:** the C4 si mark DDL for Accept; merging the old generic sms row `ctr_1278ed6f…`, which is still live beside the new one.
- **Not built:** C5 move, Seal, native consumption of a frozen revision, and adoption commands for rescan deltas.
- **Tests (clean worktree, desktop):** 223 passed, 22 errors. All 22 are embedded-SurrealDB tests that pin surrealdb 3.0.0b10; the desktop has 3.0.0b8, so this is environment only and was not re-run on the VPS. Codex receipts claim 47 placement and 28 rescan tests passed on the ovh-files devbox.
- **Broken:** nothing in the deployed code. The SMS detector commit is on main twice (b42cf758d and f4e163c94, identical; harmless).

## Domain review: BE2 (repin, CP steps 3–4, purge), reported by its session ~20:48 EST

- **Verdict:** mostly done; 3 open items and 1 test-environment problem.
- **Done and live:**
  - Repin: Intake and the Platform API both pin surrealdb 3.0.0b10, with an override for surrealfs's b8 pin (fad97462b).
  - Purge route: 6816779cd + 8587a8832 (include_processed, dry_run) are deployed on rz41. `POST /api/unit-catalog/commands/purge` is in the live OpenAPI, and the test unit +12025550197 is gone.
  - Step 3a/3b: the Platform API serves the Intake `/context/*` routes in-process (63ff18747, 578c3de9a, 3beede6e2).
  - Step 3c: the Superindex answers 404 for `/context/unit-catalog`. The route removal landed inside an unrelated search commit (027e12405); the later b4aea3bc1 and its revert didn't restore the routes.
  - Step 4: proffer-worker points `INTAKE_CONTEXT_BACKEND_URL` at rz41 :9071 (2b851b147). **proffer-worker is now deployed at `fd69a09b5`** (deploy 2971), newer than the `8a34435d3` noted at the top; its app status reads "running:unknown".
- **Not done / not verified:**
  - The Superindex still mounts `/workspaces`. It can come off now that 3beede6e2 is live.
  - `/surrealfs-dav` is on both apps; whether OpenList and Brain have been repointed is unverified.
  - The purge receipt row and the `/api/live` DELETE event have no GET to observe.
  - No one has checked whether a Coolify env value overrides proffer-worker's `INTAKE_CONTEXT_BACKEND_URL`.
- **Test environment:** test_intake_mount's version gate fails in the desktop uv venv (FastAPI 0.136.3 against 0.141.1 in requirements.txt). The devbox passes 20/20 (BE2-BOOT-GATE).
- **Answer to its question:** unit `206f286e-73be-5f6b-ab8f-81635e1b0f7d` is **real**: Matt's ChatGPT export (`casevault.ai_chat_intake.original_mattsalem85`, pinned B2 original, 23 conversations). It is not test data. Do not purge it.
- **Open for Matt:** take `/workspaces` off the Superindex now?

## Domain review: BE (one Probata backend, CP steps 2–4), reported by its session ~20:50 EST

- **Verdict:** mostly done and live; not finished.
- **Done and live:**
  - The Workbench is served by the Platform API (rz41 at `5c2db1612`).
  - SurrealDB SDK 3.0 is in the image.
  - The Intake routes are moved onto the Platform API, which refuses requests without identity and returns 200 when signed (test_intake_mount 10 passed).
  - The Superindex copies of those routes return 404.
  - proffer-worker at `fd69a09b5` points at :9071.
  - The purge route with its cascade: the test Accept is fully gone (unit, B2 and CS container).
  - `/workspaces` calls Intake in-process.
  - The duplicate-key deploy guard is live.
- **Not done:**
  - The CaseBible context leg is deployed and reports itself configured, but no live keyword or hybrid query has been run through it (`live_verified: false`).
  - **Opening a real workspace returns 503 "Shared source placement is not configured"** from the Go proffer starter: placement was made opt-in in 35140b6ed and its settings don't exist yet.
  - `/workspaces` (waiting on a log watch) and `/surrealfs-dav` (still read by the Unity trial) are still on the Superindex.
  - The proffer-worker repoint has never been observed on a real package or SBV run.
  - uv.lock (FastAPI 0.136.3) and requirements.txt (0.141.1) disagree; owner decision.
- **Failing tests (nothing failing live):**
  - The DuckDB pin test expects `==2.0.0`; 99c72aa41 changed it to `>=2.0.0`.
  - Intake test_package_process: 2 of 49 fail. A started-package route returns 503 where 202 is expected, and the DuckDB template-format set lacks `bracketed_message_transcript_v1`; environment or code is undetermined, and these routes now run in the Platform API.
  - test_proffer_deploy_contract: 3 fail with `KeyError CASEBIBLE_R2_CONFIG_PATH`; already routed.
