# Workbench claim comparison and intermediate products

Date: 2026-12-13 (Eastern) · [TASK-72](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-72) · [current delivery sequence](../planning/2026-12-12-workbench-api-analysis-reconciliation.md#ordered-vertical-slice-ticket-sequence-tracked-in-stele-doc-320)

- **DEAD** — No replacement reader, duplicate investigation store, or standalone Timesketch backend is needed for this slice.
- **PIVOTED** — Start from a claim in a retained AI chat. Use messages and recorded GPS as distinct material to compare with that claim in the same Workbench case.
- **RULINGS** — Keep the SBV-derived reader, the Timesketch investigation workflow, graph, comparisons and reports in Workbench. Keep the existing cases and Platform API. Let the owner mark one message, an exact range, or a whole thread as relevant and add notes.
- **UNCOMMITTED** — This pass changed no application code, schema, data, credentials or deployment. The shared workstation has unrelated edits.
- **BLOCKED ON OWNER** — Google Cloud denied the current account access to the existing Drive project’s OAuth clients. The existing request for project-admin access remains open. The approved SurrealKit type generator also has a separately recorded upstream gap under [TASK-310](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-310).

## First end-to-end path

1. Open one attributed claim in a retained AI chat using its exact turn, original words and revision. Use [TASK-314](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-314) for the existing candidate, review and typed publication path. Distinguish the user’s statement from assistant-generated wording and maintain the provenance of any promoted claim.
2. In the same Workbench case, select an exact SMS message range and add an optional relevance note. Resolve the original occurrences, including the selected backup revisions and message coordinates. Carry [TASK-315](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-315) support and conflict references against the exact claim revision.
3. Open the relevant device GPS window in the same Timesketch-style timeline. Preserve statement time, time referred to, GPS observation time, device attribution, accuracy and coverage. A missing observation, a point outside the window and a point that conflicts with the claim are distinct.
4. Save a draft Evidence Assessment Card through the typed contract under [TASK-318](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-318). Reopen the card after refresh and follow both its claim and source links back to the exact views. Related graph edges, other intermediate artifacts, comparisons and reports should consume those same references. A later import or correction can lead to a new draft revision with its own inputs.

For side-by-side compare, let either pane choose the same or a different conversation. Preserve device/capture labels, the selected time window and coverage on both sides. Treat matched and one-sided records as observations of the selected captures.

## Checked in production

- `GET /v1/sms/tables` returned 200; `GET /v1/sms/runs` returned 200 with nine entries. The SMS table reader and existing run data are available.
- `GET /api/timeline?view=claims&limit=1` and `GET /api/timeline/messages?limit=1` returned 200 with zero items in the checked scope. `GET /v1/sms/sources` returned 500.
- Retained AI Context’s existing publication captures exact accounts and tangible works. Its current claims view explicitly says atomic claim extraction has not run. An accessible typed schema is not a completed writer or live comparison.
- Unified Thinking run `be3996157e1e4a9aa6f25fd2e6165d57` carries the source clarification from the initial graph, second-order and systems pass.

Resume the checked order at TASK-310 → TASK-311/TASK-313 → TASK-314. Keep the Drive/Studio/Intake path in its current lane. The real acceptance is one saved card grounded in a reviewed chat claim, an exact message range and a bounded GPS comparison, reopened in the same case.

## December 15 model-free claim workflow

Matt approved the verified SurrealKit output in `d876e0ba5`. [TASK-310](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-310) is complete. The first chat claim path runs through one approved source citation, the existing Go Temporal worker, the Analysis held-candidate table, a locked owner decision, and typed publication. It copies explicit first-person statements for review and makes zero model calls. Occurrence time stays unresolved unless supported. Statement time comes from the exact native turn. An accepted statement begins as an attributed, unassessed claim.

- `446177cad` implements the workflow and Workbench surfaces. `455eee59a` corrected the API import order. Worker release `qojup3vppaosqpupe0cjjlrt` and API release `9ckpiokwtv8pimggcfpxcetj` completed. `da98443e9` records the types generated from the live API and passed Workbench TypeScript verification.
- A real Workbench session opened the exact original Drive passage, used **Extract claims**, and opened its staged candidate in review. The run receipt reports completed with zero model calls. The stored candidate and the on-screen quote match the pinned original. The candidate is pending and the scoped Timeline read still has zero published claims.
- [Review the staged claim](https://workbench.tilapia-skilift.ts.net/workspace?view=claims&chat_review=8c5df8cea224eca59f8eedf47ac217500e7f67092d39ecfb2b56a60ee3ef9512&tl_kind=claim&tl_axis=said). The remaining acceptance requires Matt’s **Keep claim** action. Verify the resulting claim from both Workbench **Timeline** and **Graph**, following **Open exact chat passage** from each and comparing the native text and exact range.
