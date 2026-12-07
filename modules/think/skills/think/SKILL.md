---
name: think
description: Select and apply a Think method or workflow with persistent Graph of Thoughts, source retrieval, checkpoints and graph memory.
---

# Think

Use this as the entry point for one Think graph and run. Keep a shareable trace of hypotheses, observations, evidence, verification and decisions.

1. Use `think_methods` to show matching methods or workflows with descriptions. If the user selects an exact method, keep it. Load its full instructions with `think_skill`.
2. Begin at micro depth for a single supporting lens. Use focused depth when evidence conflicts or a decision has consequences. Use full depth when requested or when the selected method requires its complete process.
3. Use `graph_list` to find an existing graph or `graph_create` for a new one. Load `reasoning` for a run, `corpus` for large message and event sources, `graph-memory` for cross-session recall, and `evidence` for document handling and source checks.
4. Use the selected method to decide what to test. Record the action, inspect the actual observation, revise the graph, and repeat until the stated deliverable and verification are covered.
5. Save a checkpoint before context compaction or a handoff. Resume by graph and run ID, and consult the original records for exact source details.

The original Think methods are in [the method registry](methods.json). Read them on demand. Agent tools act outside the graph as authorized by the user and host. Record their results as observations linked to source objects.
