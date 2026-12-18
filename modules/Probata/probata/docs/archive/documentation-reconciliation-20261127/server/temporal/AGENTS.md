**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# temporal - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Temporal owns durable sequencing and waits. Keep Activities atomic, reference-only, idempotent and fail-closed.
- Healthy approval pauses are workflow state through Signals, Queries and Timers, not worker memory or short-lived cache.
- This Python subtree is an adapter/compatibility boundary while the Go runtime is primary. Do not create a second orchestration contract.
- Worker registration success is not a durability exit test; prove restart/resume and receipts live.
