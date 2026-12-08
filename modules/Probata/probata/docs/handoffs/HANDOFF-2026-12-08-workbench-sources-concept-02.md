# Workbench Sources Concept 02

Session: `01a23798-43c5-78d2-9253-319c9a9dbb6c`

## State on December 8, 2026

- **DEAD:** No retirement in this release.
- **PIVOTED:** No architecture change. The approved Sources layout runs on the main Workbench route.
- **RULINGS:** Matt said “do it” after the Workbench deployment and review discussion. Concept 02 was his selected layout.
- **UNCOMMITTED:** No Sources implementation edits remain. Other chats have work in the shared checkout.
- **BLOCKED ON OWNER:** No release blocker. Visual review is open.

## Release and verification

[Live Workbench Sources](https://workbench.int.mitechconsult.com/workspace?view=units&src_data=browse) serves implementation commit `e479f007a`. Coolify deployment `fwif1xitrnjc8fc38jvndvro` finished at that exact commit.

The production VPS browser showed adjacent picker and preview panels at 1440 px and stacked panels at 430 px. It rendered content from a real file, verified that opening it did not add it to the Package, and read its expanded membership from Studio. The direct file selection survived removing its parent folder. The draft name survived choosing an existing Cell and resizing. The check used read-only service operations and browser draft state.

The production and Storybook builds passed on the VPS devbox. Changed-file lint passed. Whole Workbench lint reports two existing `react/no-danger` errors in Dremio donor files.

## Open work

Create Cell calls the typed `/v1/cells` operation. The verification did not create a production Cell or submit placement. Manual picks currently use Studio Review placement. Direct Apply needs saved Studio occurrence and version IDs from the picker, followed by live verification of new Cell selection and the Package and `.PACK/` receipt.

[Stele TASK-72](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-72) · Engram `conv_oru-IXrDKFxiqnIcgagFa`
