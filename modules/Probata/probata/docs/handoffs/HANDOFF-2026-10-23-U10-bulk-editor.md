# U10 scalar metadata and optional-note editor

Byline: Codex · GPT-6 · 2026-10-23. Bounded continuation for parent chat
`01a13a49-2627-7e40-809e-7d71d43177b6` (Audit Probata Workbench UX).

## State and exact source

Implemented and committed: `f5536d3ad3f9c4987e08ea8f13bc9f28a16c2ae9`.
Branch: `codex/wb-bulk-review-continuation-20261023`.
Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-bulk-review-continuation-20261023`.
Baseline: `57965da2bd6da460b42f011add7a1bd315f9e530` from `origin/main`.
No merge, push, deployment, production write, indexing or product acceptance is claimed.

Routing reconciliation confirmed the former U10 tip and native-writer dependency
are already included in the baseline through U10 merge
`130fc21fbf317a0d71bf7a029bcd54fc28fc8a93`. The old worktree was retired during
owner-directed consolidation. Parent accepted the reconciliation and assigned
this fresh isolated continuation. The old handoff's claim that the native writer
is absent from main is historical, not a current integration blocker.

## Implemented behavior

- Existing `BulkReviewPanel` now edits one metadata field and its optional note
  across the exact saved source manifest. Text, finite Number, Boolean and Null
  are explicit types. Empty text, zero, false, explicit null and Clear remain distinct.
- Value and note each have independent Leave/Set/Clear controls. A review-mark
  note leaves that mark's value unchanged, including notes on AI context sources.
  Existing Evidence candidate eligibility remains enforced for actual mark changes.
- Existing Origin UI radio controls are directly composed with existing inputs,
  textarea and buttons. No new dependency, UI framework, writer or store was added.
- Plans clone edits and source pins, use each field's own revision, and retain
  stable command IDs. Session recovery retries the original persisted command;
  changed editor drafts are not used to reconstruct an unknown save.
- Filtering and paging change the display only. Saved membership and exclusions
  determine dispatch. The source list shows the chosen field and note after readback.
- The existing standalone legacy `test_review_overlays.py` fixture now supplies
  synthetic case-scope verification explicitly. Production operating-mode policy
  remains unchanged; the test also asserts Dev rejects writes before scope I/O.

The parent's U03 contract relay on 2026-10-23 remains a later integration concern:
marks require explicit generation/source-occurrence migration. Shared asset bytes,
fused units or new composition descendants do not authorize widening any mark.
This editor continues to support source scope only.

## Verification and receipts

All execution occurred in the existing OVH devbox
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, under
`/home/kasm-user/wb-u10-20261023`. Browser checks used the sandboxed Chrome binary
as UID 1000. No browser or heavy build/test ran on the Windows host.

Receipts: [u10-bulk-editor-20261023](u10-bulk-editor-20261023/).
The [source manifest](u10-bulk-editor-20261023/source-manifest.json) records 12
local/VPS file hashes, all byte-identical, including every changed file, both
package manifests, the radio donor and the unchanged reader regression inputs.

| Check | Result | Receipt |
| --- | --- | --- |
| Focused API tests, including legacy fixture | 32 passed; one upstream TestClient deprecation warning | `api-focused-final.log` |
| API fixture Ruff | Passed | `api-lint-final.log` |
| Frontend lint | Passed | `lint.log` |
| TypeScript and production build | Passed; existing bundle-size advisory | `build.log` |
| Standard `npm run smoke` | 299 passed, 1 failed, 8 browser-only skips | `smoke-final.log` |
| New command-contract tests | All six passed within standard smoke | `smoke-final.log` |
| Storybook build | Passed | `storybook.log` |
| U10 synthetic browser journeys | Passed at 390px and 1440px | `final-browser/browser.json`, `browser-final.log` |

The browser journeys use real keyboard events and verify independent marks,
AI candidate refusal, exact source return, numeric validation, zero/false/null/
empty/Clear, note preservation and clearing, note-only mark edits, fixed exclusions,
cross-page state and edits made while filtered. They simulate a committed response
being lost, remount the panel with the same saved manifest and simulated server,
then reconcile the original command from tab-local recovery. This is panel-reopen
proof, not a claim of browser-restart or authenticated production persistence.
Both widths have no horizontal overflow and zero axe WCAG2 A/AA violations or
incomplete results. Phone and desktop scalar-editor screenshots were inspected.

The full smoke gate is **not green**. Its one failure is
`smoke/decoded-reader.contract.test.mjs:29`, whose first render fixture lacks a
stub for `@/components/packages/ai-context-package-workspace`. The same failure
was reproduced from the unmodified baseline's reader and test, exported directly
with `git archive`; see `unchanged-baseline-reader.log`. Neither file was edited
in this continuation. Parent/reader owner must resolve that separate fixture gate.

Retained earlier attempts are not final gate evidence: shared npm/uv cache
permissions required task-local caches; an import-order error was corrected;
the first broad smoke invocation enabled unrelated browser fixtures and hit a
fixture that resolves its profile directory to `/home/to_be_deleted` from this
shortened checkout. That failed test process was stopped. Standard smoke was
rerun without the browser flag, and the owned U10 browser journey ran separately.
`checks.txt` records that initial sequential run, not the final aggregate status.
All failure logs, browser profiles and the initial downloaded receipt snapshot
remain retained; no database, source or profile was deleted.

No new PostgreSQL persistence experiment was necessary for this UI-only product
change. The older native-writer proof in `HANDOFF-2026-10-21-U10-bulk-review.md`
remains dated evidence with its original transport limitations. Current API tests
use synthetic recording boundaries, and Storybook uses an in-memory adapter.

## Remaining gates and ownership

1. Parent/reader owner: repair the independently reproduced baseline smoke fixture.
2. U02/U04: host selection save/reopen UX, grid integration and exact reader return;
   complete authenticated API/native-writer end-to-end acceptance in the application.
3. U04/U09: passage/result locator and generation contracts, plus explicit mark
   migration for any recomposition. No invented IDs or occurrence propagation.
4. U10 follow-up: source-owner eligibility adapter and larger-selection strategy
   if required. Existing bounded selections remain at the API's current limit.
5. Parent release lane: integration, deployment and real product acceptance.
   U01 still owns durable scheduling; this bounded browser save loop is not a
   Temporal processing workflow. U11 identity and U17 transfer remain separate.

Docstore preflight discovered `docstore_related_updates`, then attempted read-mode
queries for `U10` and `bulk-review` through both available governed connectors.
Both returned HTTP 502 from `https://ovh-files.tilapia-skilift.ts.net:8444/mcp`.
This local scoped handoff and its receipts are retained for review; no successful
Docstore write/readback or indexing is claimed. Shared dispatch documents were not edited.
