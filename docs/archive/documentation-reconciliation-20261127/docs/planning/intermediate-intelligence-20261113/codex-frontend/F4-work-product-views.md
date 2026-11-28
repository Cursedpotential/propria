# F4. Work-product views: Timeline, Graph, Claims (WP1–WP3, WP5)

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._ Read `README.md` in this folder first: paths, devbox, rules, gaps G1–G10, report format.
>
> **Blocked. Do not start the wiring.** The view routes these cards read (B11) are not built (`../TASKS.md` B11 row: "not started"). This handoff fixes the design so the cards are ready to wire when B11 lands. Codex may do the screen audit and the Timeline donor inventory now.

## Rules that bind this card (full text: `README.md`)

- **Where:** everything runs on the VPS devbox, never on Matt's workstation. No browser on the workstation.
- **UI:** real data only. Compact cards read-only; editing in the expanded view. One control per kind of choice, next to what it controls. Nothing that looks functional and isn't. No explanatory text. Tick to approve narrows, never widens. A relevance checkbox (`relevant`, `irrelevant`, `unmarked`) on every review surface.
- **HARD RULES:** detectors only detect and packages stay whole: never split a file, never rip apart a dependent file structure, a detector only recommends a candidate. AI chats are context, never evidence. No redaction: full names. Only Matt decides; an agent lists what waits and stops.
- **Git:** own worktree from `origin/main`. Explicit-path staging only; never `git add -A`, `-am`, `stash`, `reset` or `clean`. Uncommitted work you find in your area: follow root `AGENTS.md` "Never ignore uncommitted work". Pull `--no-rebase`, commit to `main`, push. Nothing deploys from another branch.
- **Docs in code:** a docstring on every component, hook and client function (first line one sentence; then inputs, outputs, effects, when to pick it). A byline `Codex · <model> · <date>` on every file you touch.
- **Report:** one row per exit item: `checked live`, `built, not checked`, `blocked: <prerequisite>` or `failed: <output>`, with proof. "Built, not checked" is never written as done.

## Goal, in Matt's words

