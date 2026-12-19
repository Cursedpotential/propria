---
name: think
description: Use Unified Thinking when asked to think through a task, choose a direction, compare options or revisit a decision. Run graph thinking during the work. Also opens graphs and manages saved memory.
---

# Think

For "use Unified Thinking", "graph thinking", "which way should we go", "what if" or a request to evaluate how to do something, begin the method before recommending or implementing. Preserve the user's actual question and constraints through the run. Never turn it into a diagramming, persistence or plugin test.

1. For an open, resume, export or menu request, go directly to that operation. To browse, call `graph_open` without a graph ID and use Methods. When a host needs inline choices, show core methods separately from workflows. Never start a new run just to display a menu.
2. For an unspecified or mixed approach, read the bundled `thinking-model-router` skill first. Use one method by default. Choose a reasoning mode separately. Load `reasoning` and call `think_skill` with the selected method ID. For choices default to `graph-thinking` with mode `graph-of-thoughts` and focused depth. Respect any named method or mode. Use `think_methods` to resolve other IDs. Add a supporting method only to answer a specific remaining question.
3. Prefer hosted code mode. Discover operations with `think_code_search` and call them through `think_code_execute`, passing dynamic values in `vars`. The direct tools call the same service. Use them when code mode is unavailable. Follow the current server schema. If a direct tool omits fields, use the code-mode schema.
4. Start a new run unless the user is resuming one. Immediately call the separate **graph_open** tool with the returned run graph ID, outside code mode. This launches the interactive view. Do not claim the panel appeared from an ID alone. If rendering is unavailable, show a concise comparison inline and keep working.
5. Follow the reasoning workflow and the returned process state. Inspect real results before the next decision. If a request changes direction, revise the affected option or start a linked follow-up. Report the choice or deferral, tradeoffs, what would change it and the run ID. Never use saved nodes as a measure of decision quality.
6. For a request to open, search or draw an existing graph without deciding anything, use graph-memory and the graph tools only. Use corpus and evidence for source retrieval. Keep manual graphs separate from reasoning runs. Never create an extra run for an open-only request.

Use micro depth for a supporting question, focused for decisions and conflicts, full when requested or needed. The [method registry](methods.json) indexes the original methods. Persist only shareable work products, source references and concise decision summaries.
