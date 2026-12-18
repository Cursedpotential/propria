**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Geo Data (formerly Vestigia) — Agent Entry Point

## Progressive discovery

Start with the [root guide](../../AGENTS.md) and [shared specification index](../../docs/specifications/00_START_HERE.md). Read PRP-003 data authority and the relevant PRP-002/005 requirements only when relevant to the task. Use [Geo module README](README.md) to locate Workbench paths; descend to [schema and loader guide](vestigia/AGENTS.md) only for those changes. Descend into narrower AGENTS.md files and exact executable contracts when touching those paths. Do not load unrelated module trees, legacy designs or archive snapshots as instructions. Current approved owner decisions and scoped contracts govern; historical names or plans below are not independent authority.


> _Byline: Claude Code · Sonnet · 2026-11-12. Replaces the 2026-10-02 text; old wording is in git history._

- The old Vestigia app (Next.js UI, Evidence reports, visit-locations, `Documentation/`) is dead and archived: tag `archive/vestigia-app-20261112`, files under `to_be_deleted/vestigia-app-20261112/`. Do not revive it.
- The current geo app is the Workbench Geo Data card. Its locations (UI, API, deploy, SurrealDB `analysis/geo` and `geo2`, schema, loaders, docs, secrets by name) are in [README.md](README.md).
- What remains here is the schema (`vestigia/db/`), loaders (`vestigia/ops/`) and docs the card depends on, with physical consolidation into Analysis Main explicitly deferred (TASK-29). Read `vestigia/AGENTS.md` before editing them.

## Rules

- Commit boundary is the Propria root (`git rev-parse --show-toplevel` prints `E:/AI_Workspace/Projects/Propria`). Stage explicit paths only.
- Location evidence (`Timeline.json*`, `raw_api_responses/`, `TraceIQ_*`, `traaceiq_mess/`) stays on disk and out of git; do not open or quote it unless the owner puts it in scope.
- No secrets or evidence content in tracked files. Use full names, never redact.
- Approved removals go to `to_be_deleted/`; only the owner deletes there.
