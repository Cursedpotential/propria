# TASK-72 Workbench preview evidence

December 2, 2026. Chrome rendered the Workbench Storybook on the existing VPS devbox at 1440 and 390 CSS pixels. The screenshots show illustrative names, messages, and receipts. The browser collected zero Platform requests during the journeys. Production navigation and deployment were outside this increment.

| View | Keyboard interaction observed | Desktop | Narrow | Failure |
| --- | --- | --- | --- | --- |
| [SMS import](https://github.com/Cursedpotential/propria/commit/fba622f081abd2949a5c6fdbba72ba9f97790af0) | Chose a backup, checked a thread, and opened the example run. Read participant names, dates, source row order, counts and the disabled attachment link. | [Full screen](sms-1440.png) | [Threads](sms-threads-390.png), [run](sms-390.png) | [Backup read](sms-failure.png) |
| [P3 review](https://github.com/Cursedpotential/propria/commit/839aa581064540f3228662f56b5dbe113b1ff002) | Opened a typed candidate, read the exact quote and source rows, and edited a local draft. Accept, Reject and Submit edit were disabled. | [Desktop](p3-review-1440.png) | [Narrow](p3-review-390.png) | [Queue read](p3-review-failure.png) |
| [Sources — reconstruction layout](https://github.com/Cursedpotential/propria/commit/f50160fd337a2914188299c212f755f1d41d908c) | Changed Type and Location, selected a file and folder together, opened source text, widened and narrowed candidate membership, and inspected the illustrative Cell index, Package and placement receipt. Apply and Process were disabled. | [Desktop](sources-1440.png) | [Narrow](sources-390.png) | — |
| Sources — placement layout | Same Sources component and operations. Source preview and membership sit side by side on desktop. | [Desktop](sources-placement-layout-1440.png) | [Narrow](sources-placement-layout-390.png) | — |

Sources adapts the folder expansion and in-place preview patterns from the [pinned SurrealFS React browser](https://github.com/surrealdb/surrealfs/tree/1fce4753b55aee057adb2c44c72058269aeeb5f1/surrealfs/browser/ui). The implementation uses the existing Workbench tokens and controls.

The final preview build, TypeScript check and lint on the new frontend files passed. The broad Workbench smoke run reported 285 passed, ten failed and eight skipped. A scoped rerun with the tracked workspace design tokens reproduced the same ten failing assertions on both pre-change main (`1cbbd3034`) and the preview source.

## API gaps

- **SMS.** The committed route contract includes eight operations and the frontend reflects its Unix-second dates, asynchronous status and native row shape. The Workbench OpenAPI read returned 200 with those paths absent. Backup date, alias-resolved names, pagination on lists other than messages, and the zero-count convention remain open. The holder operation is marked missing and deferred. [SMS raw-copy contract](../../../modules/Probata/probata/docs/contracts/sms-raw-copy.md) · [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21)
- **P3.** The served OpenAPI also omitted the planned extraction and candidate review operations. The [frontend mapping](../../../modules/Probata/probata/modules/workbench/web/src/lib/platform-workbench-api.ts) keeps the candidate/source and decision shapes provisional. The backend must settle the edited payload, source spans, cursors and authoritative decision readback. [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22)
- **Sources.** Confirm the single Platform API contract for exact-version browse and file preview, candidate boundaries and member pins, Cell creation and readback, placement and receipt, Cell index, and separate processing. The screenshots record the comparison that preceded the owner's selection of Concept 02. [Sources plan](../../planning/task72-ui-plan-20261130.md#manual-package-creation) · [TASK-72](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-72)
