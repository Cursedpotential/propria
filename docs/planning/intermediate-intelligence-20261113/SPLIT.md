# Frontend/backend integration split

The split applies: the existing Workbench consumes the persistent Platform API. Both remain in the same monorepo and existing deployment. No new app is scaffolded.

## Contract first

The backend supplies versioned intermediate record/schema, captured-input manifest, bounded source-reference validation, publication/review receipts and eight living-view response contracts. Each record preserves exact source references and the phase/origin of the operation. Source-derived content is distinguishable from a new analytical judgment. Errors preserve failure/partial coverage rather than fabricating a successful empty result.

The wire contract is generated from the platform Pydantic models and mounted route definitions. Existing `/api/analysis` approved-lane APIs remain their own contract; the new intermediate path must not collide with or silently replace them. The implementation delta uses `/api/intermediate` within the existing host. Sources and full document content are addressed by exact existing references.

## Backend workstream

Owns `server/contracts/intermediate*.py`, `server/analysis/intermediate/`, bounded API adapters and tests, and narrowly required Brain pack/adapter changes. Reuses Studio membership/source reads, the existing connection, model gateway, temporal authority and engine. Can be verified with the supplied fixtures plus actual domain functions, API transport and existing server transaction readbacks; global no-mocks policy applies.

## Frontend workstream

Owns only the relevant existing Context/Knowledge/document/timeline presentation and its typed API consumer. The Context card remains the package processing/preview surface; eight living outputs are views over shared records, not eight additional processing engines or 110 pages. Early context can show recovered work, stated chronology, claims and recorded strategies before deeper analytical or legal operations exist.

Frontend implementation depends on the actual generated API schema, not backend storage layout. Build/type checks are independent of live data; acceptance uses a real authorized package read through the existing app. Do not present a static mock as connected behavior.

## Synchronization points

1. Record/source/snapshot wire schema before consumers render results.
2. Exact source-opening locators and container/package permission behavior before linking a claim to source.
3. Phase/coverage/review semantics before status labels or approvals are shown.
4. Live backend deployment and actual readback before browser acceptance.
