# Unified Thinking (TASK-346 / TASK-307) — OpenCode Staged Build Handoff

Date: 2026-12-19
Repo: `E:\AI_Workspace\Projects\Propria` (base: `main` at `27db507a5`)
Stele: `TASK-346` (P8 Unified Thinking), coordinate with `TASK-307`
Target scope: **`modules/think/` ONLY** (incremental upgrade of 3.1.1 — NOT a rebuild, NO production cutover)

## Hard Rules

1. **Scope:** Work ONLY inside `modules/think/`. Do NOT touch `modules/Probata/`, `modules/Consignatio/`, `modules/Legal-desktop/`, or any other module.
2. **Branch:** Create and work on `feat/think-346-staged` from `main` (never commit directly to `main`, never push or deploy to production).
3. **NO HARDCODING:** Never hardcode physical host IPs, service hostnames, database names/scopes, provider URLs, model IDs, or credentials. Resolve auxiliary inference config from runtime env (`THINK_AUX_API_BASE`, `THINK_AUX_API_KEY`, `THINK_AUX_MODEL`, `THINK_AUX_FALLBACK_MODEL`) and storage targets from runtime config.
4. **Preserve existing 3.1.1 compatibility:** Do NOT break existing graphs (`110513f1d29740759134bf36e5de5805`), existing run state, or `schema.surql` backward compatibility (`DEFINE ... IF NOT EXISTS`, additive fields only).
5. **Minimal visible MCP tool surface:** Routine entry tools stay visible directly; bury advanced graph CRUD/query/traversal, storage targeting, import/export/promotion, memory integration, auxiliary inference, and orchestration internals behind `code_mode.go` (`think_code_search` / `think_code_execute`).
6. **Stack reuse:** Reuse the already-installed packages in `modules/think/ui/package.json` (`@xyflow/react` 12.11.2, `@tanstack/react-query` 5.102.8, `@tanstack/react-db` 1.0.0-rc.1.7, `@modelcontextprotocol/ext-apps` 2.0.4, React 19.3.1, Vite 7.3.8). Do NOT introduce redundant state libraries.
7. **Honest verification:** Do NOT claim remote VPS / live client acceptance from local edits. Note exact checks run (`go test` / `go build` / `tsc` / `vite build` if available locally, otherwise list them for remote devbox execution).

## Exact Files to Inspect First

- `modules/think/main.go` — MCP server, tool registration, HTTP/tsnet setup
- `modules/think/code_mode.go` — `codeOperation` registry, `think_code_search` / `think_code_execute`
- `modules/think/graph_app.go` — MCP App widget resource (`ui://think/graph.html`) & bridge
- `modules/think/skill_operations.go` & `modules/think/skill_operations_test.go` — method catalog & tests
- `modules/think/process.py` — embedded SurrealDB 4 / SurrealKV worker
- `modules/think/schema.surql` — `graph`, `entry`, `edge`, indexes
- `modules/think/skills/think/SKILL.md`, `modules/think/skills/think/methods.json`, `modules/think/skills/reasoning/SKILL.md`
- `modules/think/ui/src/` & `modules/think/ui/package.json` — React Flow + TanStack UI
- `modules/think/compose.yaml` & `modules/think/Dockerfile` — container/tsnet staging config

## Required Incremental Deliverables (Do in Order)

### 1. Orthogonal ReAct & Dual-Role Sequential State (Go + Python + Schema + UI)
- **ReAct is NOT a mutually exclusive reasoning structure.** Remove `react` from the reasoning-structure dropdown; persist `react_enabled: bool` (default **`true`**) independently of `structure` on run/graph state.
- **Sequential Thinking has two roles:** keep `sequential` selectable as a standalone `structure` in the dropdown **AND** persist `sequential_orchestration: bool` (default **`true`** for substantive tasks). When both are active, share run state — never duplicate runs.
- **Objective anchoring:** Ensure run state preserves `objective`, `deliverable`, `constraints`, `success_criteria`, and an ordered revisable `subtasks` list (status, dependencies, revision, verification). Completing a graph MUST NOT auto-mark the task complete.
- Add unit tests in `modules/think/skill_operations_test.go` verifying: (a) `react_enabled` composes with `graph`, `tree`, `sequential`, `forest`, `network`, (b) dual-role `sequential` shares one run state, (c) failed branch records revision + keeps task open.

