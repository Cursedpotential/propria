# Unified Thinking (TASK-346 / TASK-307) — Pass 2 Complete Gap Closure (Typed & Efficient)

Date: 2026-12-19
Repo: `E:\AI_Workspace\Projects\Propria` (branch: **`feat/think-346-staged`**, base: `1335672cb`)
Scope: **`modules/think/`** + one concise primary-skill section in root **`AGENTS.md`** ONLY. Do NOT touch `modules/Probata/`, `modules/Consignatio/`, `modules/Legal-desktop/`, do NOT push, do NOT deploy.

## Hard Rules

1. **Stay on `feat/think-346-staged`.** Never commit to `main`, never push, never deploy.
2. **NO HARDCODING:** Zero hardcoded host IPs, DB names, provider URLs, model IDs, or credentials. All aux inference resolves from `THINK_AUX_API_BASE`, `THINK_AUX_API_KEY`, `THINK_AUX_MODEL`, `THINK_AUX_FALLBACK_MODEL`.
3. **Preserve 3.1.1 backward compatibility:** Existing saved runs (including legacy `structure: "react"`) must still load cleanly; `schema.surql` remains additive only (`DEFINE ... IF NOT EXISTS`).
4. **Type everything cleanly:** Use explicit Go structs + JSON schemas (`code_mode.go`, `aux_client.go`), Python typed dicts/validation (`process.py`, `store.py`), and TypeScript interfaces/unions (`ui/src/model.ts`).
5. **Keep top-level MCP tool surface minimal:** All new Cognitive Orchestration & auxiliary operations MUST be `CodeOnly` (discoverable via `think_code_search`, callable via `think_code_execute`), NOT noisy top-level tools.

## Exact 6 Deliverables (Close Every Missed Gap from Audit)

### 1. Strict 4-Category Taxonomy + Remove `react` from Active Structure Dropdown
- **Reasoning structures (`structure`):** `chain | sequential | tree | forest | dag | network | cognitive_orchestration`. Remove `react` from the active UI dropdown (`ui/src/model.ts`, `ui/src/Editors.tsx`) while keeping read-only compatibility in `process.py` for legacy runs (auto-mapping legacy `react` to `react_enabled: true`).
- **Thinking modes (`thinking_modes: string[]`, multi-select within ANY structure):** `systems | second_order | first_principles | critical | lateral | divergent | convergent | causal | counterfactual | analogical | abductive | deductive | inductive | reflective`.
- **Analytical techniques (`techniques: string[]`, composable):** `pre_mortem | thought_experiment | hypothesis_testing | devils_advocate | five_whys | scenario_analysis | assumption_testing | decision_matrix`.
- **Execution & orchestration controls:**
  - `react_enabled: bool` (default **`true`**, always composable on top of every structure)
  - `sequential_orchestration: bool` (default **`true`**, **dual-role**: selectable as standalone `structure` AND as overlay checkbox sharing one run state — never duplicate runs)
  - `depth: "adaptive" | "micro" | "focused" | "full"` (`micro` runs silently)
  - `manual_lock: bool` (manual choice is **never** overridden by the router)
  - `layout` stays strictly separate from `structure` (layout changes never mutate edges).

### 2. Real Typed `Cognitive Orchestration` Operations (`CodeOnly`)
In `code_mode.go` (with Go input/output structs derived via `jsonschema.For[T]`), register:
- `think.orchestrate` — coordinates a selected structure + modes + techniques + specialist roles + shared run state.
- `think.ultrathink` — deep multi-stage structured pass anchored to `objective` / `deliverable` / `success_criteria`.
- `think.multi_perspective` — typed multi-angle evaluation with distinct speaker/role labels.
- `think.constructive_dissent` — structured adversarial / counterargument pass surfacing failure modes and alternative readings.
Keep each operation lightweight, deterministic where possible (zero mandatory LLM call), and fully persisted onto the active graph/run.

### 3. Selective Slash Commands + Searchable Interactive Command Menu (MCP + UI)
- Define one typed command registry (Go + TS shared shape) with **only selective high-value shortcuts**:
  `/think`, `/sequential`, `/graph`, `/second-order`, `/counterfactual`, `/hypothesis`, `/experiment`, `/compare`, `/resume`, `/history`, `/menu`.
- Expose `think.commands_list` (`CodeOnly` typed discovery with `query` + `category` filter) returning name, description, args schema, and target operation/preset.
- Build a dark, minimal, searchable **CommandMenu** component in `modules/think/ui/src/CommandMenu.tsx` (opened via `/menu` or button in header) letting the user click/run shortcuts, select presets, or jump to history/resume.

