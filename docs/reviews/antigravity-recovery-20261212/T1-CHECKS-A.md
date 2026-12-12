# TASK-309 smoke contract review, first group

Reviewed `32c312f86` against the nine failures reported in the existing Linode devbox log at `/home/kasm-user/work/task309-smoke-direct.log`. TASK-309 in Stele requires the browser-free Workbench checks and the deployed operator journey.

| Check | Source finding and edit |
|---|---|
| `catalog-studio-membership` | Commit `1fea613ac` applied Cell terminology. `studio-catalog-adapter.ts` now exposes `Cell home` for both packages and cells. The assertions still compare the recorded home and exact original source locator separately and require `Not recorded` when the home is absent. |
| `context-flow-rail` | `shared/types.ts` now aliases the generated `ProfferPreviewReceipt` schema. The check follows that alias and inspects the schema’s receipt discriminant for `raw_source_verification` and absence of custody, with the existing display checks intact. |
| `conversation-actions` | `conversation-list.tsx` renders the checkbox and its enclosing label before the sibling conversation link. The assertion follows the JSX boundaries across lines and retains the individual accessible label check. |
| `dremio-donor` | Markdown table formatting pads the identifier cells in `CAPABILITIES.md`. The check still includes every A–F checklist row and requires its disposition. Donor provenance and hash assertions are unchanged. |
| `entities-panel` | `message-detail-panel.tsx` renders a single compact marker for the selected, non-native message. The assertion spans the multiline markup and retains the exact message ID, handle, mode, and compact form. |
| `imported-library` | `read-workspace.tsx` uses a parenthesized multiline return. The assertion verifies the source branch and the reader’s source/thread React key and parameters, with the global analysis checks retained. |
| `intake-selection` | The original approved token package remains the baseline. CSS hex case is equivalent. The test compares every key and value against that baseline with the two recorded compact rail values implementing the owner's direction in `890c06954`. The existing accessibility contrast checks still run against the app values. |
| `mobile-shell` | `router.tsx` registers `/m` and desktop as root siblings in a multiline array that now also includes Activity. The assertion verifies the two root sibling entries and their respective mobile child registrations. |

The app token file gained a comment identifying the compact rail ruling. Runtime values and components were untouched. No checks were run from this worker. VPS smoke and live verification are pending the parent run.
