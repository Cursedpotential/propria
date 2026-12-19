---
name: thinking-model-router
description: Select and combine the smallest useful set of methods when a user says use Unified Thinking, asks for a decision, or has not specified a method. Preserve named methods.
---

# Choose the approach

Identify the actual question, constraints and what result could change the next action. Honor an explicit method or workflow. For open, resume, save, export or menu requests, perform the requested operation without starting unrelated analysis. If the request is simply "use Unified Thinking", use the current task as the objective. Ask only if no task can be identified.

Choose the reasoning structure independently. Use sequential steps for dependencies, a tree for candidate pruning, a graph for interacting alternatives, and ReAct for checks against tools. A request for a chain of reasoning can be met with a concise sequence of verifiable findings. For routine work without a decision, perform the operation directly.

Pick one primary method by its purpose. Search `think_methods` with query `core` for the short list, by keyword for a specific method, or with `workflows` for a complete workflow. Use `think_skill` for the selected IDs only. Never load the whole library.

| Question | Starting point | What to check |
|---|---|---|
| Which direction, implementation or design should we choose? | graph-thinking in graph-of-thoughts mode | Compare feasible options on shared criteria and test what would reverse the choice. |
| What failed? | debug or thinking-five-whys-plus in react mode | Reproduce a failure and separate competing causes with observations. |
| Is this supported? | verify-claim in react mode | Check original sources, contrary observations and the scope of the claim. |
| How should an agreed approach be sequenced? | plan in sequential-thinking mode | Verify prerequisites, effects and rollback at each dependency. |
| Which candidate should survive? | evaluate in tree-of-thoughts mode | Compare candidates with one rubric and preserve objections. |
| What changes over time? | thinking-second-order in sequential-thinking mode | Follow delayed effects, affected parties and feedback. |
| What if a premise changes? | thinking-thought-experiment or sensitivity-analysis | Hold other inputs fixed, vary the premise and locate the switching point. |

Preserve a named primary method. For a decision with named supporting methods, keep the graph-thinking decision structure and use each supporting method on its relevant steps. Name the method and its purpose in one short sentence on the run. Use focused depth for consequential decisions. For routine work keep it brief.

## Combine only to close a gap

Prefer one method. Add a second only for a distinct unanswered question. Use a third only when a remaining blind spot could reverse the outcome. Avoid redundant approaches. For example, compare a migration with graph-thinking, assess downstream operational costs with thinking-second-order, then test one uncertain assumption with a thought experiment if it still matters. Use one run. Apply supporting methods to specific steps with their method IDs. Preserve the original decision and common criteria.

Use a targeted challenge when a proposal looks too easy. Present the strongest objection and a check that would settle it. When interests conflict, compare only the affected perspectives. For complex work split independent checks and reconcile them once. These are ways to structure the work. Never claim separate reviewers ran without actual reviewer results. Resolve disagreement by the stated constraints and stronger evidence. If uncertainty remains decisive, defer and state the smallest useful check.

Load `reasoning`. Call `graph_open` directly as soon as the run starts. If the app is unavailable, report the ID and continue. At each result check assumptions, scope, simpler alternatives and observable verification. Revisit only affected work. Deliver one integrated answer with the recommendation, tradeoff and evidence that could change it.
