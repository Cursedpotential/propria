### Review and audit graph

**Nodes:** analysis runs, tool calls, model calls, prompts, policies, checkpoints, reviewer decisions, validation results, failures, retries.

**Edges:**

```text
run_used_tool
run_used_model
run_used_prompt
run_bound_policy
checkpoint_of
reviewed_object
approved_revision
rejected_revision
failed_at
retried_as
terminated_because
```

