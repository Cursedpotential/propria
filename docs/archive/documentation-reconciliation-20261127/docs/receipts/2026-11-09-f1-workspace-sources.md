# F1: twelve-card Workspace and the Sources card on Container Studio

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-09_

Commit `97f2c0379` (live in Platform API deployment at `8e7d26790`, Coolify `rz41wqhpjfh1rj796ixvjhfs`, which serves the Workbench web). Reading only: no container was created, changed or moved.

## What renders

- All twelve cards from the approved design (Sources, Metadata, Provenance, Messages, Context, Knowledge Processing, Timeline, Geo Data, Graph Relationships, Claims & Knowledge, Activity & Workflow, Audio & Video) in `unit-workspace/page.tsx`.
- Every card except Sources shows a "Not wired yet" sentence naming what it waits on (the work step that reads and parses a container, the vectors in SurrealDB, the Vestigia adapter, no chosen media backend). No numbers, charts, green checks or sample rows. No extracted or parsed data is previewed (Matt, 15:00).
- A card still shows its old body only when an older catalog source is pinned in the URL (Metadata, Provenance, Messages, Context, Knowledge Processing, Activity).

## What the Sources card reads

- Compact, nothing selected: `GET /api/studio/api/containers`. Lists containers newest first with provider and file count, and a strip with container and file totals. Selecting one (`container=<id>`) uses `GET /containers/{id}/view` and shows its packages (as parts, not datasets), file count and findings. The expanded Sources view's container page has a "Select for Workspace" link.
- B2 file names and paths: a search box using `searchDiscovery` (`GET /api/intake/discovery/search`, filename substring). Searching inside files is marked not wired.
- Browsing the B2 tree is the existing expanded Sources vault tree (Dremio donor components, `scan-roots` and `tree`); unchanged.

## Verified live (HTTP reads against workbench.tilapia-skilift.ts.net, 18:30 EST)

- `/workspace` 200; its lazy chunk `page-DL42JiqX.js` contains the new strings ("Not wired yet", "Choose a container", "Search B2 file names and paths", the Messages wait sentence).
- `/api/studio/api/health` 200; `/containers` 200 (59 containers, 13,535 files); `/containers/ctr_66f1aee0a82fe3510c8f6367/view` 200 (12 packages, 4,254 files); `/volume` 200.
- Discovery search `q=sms` 200, 5 items, backend `casebible_preingest_catalog`, coverage `catalog_snapshot` (the frozen catalog snapshot, not the SurrealDB index).
- Local: `npm run build`, `npm run lint` (0 errors, 43 existing warnings), `npm run smoke` (274 pass, 0 fail).

## Not verified (no browser on this desktop)

- The rendered look of the twelve cards, the Sources list, selection by link, the search box and its results, against the approved image. Please open `/workspace` and `/workspace?container=ctr_66f1aee0a82fe3510c8f6367`.
- The VPS browser journeys in `smoke/matter-flow.smoke.test.mjs` and `deploy/workbench-audit` were not run.
- Discovery search results come from the catalog snapshot, which is incomplete and does not reflect the new `propria-containers/` and `propria-vault/` B2 prefixes.

## Dropped or changed from the leftover edits

- Kept: `index.html` title, `sources-live-refresh.mjs` stream check, container binding in `page.tsx`, the compact counts from Container Studio only (the retired `/api/unit-catalog` is no longer read).
- Cut: the per-card container bodies (Metadata, Provenance, Messages, Activity from container data), because Matt said no previews of extracted or parsed data and those cards wait on their own backends.
- Not mine, not committed: `docs/design/workspace-system/{tokens.css,approval-manifest.json,validation-report.json}` (hash-governed), the Container Studio detector, engine and test files, and the uncommitted `server/studio` edits (B3 owns and has committed its own).
- Changed `smoke/studio-intake.contract.test.mjs`: it asserted the old "Working containers" and "Cataloged units" labels.
