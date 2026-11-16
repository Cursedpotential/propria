# Quarantine from the 2026-11-16 review of uncommitted work

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._ Matt asked (11:09): "Review all unfinished or stage work. Reconcile whether or not it's good applicable work and either assign it to somebody to finish or closed out." Only Matt deletes from `to_be_deleted/`.

| Folder | What | Why it is here |
|---|---|---|
| `deleted-docs/<original path>` | 11 dated handoffs, receipts and proofs (Oct 2026) and the archived Vestigia app's CNF memory file, which had been deleted from disk without being quarantined (deleter unknown, before 2026-11-13). | The rule is quarantine, not delete. Restored from git and moved here unchanged. |
| `untracked/codebase_analysis.md` | Root-level "Propria codebase analysis" of 2026-11-04 (no byline). | Describes the retired Superindex/Weaviate/Neo4j/Agno/accept flow throughout; a scratch file at the repo root. |
| `untracked/.../test_pg_search_sql.py` | Tests of the Superindex PostgreSQL search SQL (Claude Code, 2026-11-09). | The Superindex is dead (Matt, 2026-11-16 09:18). |
| `message-data-editor-20261114/` | Codex lane 01a1d85b's message data editor: `message_review.py`, its test, `message-data-editor.tsx`, and `tracked-changes.patch` (its edits to `context_reader.py`, `context-message-reader.tsx`, `context-reader-client.ts`, `mount.py`). Built and devbox-tested, never deployed. | Matt rejected it on 2026-11-14 06:27 EST ("I do not approve at all"; "That might work for the normalized tables. But not for the incoming tables."). Corrections now belong to E1 pause 1 on the SBV fork's own format schemas. The tracked files were restored to `main`. |
| `geo/devbox-geo-trips-check.mjs` | Headless-Chrome walk of the Geo Data Trips tab (Claude Code, Fable 5.2, 2026-11-10), never committed. | Run once on the devbox (2026-11-16) against the deployed `https://workbench.tilapia-skilift.ts.net/workspace?view=geo`: `page did not load`, exit 1. The tabbed Geo layout it drives (`.pw-geo-maptab`, `.pw-module-tabs`, a Trips tab) exists neither in the deployed page nor in main's source; the Geo card was redesigned since. |

**Root quarantine restored (Matt, 2026-11-16 12:42: "No, restore them"):** 238 files under `to_be_deleted/docs-slim-20261112/`, `docs-retired-20261112/` and `agent-memory-20261112/` had been deleted from disk without being committed, before 2026-11-13 10:55. Matt did not do it, and no session log shows who did. All 238 were restored from git. If they disappear again, find the process that removes them.

`docs/planning/DRAGONFLY-CONCURRENCY-ASSESSMENT-20261021.md` was restored in place instead, because `docs/planning/VIP-EXPOSURE-PROPOSAL-20261021.md:129` links to it.
