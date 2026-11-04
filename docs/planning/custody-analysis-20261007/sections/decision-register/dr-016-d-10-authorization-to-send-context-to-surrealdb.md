### D-10 — Authorization to send context to SurrealDB

**Status: RESOLVED**

Use a two-level authorization model:

1. **Source enrollment requires an owner-authorized action.** The owner selects the source, scope, matter, and access policy.
2. **Incremental synchronization may run automatically after enrollment** for the approved source and scope.

Automatic synchronization must stop when:

- Source authorization is withdrawn.
- Scope changes.
- Access policy changes.
- Identity of the upstream source changes.
- Validation fails materially.
- The adapter detects destructive drift.

This preserves meaningful owner control without requiring a click for every new message after a source has been deliberately enrolled.

