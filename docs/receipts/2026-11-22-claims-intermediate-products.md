# Claims continuation: source checks and actual live-flow boundary

Codex · GPT-6 · 2026-11-22 (America/New_York). Source baseline `a675f306d` plus the four exact frontend files below. This increment is source-built and independently reviewed. It is not deployed or accepted as a populated P3 → S5 → Claims flow.

## What changed

P3 now reuses the existing P1/P2 package-file draft hook and three-state relevance control. Each package file retains workflow/batch/revision drafts, original frozen requests/keys, legacy records and prior refused attempts. A new revision starts empty. Storage failure blocks dispatch; preflight locks edits and rechecks the exact pending review and selected candidate IDs. Mutations carry their immutable draft snapshot. A competing request-key decision is separate; authorization failure cannot discard an earlier ambiguous attempt. Applied badges/relevance/publication status come from matching decision readback, not local choices.

Claims/Event rows expose recorded stage and relevance, source attribution, knowledge basis and uncertainty. Exact stored spans remain visible beside pinned source-turn links. A proposition or missing quote is not styled as source words; missing status/identity is not fabricated. Publication links distinguish dated and undated **package** results and keep the decision's aggregate counts separate.

The source stays within the existing review/Analysis routes, design tokens, TanStack state and reader helpers. No new endpoint, schema, card, extraction recipe, clinical label or evidence promotion was introduced. Relevance is the stored choice supported by the existing P3 contract; this increment does not establish independent analysis-move/hide behavior.

## Exact-source compilation

Existing host `ovh-files` / `100.91.190.107`; devbox `6a54ca90b877` (`devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913`); user `kasm-user`; Node `22.23.5`. Final lane `/home/kasm-user/work/codex-claims-products-release-20261122-57b0`. Base Workbench/design snapshot: 749 source files, 10,618,880-byte tar; four explicit edited files transferred separately. No corpus, secret, workstation environment or local node_modules was transferred.

| Exit | State and evidence |
|---|---|
| Focused ESLint | Checked source, exit 0 on all four final paths |
| TypeScript/Vite | Checked source, exit 0 |
| Storybook compilation | Checked source, exit 0 |
| Full lint | Failed outside this increment: 2 errors / 50 warnings; existing Studio consolidation set-state-in-effect and eqeqeq, logs retained in preceding lane |
| Live P3 choices/reload/retry/relevance | Blocked: no actual P3 batch for this package and this increment not deployed |
| Full synthetic/fixture suite | Not used as live evidence; no new mocks, synthetic fixtures, case records or parallel stack created |

The first lane `/home/kasm-user/work/codex-claims-products-20261122-57b0` installed its own dependencies and passed focused lint/build/Storybook; final lane reused that task-owned installation. The final two-line response-identity hardening was recompiled in the release lane. Full lint was not redundantly rerun after that hardening. Static checks establish compilation only.

All four independently read release hashes matched the local worktree before landing:

| Workbench source suffix | SHA-256 |
|---|---|
| src/components/review/use-candidate-review-draft.ts | a0b8120b629729a04d4a9108e7ed5adae4bf24ca5d972f35062c5fb64583e964 |
| src/components/review/candidate-decision.tsx | 23083c423ef476af742840cdc5064df905b52552034f75b193050b9223a530fb |
| src/lib/review-client.ts | ad8dead813bd189816fae1b133407477372801a1c2100ce5b356f5089ba0dd2b |
| src/app/unit-workspace/analysis-timeline.tsx | 20c6df4dd5ea0113b8ef25aa356c0270ed528fd90f8a5baff527383ead4b2bce |

## Actual deployed flow

Coolify independently reported Platform API deployment `sotkb9tr9uswh8cpdubg7xkd` finished at `2026-11-23T04:35:46Z` for `a675f306d`. This is Claude's release, before this frontend increment. The latest observed finished worker/Brain history predates the new pipeline; no new worker/Brain acceptance is inferred.

