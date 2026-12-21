---
name: think
description: Use Unified Thinking when asked to think through a task, choose a direction, compare options or revisit a decision. Run graph thinking during the work. Also opens graphs and manages saved memory.
---

# Think

For "use Unified Thinking", "graph thinking", "which way should we go", "what if" or a request to evaluate how to do something, begin the method before recommending or implementing. Preserve the user's actual question and constraints through the run. Never turn it into a diagramming, persistence or plugin test.

## Reasoning structures (semantic topology)

Choose the structure that matches how the question connects, not how it should look. Structure is independent of visual layout: changing layout never mutates edges.

| Structure | When to use |
|---|---|
| `chain` | A single dependent line of findings (A → B → C). |
| `sequential` | Each step follows its predecessor; share one run state (dual role: also an orchestration flag). |
| `tree` | Sibling candidates evaluated independently (scores / keep-prune). |
| `forest` | Multiple independent trees side by side. |
| `dag` | Many-to-one dependencies with no cycles. |
| `network` | True many-to-many with cycles allowed; no accidental cycle ban. |
| `cognitive_orchestration` | Combine a structure with the orthogonal layers and revise as evidence arrives. |

Cognitive Orchestration is the overarching practice of combining a structure with the orthogonal layers below and revising as evidence arrives.

## Cognitive Orchestration operations (code mode only)

`think.orchestrate`, `think.ultrathink`, `think.multi_perspective`, `think.constructive_dissent` coordinate structure + thinking modes + techniques + specialist roles onto the shared run state. They make zero mandatory LLM calls and every stage is persisted to the active graph/run. `think.commands_list` (query + category filter) discovers the selective slash commands below. All are CodeOnly: reachable through `think_code_search` / `think_code_execute`, never top-level MCP tools.

## Orthogonal layers (independent of structure)

These compose with any structure above and share a single run state — never duplicate runs.

- **ReAct loop** (`react_enabled`, default **on**): a standing thought → action → observation loop. It is NOT a mutually exclusive reasoning structure; it composes with `chain`, `sequential`, `tree`, `forest`, `dag`, and `network`.
- **Sequential orchestration** (`sequential_orchestration`, default **on** for substantive tasks): when `sequential` is the structure and orchestration is on, all steps share one run state (single tips/frontier) instead of spawning duplicate runs. Dual role: `sequential` is also a selectable structure; the flag is the overlay on any structure.
- **Depth** (`depth`): `adaptive` | `micro` | `focused` | `full`. `micro` runs silently.
- **Manual lock** (`manual_lock`): a manual choice is never overridden by the router.
- Layout stays strictly separate from structure: layout changes never mutate edges.

## Objective anchoring

Every run preserves the task outcome separately from graph completion. Completing a graph MUST NOT auto-mark the task complete. Track:
- `objective` — what the run is trying to decide or produce
- `deliverable` — the concrete work product
- `constraints` — boundaries the solution must respect
- `success_criteria` — how you'll know it's done
- `subtasks` — an ordered, revisable list (status, dependencies, revision, verification). Graph completion ≠ task completion; mark subtasks done independently.

## Thinking modes & techniques

Thinking modes (multi-select, composable with any structure): `systems`, `second_order`, `first_principles`, `critical`, `lateral`, `divergent`, `convergent`, `causal`, `counterfactual`, `analogical`, `abductive`, `deductive`, `inductive`, `reflective`.

Analytical techniques (composable): `pre_mortem`, `thought_experiment`, `hypothesis_testing`, `devils_advocate`, `five_whys`, `scenario_analysis`, `assumption_testing`, `decision_matrix`.

Run envelope modes (legacy `mode`, kept for saved-run compatibility; `react` is no longer a user-chosen structure): `graph-of-thoughts`, `tree-of-thoughts`, `sequential-thinking`, `react`.

Clickable workflow presets pre-fill structure, thinking modes, techniques, sequential orchestration and ReAct:

- **architecture_design** — network + Systems + Second-order + Pre-mortem
- **troubleshooting** — network + Abductive + Causal + Hypothesis Testing
- **complex_implementation** — sequential + Systems + Five whys
- **infrastructure_migration** — network + Systems + Second-order + Pre-mortem + Scenario
- **strategic_decisions** — DAG + Decision Matrix + Counterfactual + Second-order
- **brainstorming** — tree + Divergent + Convergent
- **evidence_analysis** — network + Abductive + Hypothesis Testing
- **critical_review** — sequential + First Principles + Devil's Advocate + Reflective
- **research** — DAG + Hypothesis Testing + Reflective
- **risk_assessment** — network + Pre-mortem + Scenario + Second-order

**Karpathy** reasoning guidelines are built into every run and individually callable; **Matt Pocock** thinking techniques remain independent (select explicitly when wanted).

## Method selection

For an unspecified or mixed approach, read the bundled `thinking-model-router` skill first. Use one primary method by default. For choices default to `graph-thinking` with mode `graph-of-thoughts` and focused depth. Respect any named method or mode. Use `think_methods` to resolve IDs. Add a supporting method only for a specific remaining question.

Start a new run unless resuming one. Immediately call `graph_open` with the returned run graph ID, outside code mode. Follow the reasoning workflow and returned process state; inspect real results before the next decision. Report the choice or deferral, tradeoffs, what would reverse it, and the run ID.

## Graph memory

