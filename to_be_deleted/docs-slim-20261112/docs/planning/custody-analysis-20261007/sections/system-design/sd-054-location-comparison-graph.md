### Location-comparison graph

**Nodes:** location claims, observations, comparison runs, travel assumptions, attribution uncertainty, stale-location risk, comparison outcomes.

**Edges:**

```text
compares_claim
compares_observation
uses_travel_assumption
qualified_by_device_attribution
qualified_by_timestamp_uncertainty
qualified_by_accuracy_region
qualified_by_import_gap
resulted_in
reviewed_by
```

Permitted outcomes:

- Consistent.
- Approximately consistent.
- Spatial tension.
- Temporal tension.
- Device-person ambiguity.
- Source conflict.
- Stale-location risk.
- Incomplete interval.
- Reviewed material inconsistency.
- Unresolved.

