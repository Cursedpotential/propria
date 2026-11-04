### D-09 — Incremental processing

**Status: RESOLVED**

Implement one durable change-propagation mechanism:

- Transactional outbox or equivalent durable source event.
- Idempotency key.
- Per-sink cursor.
- Retry policy.
- Dead-letter record.
- Replay operation.
- Correction and withdrawal semantics.
- Dependency-based invalidation.
- Reprocessing receipt.

Do not create multiple competing synchronization paths.