For open/search/draw of an existing graph without deciding, use graph-memory and graph tools only. Keep manual graphs separate from reasoning runs. Never create an extra run for an open-only request.

## Auxiliary inference (env-driven, code mode only)

An auxiliary OpenAI-compatible model client (`/chat/completions`; LiteLLM / NVIDIA NIM compatible) is configurable entirely from environment:
- `THINK_AUX_API_BASE` — base URL
- `THINK_AUX_API_KEY` — bearer token
- `THINK_AUX_MODEL` — primary model id
- `THINK_AUX_FALLBACK_MODEL` — fallback model id

Nothing is hardcoded: no host, model id, or credential. When unset, the client reports `disabled: true` and deterministic graph operations never require inference.

Call it through code mode only — never a top-level MCP tool. Every assist carries a strict `task_kind`: `graph_build`, `graph_organize`, `background_reason`, `decompose_tasks`, `recommend_methods`, `compress_context`, `retrieve_memory`, `monitor_progress`, `second_opinion`, `review`.

```js
const assist = think.aux_assist({
  graph: vars.graphId,
  run: vars.runId,
  task_kind: "second_opinion",
  prompt: "Summarize the unresolved options and their strongest objections for run " + vars.runId,
});
```

The typed result is `{ status: "ok" | "disabled" | "error", task_kind, result, model_used, fallback_used, latency_ms, input_tokens, output_tokens, error? }`. Disabled (no network call) when `THINK_AUX_API_BASE`, `THINK_AUX_API_KEY` and `THINK_AUX_MODEL` are unset; a fallback model is tried when `THINK_AUX_FALLBACK_MODEL` is set.

## Graph chat panel (collapsible, dark)

Inside the graph app, a collapsible dark chat panel persists messages alongside the run. It supports asking about the selected node/edge/branch or the full run, clickable node/edge references, visible edit/revision history, and submitting corrections/task revisions with attribution and an optimistic revision check (no silent overwrites on concurrent updates). Messages are stored additively (new `chat` table in schema.surql) and included in export.

## Selective slash commands and command menu

`/think`, `/sequential`, `/graph`, `/second-order`, `/counterfactual`, `/hypothesis`, `/experiment`, `/compare`, `/resume`, `/history`, `/menu` — the selective high-value shortcuts, mirrored in Go (`think.commands_list`) and TypeScript (`COMMANDS`). The dark, searchable CommandMenu (`/menu` or the header button) lets the user click a shortcut, apply a workflow preset, or jump to history/resume.

## Code Mode discovery examples

Routine entry tools stay visible directly; advanced graph CRUD/query/traversal, storage targeting, import/export/promotion, memory integration, auxiliary inference, and orchestration internals are buried behind `think_code_search` / `think_code_execute`.

For a fresh task, search for `start a run` and pass the returned `workflow.start` operation and arguments to `think_code_execute`. Replace the example title and question with the user's objective. Keep the returned run ID and use `state.allowed` to choose the next action. Call the separate `graph_open` tool when the host supports the app.

To continue, call `think_code_search` with `{"operation":"think_resume","arguments":{"graph":"<saved run ID>","compact":true}}`. This read returns the stage, allowed steps, and any checkpoint or conclusion summary. Omit `compact` when you need the original run and its current frontier. Browse recent runs through `graph_list` with `storage: "run"`.

```js
// Discover advanced operations
think.code_search({ query: "export" })

// Start a run with objective anchoring + subtasks (code mode)
const run = think.think_step({
  title: "Which schedule?",
  text: "Compare fixed vs usage-based pricing.",
  kind: "start",
  mode: "graph-of-thoughts",
  structure: "network",
  method: "graph-thinking",
  depth: "focused",
  react_enabled: true,
  sequential_orchestration: true,
  objective: "Choose the lower-cost processing schedule.",
  deliverable: "Pricing decision with supporting evidence.",
  constraints: ["must cite a source or name the hypothetical"],
  success_criteria: ["both options reviewed", "conclusion recorded"],
  subtasks: [{ id: "s1", title: "Review fixed plan", status: "open" }],
});

// Record a branch and its review
think.think_step({ graph: run.graph, kind: "branch", title: "Fixed plan", text: "Flat $10" });
think.think_step({ graph: run.graph, kind: "action", title: "Calculate fixed cost", parents: [branchId] });
think.think_step({ graph: run.graph, kind: "observation", title: "$10 for 8 calls", source: "Hypothetical / eight requests", parents: [actionId] });
think.think_step({ graph: run.graph, kind: "critique", title: "Fixed under load", text: "Cheaper above 10 requests", parents: [obsId] });

// Merge and conclude
think.think_step({ graph: run.graph, kind: "merge" });
think.think_step({ graph: run.graph, kind: "conclusion", title: "Choose fixed at twelve requests" });

// Auxiliary assist (code mode only, env-driven)
think.aux_assist({ graph: run.graph, run: run.run, prompt: "What would reverse this pricing decision?" });

// Checkpoint before compaction; resume after
think.think_checkpoint({ graph: run.graph, run: run.run, summary: "...", frontier: [...] });
think.think_resume({ graph: run.graph, run: run.run });

// Export to hosted storage
think.graph_export({ graph: run.graph });
```

Use micro depth for a supporting question, focused for decisions and conflicts, full when requested or needed. The [method registry](methods.json) indexes the original methods. Persist only shareable work products, source references and concise decision summaries.