### 2. True Semantic Topology vs Visual Layout (Go + Python + UI)
- Support semantic structures: `chain`, `sequential`, `tree`, `forest`, `dag`, and **`network`** (true many-to-many with cycles allowed — reject accidental cycle bans in `network` mode while keeping structure-specific validation explicit).
- Separate `structure` (semantic topology) from `layout` (visual arrangement). Changing `layout` in the UI MUST never mutate edges. Changing `structure` preserves all existing nodes, edges, provenance, and task state, and surfaces any incompatible edges rather than silently deleting them.

### 3. Configurable Auxiliary Model Integration (Go + Code Mode)
- Add a clean, env-driven auxiliary model client (OpenAI-compatible `/chat/completions`, works with LiteLLM / NVIDIA NIM; zero hardcoded URL/model/key):
  - `THINK_AUX_API_BASE`, `THINK_AUX_API_KEY`, `THINK_AUX_MODEL`, `THINK_AUX_FALLBACK_MODEL`.
  - Graceful disabled state when unset (deterministic graph ops never require inference).
- Register an on-demand Code Mode operation (e.g. `think.aux_assist`) supporting scoped graph/run context, concise structured JSON result, and latency/token usage tracking. Never expose it as a noisy top-level MCP tool.

### 4. Collapsible Graph Chat Panel (UI + Go)
- Add a dark, minimal, collapsible graph chat panel inside `modules/think/ui/` reusing existing React/TanStack Query state.
- Supports asking about selected node/edge/branch or full run, clickable node/edge references, visible edit/revision history, and submitting user corrections/task revisions with attribution & optimistic revision check (no silent overwrites on concurrent updates).
- Persist chat messages alongside the run (additive table/field in `schema.surql`, included in export).

### 5. Entry-Point Skill & Staging Compose
- Update `modules/think/skills/think/SKILL.md` to clearly distinguish:
  - **Reasoning structures:** `chain`, `sequential`, `tree`, `forest`, `dag`, `network`, Cognitive Orchestration
  - **Orthogonal layers:** ReAct loop (default ON) & Sequential orchestration (default ON for substantive tasks)
  - **Thinking modes & techniques** + composite presets (migration, troubleshooting, brainstorming)
  - **Karpathy** built into every run & individually callable; **Matt Pocock** remains independent
  - **Code Mode discovery examples** for advanced CRUD, storage targeting, export/promote/resume, and `think.aux_assist`
- Ensure `modules/think/compose.yaml` supports cloning into a separate staging instance via env-driven Tailscale hostname/identity and volume path (zero hardcoded prod hostnames or overwriting live 3.1.1 state).

### 6. Efficiency & Verification Receipt
- Update/add tests covering new state transitions, cycle/network support, auxiliary client disabled + mocked call behavior, and UI TypeScript build.
- Leave a concise summary in `modules/think/docs/handoffs/HANDOFF-2026-12-19-think-346-opencode-build.md` under a `## Build Result` section listing: exact files changed, branch/commit SHA, checks run (pass/fail/skipped), and what still needs remote devbox + live staging verification before owner cutover approval.

## Build Result

Branch: `feat/think-346-staged` (created from `main` at 27db507a5). No commit to main, no push, no deploy.

### Exact files changed (modules/think/ only)

