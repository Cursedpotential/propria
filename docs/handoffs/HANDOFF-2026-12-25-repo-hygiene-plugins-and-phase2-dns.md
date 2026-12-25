# HANDOFF — 2026-12-25 — Repo Hygiene, Plugin Separation (`TASK-364`), and Phase 2 Diagnostics

## Current State

- **`Propria` (`main`):** Clean and pushed at `bc6a685bf` (`5c3b38efe` removed dead `src/app/conversations/page.tsx`, `src/lib/message-collection.ts`, `smoke/imported-conversation-selection.test.mjs`, updated `smoke/conversation-actions.contract.test.mjs` — `393` passed, `0` failed, `8` skipped; `bc6a685bf` committed `docs/` + `make-it-work/` reorganization).
- **Worktrees & Scratch:** Removed `.continue/`, `.trae/`, 3 clean internal worktrees, and 4 dead sibling worktrees (`Propria-melissa`, `Propria-phase2`, `Propria-task315`, `Propria-task346`). `E:\AI_Workspace\Projects\Propria-fresh` pulled to `5c3b38efe` (1 commit behind `bc6a685bf`).
- **Stele (`propria-bhian`):**
  - Closed (`done`): `TASK-66`, `TASK-67`, `TASK-69`, `TASK-27`.
  - Created: `TASK-361` (SBV upstream backend library into Go agent + Activity/Summary Workbench views, P1), `TASK-364` (move `think`, `geospatial-intelligence`, `melissa`, `people-discovery`, `file-toolkit` to `propria-plugins` and retire `modules/family-court`, P1).
  - Updated `TASK-346` with Obot/MCP consolidation targets (retire `storage-read`/`storage-write` in favor of Filestash passthrough + `seafile`, merge `docstore` into `dev-docs`, collapse 4 Surreal MCPs into 1 unified hosted SurrealDB plugin/MCP, drop `contextforge` for `obot`, drop `morph-mcp`/`mobbin`, keep `deepthinking`/`sequential-thinking` until `unified-thinking` is verified).
- **Engram:** Saved verbatim conversations `conv_9S11bmgyVUqFz47oDMdFT` (CourtReady UI), `conv_s6RIwoM4mAySz9W-gjEoh` (Graphiti + Relate scratchpad → SurrealDB), `conv_mrbiz80ajJZA3FYTHz3jv` (SBV backend library), `conv_fdW7ncWmwkZJNcQ6E1FNu` (MCP/Obot targets), `conv_6FZqkTonfCrMpBSHp9N-p` (Plugin repo separation / `family-court` removal).
- **Antigravity local config:** Installed 6 split plugins (`tanstack`, `temporal`, `app-planning-handoff`, `graphrag`, `google-takeout-parser`, `unified-thinking`), disabled `morph-mcp` & `mobbin` in `~/.gemini/config/mcp_config.json`, archived 18 off-domain `.agents/skills/` to `.agents/skills-archive/` and 11 global skills to `~/.agents/skills-archive/`.
- **Phase 2 Baseline (`deploy/dns/check_routes.py`):** `31/42` passed (`100.77.129.19` and `100.124.0.81` CoreDNS both answer `logto.int.mitechconsult.com -> 100.77.129.19`). Failures: `contextforge.int` & `contextforge-ui.int` (`502`), `logto.int` / `devbox.int` / `seafile.int` / `spacedrive.int` / `unity-catalog.int` (`URLError`), `filestash.int` (`302`), `opencode.int` (`200`), `legal.int` (`200`), `surrealdb` (`401`). `obot.mitechconsult.com` does not resolve (`Could not resolve host`).

## Next Steps

1. **`TASK-364` (`propria-plugins` cleanup & migration):**
   - Audit `C:\Users\matts\.claude\local-plugins` (`Cursedpotential/propria-plugins`), which currently has uncommitted deletions (`plugins/case-bible/`, `plugins/think/`, `to_be_deleted/`) and untracked folders (`agent-codemode-main/`, `agentskills-main/`).
   - Deduplicate plugin versions, then migrate `modules/think`, `modules/geospatial-intelligence`, `modules/melissa`, `modules/people-discovery`, and `modules/file-toolkit` cleanly into `propria-plugins`.
   - Remove `modules/family-court` from `Propria` and clean its remaining references (`compose.think-linode.yaml`, `modules/Legal-desktop/api/legal_workspace/services/family_court_toolkit.py`, `modules/Probata/probata/scripts/docstore/scope.py`, `sync_family_court_console.sh`, `push-local-docstore-sources.py`, `.gitignore`).
2. **Phase 2 (Tailnet / Obot / DNS):**
   - Fix SSH host key/access to `hetzner-control` / `linode-propria`, inspect `tailscale serve status` + live containers, clean offline Tailscale nodes (`ovh-data`, `workstation-mcp`, `tool-gateway-node`, `mcp-runtime`), and resolve `check_routes.py` `URLError`/`502` routes.
   - Provision `obot.mitechconsult.com` DNS and execute ContextForge → Obot cutover (`KNOW-363`, `TASK-346`).
   - Decide CoreDNS vs. Technitium (`TASK-347`: Technitium currently scaffolding only, `.env` missing).
3. **Phase 1 Remaining (`TASK-21`):**
   - Complete production SurrealDB `4.1.5` API/worker replay + combined CI (`probata-validate.yml`, `probata-workbench.yml`), decide on resuming paused Jina backfill, and unblock `HANDOFF-2026-12-20-sms-duplicate-retirement.md`.
