**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# AGENTS.md — Workbench browser application

**Execution: sync or copy source to the existing VPS devbox, then run every install,
lint, typecheck, test, build, server and browser command there. No project execution
on the owner's workstation, including browser-free smoke tests.** This is the owner's
2026-11-13 rule in the monorepo root AGENTS.md and applies to all commands below.

> _Byline: Codex · GPT-5.6-Sol · 2026-08-30._

Start with the [root guide](../../../../../../AGENTS.md) and [Workbench guide](../AGENTS.md). Follow the [current design scope](../../../../../../docs/design/workspace-system/APPROVAL.md#current-scope-after-the-november-28-ui-review) for the visual reference and current workflow routing.

## Active Workbench design authority

The existing Search, Container Studio and Intake interfaces were rejected on November 28. Preserve their governing contracts and reusable behavior. The [November 28 concepts](../../../../../../docs/design/ui-ux-audit-20261128/README.md) support the isolated frontend prototype under TASK-72, with clearly synthetic data and proposed read-only adapter seams. Keep prototypes outside production routes; no backend implementation or design approval follows from a mockup. Geo and Dawarich remain a separate owner discussion.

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

Open the actual owner-approved workspace visual reference identified by the
[current design scope](../../../../../../docs/design/workspace-system/APPROVAL.md#current-scope-after-the-november-28-ui-review)
before visual implementation. Retain shared tokens and usable primitives; use current
owning contracts for workflow requirements.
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
- Follow [PRP-003 data ownership](../../../../../../docs/specifications/PRP-003_Data_Knowledge_and_Storage.md#4-domain-specific-authority-not-one-canonical-database) and the owning contracts. Platform, Reference, Brain and Analysis data, PostgreSQL operational state/receipts and Temporal execution history have distinct authorities. Holdings owns external discovery/access. Browser state cannot promote, approve or rewrite records or evidence by implication.
- Glide Data Grid is the target for data-heavy operator tables; migrate one complete table at a
  time and preserve its API/custody contract.
- TanStack Query owns server-state caching, mutations, invalidation and job polling. An in-memory
  QueryClient does not persist results across reloads. Reopen durable results from their owning
  backend using exact source, revision and run references; do not infer one universal database.
  TanStack Router search owns shareable view state.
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

Follow existing owner authorization and current module scope. Bring genuine unresolved design choices to the owner and continue unaffected authorized work; do not reintroduce a blanket confirmation gate. See the [shared workflow rules](../../../../../../docs/agents-md-restructure/propria-workflow.md).

## One definition per thing (owner, 2026-11-24 08:27-08:31 EST)

Matt, verbatim: "Your primary instruction at this fucking point? Don't fucking patch. Don't fucking patch. Fix the fucking code. Don't hard code. Modularize. Use variables."

- Keep route paths and typed domain operations in their existing API client modules. Reuse shared request transport where behavior is equivalent, including same-origin credentials, errors and cancellation. Preserve domain-specific responses, streaming, range reads and upload behavior. Screens use typed clients. Trace existing callers before consolidating transport.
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

## Backend operation and source boundaries

Use the existing [Probata operation rules](../../../AGENTS.md#atomicity--every-unit-must-be-assignable-to-a-temporal-activity) and [engineering standard](../../../../../../docs/specifications/standards/engineering.md). Backend processing units remain bounded and safely retryable, with sequencing and review in the owning Go/Temporal workflow. Pass approved source/version locators across orchestration boundaries. Keep source bytes and bundles out of Temporal history, any retained n8n workflow payload, and PostgreSQL Activity requests. Browser controls are ordinary UI, not a new Activity family. Reconcile any retained n8n integration against actual current callers before changing it.

Original-file and attachment integrity are distinct from record identity. Do not impose mandatory per-message cryptographic hashing or a custody admission gate on context processing. Preserve exact source occurrence, native IDs, source spans and original/derivative distinctions.

## UI acceptance

Preserve exact selection and source/version/revision pins, supported URL query/fragment and Back/return state. Distinguish loading, confirmed empty, denied, failed, partial, stale and unavailable. Show the actual date basis; unknown occurrence time remains unknown. Preserve review decisions, actual batch/run grouping and source links. Measure query fanout before optimizing it. Graph views disclose coverage and use the approved typed data contract. Follow the [dated UI finding disposition](../../../../../../docs/receipts/2026-11-28-three-audit-reconciliation.md#ui-audit) for the known gaps and existing owners.

Acceptance uses the deployed revision and authenticated rendered journey on the existing VPS, with actual request/response/error and source return. Source, Storybook and mockups are distinct evidence. Component or dependency overlap requires actual usage and behavior tracing before consolidation or retirement.

<!-- Merged from CLAUDE.md on 2026-09-26: Claude Code v2.1.277+ reads AGENTS.md natively, so the separate CLAUDE.md is retired. -->
<!-- Byline: Codex · GPT-5 · 2026-08-27. -->
Read the owning [Probata contract](../../../AGENTS.md) and the
[Geo component inventory](src/app/unit-workspace/geo/AGENTS.md) for Geo work.
Folder guidance is in `AGENTS.md`; retired `AGENT_MEMORY.md` files are not active inputs.