- "We have a Tri temporal system that will allow us to run agents. With or without hindsight, based on a query filter, that's fucking it." **[owner 2026-11-15 14:26]**. "Horizon Delta I. Believe is the the correct mode that we are looking for." **[14:28]** There are no walks.
- The Brain's output feeds Claims & Knowledge, the Timeline and the Graph tab **[owner 2026-11-11 13:40–13:46, `docs/DONORS.md`]**.
- The eight work-product homes are Matt's; their specifications in `../WORK-PRODUCTS.md` are Claude's proposals **[that file's header]**.

## Which view goes on which card

| Work product (`../WORK-PRODUCTS.md`) | Card (`app/unit-workspace/page.tsx`) | State |
|---|---|---|
| WP1 Evidence and Assertion Ledger | Claims & Knowledge (`:68`) | design ready; B11 missing |
| WP2 Master Chronology and Event Dossiers | Timeline (`:65`) | design ready; B11 missing; Timesketch fork not started |
| WP3 People, Witnesses and Knowledge | **no card** (G8) | **blocked on Matt**: the workspace has 12 cards and none is People |
| WP5 Issues, Allegations and Proof | Claims & Knowledge (`:68`), its second view **[Claude]** | design ready; B11 missing |
| Graph relationships of WP1–WP3 | Graph Relationships (`:67`) | existing `GraphModule`; B11 missing |

- **[Claude] WP3:** do not add a People card. Matt either names a card for it or places it (for example inside Graph). Existing people pieces to reuse when he does: `components/identity/*` (unknown numbers, "who is this"), `components/entities/*`, `app/unknown-numbers/page.tsx`.
- WP4, WP6, WP7 and WP8 are out of scope.

## Donor decisions (`docs/DONORS.md`)

| Card | Donor | Mode | State |
|---|---|---|---|
| Timeline | **Timesketch fork** (Apache-2.0) | Option B: React vis-timeline over SurrealDB, analyzers as Activities through a SurrealDataStore adapter. No OpenSearch | not started **[owner 2026-10-30]** |
| Claims & Knowledge | **INITE Brain** | WHOLE behind the card | Brain built (S3), not deployed |
| Graph | no donor row; the card already renders `GraphModule` (`app/unit-workspace/graph-module.tsx`, `relationship-graph.tsx`; `@antv/g6` in `package.json`) | — | renders today from retrieval relationships (`graphSelection`, `workspace-summary.tsx`) |

- Anti-knockoff rule: the Timeline's capability checklist comes from the Timesketch fork's own source, reviewed side by side before acceptance. No reduced imitation under its name.

## Backend contract

- **None exists for these views.** B11 ("work-product views on the Brain") is not started (G7).
- **Do not wire to** `/api/intermediate/containers/{container_id}/publications/{publication_id}/views` (`server/api/intermediate_routes.py:253`). It renders the older intermediate bundle's eight outputs (`server/analysis/intermediate/views.py`), not WP1–WP5 over Brain facts. What happens to `views.py` is Matt's call (GAPS Q11).
- **What B11 must give each row** (from `../WORK-PRODUCTS.md` shared rules; the parent session builds it): kind label (`claim`, `recollection`, `event`, `primary_source`, `ai_context`, `needs_testimony`), stage (`context`, `analysis`, `evidence`), review state, and the exact source locator. A horizon parameter that filters on `discovered_at <= horizon` (`../VOCABULARY.md` §2).
- The Brain's existing reads that B11 may build on (E1 §0a): `/v1/facts/:id/provenance`, `/v1/entities/:id/timeline`, `/v1/search`. The browser never calls the Brain directly.

## The views (UI)

Shared, every view:
- Each row shows its kind label, stage and review state.
- Each row opens its exact source (the Context reader or Messages reader at that record).
- **One hindsight control:** a horizon date. It filters on `discovered_at <= horizon`. It is a query filter only: no walk, session or memory state **[owner 2026-11-15 14:26]**.
- **No row says "verified" or "evidence" unless it is a promoted primary source.** AI-chat rows never do.
- Compact cards read-only; filters and actions in the expanded view. No explanatory text.

Per view, the columns and actions are those in `../WORK-PRODUCTS.md`:
- **WP1 (Claims):** speaker (named), exact words, `occurred_at`, knowledge basis, stance, hedge, kind, support and contradiction counts, relevance, review state. Filters: speaker, kind, stage.
- **WP2 (Timeline):** description, `occurred_at` with precision and relative anchor, participants, place, the accounts describing it, disputed attributes, identity state. Merge and split proposals are reversible. Two accounts of one event open side by side.
- **WP5 (Claims, second view):** issue, allegation, response, support and contradiction with independence, gaps, adverse items, candidate contradictions. A proposed contradiction is never labelled a lie.
- **Graph:** `said_by`, `describes`, `participated_in`, `occurred_before`, `supports`/`contradicts`, `reported_to` (edge names, `../VOCABULARY.md` §4). Time is never an edge.

## Prerequisites (stop and report if missing; never invent a route)

| # | Needed | State | Who |
|---|---|---|---|
| P-q | B11 view routes on the Brain for WP1, WP2, WP5 and the Graph, with the row fields above and the horizon filter | not started | parent session |
| P-r | Committed Brain facts for the `chatgpt` package (P3 decided and committed) | needs all of F3's prerequisites | parent session; Matt's decisions |
| P-s | Matt's ruling on where WP3 People lives (G8) | not asked yet | Matt |
| P-t | Matt's ruling on the older `views.py` (GAPS Q11) | open | Matt |
| P-u | The Timesketch fork's capability checklist from its source | not started | Codex may do this now, read-only |

## Exit (hard, live, in the devbox Chrome on the `chatgpt` package)

Runs only after P-q and P-r. Container `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`, package `pkg_b0acbecdf0d6dcf6ec5f3edd`. Screenshot every step.

1. The Timeline, Graph and Claims cards render WP2, the Graph, WP1 and WP5 from the B11 routes, matching the routes' answers (attach them).
2. Each row opens its exact source.
3. Changing the horizon changes the rows: `../ACCEPTANCE.md` A9 (a claim discovered 2025-01 is absent at horizon 2024-12-31 and present at 2025-02-01), with real or labelled-and-purged test rows.
4. No row on an AI-chat source shows "verified" or "evidence".
5. Lint, build, smoke and Storybook on the devbox, against the F0 baseline.

## Out of scope

- B11 and every other backend change.
- WP4, WP6, WP7, WP8; analysis (B12); evidence promotion (B13).
- Adding or removing a card.
- Walks of any kind.
