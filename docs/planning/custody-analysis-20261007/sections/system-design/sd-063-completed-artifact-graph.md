### Completed-artifact graph

**Nodes:** external completion receipts, completed artifact references, active/revoked states, synchronization checks.

**Edges:**

```text
receipt_verified_by
completed_as
superseded_by
revoked_by
status_checked_at
```

Only a restricted synchronizer may write these records.

