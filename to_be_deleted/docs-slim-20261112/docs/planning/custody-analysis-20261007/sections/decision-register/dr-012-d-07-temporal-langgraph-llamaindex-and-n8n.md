### D-07 — Temporal, LangGraph, LlamaIndex, and n8n

**Status: RESOLVED**

- **Temporal:** Durable orchestration, retries, checkpoints, resumability, long-running waits, reprocessing, and human-review signals.
- **LangGraph:** Bounded analytical state machine within a Temporal activity or child workflow.
- **LlamaIndex:** Internal retrieval/indexing adapter where it adds value; never an independent source of truth or alternate agent-facing store.
- **n8n:** Human-facing review, operator triggers, notifications, and approval presentation; never canonical orchestration or evidence authority.

A successful n8n node or Temporal workflow does not establish formal evidence completion.

