# HANDOFF — 2026-12-25 — `propria-plugins` Cleanup & Module Migration (`TASK-364`)

**Owner ruling:** Engram `conv_6FZqkTonfCrMpBSHp9N-p` · **Stele:** `TASK-364`

## Goal

Move all agent plugins / MCP Apps out of `Propria/modules/` into `Cursedpotential/propria-plugins`, clean up `propria-plugins` so multiple versions of the same plugin are not stacked on top of each other, and remove `Propria/modules/family-court` completely.

## Current State

### 1. Target Repo: `C:\Users\matts\.claude\local-plugins` (`Cursedpotential/propria-plugins`)
- **HEAD / Remote:** `bb1a695` (`main` == `origin/main`).
- **Working tree is heavily dirty (uncommitted deletions + untracked dirs):**
  - Uncommitted `D` deletions across: `plugins/cf` (402), `plugins/think` (218), `plugins/case-bible` (177), `plugins/family-court-toolkit` (167), `plugins/superindex` (120), `plugins/propria-docstore` (71), `plugins/llm-probes` (64), `plugins/migration-passes` (57), `plugins/michigan-construction-project` (55), `plugins/surrealdb` (53), `to_be_deleted` (50), `plugins/codebase` (36), `plugins/scout` (35), `plugins/memsearch` (35), `plugins/law` (30), `plugins/search` (25), `plugins/sequential-react-ship` (25), `plugins/graphrag` (23), `plugins/portkey` (19), `plugins/mental-health` (17), `plugins/finance` (17), `plugins/crewai` (15), `plugins/propria-mcp-hub` (10), `plugins/propria-toolbox` (8), `plugins/n8n` (8), `plugins/semantica-skill-router` (4).
  - Currently remaining on disk under `plugins/`: `_stale`, `.memsearch`, `.remember`, `app-planning-handoff`, `claude-never-forgets`, `claude-reflect`, `coolify-write`, `ops`, `platform-engineering-skills`, `tanstack`.
  - Untracked at root: `.cnf`, `agent-codemode-main`, `agentskills-main`.

### 2. Source Modules in `E:\AI_Workspace\Projects\Propria\modules\`
- **Retire / Delete (implemented wrong, supposed to be standalone):**
  - `modules/family-court`
  - Remaining references in `Propria` to clean up:
    - `modules/Legal-desktop/api/legal_workspace/services/family_court_toolkit.py` (references `modules/family-court/console/src/mcp-app/src/store.ts`)
    - `modules/Probata/probata/scripts/docstore/scope.py` (`'family-court-workbench'`)
    - `modules/Probata/probata/tools/push-local-docstore-sources.py` (`"family-court"`)
    - `modules/Probata/probata/scripts/sync_family_court_console.sh`
    - `.gitignore` lines 178, 179, 289
    - `AGENTS.md` Module Routing table (`Family-court | modules/family-court/ | FL-MCP workbench`)
- **Migrate to `propria-plugins` (agent plugins / MCP Apps):**
  1. `modules/think` — Unified Thinking (Go server + SurrealDB schema + React UI + `.claude-plugin` / `.codex-plugin` / `plugin.json`). Note: `compose.think-linode.yaml` in `Propria` root references `context: ./modules/think`; `AGENTS.md` also documents `modules/think`.
  2. `modules/geospatial-intelligence` — Geo agent plugin (`release/`, `reparse/`, `qa/`, `hosted/`, `binding/`, `pack.py`).
  3. `modules/melissa` — Melissa MCP App (Go server + OpenAPI specs + Vite UI + `skills/melissa`).
  4. `modules/people-discovery` — People Discovery MCP App (`main.go`, `mcp.go`, `app.html`, `people_extract.py`, etc.).
  5. `modules/file-toolkit` — `toolkit.py` Python MCP server.

## Next Steps

1. **Audit & clean `C:\Users\matts\.claude\local-plugins` first:**
   - Check `git stash list` and resolve the uncommitted deletions (`plugins/*`, `to_be_deleted/`) vs. `bb1a695` — remove genuinely dead/retired plugins (`superindex`, `portkey`, `n8n`, `family-court-toolkit`, `to_be_deleted`, `_stale`) and restore or keep only active plugins so there is **one canonical version per plugin** (no stacked duplicates).
   - Decide/clean untracked `agent-codemode-main/` and `agentskills-main/`.
2. **Migrate the 5 `Propria/modules/*` plugins into `propria-plugins`:**
   - Reconcile `Propria/modules/think` against `propria-plugins/plugins/think` at `bb1a695` (`Propria/modules/think` has the newer `feat/think-346-staged` / `aux_client.go` / `GraphChat.tsx` / `CommandMenu.tsx` work) — keep one clean `plugins/think` (with `compose.think-linode.yaml` updated or moved).
   - Move `geospatial-intelligence`, `melissa`, `people-discovery`, and `file-toolkit` into `plugins/<name>/` in `propria-plugins` with clean `plugin.json` / `.claude-plugin` / `.codex-plugin` / `.mcp.json` manifests.
3. **Clean `Propria`:**
   - Remove `modules/family-court` and the 5 migrated module folders from `Propria/modules/`.
   - Remove/update the `family-court` and `modules/think` references listed above (`family_court_toolkit.py`, `scope.py`, `push-local-docstore-sources.py`, `sync_family_court_console.sh`, `compose.think-linode.yaml`, `.gitignore`, `AGENTS.md`).
   - Commit and push both `propria-plugins` and `Propria`, and close `TASK-364` in Stele.
