### Authority model

SurrealDB should be authoritative only for the analytical domain:

- Every input affecting an analytical finding must have a validated SurrealDB representation.
- Analytical graph state, timelines, observations, hypotheses, reviews, and candidate handoffs are read from SurrealDB.
- A finding must be reproducible from a pinned analytical generation or snapshot.
- Upstream systems remain authoritative for records they originate.
- Original-file repositories remain authoritative for retained originals.
- PostgreSQL may remain authoritative for workflow authorization, formal promotion, custody, canonical receipts, and operational registries.
- The formal evidence service remains authoritative for evidence-workflow state.
- A SurrealDB reference to a completed artifact is not the authority that completed the workflow.

