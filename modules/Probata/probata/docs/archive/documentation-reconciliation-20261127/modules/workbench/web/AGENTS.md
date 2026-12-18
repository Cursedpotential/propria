**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# AGENTS.md — Workbench browser application

**Execution: sync or copy source to the existing VPS devbox, then run every install,
lint, typecheck, test, build, server and browser command there. No project execution
on the owner's workstation, including browser-free smoke tests.** This is the owner's
2026-11-13 rule in the monorepo root AGENTS.md and applies to all commands below.

> _Byline: Codex · GPT-5.6-Sol · 2026-08-30._

Before starting, read the root [AGENTS.md](../../../../../../AGENTS.md) "Required Reading" (blueprint and intermediate-intelligence handoff) and "The current workflow".

## Active Workbench design authority

The owner retired the previous Workbench design system on 2026-11-05. The
September shared surface design, its graphite/indigo and warm-paper theme, the
older General/Advanced mockups, the current legacy frontend, and the rejected
`propria-workspace-preview.html` are historical records. Remove them from active
design briefs, implementation prompts, and visual acceptance checks.

Its tokens were deleted from the code on 2026-11-10 (owner: "DELETE THIS SHIT"). Every screen
styles itself with the approved workspace tokens (`--pw-*`, `src/app/unit-workspace/workspace-tokens.css`,
set on `<html class="propria-workspace-v1">`) through the Tailwind aliases in `src/app/globals.css`
(`bg-pw-surface`, `text-pw-text-muted`, `border-pw-border-subtle`, `rounded-pw-control`, …). There is
no light mode and no ThemeProvider. Glide grids take `useWorkspaceGridTheme` from
`src/components/shared/workspace-grid-theme.ts`. The mapping and the owner's rulings are in
`docs/planning/retired-tokens-20261110/MAPPING.md`. _Claude Code · Opus 5.5 · 2026-11-10_

Open the actual owner reference, `Propria Intelligence Workspace Dashboard.png`,
before making UI decisions. It is recorded in the
[redesign handoff](../../../../../../docs/planning/workbench-rebuild-20261018/HANDOFF-2026-10-28-OWNER-STOP.md).
Use the owner-approved code and functionality donors for their assigned surfaces.
Identify the exact donor component and the behavior being reused before changing a
view. When a reference is missing or conflicts with another, resolve that issue
before writing replacement presentation or binding a backend contract to the screen.

Review the rendered screen against the actual references. Check the palette,
spacing, proportions, navigation, control placement, card contents, and the full
interaction. A palette name, a nine-card count, a successful endpoint, or a
preview on a legacy route is insufficient evidence of design acceptance. Keep
working backend capabilities available while the redesigned view is reviewed.

- This subtree is React + Vite + TypeScript. Do not restore Next.js conventions, imports, runtime
  environment access, server components, or server actions.
- Browser build-time variables use `import.meta.env.VITE_*`. The production default is same-origin;
  do not bake a private service address into the client bundle.
- TanStack Router owns browser navigation. Preserve deep-link behavior through the FastAPI SPA
  fallback and keep unknown `/api`, health, docs, and asset paths as real 404 responses.
- Storybook uses the React/Vite builder. A Storybook build proves component compilation, not the
  deployed application or live API wiring.
- Finish and smoke-test one functional operator path before exposing another navigation
  destination. Do not advertise disconnected advanced surfaces.
- SurrealDB owns application data, analysis results, graph data and derived works; PostgreSQL
  owns process journaling only (current `docs/OWNER-RULES.md` supersedes the older storage wording).
  Browser state cannot promote, approve, or rewrite evidence by implication.
- Glide Data Grid is the target for data-heavy operator tables; migrate one complete table at a
  time and preserve its API/custody contract.
- TanStack Query owns server-state caching, mutations, invalidation and job polling. An in-memory
  QueryClient does not persist results across reloads. Durable results must be written by the API
  to SurrealDB and loaded again by stable run ID; TanStack Router search owns shareable view state.
  Use the installed TanStack components instead of parallel fetch/state frameworks. If an offline
  cache is needed, use the official TanStack persistence integration with an explicit retention
  policy; it never replaces the database.
- Geo's component and data-boundary inventory is in
  [src/app/unit-workspace/geo/AGENTS.md](src/app/unit-workspace/geo/AGENTS.md).
  Read it before changing Geo. Keep its file pointers and ownership map current when components
  or persistence paths change (owner correction, 2026-11-13 19:09 EST).
- Desktop/Tauri packaging is deferred until the browser application is complete. Keep desktop
  filesystem, IPC, and SQLite adapters outside browser-only modules.
- Run `npm run lint`, `npm run build`, `npm run smoke`, and `npm run build-storybook` for product
  changes. Coolify revision and live browser proof are separate required gates.
- `npm run smoke` is browser-free by default: the four browser-driven tests in
  `smoke/matter-flow.smoke.test.mjs` skip unless `SMOKE_BROWSER` names a browser executable. Never set it
  on the owner's desktop (headless Chrome/Edge froze it; owner ban 2026-09-24); run them on a VPS or in CI.
  _Byline: Claude Code · Opus 5.5 · 2026-09-26_

