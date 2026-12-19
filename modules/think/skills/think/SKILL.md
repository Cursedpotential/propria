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

Cognitive Orchestration is the overarching practice of combining a structure with the orthogonal layers below and revising as evidence arrives.

## Orthogonal layers (independent of structure)

These compose with any structure above and share a single run state — never duplicate runs.

- **ReAct loop** (`react_enabled`, default **on**): a standing thought → action → observation loop. It is NOT a mutually exclusive reasoning structure; it composes with `chain`, `sequential`, `tree`, `forest`, `dag`, and `network`.
- **Sequential orchestration** (`sequential_orchestration`, default **on** for substantive tasks): when `sequential` is the structure and orchestration is on, all steps share one run state (single tips/frontier) instead of spawning duplicate runs.

## Objective anchoring

Every run preserves the task outcome separately from graph completion. Completing a graph MUST NOT auto-mark the task complete. Track:
- `objective` — what the run is trying to decide or produce
- `deliverable` — the concrete work product
- `constraints` — boundaries the solution must respect
- `success_criteria` — how you'll know it's done
- `subtasks` — an ordered, revisable list (status, dependencies, revision, verification). Graph completion ≠ task completion; mark subtasks done independently.

## Thinking modes & techniques

Modes: `graph-of-thoughts` (compare alternatives), `tree-of-thoughts` (sibling evaluation), `sequential-thinking` (dependent steps), `react` (act-observe loop).

Composite presets:
- **migration**: sequential + ReAct on, subtasks for each migrated component, success criteria = verified behavior parity.
- **troubleshooting**: graph-of-thoughts + decision comparison, fault-tree / current-reality-tree techniques, observation evidence required.
- **brainstorming**: network structure (many-to-many, cycles allowed) + tree-of-thoughts to prune, then merge to a conclusion.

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

Call it through code mode only — never a top-level MCP tool:

```js
const assist = think.aux_assist({
  graph: vars.graphId,
  run: vars.runId,
  prompt: "Summarize the unresolved options and their strongest objections for run " + vars.runId,
});
return { assistant: assist.result, model: assist.model, latency_ms: assist.latency_ms, tokens: assist.total_tokens };
```

Each result includes `model`, `latency_ms`, `prompt_tokens`, `completion_tokens`, `total_tokens`, and `disabled` when inference is unavailable.

## Graph chat panel (collapsible, dark)

Inside the graph app, a collapsible dark chat panel persists messages alongside the run. It supports asking about the selected node/edge/branch or the full run, clickable node/edge references, visible edit/revision history, and submitting corrections/task revisions with attribution and an optimistic revision check (no silent overwrites on concurrent updates). Messages are stored additively (new `chat` table in schema.surql) and included in export.

## Code Mode discovery examples

Routine entry tools stay visible directly; advanced graph CRUD/query/traversal, storage targeting, import/export/promotion, memory integration, auxiliary inference, and orchestration internals are buried behind `think_code_search` / `think_code_execute`.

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
