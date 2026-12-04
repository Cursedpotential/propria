# HANDOFF 2026-12-03: front-end lint, format and API data shapes, part 2 (Codex)

> _Byline: Claude Code · Fable 5.2 · 2026-12-03. Owner asked for the split at 20:51 EST: "give codex more i hazve more usage there"._

Session: d48de57f-b4b9-4152-98d4-b5b71453647b
STATUS: NOT STARTED. Section A needs the shared config from part 1 (`HANDOFF-2026-12-03-frontend-lint-part1-sonnet.md`, step 1) to be on `main`. Section B does not; start there if part 1 has not landed.

Read part 1 first: it holds the owner's words, the repo state and the IBM config. Your standing lane rules are in `HANDOFF-2026-12-02-codex-frontend-lane.md`.

## A. Lint and format on the remaining front ends

For each, replace the local rules with an import of the shared config, add `lint` and `format` scripts, run, fix what is reported:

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
