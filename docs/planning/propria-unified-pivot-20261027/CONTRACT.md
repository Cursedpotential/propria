# Propria Unit Workspace shared contract v0 — proposed, not deployed

This is a **behavioral integration contract**, not authorization to introduce another runtime or new global rules. Prefer preserving typed existing Workbench BFF/Temporal endpoint contracts.

## Stable identity
```ts
type UnitRef = {
  unit_id: string;                     // stable accepted unit identity
  manifest_revision: number;            // PG accepted manifest revision
  source_version_ref: string;           // exact source generation/version, not a display path
  member_id?: string;                   // member in atomic package
  native_locator?: {kind:string, ordinal?:number, page?:number, bbox?:number[], span?:[number,number], time?:string};
};
type WorkbenchContext = {
  unit: UnitRef; selectedRecordRef?:string; selectedChunkRef?:string;
  selectedEventRef?:string; activeCard?:string; filters?:Record<string,unknown>;
  scrollAnchor?:string; returnTo?:string;
};
type ActivityOutcome = {
  workflow_id:string; run_id:string; status:'registered'|'running'|'partial'|'failed'|'complete';
  stages: Array<{id:string, status:string, receipt_ref?:string, derived_ref?:string, error?:string}>;
  source_return?:{provider:string,key:string,provider_version_id:string,native_locator?:object};
};
```

## BFF logical operations (route names adapt to current workbench)
- `GET /api/units/{unit_id}?revision=...` — read one accepted unit, PG authority; no evidence write.
- `GET /api/units/{unit_id}/workspace` — source-backed card summary with selected member/status and SurrealFS logical node ref; must not claim every card is processed.
- `GET /api/units/{unit_id}/members?cursor=...` — stable member grouping, availability, native locators and pending gaps.
- `GET /api/units/{unit_id}/related?kind=...&cursor=...` — exact Surreal intake relation projection, distinct from canonical membership.
- `GET /api/units/{unit_id}/source-return?member_id=...&version=...` — version-pinned original open via existing source adapter, not SurrealFS computed path.
- `POST /api/units/{unit_id}/working-collections` — only reviewed working collection with idempotency key, expected revision and authorized actor; does not change PG accepted membership.
- `GET /api/workflows/{workflow_id}/status` — read existing Temporal workflow state/receipts.

## Backing authority
B2 physical originals; PG accepted catalog; CocoIndex owns only derivative/staging tables; standalone DuckDB 2.0 performs ELT; Dremio owns logical VDS; SurrealDB intake+analysis own working graph/vector/memory; SurrealFS owns working file entries; no automatic acceptance, evidence promotion or wholesale B2 copies.

## State/events
Use current authenticated same-origin BFF with existing CORS/CSRF policy. Status response cannot turn "selected" into "published" without sink readback. Error shape follows existing Workbench `ApiError` (HTTP 409 revision conflict, 410 retired generation, 403 denied, 503 source unavailable), not new untyped envelopes. No new websocket if current polling/streaming works. Existing source ref/version must survive browser reload and card collapse/expand.

## Synchronization gates
1. Parent Uxx lane acknowledges identity and return link before UI/migration work.
2. Backend and frontend adopt real DTO and authorization check independently in mocked tests.
3. SurrealFS projection passes cold-reopen before user sees file entries as durable.
4. Real five-family acceptance, replay and donor parity before release.
