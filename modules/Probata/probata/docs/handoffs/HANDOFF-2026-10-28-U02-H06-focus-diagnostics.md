# U02 H06 first browser failure: diagnostic preparation — 2026-10-28

Byline: Codex · GPT-6 · U02, chat `01a17216-be5c-7a62-aacf-f476e0cf3ed3`.

Status: narrow harness diagnostics prepared and committed; parent re-review/execution remains separate. No production fix is claimed or made. No runtime, Node syntax check, browser, SSH, network or push occurred in this follow-up.

## Exact source and preserved failure

Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-unit-workspace-20261028`, branch `codex/wb-unit-workspace-20261028`.

Diagnostic source commit: `c497e2913a663ec925c322d9354df98220798640`.

Only changed source path: `modules/Probata/probata/modules/workbench/web/smoke/source-workspace.browser.mjs`.

| Property | Exact value |
| --- | --- |
| Git blob | `59b2218b37e213bf332c9eb271d357bfd1cbda5c` |
| Bytes | `53005` |
| SHA-256 | `c86cd9eb7592e9bf34dd10469296b8a198b281c55e5049409aa7c1902a760357` |

Raw working bytes match the committed Git blob. PowerShell/.NET calculated the raw SHA-256 without executing JavaScript. The commit changes only the harness, with 81 insertions and 8 deletions.

The failed fixture remains preserved at `fc1d57fc1d0c2b9b2f129082a531cd849ddcc7a5`, SHA-256 `6388af4abedbaab42a5052eca18d0f765e62c499e41cd6866db79dcb6a13186b`. No failed proof or prior handoff was modified.

Parent-provided result inspected locally: `E:/AI_Workspace/Projects/Propria/.local/wb-supervision-20261028/h06-browser-run1/RESULT.json`, SHA-256 at readback `75f47acb913034494ac2ebb681be29a8932183207b7764aec3de9a6c9f6fdc4e`.

That receipt records syntax exit 0, runtime exit 1 after 4.007 seconds, and `Tab containment original/390/0/3` at the old harness line 373. It records exact text original/download transport success and supported video encoding; later journeys did not run. It also records unchanged 350 source files, 133 dist files and fixture; normal owned-browser closure, no remaining observed processes, `absenceProven: true`, and parent owned-group absence. These are inspected parent-run receipts, not executions performed by U02 here. Parent independent proof collection/third absence was still underway when the assignment arrived.

## Diagnosis boundary

The failed assertion records only that the open dialog did not contain `document.activeElement`. It lacks the active-element identity, `document.hasFocus()` and event trace needed to determine whether focus moved to browser chrome or to a background-page element.

The actual `source-workspace-session.tsx` uses `showModal()`, focuses its return control, and handles cancel/close; it does not implement a custom Tab handler. That source observation does not establish the cause of the runtime failure. No product file was changed. A diff of the production `src` tree against the failed fixture commit is empty.

The next run must distinguish a loss of document focus while the dialog remains modal from a background element receiving page focus. A body active element alone is insufficient proof of browser-chrome focus. The current failure remains unresolved until the new observations are collected; the assertion continues to fail rather than accepting either possibility automatically.

## Diagnostic changes

- Passive listeners record keydown/keyup and focus transitions without calling focus, preventing defaults, stopping propagation or substituting production components. Each trusted key records before/after active-element tag, explicit role, bounded DOM path, document focus/visibility, dialog open state and `matches(':modal')`.
- Captured events include key, code, Shift state, `isTrusted`, target and bounded composed path. Each observation drains a buffer capped at 64 events and reports dropped events. Up to 2,000 key-step records are retained. Tab records carry the exact existing assertion label, including card, width, direction and index.
- The original containment assertion is unchanged. Diagnostics are observational and do not alter the expected result, loop bounds or focus behavior. Diagnostic failures are recorded separately.
- A failed journey attempts a viewport screenshot before closure, bounded to two seconds and a 12 MiB encoded response. Cancellation/already-stopping cases skip capture. The bytes remain in memory until owned-child cleanup and loopback server closure finish; only then is `failure-before-close.png` persisted with a five-second write bound. Result metadata records capture status, byte hash and persistence outcome. Capture/write failure cannot suppress browser cleanup or replace the original assertion failure.

## Verification and next gate

Completed: bounded local receipt inspection, full production session source inspection, review of the complete changed harness diff, working/staged `git diff --check`, explicit one-file commit, raw/Git blob equality, SHA-256 readback and production-source unchanged comparison. No JS parser/import or runtime command ran here.

Parent next gate: inspect the pinned diagnostic diff, authorize any syntax/runtime attempt separately, retain its complete focus trace and failure screenshot, then decide whether a precise product fix is warranted. This handoff grants no runtime or deployment authority and does not claim browser acceptance. External publication/indexing remains with the parent under the current hold.
