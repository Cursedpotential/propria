# Workbench Sources Concept 02

Session: `01a23798-43c5-78d2-9253-319c9a9dbb6c`

## State on December 8, 2026

- **DEAD:** No retirement in this release.
- **PIVOTED:** The first live Sources release kept legacy controls. The owner rejected that presentation and directed a correction to Concept 02.
- **RULINGS:** Matt said “do it” after the Workbench deployment and review discussion. Concept 02 was his selected layout.
- **UNCOMMITTED:** No Sources implementation edits remain. Other chats have work in the shared checkout.
- **BLOCKED ON OWNER:** No release blocker. Visual review is open.

## Release and verification

[Live Workbench Sources](https://workbench.int.mitechconsult.com/workspace?view=units&src_data=browse) first served Concept 02 at `e479f007a` via Coolify deployment `fwif1xitrnjc8fc38jvndvro`.

The production VPS browser showed adjacent picker and preview panels at 1440 px and stacked panels at 430 px. It rendered content from a real file, verified that opening it did not add it to the Package, and read its expanded membership from Studio. The direct file selection survived removing its parent folder. The draft name survived choosing an existing Cell and resizing. The check used read-only service operations and browser draft state.

The production and Storybook builds passed on the VPS devbox. Changed-file lint passed. Whole Workbench lint at `e479f007a` reported two `react/no-danger` errors in Dremio donor files.

## Dremio lint follow-up

Matt asked to fix the two lint errors. Commit `47be6ef79` changes the existing SVG icon and Wiki Markdown renderers to mount sanitized DOM fragments. Full Workbench lint passed with zero errors and 45 existing warnings. The production and Storybook builds also passed.

The combined Platform API rollout `quj3rwjewczvc5js5e5k6kvw` finished at `47be6ef79`. The VPS browser rendered 12 SVG icons in real Sources folder nodes and 10 in existing Cell rows, matching the live baseline. The retained Wiki details panel has no production entry point and was checked by lint and build.

## Open work

Create Cell calls the typed `/v1/cells` operation. The verification did not create a production Cell or submit placement. Manual picks currently use Studio Review placement. Direct Apply needs saved Studio occurrence and version IDs from the picker, followed by live verification of new Cell selection and the Package and `.PACK/` receipt.

## Reviewed Sources correction

Commit `f73a5d205` replaces the split folder tree and file table with one checked Dremio tree. Browse has Type and Location controls, file preview is independent of membership, and Candidate Packages open inside the picker. The Workspace keeps a collapsed Waiting on you strip on Sources. The picker and Cell and placement occupy the desktop left column. Source preview and Package membership occupy the right column. See the [owner’s updated layout in the Sources plan](../../../../../docs/planning/task72-ui-plan-20261130.md).

On the VPS, the built UI ran against existing Workbench services and real source data at 1066, 1440, and 390 px. It opened a real file, kept a direct file pick after removing its parent selection, showed server-calculated membership changes, and kept the Package draft through destination changes. The production and Storybook builds passed, as did lint for the changed files. Full Workbench lint reported an unrelated Prettier error in `src/app/sms/page.tsx`.

Coolify deployment `eigadmtrreqov5uodagsybwn` finished at `f73a5d205`. The same journey passed against the deployed page. The left placement panel started inside the 1066 px pane. The 390 px view flowed in order without horizontal overflow. The Type and Location filters and Candidate Packages worked against current data. The browser opened the Create Cell form and switched to an existing Cell without losing the draft. It used read-only service operations and local draft state.

[Stele TASK-72](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-72) · Engram `conv_oru-IXrDKFxiqnIcgagFa`
