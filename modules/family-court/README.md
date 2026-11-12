# Family Court (parked)

Two versions of the Family Court tool live here side by side. Neither is part of the platform. Matt will reconcile them and redo the module.

## What Matt said (2026-11-12)

- Neither copy is the best one.
- `console/` is the closest to what it was supposed to be, with some tweaks.
- After that it got badly broken by agents:
  - it was mashed in with other products;
  - it took over databases (for example the `fct` SurrealDB namespace, archived and removed 2026-11-10);
  - it was intermeshed with the Advocatio legal workdesk in a way it was never supposed to be (for example `modules/Legal-desktop/api/legal_workspace/services/family_court_toolkit.py` reads the console's `store.ts`);
  - it was deployed entirely wrong.
- `workbench/` is another agent-made variant.
- Both are parked so Matt can reconcile them and redo the module.

## What it was meant to be (Matt, 2026-11-12)

- The resources inside it (legal references, guides, templates, approved materials, the custody-guide content) were meant to be adopted by the platform: put into the platform's document stores and used as reference by the legal workdesk (Advocatio) or whatever part of the platform needs them.
- The application itself was meant to become a slimmed-down, mobile-ready companion to the legal workdesk. It would do less analysis and more planning, reference lookup, and uploading of legal documents and schedules, using the same shared reference materials.
- It was done all wrong (see above).
- Mobile work is currently the lowest priority (owner, 2026-10-28, root `AGENTS.md`), so the rebuild waits on Matt.

## Folders

- `console/`: the console. Deployment mirror of the plugin `E:/AI_Workspace/plugins/plugins/family-court-toolkit`. The Coolify app `family-court-console` is not maintained and will break on its next deploy (its base directory and watch path changed; nothing was changed in Coolify).
- `workbench/`: the former `modules/FL-MCP` (Family Court Workbench).

_Byline: Claude Code · Sonnet · 2026-11-12_
