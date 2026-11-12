## Traversal and stopping rules

Default bounded investigation limits:

- Maximum three graph hops.
- Maximum twenty-five expanded edges per node.
- Maximum five hundred retrieved units before reranking.
- Maximum fifty event-cluster candidates.
- Maximum twenty source-family references per finding.
- Policy-defined excerpt size per model call.
- Server-side matter, date, participant, purpose, and access filters before ranking.

Stop when:

- The frontier yields no new material entity, source family, time constraint, contradiction, alternative, or counterexample.
- The configured budgets expire.
- Matter scope is crossed.
- Authorization fails.
- A pinned source revision becomes stale.
- Required imports are incomplete.
- Provenance validation fails.
- Exact source spans cannot be resolved.