Direct machine-authenticated reads and native devbox Chrome visited the real deployed Workbench. No built-snapshot proxy or substituted response was used. All application writes were blocked; the machine-token exchange used the existing mounted identity.

Final browser/route run: `2026-11-23T04:54:17.921Z`–`04:55:14.149Z` (22 November Eastern). Private receipt `/home/kasm-user/work/codex-claims-live-dom-20261122-57b0/claims-live.json`.

| Actual operation | Observed result | Acceptance |
|---|---|---|
| Retained container overview | HTTP 200, `container-context-overview/v1` | Checked live |
| Pending review queue | HTTP 200, one run, no query error | Checked live |
| Current adopted ChatGPT execution | `package-process-2137f48560d364450e16f532916eebb00259420b4727d42265a5c93102402421`, run `01a1e70f-5798-7312-82ff-0def9f079150`; P1 revision 1, file `fd4a30eb8d612a81ff6c74d1d`, six reminders | Checked live; no P3 batch to test |
| Dated Claims/events and undated claim/event APIs | All four return HTTP 503 naming missing Analysis connection configuration | Failed real flow, exact blocker below |
| Deployed Claims, Undated Claims and Timeline screens | Actual DOM displays “Analysis read unavailable” and the same configuration error; expected 503 network failures | Checked live failure presentation; no populated result acceptance |
| Deployed Context screen | DOM lists 4 conversations, 217 messages and 61 work revisions | Checked live display only; those retained outputs are not new S5 products |
| Deployed Processing screen | Actual one-member execution, awaiting_metadata/P1, format chatgpt_official_json, verified 225 records and a bounded retained page | Checked live read-only; no ordinary review submitted |
| Layout/runtime | No horizontal overflow at 1920 on five visited screens; no unexpected JavaScript exception reported; expected Analysis network failures remain | DOM evidence only |
| Screenshot/pixel comparison | Page.captureScreenshot timed out; audit continued with DOM/network evidence | Visual verification unavailable |
| Populated source reopen, packet revisions, rejected/held retention, re-extraction | Not exercised because P3/publication/read prerequisites absent | Blocked, not passed |

The exact API response is:

> Analysis store (analysis/main) is not configured: set ANALYSIS_SURREAL_URL, ANALYSIS_SURREAL_USER, ANALYSIS_SURREAL_PASSWORD or ANALYSIS_SURREAL_PASSWORD_FILE

The same machine identity successfully reads context/pending. This is an actual point-of-use Analysis configuration gap, not a blanket authentication conclusion. No credential or DDL default was supplied to bypass it. The P1 pause also prevents a real held-batch/review/publication check. An existing historical execution cannot be claimed as a new Brain-enabled execution.

The initial legacy screenshot check stalled; only its own verified audit processes were stopped. A bounded rerun identified screenshot capture as the stall. The final run preserved DOM results and recorded capture as unavailable. These audit corrections did not change application source or a running service.

## Original-plan coverage and next ownership

All three Research reports and every source-review disposition are retained in `docs/planning/claims-intermediate-20261122/`. The current S5 path covers claims, candidate events and a partial packet; it does not yet implement the other original typed objects, five remaining intermediate artifacts, behavior layer, horizon/snapshot reads or a packet reader. Full source/version/span and review continuity gaps are listed in CONTRACT-RESEARCH.md, including stable re-extraction identity and prior-review references. Existing typed intermediate adapters are identified for reuse. No old ctx_* result is counted as delivery of the new plan.

Claude owns backend/deployment reconciliation: the approved Analysis reader identity/configuration and schema/copy readiness; rebuilt Brain/worker pack/flags/key mounts; actual reviewed E1 execution; and the remaining typed producers/read contracts. Matt owns ordinary package/file/candidate decisions. Codex supplies this source increment and resumes the populated screen journey when those concrete prerequisites exist.

Root sent the verified 503 and current P1/no-P3 state through A2A task `01a206bd-5175-7ea2-bbaa-e2c783c453f9`. Transmission is not peer acknowledgment. No deployment, DDL, source/data move or ordinary case decision was performed by this lane.
