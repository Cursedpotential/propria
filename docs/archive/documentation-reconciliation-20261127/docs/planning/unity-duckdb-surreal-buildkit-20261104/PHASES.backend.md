# Backend phases

## P0: prove the runtime path

Scope: inspect current service addresses, image/source revisions, task queues, Python/Go/client versions, storage endpoints and identity; reconcile DuckDB <2 versus 2.0. Reuse existing VPS services through Coolify. Run existing focused checks before changing integration code. No new production service or catalog write is implied by reading this kit.

Gotchas: A1, A2, A6, B1, B3.

Exit: Worker reads one selected source version and independently reads a committed Unity-registered table batch using the actual VPS/B2 configuration; exact versions and source revision recorded.

## B1: catalog -> existing detector

Scope: proposed catalog_unity.py adjacent to catalog.py, source opener, explicit reader selection in api.py, identity alias persistence, pagination/coverage. Preserve InventoryRow and DiscoveryReport behavior. Do not mint a new scanner framework.

Gotchas: S1, A3, A4, A6, A8, A9.

Exit: Existing detector/reassembly code runs from Unity-backed inventory for one bounded export; every observed occurrence is classified or explicitly unresolved, with complete coverage reported honestly.

## B2: normalize and publish

Scope: existing server/tools/parsers/ai_chat and _chatminer_adapter.py, proposed server/intake/catalog_ingest/normalization.py and publication.py; Go workflow bindings under modules/engine/catalogingest. Keep raw source and complete conversation structures. Native attachment matching and streaming are execution work in this phase, not future schema notes.

Gotchas: S2, S3, S5, A4, A5, B2.

Exit: One selected export publishes a durable batch with native-to-normalized loss accounting, branches/parts, exact source pointers, and missing attachments preserved; replay does not duplicate logical records.

## B3: project and read back

Scope: proposed server/intake/catalog_ingest/projection.py, existing Surreal access layer, proposed server/studio/catalog_ingest.py for the operation contract, existing reader route composition. Match the deployed Surreal SDK before writing. Embeddings remain optional.

Gotchas: S2, S3, A6, A7, B1.

Exit: Surreal reads back the published messages/relationships, resumes an interrupted projection, and returns an exact resolvable original reference for a selected message.

## B4: verified whole-container placement

Scope: existing modules/engine/placement service and workflow, proposed catalog authority adapter and placement planning helper. Preserve compressed/uncompressed/.propria layout. Normalize and place independently; place only from the selected revision and explicit scope.

Gotchas: S1, S4, A6, B2, B3.

Exit: One reviewed whole-container plan completes copy/verify/location publication/readback with stable IDs and explicit collision/stale-source behavior.

## B5: catalog cutover

Scope: census every si consumer, migrate versioned observations with historical status and aliases, compare counts and exact object samples, select Unity reader, preserve rollback references. Do not backfill historical rows as freshly processed context. No dual independent source-catalog writers after cutover.

Gotchas: S1, S3, A8, A9.

Exit: Source inventory and consumer parity are reconciled, Unity is the selected source authority, old si IDs resolve, and rollback does not lose source or annotation data.
