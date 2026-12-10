# Workbench candidate controls and Package placement

Session `01a23798-43c5-78d2-9253-319c9a9dbb6c` · December 9, 2026 Eastern · [Stele TASK-72](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-72)

- **DEAD** No retirement in this slice.
- **PIVOTED** Sources shows waiting reviews from a compact button. Opening its popover leaves the Browse position fixed. Candidate Packages filters, sorts and groups before pagination on the existing Studio read.
- **RULINGS** Matt asked to finish Browse through Apply, called out the oversized purple box, and requested candidate filtering, sorting and grouping. Package type is the grouping used in this release.
- **UNCOMMITTED** None in this lane. Concurrent changes elsewhere in the checkout remain separate.
- **BLOCKED ON OWNER** Nothing for the covered flow. Workstation tailnet HTTPS was intermittently unreachable after reconnecting the existing Tailscale client. The Linode devbox reached the normal native Tailscale Workbench address with its admitted owner principal.

## Deployment and readback

`84ca6282ec720a7ad24ba30ec21e9ff9d005a621` is running on the original Linode Platform API. Production and Storybook builds passed on the devbox. Scoped ESLint found four inherited formatting errors in `create-blocks.tsx` and one existing Fast Refresh warning in `candidate-list.tsx`.

The authenticated browser opened and dismissed the 28 px review control without moving Browse. It sorted real candidates in both file-count directions, grouped by type, filtered to available candidates, and narrowed by name to 32 matching rows. The candidate table fit its pane at 1,440 px and 390 px, with no page overflow. A separate live database read verified page boundaries, name ordering, descending file count, grouping and filtering without duplicate candidate IDs.

The same browser picked the existing transfer-check README, named the Package, created `workbench_flow_check_20261209` (`ctr_db708f8210c464dac8ffb803626c4e66`), and confirmed the new Cell appeared selected while the checked file and draft name persisted. The Cell index was empty at revision 1. Review placement showed the exact destination, and Apply returned HTTP 202 under activity `placement_0803857c2db1317378fd13ebcf185751`. The activity completed, the browser showed its verification message, and index revision 2 contained [the new Package](https://workbench.tilapia-skilift.ts.net/workspace?view=units&src_data=cells&source_mode=intake&studio_view=containers&studio_container=ctr_db708f8210c464dac8ffb803626c4e66&studio_package=pkg_cff93757d8992a576e0085d9861a1288).

B2 returned `README.md` (14,854 bytes), `.PACK/manifest.json` (1,460 bytes), and `.PACK/package.yaml` (487 bytes) at the planned destination. The placed file and exact saved source version share SHA-256 `9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79`. Placement hid the unversioned source key and the pinned original version still returns HTTP 200. Workbench reopened the Package from Cells and previewed the pinned README at both tested widths. The verification Cell and Package were retained.
