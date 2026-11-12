### Blocking and access graph

**Nodes:** block events, unblock events, contact restrictions, platform indicators, failed contact attempts, alternative channels, block claims.

**Edges:**

```text
account_blocked_account
blocked_on_platform
block_began_at
block_ended_at
block_reported_by
block_indicated_by_platform
prevented_attempt_reportedly
alternative_available_through
restriction_required_by
restriction_permitted_by
restriction_conflicted_with
```

A failed call or undelivered message does not prove blocking.

