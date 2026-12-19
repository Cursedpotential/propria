---
name: reasoning
description: Evaluate a decision in Unified Thinking with tested options, second-order consequences, counterexamples and a saved result. Also run sequential, tree and ReAct workflows.
---

# Decide while doing the task

Use the hosted Think operations as the work unfolds. Do not prewrite a conclusion and fill in a graph afterward. Keep private deliberation out of the graph. Store compact, inspectable findings and their basis.

Use the graph decision protocol below for comparing alternatives. When a different primary method or mode was requested, preserve it and apply its own steps. For mapping relationships alone use graph-memory. Call `graph_open` directly for the new run in any mode.

## Graph decisions

1. Call `think_step` with kind `start`, method `graph-thinking`, mode `graph-of-thoughts`, depth `focused`, a specific title and text identifying the decision, common criteria, constraints and uncertain assumption. Use `graph` only for a relevant existing source. Keep both returned IDs. Call **graph_open** directly with the new graph immediately. Continue on this run graph.
2. Add at least two distinct `branch` options from the start ID. Each must answer the same question. Describe the initial effect, the next consequence, affected dependencies and what would rule it out. Components of a system are not competing options. Include keeping the status quo when viable.
3. For **each option** follow its current tip using `parents: [tip]`. Record an `action` naming the check that could change the choice. Perform it using the appropriate tool or an explicit controlled scenario. Inspect the result before writing an `observation`. Attach valid evidence IDs where available or a precise source locator. Use an explicit method ID and depth for a supporting check. Return to the primary method afterward. For a simulation use a source such as "hypothetical / late cancellation" and identify fixed inputs. Distinguish a reported result from independently checked evidence. A failed lookup leaves a gap.
4. Write a `critique` on that observation. Change one material assumption, compare the baseline and changed outcome, trace the effect on other work and identify what stays fixed. Decide whether the option survives. When a branch undermines another, use `revision` on the affected tip and repeat its check. Preserve contrary evidence and unresolved alternatives.
5. `merge` all current critiques together. Compare on the same criteria. Explain interactions, strongest objection and what the checks changed or confirmed. Use `conclusion` on that comparison to choose a course or explicitly defer for missing evidence. State the decisive tradeoff, reversal condition and next action. Follow the finding in the actual task. Give the user a short side-by-side comparison and a run ID. Never claim that a method passed because a graph exists.

Read `process.allowed` and `process.decision` after writes. The latter lists options and their tip IDs. Omit parents for automatic root, merge and conclusion selection. On earlier servers use explicit parents and follow the same checks even if the server does not enforce them. Use code mode for related operations, passing IDs and text via vars. Break between planning a check and recording its observed result. If a write times out, read back before retrying. If blocked, save progress and describe the concrete gap.

## Other methods

- Sequential Thinking follows each predecessor. Link a revision to the step it corrects. Check the intermediate result before using it.
- Tree of Thoughts evaluates siblings with a score or keep/prune assessment and retains rejected candidates. Choose from evaluated options.
- ReAct pairs each action with its observation. Native retrieval is for ReAct only. For external work, use the authorized tool and record the actual result.
- A concise chain of dependent findings can explain a result. Give assumptions, checks and conclusions. Never request private chain of thought.

## Return later

Each start creates an auto-saved working run. Use `graph_list` with storage `run` to rediscover it. At handoff or interruption use `think_checkpoint` with graph, run, summary, frontier and evidence IDs. For longer tasks use stable todos and attempt outcomes via code mode. On return call `think_resume`, open the graph and inspect the latest entries, including changes since the checkpoint. Continue incomplete work. For a completed run read the conclusion. If the question changes, start a new run with the prior graph as source and reference the earlier finding. Never overwrite the original. When asked to save permanently or export, call `graph_export` and verify the returned hosted graph with `graph_read`. Return its ID separately from the working ID.
