# F0. Preflight: baseline, card ownership, screen audit

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._ Read `README.md` in this folder first: paths, devbox, rules, report format.

## Rules that bind this card (full text: `README.md`)

- **Where:** everything runs on the VPS devbox, never on Matt's workstation. No browser on the workstation.
- **UI:** real data only. Compact cards read-only; editing in the expanded view. One control per kind of choice, next to what it controls. Nothing that looks functional and isn't. No explanatory text. Tick to approve narrows, never widens. A relevance checkbox (`relevant`, `irrelevant`, `unmarked`) on every review surface.
- **HARD RULES:** detectors only detect and packages stay whole: never split a file, never rip apart a dependent file structure, a detector only recommends a candidate. AI chats are context, never evidence. No redaction: full names. Only Matt decides; an agent lists what waits and stops.
- **Git:** own worktree from `origin/main`. Explicit-path staging only; never `git add -A`, `-am`, `stash`, `reset` or `clean`. Uncommitted work you find in your area: follow root `AGENTS.md` "Never ignore uncommitted work". Pull `--no-rebase`, commit to `main`, push. Nothing deploys from another branch.
- **Docs in code:** a docstring on every component, hook and client function (first line one sentence; then inputs, outputs, effects, when to pick it). A byline `Codex · <model> · <date>` on every file you touch.
- **Report:** one row per exit item: `checked live`, `built, not checked`, `blocked: <prerequisite>` or `failed: <output>`, with proof. "Built, not checked" is never written as done.

## Goal

- Record the web app's baseline before any card changes, so later failures are not blamed on card work.
- Record who owns each card's files today, so two sessions never edit one screen.
- Audit the existing workspace screen against Matt's UI rules, so each card handoff fixes only its own screen.
- **No product code changes in F0.**

## Read first (whole files)

- Root `AGENTS.md`; `docs/OWNER-RULES.md` (the HARD RULE block and "Containers and packages"); `docs/DONORS.md`.
- `modules/Probata/probata/modules/workbench/web/AGENTS.md`.
- `../E1-ENGINE-DESIGN.md` §2b–§2c; `../WORK-PRODUCTS.md` "What Matt can adjust at each pause"; `../VOCABULARY.md` §5.
- `app/unit-workspace/AGENTS.md` and `app/unit-workspace/geo/AGENTS.md`.

## Steps (all on the devbox)

1. **Baseline.** Lane `/home/kasm-user/work/codex-f0-<yyyymmdd>/`, source = `git archive` of `origin/main`, commit recorded in `SOURCE_REV`. From `modules/Probata/probata/modules/workbench/web`:
   - `npm ci --no-audit --no-fund`
   - `npm run lint`
   - `npm run build`
   - `npm run smoke`
   - `npm run build-storybook`
   - Record exit code, counts and the first failure of each. **Fix nothing.** The last recorded baseline (B0, 2026-11-15) had `npm ci` and `npm run build` passing with a chunk-size warning only (`../TASKS.md` "B0 baseline").
2. **Browser journeys.** Run `smoke/matter-flow.smoke.test.mjs` in the devbox with `SMOKE_BROWSER=/opt/google/chrome/chrome`.
   - Note: `smoke/run-in-devbox.sh` archives `modules/workbench/web` from the repository root. Since the monorepo import the path is `modules/Probata/probata/modules/workbench/web`, so the script likely fails as written. Record what happens; do not fix it in F0.
3. **Live screen check.** In the devbox Chrome, open `https://workbench.tilapia-skilift.ts.net/workspace?container=ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`. Screenshot the overview and each of the 12 expanded cards. Note the load time (open item: the ~40-second `chatgpt` load, old T11).
4. **Card ownership.** For each card, list:
   - the files that render it (start at `app/unit-workspace/page.tsx:58-73`, `workspace-summary.tsx:403-432`, `retained-context.tsx:10-60`);
   - the last commit and author on each file (`git log -3 --format='%h %ad %an %s' -- <file>`);
   - uncommitted changes in the shared checkout (ask the parent session; for example `lib/context-reader-client.ts` was dirty on 2026-11-16);
   - open Engram threads that claim the screen (search `project="Propria"`, limit 10, per card).
5. **Screen audit.** Check every card against the rules in `README.md` ("UI rules"). List each breach with `file:line` and a screenshot. Examples already seen in the code:
   - explanatory sentences in cards (`page.tsx:311`, `retained-context.tsx:56`);
   - disabled controls that look functional (`page.tsx:190, 193-194, 204, 208`);
   - "Not wired yet" states (`workspace-summary.tsx:416-417`).
6. **API reachability, read-only.** From the devbox, with a signed-in identity the parent session gives you, call:
   - `GET /api/review/pending` (S2): record status and body;
   - `GET /api/intake/packages/pkg_b0acbecdf0d6dcf6ec5f3edd/process/<workflow_id>` for the two legacy runs in `../LIVE-READBACK-20261114.md:28-30`.
   - These answer "is S2 deployed?" Record what you see; do not retry or work around a 404 or 503.
7. **OpenAPI.** Fetch the Platform API's OpenAPI document and record whether the `/api/review/*` request bodies appear in it (gap G3 says they do not). Record whether any type generator exists in `package.json` (none at `8eef539a4`).

## Exit (hard)

- A receipt `docs/receipts/<yyyy-mm-dd>-codex-frontend-F0.md` with:
  - the baseline table (check, result, first failure), host, devbox container, lane, source revision;
  - the card ownership table;
  - the screen audit list with screenshots (paths in the lane, copied next to the receipt if small);
  - the API reachability results (status codes as observed);
  - the OpenAPI finding.
- One row added to `../TASKS.md` only by an explicit-path edit after `git diff` shows the file clean; otherwise hand the row to the parent session.

## Out of scope

- Any product code change, dependency change or fix.
- Deploying anything.
- Sending any review decision.

## Git

- Commit only the receipt (and the TASKS row if clean), explicit paths, to `main`. See `README.md` "Git".
