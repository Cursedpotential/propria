---
name: reasoning
description: Run Graph of Thoughts, Tree of Thoughts, Sequential Thinking or ReAct with structured steps and durable checkpoints.
---

# Reasoning runs

1. Start with `think_step` kind `start`, the chosen method ID, goal and constraints. Set `mode` to `graph-of-thoughts`, `tree-of-thoughts`, `sequential-thinking`, or `react`. Pass a source graph ID as `graph` if it already contains relevant material. Keep the returned `graph` and `run` IDs for subsequent calls.
2. Add bounded `branch` steps for materially different hypotheses or retrieval approaches. Start each from a prior step ID. State the evidence that would change or falsify each hypothesis.
3. Use `action` to record a concrete retrieval or verification step. Execute it through the appropriate available tool. Record `observation` with the actual result and source entry IDs.
4. Use `critique` and `revision` to record changed assumptions and follow-up queries. Carry forward unresolved contradictions. Use `merge` with two or more branches when synthesis preserves the relevant evidence from each.
5. Save `think_checkpoint` with findings, contradictions, next queries and evidence IDs. After compaction, call `think_resume` and inspect any source records needed to continue.
6. Finish with a `conclusion` referencing the supporting branches and evidence. State verified coverage, unknowns and source limitations in the deliverable.

On a new run, use `todos` on `think_step` to add or update work items. Give each item a stable run-local `id`, a title when creating it, and status `open`, `done`, or `cancelled`. To record an attempt, add `attempt.outcome` of `succeeded`, `failed`, or `blocked` to an intermediate step. When retrying, also set `attempt.retry_of` to the prior failed or blocked step ID. Revisions and retries advance the iteration count. Read `think_resume` for the current work state and checkpoint. At completion, use `graph_export` with the run graph ID when the owner wants a permanent copy in graph memory, then open the returned hosted graph ID.

In Sequential Thinking, link each next step to its predecessor and link revisions to the step they correct. In Tree of Thoughts, record alternatives as sibling branches and keep abandoned branches visible with their critiques. In Graph of Thoughts, preserve relationships when branches converge. In ReAct, alternate concrete actions with their observed results. Use `graph_open` with the run graph ID to inspect saved stages, branches and checkpoints.
