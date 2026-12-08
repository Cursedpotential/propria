# Workbench Sources Concept 02

Session: `01a23798-43c5-78d2-9253-319c9a9dbb6c`

## State on December 8, 2026

- **DEAD:** No retirement in this release.
- **PIVOTED:** No architecture change. The approved Sources layout runs on the main Workbench route.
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

[Stele TASK-72](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-72) · Engram `conv_oru-IXrDKFxiqnIcgagFa`
