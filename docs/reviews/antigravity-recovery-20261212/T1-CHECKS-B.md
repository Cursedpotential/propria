# TASK-309 Workbench smoke reconciliation, group B

2026-12-12. The prior Linode devbox log at `/home/kasm-user/work/task309-smoke-direct.log` contains 14 named failures across the ten files below. Nine depended on source layout, three expected old display labels, and two referenced superseded discovery or navigation interfaces.

| Smoke file | Failed cases | Disposition |
| --- | ---: | --- |
| `proffer-operator-surface.contract.test.mjs` | 3 | Preserve explicit-tab precedence and the Messages, Calls, Records and Overview fallback order across line breaks. Check the Entities branch's separate AI-chat notice and pinned extraction panel. Preserve the copy disclosing that Context review does not run the later SurrealDB projection. |
| `record-inspection.test.mjs` | 1 | Check that the expanded inspector mounts the comparison with the exact source, record and generation key. Retain the read-only checks. |
| `repair-builder.contract.test.mjs` | 1 | Check the shared boolean switch and the menu action that adds the specific tool ID. Keep the proposal, validation, execution and polling assertions. |
| `review-overlays.contract.test.mjs` | 2 | Check the metadata screen's state, preview handle and matter mode, and the context-review panel's exact message ID and preview handle across multiline JSX. Retain the checks for separately saved hindsight foreshadowing. |
| `sbv-viewer-link.contract.test.mjs` | 1 | Check that stored human messages offer the real pin-preserving SBV URL on the accessible “Read file in SBV” link. The existing behavioral checks still cover all four pins and record ordinal. |
| `studio-intake.contract.test.mjs` | 1 | Bind “Cells” to the existing inventory count, check ordered search, created-cell and create controls, and verify the current empty-state wording. Keep the stream gate, donor and shared-client checks. |
| `studio-proposals.test.mjs` | 2 | Expect current Cell Studio copy while preserving the exact cell ID, membership revision and server error. Verify both Proposal routes point to the same page across line breaks. Keep the navigation and decision-only write checks. |
| `unit-assets.test.mjs` | 1 | Check that the existing bubble attachment slot receives original item references, count and read status. Keep separate assertions for derived attachment rendering. |
| `unit-workspace.test.mjs` | 1 | Check that exact source and thread links return their readers before discovery. Assert the current Imported Library component is present on the unselected path. The earlier source-order check named the retired ReadSearch component. |
| `workspace-navigation.contract.test.mjs` | 1 | Call `workspaceSection(params, sourceKind)` as the Workbench does. Preserve human messaging, AI conversation, document and native-source-precedence coverage. |

The changes are confined to these smoke files. Source inspection and `git diff --check` are complete. Updated serial smoke execution and authenticated Workbench acceptance are tracked under [TASK-309](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-309) and will be established by the parent verification run. [Prior VPS receipt](../../../modules/Probata/probata/docs/receipts/2026-12-12-task309-recovery.md)
