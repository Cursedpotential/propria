**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# sql - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Migrations are numbered and append-only; never edit an applied migration.
- Migration 0036 must never be applied to the legacy `ai` database; verify the latest handoff before any database write.
- Preserve reference and hand-labeled gold data according to its controlling decision; re-ingest disposable design data from originals.
- Schema validation claims are bounded until applied and queried against the intended live target.
