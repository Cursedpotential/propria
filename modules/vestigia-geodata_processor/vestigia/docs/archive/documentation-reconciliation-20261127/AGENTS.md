**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Geo Data (formerly Vestigia) — Agent Entry Point

> _Byline: Claude Code · Sonnet · 2026-11-12. Replaces the 2026-10-02 text; old wording is in git history._

- The old Vestigia app (Next.js UI, Evidence reports, visit-locations, `Documentation/`) is dead and archived: tag `archive/vestigia-app-20261112`, files under `to_be_deleted/vestigia-app-20261112/`. Do not revive it.
- The current geo app is the Workbench Geo Data card. Its locations (UI, API, deploy, SurrealDB `analysis/geo` and `geo2`, schema, loaders, docs, secrets by name) are in [README.md](README.md).
- What remains here is the schema (`vestigia/db/`), loaders (`vestigia/ops/`) and docs the card depends on, pending a move at the 2026-11-12 flatten. Read `vestigia/AGENTS.md` before editing them.

## Rules

- Commit boundary is the Propria root (`git rev-parse --show-toplevel` prints `E:/AI_Workspace/Projects/Propria`). Stage explicit paths only.
- Location evidence (`Timeline.json*`, `raw_api_responses/`, `TraceIQ_*`, `traaceiq_mess/`) stays on disk and out of git; do not open or quote it unless the owner puts it in scope.
- No secrets or evidence content in tracked files. Use full names, never redact.
- Approved removals go to `to_be_deleted/`; only the owner deletes there.
