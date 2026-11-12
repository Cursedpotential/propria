### Legal procedure and deadline graph

**Nodes:** procedural vehicles, filing events, service events, triggering events, deadline rules, adjustment rules, forms, local practices, prerequisites, hearings, objections, appeals, verification states.

**Edges:**

```text
triggered_by
calculated_under
adjusted_under
requires_form
requires_service_on
must_precede
must_follow
subject_to_exception
confirmed_by_clerk
verified_against_official_source
superseded_by
unsafe_to_calculate_automatically
```

This graph is mandatory because the toolkit audit identified unsafe deadline logic, overbroad appeals language, wrong form references, and missing modules.[^1]