> _Sprint-mode policy REMOVED 2026-08-25 on owner order ("you're grounded — remove it entirely"). Confirm-and-discuss-before-changing is back in force._

## One definition per thing (owner, 2026-11-24 08:27-08:31 EST)

Matt, verbatim: "Your primary instruction at this fucking point? Don't fucking patch. Don't fucking patch. Fix the fucking code. Don't hard code. Modularize. Use variables."

- Route paths live in the API client modules (`src/lib/*-client.ts`), each with one request helper. Screens never call `fetch` on an API path.
- Record-type, kind and state words become screen text through `src/lib/labels.ts` (`typeLabel`). Fix a label there, never per screen.
- One component per job, reused. Fix the definition, not each occurrence; when touching a file that breaks this, fix the source.
_Recorded by Claude Code · Opus 5.5 · 2026-11-24._

## Browser checks stay off the owner's desktop

> _Byline: Claude Code · Opus 5.5 · 2026-09-26 — owner rule 2026-09-24, restated 2026-09-26._

Never launch Chrome, Edge, a headless browser or Playwright on the owner's desktop; it freezes the
machine. The browser journeys in `smoke/matter-flow.smoke.test.mjs` run only on a VPS:
`smoke/run-in-devbox.sh` runs them in the ovh-files devbox (see `README.md`, "Browser journeys run
on a VPS only"). On Windows they skip in the default gate and `smoke:matter-flow` refuses to start. The
"live browser proof" gate above requires the actual rendered journey in a VPS browser. API checks
supplement it; they do not replace rendered interaction, reload, or Back checks. Never use a browser
on the desktop.

## ATOMICITY — every unit must be assignable to a Temporal Activity

> _Owner directive · 2026-09-02. Binding on every directory below this file.
> Reinforces the 2026-08-25 boundary ruling, ADR-0061, and D-077._

**Write every unit of work so it can be handed to one Temporal Activity, and never
conflate multiple processes into one unit.**

Owner, 2026-09-02: *"Everything needs to be modular so that it can be assigned to
Temporal activities. We can't be conflating or mixing a bunch of processes into one.
Yes, the engine can call individual ones, but it's going to be calling the Activity
more likely than 99.9% of the time."* And: *"Or to be added into an n8n node which
gets run as an activity, however that shape looks."*

Rules, in force everywhere:

1. **One unit does one thing.** A parser parses and does nothing else (owner,
   2026-08-29: *"they parse, they do nothing more"*). A chunker chunks. A hasher
   hashes. If a function does two of those, it is wrong and must be split before it
   is wired to anything.
2. **Hashing is its own Activity family and is never folded into parsing, chunking,
   or normalization.** Custody hashing is separate machinery with its own boundary
   (D-077, four hash moments; see `docs/reference/HASH-TAXONOMY-2026-08-29.md`).
3. **The Activity is the normal caller.** Direct in-process calls stay legitimate —
   but the overwhelmingly common path is invocation *as*, or from *within*, a
   Temporal Activity. Design signatures for that: bounded inputs, bounded outputs,
   no ambient state, no hidden I/O, deterministic given its inputs, safely
   retryable. An Activity may be retried; anything that breaks on a second identical
   call is a defect.
4. **Three call shapes, one unit.** The same unit must serve all of them without
   knowing which is in play: (a) called directly in-process; (b) invoked as a
   Temporal Activity; (c) **wrapped as an n8n node that is itself executed as, or
   from within, an Activity.** n8n owns the visual flow, Temporal owns durability,
   the unit owns one job. A unit that needs to know its caller has a boundary
   violation in it.
5. **Pass references, never payloads.** Source bytes and bundles move by locator
   (`upload://`, `r2://`, sealed `file://`), never through Temporal history, an n8n
   payload, or a PostgreSQL activity request.
6. **No orchestration inside a unit.** Sequencing, fan-out, retries, and human gates
   belong to the workflow (`modules/engine/proffer`) and to n8n's visual flow — never
   buried inside a parser, decoder, chunker, or repository method.
7. **New capability = new Activity, registered in the stage graph.** Do not widen an
   existing Activity to cover a second concern because it is convenient.

The test before adding or editing anything here: *could this be scheduled on its own,
retried, wrapped as an n8n node, and reasoned about in isolation?* If not, it is not
finished.



<!-- Merged from CLAUDE.md on 2026-09-26: Claude Code v2.1.277+ reads AGENTS.md natively, so the separate CLAUDE.md is retired. -->
<!-- Byline: Codex · GPT-5 · 2026-08-27. -->
Read the owning [Probata contract](../../../AGENTS.md) and the
[Geo component inventory](src/app/unit-workspace/geo/AGENTS.md) for Geo work.
Folder guidance is in `AGENTS.md`; retired `AGENT_MEMORY.md` files are not active inputs.

