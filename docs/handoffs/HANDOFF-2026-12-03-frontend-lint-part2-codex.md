# HANDOFF 2026-12-03: front-end lint, format and API data shapes, part 2 (Codex)

> _Byline: Claude Code · Fable 5.2 · 2026-12-03. Owner asked for the split at 20:51 EST: "give codex more i hazve more usage there"._

Session: d48de57f-b4b9-4152-98d4-b5b71453647b
STATUS: NOT STARTED. Part 1 has landed; both sections can start.

## Part 1 result (2026-12-03 21:30 EST, re-run by Claude)

- **The shared config is on `main`:** `config/frontend-lint/eslint.shared.mjs` exports `createFrontendConfig({ignores, browser, e2e, node, reactRefresh})`; `.prettierrc` sits beside it. A front end's `eslint.config.mjs` is one import by relative path (see `modules/Consignatio/ContainerStudio/web/eslint.config.mjs`). Plugins resolve from `config/frontend-lint/node_modules` (run `npm ci` there once); a front end adds only `eslint` and `prettier`.
- **Container Studio web: done.** `npm run lint` exit 0 (1 warning, `react-hooks/incompatible-library` in `Packages.tsx`), `npm run typecheck` exit 0.
- **Legal-desktop web: NOT done.** `npm run lint` exits 1 with 23 errors and 4 warnings: `@typescript-eslint/no-require-imports` 9 (three `.cjs` smoke scripts), `no-alert` 5 (`confirm()` in `ClaimsWorkspace.tsx`), `react-hooks/set-state-in-effect` 5-6, `react-hooks/purity` 1, `react-hooks/refs` 1, `exhaustive-deps` 4 warnings. These need a dialog component and refactors. **They are yours** (owner 2026-12-03 21:52, verbatim: "Give them to Codex"): see section A, item 0.
- Sonnet's own choices, not ruled on by the owner: `printWidth: 120` and `endOfLine: "auto"` in `.prettierrc` (the other four values come from IBM's `prettier.config.js`); the Workbench rules applied to every block; `react-hooks` v7 flat recommended rules (these produce the `set-state-in-effect`, `purity` and `refs` errors); `react-refresh` opt-in.
- One smoke test in Legal-desktop ("keeps palette control in the shared token source") fails before and after this work, per Sonnet; not re-run by Claude.

Read part 1 first: it holds the owner's words, the repo state and the IBM config. Your standing lane rules are in `HANDOFF-2026-12-02-codex-frontend-lane.md`.

## A. Lint and format on the remaining front ends

For each, replace the local rules with an import of the shared config, add `lint` and `format` scripts, run, fix what is reported:

0. **`modules/Legal-desktop/web`: clear the 23 lint errors left by part 1.** Config, scripts and formatting are already in. Do this first.
   - `no-alert` (5, `confirm()` in `ClaimsWorkspace.tsx`): replace with a dialog component from the design system the app already uses; the action still runs only on the owner's click.
   - `react-hooks/set-state-in-effect`, `react-hooks/purity` (`timeline/page.tsx`, `Date.now()` in a server component), `react-hooks/refs` (`ClaimsWorkspace.tsx:246`): fix the code; check each changed screen in the running app, not only by lint.
   - `@typescript-eslint/no-require-imports` (9, three `.cjs` smoke scripts): either convert the scripts to ESM and show they still run, or propose a scoped exemption to the owner. Do not switch the rule off on your own.
   - The smoke test "keeps palette control in the shared token source" fails before and after part 1; report its cause, fix it only if it is in the front end.
   - Also check `modules/Consignatio/ContainerStudio/web/src/**/FilePreview.tsx` in the running app: part 1 rewrote its blob-URL handling (`useObjectUrl`, commit e763ddbcc) and nobody has looked at it live.
1. `modules/Probata/probata/modules/workbench/web` (has a config and a workflow; the workflow keeps running `npm run lint`, `npm run smoke`, `npm run build-storybook`)
2. `modules/family-court/workbench` (has a config, no workflow)
3. `modules/Probata/probata/modules/custom/llm_probe_ui` (Next default config)
4. `modules/Consignatio/Intake` and `modules/Consignatio/Intake/evidanceio`
5. `modules/Probata/probata/plugins/docstore/control/picker`
6. `modules/family-court/console/src/mcp-app` (Node server code: the server block of the shared config)

Then:

7. **Make it run without anyone remembering.** One GitHub workflow that lints, typechecks and builds every front end listed in parts 1 and 2 when its files change. The list of front ends lives in one place that the workflow reads; it is not repeated per job. Check first whether `probata-workbench.yml` is currently passing and report it.
8. Before removing or skipping any front end as dead, check `docs/DEAD-PIVOTED.md`. A dead one is reported to the owner, not linted and not deleted.

## B. API data shapes

State: Zod is installed in three packages and imported in four files (`workbench/web/src/lib/agent-workspace-tools.ts`, `family-court/workbench/src/routes/timeline.tsx`, `family-court/console/src/mcp-app/src/{server,store-tools}.ts`). No front end generates types from the API. Responses are typed by hand and never checked when they arrive. The only generated file is `workbench/web/src/lib/shared/proffer-parser.generated.ts`.

1. **Generate, do not hand-write.** The platform API (FastAPI, `http://100.72.169.40:8000`, tailnet only) publishes its OpenAPI. Generate the TypeScript types and the response schemas from that document into one generated folder per front end (`src/generated`, already ignored by the shared lint config). The generator and the OpenAPI address are set in one place.
2. **Check at the boundary.** One API client per front end parses each response against its generated schema; a response that does not match fails loudly with the operation name and the mismatch (owner, 2026-11-23: "Things need to fail more loudly"). Screens import types from the generated folder only.
3. **Replace the hand-written types** for platform API responses with the generated ones, one screen area at a time, starting with the Probata Workbench.
4. **Drift check in the workflow:** regenerate and fail if the committed generated files differ.
5. If an operation is missing from the OpenAPI or its schema is `any`/untyped, list it for the Claude backend lane. Do not guess the shape and do not change backend code.

Propose the generator choice (for example `openapi-typescript` plus Zod schemas, or one tool that emits both) with one paragraph of reasons before installing it; the owner has not picked one.

## Rules

- Commit to `main`, no branches, no worktrees. Always `git commit -m "..." -- <paths>`. Never `git add -A`.
- Do not touch `AGENTS.md`, `CLAUDE.md`, `.handoff/`, `.a2a-bridge/`, `history.txt`, forks, `to_be_deleted/`, `vendor/`, or backend code.
- Heavy build and test runs go on the devbox, not the workstation.
- Formatting changes in their own commit per front end.
- No `eslint-disable`, no rule switched off, no `as any` to get a pass; report the count and the rule instead.
- Live checks only: the generated client is verified against the deployed API, not a mock.
- Done per front end: `lint`, typecheck and build exit 0, with the output shown. Done for B: one real screen reading through the checked client against live, shown.

## Not decided by the owner (Claude's proposals; he can change any)

- The order of front ends and which are in this part.
- Runtime checking of every response (versus types only).
- The drift check and the single workflow.
- Starting B with the Probata Workbench.
