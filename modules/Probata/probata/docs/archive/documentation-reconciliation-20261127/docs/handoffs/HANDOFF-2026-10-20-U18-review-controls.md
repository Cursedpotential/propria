# U18 shared review controls — first increment

Byline: Codex · GPT-6 · 2026-10-20.

## Reservation before edits

Own worktree: `_worktrees/wb-review-ui-components-20261020`.
Branch: `codex/wb-review-ui-components-20261020`.
Base: `7d9727a46b3ece1f3dbee31991f3942f636eb042`; remote main independently
matched with `git ls-remote` before worktree creation.

Reserved new files only:

- `modules/Probata/probata/modules/workbench/web/src/platform-ui/donors/reui/**`
- `modules/Probata/probata/modules/workbench/web/src/platform-ui/review-controls.tsx`
- `modules/Probata/probata/modules/workbench/web/src/platform-ui/review-controls.stories.tsx`
- `modules/Probata/probata/modules/workbench/web/src/platform-ui/review-controls.md`
- `modules/Probata/probata/modules/workbench/web/smoke/review-controls.browser.mjs`
- This handoff and its `u18-review-controls/` verification receipts.

No shared checkout edits, business screen edits, router, global theme, dependency or
backend changes. U04 owns reader composition; U10 owns persistent review marks.

## Reconciliation

Read COMMON-BRIEF, U18 brief, HANDOFF-CURRENT and MODULE-FIRST-DELIVERY in the
shared checkout. Current handoff wins over older memory. Existing
`components/ui/{button,checkbox,sheet,badge}.tsx` and `app/globals.css` are
the implementation siblings. `components/review/context-review.tsx` shows the
existing attributed persistence lane; U18 must not introduce a competing writer.

Retained `workbench-unit-workspace-20261017` at
`7705a0b45262eb3501a7733de1c9c737bbe44e75` was clean when inspected.
Its UI-primitives/platform-ui diff against main was empty. It remains registered.
The package workspace named in the plan is not present in main; its integration
remains with U04. No presumed package host is built here.

Docstore related-update retrieval confirmed the four independent marks and the
current handoff routing, with explicitly partial literal-search coverage.
Memsearch returned older/unrelated results, which were not used as current design
authority. Complete last-week Claude/Codex, CNF and remember reconstruction was not
established in this bounded increment.

## Design intent

Matthew needs to read original content, compare separately attributed results,
select exact items and return to the same place. Source, version, locator,
selection, context and result are the domain vocabulary. The signature is the
readable source paired with a precise version/locator in secondary details.

Reuse warm paper, card white, graphite ink, muted stone and indigo from existing
tokens. Keep the current type family, 16px reading text with 1.5 line height,
compact 4px-based control spacing and quiet borders. Source content gets the
largest region; technical data belongs in the existing sheet. Reject decorative
charts, competing palettes and permanently narrow phone split panes.

The completed increment and its verification are recorded below.

## Owner correction, 02:19–02:20 EDT

Reuse donor implementation, not merely inspiration and hand-built substitutes.
Fork the useful portions, adapt/add/subtract for the existing framework, and use
inspiration only where the actual donor is incompatible. Accordingly, the first
custom tab/notice rendering is being replaced by a bounded ReUI source fork.
The framework, dependencies, tokens, grid and navigation remain existing ones.

## Implemented increment

ReUI source fork `067aa0dc7f8bbfec1cd76fc5ad31f842be5f569a` supplies the
actual tabs and responsive alert implementation. The fork retains original source
bytes, SHA-256 values, MIT notice and the adaptation list in
`web/src/platform-ui/donors/reui/UPSTREAM.md`. No ReUI registry installer was run.

`web/src/platform-ui/review-controls.tsx` provides thin Probata adapters for the
fork and existing Button/Badge/Checkbox/Sheet. The source header and reading
surface compose them without touching product routes or screens. Four Storybook
stories show ready, loading, empty and error/retry states using synthetic content.
Usage and U04/U10 integration contracts are in `review-controls.md`.

The complete 56-row U18 donor assignment is retained in
`u18-review-controls/DONOR-INVENTORY.csv`. ReUI is the newly copied donor in this
increment. COSS requires Base UI compatibility adaptation before copying; the
morluto/Psst.js/Oculus II primary-source identity/license gaps remain explicit.
Those gaps do not prevent using verified compatible donor source.

## Verified on ovh-files

Isolated devbox directory: `/home/kasm-user/wb-u18-donor-20261020`.
Chrome ran as `kasm-user` with its sandbox, on ovh-files only.
Final code SHA-256 values matched the local worktree independently.

| Check | Result and scope |
|---|---|
| Existing lint script | PASS, zero errors; 25 warnings in existing files, none in U18 |
| Existing build script | PASS, TypeScript and Vite; existing large-chunk warning retained |
| Browser-free smoke suite | PASS, 211 tests, zero failures, four opt-in browser tests skipped |
| Existing Storybook build | PASS, including forked donor components and all four stories |
| U18 rendered journey | PASS at 390px and 1440px; real keyboard events |
| Selection and return | Selection stays checked through drawer close; Hindsight remains independent; supporting-source button returns focus |
| Drawer | Focus trap, Escape return, 390px phone width and 512px desktop width |
| Tabs | Arrow focus, explicit Enter activation, disabled-tab skipping and support return |
| Reading space | 342px phone / 594.875px desktop; 16px text, 24px line height; no page overflow |
| Accessibility | axe WCAG A/AA: zero violations and zero incomplete checks for the two ready-state widths |
| Result states | Loading, empty, error and synthetic retry rendered at 390px with no overflow |
| Visual inspection | Source phone/desktop, phone drawer, phone error and desktop dark screenshots inspected |

`u18-review-controls/VERIFICATION.json` is the final gate summary;
`u18-review-controls/u18-receipts/browser.json` is the final rendered receipt.
The original `gates.txt` records the first harness failure and is historical,
not the final browser result. Failed attempts are preserved: wrong launch user,
DOM-object serialization, incomplete native Enter input, measuring a moving
drawer and issuing Enter before Radix's asynchronous focus movement. The final
harness corrects those defects without bypassing component assertions. No donor
implementation was changed merely to make those harness failures disappear.

No Windows browser, production writes, paid processing, deployment, push, merge,
source quarantine, deletion or host lifecycle actions occurred. Browser profiles
and both isolated devbox test directories remain retained for owner cleanup.

## Delivery state and precise remaining work

- **Implemented and component-tested:** the source fork, adapters, interactive
  specimens, usage guide, donor inventory and reproducible VPS checks.
- **Integrated into product screens:** not yet. U04 owns the actual package/master
  reader and must compose these imports with its current retained reader work.
- **Persistent marks and reopen:** U10 supplies attributed writers, expected
  revisions, per-item partial/unknown outcomes and exact selection membership.
  The specimen makes no save claim and is intentionally labelled unsaved.
- **Large-source acceptance:** A25 remains open; use existing Glide/paging
  adapters with representative input rather than adding grid logic here.
- **A15/A23/A24/A26:** this supplies bounded component evidence only. Real
  source-type journeys, source resolution, persisted navigation/reopen and
  integrated donor use still require the owning modules' receipts.
- **Further donor extraction:** select the next actual gap, extract compatible
  source, retain its revision/license, and adapt it. Do not turn the 56-row list
  into either a blanket installation queue or an inspiration-only inventory.
- **Deployed, indexed and owner-accepted:** not claimed. Current parent planning
  files and other chats' worktrees remain unchanged.
