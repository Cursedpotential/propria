# Deployed Docstore retrieval verification — before ordinary indexing

**Result: all 13 bounded routing checks passed.** Observed 2026-11-29 around 03:49 UTC, after root independently verified release `41c03382be13d5387c8c9109a3fbb5fefe4ffc5b` in both existing consumers. This phase made read-only calls only. It did not start indexing or change source, lifecycle or approval state.

## Verified live

- Public MCP capabilities for `coco_docstore_search` and `docstore_search` advertise default `current` and all seven accepted scopes.
- The live HTTP `/openapi.json` advertises the same default and enum. An invalid `approved` scope returns HTTP 422.
- Public primary search with omitted status, explicit current through the discovered dispatcher, compatibility search with omitted status, and direct HTTP `GET /recall` with omitted status returned the same six document IDs for `analysis graph intermediate work products`.
- Those current results contained one active and five unverified records. Explicit active search returned only active records.
- The existing unverified workbench rebuild plan was returned by current searches, excluded by exact active, and still read directly as unverified.
- Explicit all positively returned the already retracted decision log; the same query through every current route excluded that exact ID. Its bounded body remained directly readable.

## Exact examples

| Document | Observed behavior |
|---|---|
| `document:propria_docs_planning_workbench_rebuild_20261018_rebuild_plan_md` | Stored unverified; visible under current; absent under active; direct read succeeds |
| `document:docs_decision_log_md` | Stored retracted; returned under all; absent from current; direct read succeeds |
| `document:docs_change_order_md` | Still active and visible under current at this stage, as expected before the ordinary metadata-ingestion run |

These are retrieval-scope observations. Describing a stored row as unverified or current does not assert that its design is approved or that all of its historical guidance remains authoritative.

## Evidence and remaining phase

`docstore-live-routing-preindex.json` records the returned schemas, bounded result identities/statuses, exact-read metadata, direct API observation and all 13 true assertions. It contains no source bodies or credentials.

The 32-source lifecycle cleanup, corresponding chunk statuses, post-run attribution and continued historical preservation remain for the ordinary worker and root's exact metadata readback. This receipt makes no claim that those changes have happened. Bounded direct readability is not a full-body integrity verification, and bounded search results are not an exhaustive corpus audit.

