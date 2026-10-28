# U02 H06 harness reset/resource/cleanup corrections — 2026-10-28

Byline: Codex · GPT-6 · U02, chat `01a17216-be5c-7a62-aacf-f476e0cf3ed3`.

Status: harness-only corrections prepared and committed; parent source review and one separately assigned matching browser attempt remain pending. Production source stays frozen at `dbac7e1a56bde3e0cd533f0e0b704face851efd9`. No Node, test, build, install, browser, SSH, network, push or shared-dispatch action ran here.

## Exact source and allocation

Parent `01a13a49-2627-7e40-809e-7d71d43177b6` authorized only the existing harness plus this precise handoff after the final-focus run reached the phone source-reset sequence and failed. Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-unit-workspace-20261028`; branch: `codex/wb-unit-workspace-20261028`.

Source commit: `6b58023ae9a8f35f341fa15941bd7fae96e44f92`.

Only source path: `modules/Probata/probata/modules/workbench/web/smoke/source-workspace.browser.mjs`.

| Property | Exact value |
| --- | --- |
| Git blob | `cd2b9a9a13656a34a9fcbca84a92a59715536f30` |
| Bytes | 55888 |
| SHA-256 | `a1b9bcea157d48dfbb19df9c50429827ab0c9d8dd2c66071485d1dd261692289` |

Raw working bytes match the committed Git blob. SHA-256 was computed with PowerShell/.NET without executing JavaScript. The commit changes 51 insertions and 12 deletions in the harness only.

## Preflight against actual receipts and source

Inspected preserved local receipts under `E:/AI_Workspace/Projects/Propria/.local/wb-supervision-20261028/h06-browser-focus-final-r1/`:

| Receipt | SHA-256 |
| --- | --- |
| `FAILURE-READBACK-ROUTES.json` | `7c8ef491518128f161870b12bc0f1eb467b96fd94e2fe40fe1e83ff94cca127a` |
| `proof/result.json` | `3f6a0e693eedf5e90a3bcdae83bfde4ad872f8d7f96b91344a823e0ae15e3522` |

The result has 23 recorded case entries, including the explicit PDF retry NOT_COVERED entry. It records phone-width focus/return/reader/retry progress and independent query recovery before `CDP -32000 Object reference chain is too long`; the last requests include pinned text v2 delivery. The next source setup expression assigned a DOM node and returned that assignment through the helper's `returnByValue: true`. This is consistent with the failure; the receipt does not identify the exact failing evaluation expression by itself.

All five blocked URLs are Chrome's own `chrome://resources/` CSS/JS: text_defaults_md.css, assert.js, lit.rollup.js, load_time_data.js and bindings.js. The old interceptor treated these as external because its permitted schemes omitted `chrome:`.

The original cleanup performed one post-close census immediately after root closure. It recorded 14 observed identities and two still present, with `absenceProven: false`. The bounded parent readback records later independent owned absence. Neither the failed cleanup result nor the later parent proof was altered here.

The parent also reports source checks matching `dbac7e1a`: lint PASS, full smoke 222 PASS / 0 FAIL / 4 SKIP, four Storybook stories PASS, and unchanged 351 source / 30,869 dependency files. These remain parent-reported suite outcomes, not rerun here or treated as complete browser acceptance.

## Three bounded harness changes

1. **CDP setup returns:** DOM-reference setup now returns undefined through an IIFE or `void`. The modal-closed assertion returns Boolean rather than a possible DOM node, preserving its requirement that no dialog remains open. Reader disconnection, changed source pin, v2 selection and retained v1 checked-source assertions remain in place.
2. **Browser-internal resources:** only GET URLs matching `chrome://resources/` plus a restricted path ending `.css` or `.js` receive the new allowance. Other Chrome pages, methods, query-bearing URLs and arbitrary external HTTP are not added. Full intercepted CDP parameters, session, classification and allowance decision are retained separately in `browserInternalRequests`, capped at 5,000; exceeding the evidence cap blocks subsequent internal requests and fails the existing zero-blocked assertion. Native bundled module imports under that same resource host are included. Existing same-origin HTTP method/write guards and the final `blocked.length === 0` assertion remain unchanged.
3. **Absence settlement:** the pre-close census and original observed identities remain. After root closure, a six-second overall poll budget (up to 25 attempts, at most 250 ms pauses, each census bounded by remaining budget and four seconds) permits children time to exit. Every result, including the first post-close census, is retained. Exact-profile identities first observed during polling remain tracked by PID plus start time. Any observation failure prevents absence success; remaining identities at deadline still fail. Polling never signals processes; only the existing verified returned ChildProcess can receive TERM/KILL. Cleanup still precedes receipt persistence.

No containment assertion or diagnostic was weakened. No production component, story, dependency manifest, source identity or failed proof changed.

## Checks and remaining gate

Completed here: bounded receipt/source inspection, full changed diff review, working and staged `git diff --check`, explicit one-file commit, raw/Git blob equality, SHA-256 readback and clean source-commit status. Comparison against `dbac7e1a` for production `src`, package.json and package-lock.json is empty.

Not performed here: syntax/runtime checks or a new browser attempt. Desktop-width completion, completion of source resets, reload/full-route and live backend journeys remain unclaimed. PDF plugin rendering/retry limitations remain explicit. Existing failed 19-file proof package is preserved; this follow-up does not retrospectively turn that run into PASS.

Parent next step: independently review and push the exact harness, then assign one fresh bounded browser attempt against the unchanged matching production assets. Parent instructed against repeating unchanged broad suites. External publication/indexing remains with the parent under the current hold.