### 4. Clickable Composite Workflow Presets (`ui/src/model.ts` + `ui/src/Editors.tsx`)
Add typed `WORKFLOW_PRESETS` and a clickable preset picker pre-filling `structure`, `thinking_modes`, `techniques`, `sequential_orchestration`, and `react_enabled`:
- `architecture_design` (Graph + Systems + Second-order + Pre-mortem)
- `troubleshooting` (Graph + Abductive + Hypothesis Testing + Causal)
- `complex_implementation` (Graph + Sequential + Decomposition)
- `infrastructure_migration` (Graph + Systems + Second-order + Pre-mortem + Scenario)
- `strategic_decisions` (DAG + Decision Matrix + Counterfactual + Second-order)
- `brainstorming` (Tree + Divergent + Convergent)
- `evidence_analysis` (Graph + Abductive + Hypothesis Testing)
- `critical_review` (Sequential + First Principles + Devil's Advocate + Reflective)
- `research` (DAG + Hypothesis Testing + Reflective)
- `risk_assessment` (Graph + Pre-mortem + Scenario + Second-order)

### 5. Typed Auxiliary Model Duties + Graph Chat Integration (`aux_client.go` + `GraphChat.tsx`)
- Expand `think.aux_assist` input with a strict typed `task_kind` enum covering ALL background and on-demand jobs:
  `graph_build | graph_organize | background_reason | decompose_tasks | recommend_methods | compress_context | retrieve_memory | monitor_progress | second_opinion | review`.
- Return typed result struct: `status` (`ok | disabled | error`), `task_kind`, `result` (JSON/string), `model_used`, `fallback_used`, `latency_ms`, `input_tokens`, `output_tokens`.
- Wire `GraphChat.tsx` so sending a question/correction passes scoped node/branch/run context through the bridge/aux op (graceful fallback when aux env is unset), shows clickable node/edge references, edit/revision history, and enforces optimistic concurrency (no silent overwrite of primary agent edits).

### 6. Shared `AGENTS.md` Primary Skill Pointer + Verification Receipt
- Add **one concise section** to root `AGENTS.md` pointing agents to **`modules/think/skills/think/SKILL.md`** (`unified-thinking`) as the primary reasoning & execution skill (Sequential orchestration + ReAct loop, thinking structures are instruments for the task — never substitute deliverables, minimal progressive loading, delta reads).
- Run `go build ./...`, `go vet ./...`, `go test ./...`, `python -m unittest -v`, and UI `tsc --noEmit && vite build`.
- Append `## Build Result` to this file listing exact files changed, branch/SHA, checks passed/skipped, and commit cleanly on **`feat/think-346-staged`**.

## Build Result

Branch: `feat/think-346-staged` (base `1335672cb`), commit `009602129aeb2fec02403252d03307050d112e71` — **not pushed, not deployed**.

Files changed:
- `modules/think/code_mode.go` — `registerTypedCodeOp` helper; `think.commands_list` query/category discovery; CodeOnly Cognitive Orchestration ops `think.orchestrate`, `think.ultrathink`, `think.multi_perspective`, `think.constructive_dissent` persisted to the active graph/run via the store (zero mandatory LLM calls); typed `think.aux_assist` input (task_kind enum) and typed result (`status: ok | disabled | error`, `task_kind`, `result`, `model_used`, `fallback_used`, `latency_ms`, `input_tokens`, `output_tokens`, `error?`)
- `modules/think/aux_client.go` — `auxOutcome`/`chat` track `fallback_used`
- `modules/think/main.go` — `registerOrchestrationOperations` wired into `newMCP`
- `modules/think/skill_operations_test.go` — aux disabled shape, task_kind validation, operation registration tests
- `modules/think/process.py` — `THINKING_MODES`/`TECHNIQUES`/`DEPTHS` vocabularies; `thinking_modes`, `techniques`, `depth`, `manual_lock` persisted to run state; legacy structure `react` read-only compatibility (`react_enabled` forced on)
- `modules/think/store.py` — depth `adaptive` accepted in `think_step` start and entry preparation
- `modules/think/test_decisions.py` — taxonomy persistence + legacy react tests
- `modules/think/ui/src/model.ts` — structures (`cognitive_orchestration` added, `react` dropped), `thinkingModes`, `techniques`, `Depth`, `RunProcess` fields, `WORKFLOW_PRESETS` (10), `COMMANDS` (11)
- `modules/think/ui/src/Editors.tsx` — structure dropdown without react; `WORKFLOW_PRESETS` picker pre-filling structure/modes/techniques/flags/depth; thinking modes and techniques multi-selects; depth `adaptive`/`micro`/`focused`/`full`; `manual_lock`; preset and `initial`-args prefill for CommandMenu-driven starts
- `modules/think/ui/src/CommandMenu.tsx` — new dark, minimal, searchable command menu (`/menu` or header button; Enter runs top result, Esc closes)
- `modules/think/ui/src/main.tsx` — Commands header button; `applyCommand` handling operation/preset/action targets including `/resume` latest run
- `modules/think/ui/src/bridge.ts` — `think.aux_assist` and `think.commands_list` added to read-only code-mode reads
- `modules/think/ui/src/GraphChat.tsx` — aux bridge with scoped node/branch/run context per message, `task_kind` (`second_opinion`/`review`), disabled banner, optimistic revision input for corrections, assist transcripts; clickable node/edge references retained
- `modules/think/ui/src/styles.css` — CommandMenu styles
- `modules/think/skills/think/SKILL.md` — orchestration ops, task_kind enum, ten workflow presets, slash commands, taxonomy
- `AGENTS.md` — concise primary-skill section pointing to `modules/think/skills/think/SKILL.md` (`unified-thinking`)

Checks:
- `go build ./...` : pass
- `go vet ./...` : pass
- `go test ./...` : pass (14 tests)
- `python -m unittest -v` : pass (14 tests)
- `npx tsc --noEmit` : pass
- `npx vite build` : pass (`dist/index.html`, 1,002.55 kB)

Scope: `modules/think/` + root `AGENTS.md` only. `modules/Probata`, `modules/Consignatio`, `modules/Legal-desktop` untouched. Not pushed, not deployed.
