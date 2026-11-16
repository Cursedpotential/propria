# Concrete failure modes

Ranked by damage: S = incorrect state/meaning or source-policy violation; A = a broken or misleading integration; B = bounded compatibility friction.

## S1 — Internal ZIP pointers become adoptable membership

Trigger: `phone.py` emits archive entries as `PackageMember(record_pointer='zip:/...')`; `membership.py:399` rejects them. Baseline real-engine tests reproduced two failures. Correction: keep one whole ZIP member, retain the entry inventory in its metadata. Existing candidates are not migrated by a source deployment.

## S2 — Discovered, adopted and processed are conflated across tiers

Trigger: UI treats `processable=true`, `selection=keep`, catalog presence or a detector candidate as completed processing. Live database has 1 adopted package and 1,618 candidates. Use separate APIs/identities/statuses and current generation publication readback. OpenAPI is available; do not infer equivalent DTOs.

## S3 — Repeated exports or optimistic affect become facts

Trigger: repeated message copies inflate event/behavior counts, or positive text becomes a finding of real happiness/deception. Keep occurrences, source chains, independence, uncertainty and analysis records. Use `DATA-CONTRACT.md`; require contradiction and contrary-context links for performed-affect hypotheses.

## S4 — Current DuckDB extraction stages original bytes on disk

Trigger: `deploy/duckdb-elt/server.py` creates `ROOT/staging/<uuid>/source` and quarantines it afterward. This conflicts with `OWNER-RULES.md` streaming. Preserve the connector/templates while replacing that transport with an approved streaming/object-backed path. No new extraction was run in this audit; a healthy service does not resolve the conflict.

> **2026-11-14, refined — see [`GAPS-CONTAINER-MODEL-20261114.md`](GAPS-CONTAINER-MODEL-20261114.md) S4.**
> Commit `9921c8b84` added locator mode (caller-pinned locator, `b2`→`s3` via httpfs, nothing staged).
> Still open: the byte-transfer fallback and its temp file remain, and **no locator extraction has run
> live** — secret installation against real B2 is not extraction. Locator mode is the correct shape;
> the fallback is what has to go.

## A1 — Retired catalog and normalized-table readers remain reachable

Trigger: Studio `api.py` uses `SuperindexCatalog` over `si.si_catalog_current`, while entity pages read `context.normalized_record_identity` in PG. Unity registration and new Surreal data do not make those readers current. Repoint through existing governed catalog/ContextStore interfaces, test exact source/version/generation, and retain journals in PG.

> **2026-11-14, partially closed — see [`GAPS-CONTAINER-MODEL-20261114.md`](GAPS-CONTAINER-MODEL-20261114.md) A1.**
> Closed: `SuperindexCatalog` over `si.si_catalog_current` replaced in Container Studio by
> `WorkbenchSearchClient` (Find-5 endpoints), commit `92302914d`. Still open: entity extraction reads
> `context.normalized_record_identity` in PG (`server/tools/extractors/entity_events/pages.py:57`) and
> `synapse_activity` writes `context.*` — normalized data in PG violates `OWNER-RULES.md:81`.

## A2 — Detector support exceeds workflow routes

Trigger: Snapchat looks recognized in Studio but has no dedicated `routeTable` entry; calls/iMessage-specific formats return `needs_parser`; media returns `deferred_embedded_material`. Preserve visible partial outcomes; connect each donor/parser through a real Activity before calling the format complete. A generic JSON/HTML fallback can retain data without preserving messaging semantics.

## A3 — Production SurrealDB 4 differs from embedded verification

Trigger: SDK/embedded package is pinned at 3.0.0b10 while production is 4.0.1; schema/index semantics have evolved. Real embedded tests establish component behavior only. Live read-only schema/API inspection passed; no production mutation/adoption test was performed. Validate the released create/adopt flow on its actual engine before acceptance.

## A4 — Retry or stale membership changes output identity

Trigger: Activity retried after publication, package membership changes during a run, or B2 relocation replaces the original source locator. Use pinned membership/input revisions, deterministic generation/operation keys and current-location overlays. Coordinate with the active bridge owner; preserve existing accepted revision history.

## B1 — Test client dependency drift

The isolated install resolved FastAPI 0.162.7/Starlette 1.10.0 and emitted one `httpx` TestClient deprecation warning. Both scoped suites passed. No dependency upgrade or lock rewrite is part of this task.

## Review verdict

Author and judge are this session (strict self-review). Three concrete rejection scenarios remain: stale candidates still fail adoption after deployment; recognition succeeds but no Snapchat parser route runs; entity extraction reads old PG rows instead of the new generation. The strongest case against a full completion claim is the absence of any live adopted human-messaging package/run. Likely later failures are stale catalog bindings, missing parser routes and loss of source/span identity. Falsifier executed: scan a real embedded store, explicitly create and adopt the phone package, then read owner/revision/documents. It failed before the patch and passed after. Verdict: bounded detector correction verified in devbox; platform-wide messaging readiness remains open.
