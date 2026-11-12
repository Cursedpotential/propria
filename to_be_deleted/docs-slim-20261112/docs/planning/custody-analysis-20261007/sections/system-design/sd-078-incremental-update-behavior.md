### Incremental update behavior

- Additions enqueue only dependent investigations.
- Corrections preserve prior revisions and invalidate affected outputs.
- Deletions create withdrawn/unavailable states rather than silent erasure.
- Access revocations immediately prevent retrieval and invalidate affected caches.
- Prompt/model changes trigger policy-controlled reprocessing, not silent replacement.
- Failed imports remain explicit and resumable.