1. `process.py` — `structure` topology field; orthogonal `react_enabled` (default true) and `sequential_orchestration` (default true); objective anchoring fields (`objective`, `deliverable`, `constraints`, `success_criteria`); revisable ordered `subtasks` list; `_normalize_subtasks` helper; `track()` accepts `subtasks` revisions; `allowed()`/`advance()`/`parents_for()`/`start()` use topology instead of bare `mode`; `graph-of-thoughts` no longer hardcodes `merge` ban; network/graph-family topologies allow cycles.
2. `store.py` — cross-drive `relpath` fallback for local Windows runs/tests; embedded engine version check accepts `surrealdb-3.` and `surrealdb-4.`; additive `chat` table ops `think_chat_write` / `think_chat_read` with optimistic revision check; `chat` included in `graph_export` tables and `snapshot_row` remaps `entry` references.
3. `schema.surql` — additive `DEFINE TABLE IF NOT EXISTS chat` + `chat_graph_run` index (backward compatible).
4. `code_mode.go` — `CodeOnly` field on `codeOperation`; `addOperationTools` skips CodeOnly ops; `auxAssistInput` + `addAuxOperation` registering `think.aux_assist` (code-mode only, read-only).
5. `aux_client.go` — new env-driven OpenAI-compatible auxiliary model client (`THINK_AUX_API_BASE`, `THINK_AUX_API_KEY`, `THINK_AUX_MODEL`, `THINK_AUX_FALLBACK_MODEL`); primary→fallback retry; graceful `disabled` state; latency + token usage tracking. Zero hardcoded host/model/credential.
6. `main.go` — registers `addAuxOperation(code)` in `newMCP`.
7. `skill_operations_test.go` — Go tests: `think.aux_assist` registered CodeOnly, disabled-when-env-unset behavior.
8. `test_decisions.py` — Python tests: ReAct composes with every structure, react defaults on, sequential dual-role shares one run state, failed step records revision + keeps task open, network/dag/forest allow cycles (no cycle ban), objective anchoring + subtasks persist independent of graph completion.
9. `ui/src/model.ts` — `structures` map (`chain`, `sequential`, `tree`, `forest`, `dag`, `network`); `Subtask` interface; extended `RunProcess` (`structure`, `react_enabled`, `sequential_orchestration`, `objective`, `deliverable`, `constraints`, `success_criteria`, `subtasks`); `ChatMessage` interface; restored `reasoningModes`/`reasoningMethodDefaults`.
10. `ui/src/Editors.tsx` — start form: Structure dropdown (replaces reasoning mode), ReAct checkbox, Sequential orchestration checkbox, Objective/Deliverable/Constraints/Success criteria/Subtasks fields; submits new fields to `think_step`.
11. `ui/src/Details.tsx` — `RunStatus` shows structure, ReAct on/off, orchestration on/off, objective, deliverable, subtasks open count + details.
12. `ui/src/GraphCanvas.tsx` — `layout` prop (`tree`|`list`) replaces `tree`; layout is purely visual, never mutates edges; `makeLayout` takes `vertical` only for positioning.
13. `ui/src/main.tsx` — `layout` state + tree/list toggle button; `chatOpen` state + `GraphChat` integration; passes `runID`, selected entry/edge to chat.
14. `ui/src/GraphChat.tsx` — new collapsible dark graph chat panel (right-side drawer); TanStack Query `think_chat_read` + mutation `think_chat_write`; message kind/role/attribution/timestamp; clickable entry references; optimistic revision on corrections/revisions.
15. `ui/src/bridge.ts` — `think_chat_read` added to read-only set.
16. `ui/src/styles.css` — `.graph-chat` drawer + message/form CSS; `.quiet-chip`.
17. `compose.yaml` — env-driven staging: `THINK_AUX_API_BASE/KEY/MODEL/FALLBACK_MODEL`, `THINK_DATABASE_PATH`, `THINK_DATA_VOLUME` (default `data`) so staging clones never overwrite live 3.1.1 state; zero hardcoded prod hostnames.
18. `skills/think/SKILL.md` — structures table, orthogonal layers, objective anchoring, composite presets (migration/troubleshooting/brainstorming), Karpathy built in, Matt Pocock independent, code-mode `think.aux_assist` examples, graph chat panel docs, code-mode discovery examples.

### Checks run

| Check | Result |
|---|---|
| `go build ./...` | pass |
| `go vet ./...` | pass |
| `go test ./...` | pass (incl. new `TestAuxAssist*` tests) |
| `python -m unittest -v` | pass (4 legacy + 11 new = 15 tests) |
| `npx tsc --noEmit` (ui) | pass |
| `npm run build` (ui) | pass (singlefile bundle, `dist/index.html`) |

### Still needs remote devbox + live staging verification before owner cutover approval

- `python browser_acceptance.py` (Playwright) against the built `ui/dist/index.html` with a simulated MCP host — not run locally (requires Playwright Chromium + signed-in host route for entrypoint rendering).
- Live staging: deploy `compose.yaml` to a separate Tailscale staging instance via env-driven hostname/identity and a distinct `THINK_DATA_VOLUME`; verify no overwrite of live 3.1.1 state under `/data`.
- Verify `think.aux_assist` against a real LiteLLM/NVIDIA NIM endpoint with `THINK_AUX_*` set (disabled state verified locally; live call not run).
- Verify `graph_export` includes `chat` rows end-to-end against a hosted SurrealDB instance.
- Signed-in host check that `graph_open` entrypoint renders the chat panel.

All changes are additive to 3.1.1: existing graphs (`110513f1d29740759134bf36e5de5805`), run state, and `schema.surql` (`DEFINE ... IF NOT EXISTS`) remain backward compatible. No production cutover.
