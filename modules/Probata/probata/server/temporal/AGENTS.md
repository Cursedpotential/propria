**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# temporal - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Temporal owns durable sequencing and waits. Keep Activities atomic, reference-only, idempotent and fail-closed.
- Healthy approval pauses are workflow state through Signals, Queries and Timers, not worker memory or short-lived cache.
- This Python subtree is an adapter/compatibility boundary while the Go runtime is primary. Do not create a second orchestration contract.
- There is no Python Temporal worker (removed 2026-11-29, Stele TASK-259; owner 2026-11-16: one engine). The modules here are Activity bodies that `server/pystep.py` runs as capped children of the Go worker (`modules/engine/profferworker/platform_steps.go` and `packageprocess/python_steps.go` list them); there are no Python workflows. An Activity that needs its Temporal identity (attempt, run ID) gets it in the request's `temporal` object from a Go Activity wrapper, never from `activity.info()`.
- Worker registration success is not a durability exit test; prove restart/resume and receipts live.
