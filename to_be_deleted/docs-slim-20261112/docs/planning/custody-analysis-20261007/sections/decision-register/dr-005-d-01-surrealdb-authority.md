### D-01 — SurrealDB authority

**Status: RESOLVED**

SurrealDB is the authoritative store for the **analysis domain only**:

- Imported analytical context.
- Source-linked content units.
- Normalized entities and identity assertions.
- Statements, propositions, event accounts, and event clusters.
- Timelines and temporal constraints.
- Communication, interaction, location, financial, behavioral, influence, parent-child, crisis, and narrative graphs.
- Analytical observations, hypotheses, findings, revisions, and reviews.
- Candidate handoffs.
- Read-only references to completed artifacts returned by the separate evidence workflow.

SurrealDB is not authoritative for:

- Original source bytes.
- Original-source preservation.
- Formal custody.
- Owner authorization.
- Evidence identity.
- Formal evidence hashing.
- Promotion approval.
- Canonical evidence-workflow receipts.
- Truth, admissibility, or judicial acceptance.

The older platform lineage treated rebuildable graph and vector projections as subordinate to the canonical record store, while the newer design requires SurrealDB to unify analysis. The safe reconciliation is domain authority: SurrealDB controls analytical state, while source and formal-workflow authorities retain their own domains.[^1]

