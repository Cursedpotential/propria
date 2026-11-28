# Storage and deployment acceptance checklist

Prepared 2026-11-04 from the source-linked owner requirements recovered by the coordinating investigation. This is an acceptance checklist, not a claim all requirements are already implemented. It creates no new authorization to migrate, delete, deploy or change access.

## Storage and source preservation

- [ ] Object storage is writable for the intended authorized operation and identity. Verify a bounded write/readback through the actual runtime path; a mounted directory or health response alone does not establish this. [Owner source](https://chatgpt.com/c/6adf8104-c22c-83e9-bc46-5d12276ddd86?messageId=78c1cfe9-a781-4971-9e0d-78b8505e8170).
- [ ] Durable originals live in object storage. VPS copies are temporary processing/cache material with an explicit lifecycle, not the only retained originals. Preserve the complete source package and provenance before releasing temporary copies. [Owner source](https://chatgpt.com/c/6adf8104-c22c-83e9-bc46-5d12276ddd86?messageId=e04c656d-b903-4585-91c5-eae81edf82b5).
- [ ] Retain immutable compressed originals, an untouched extracted tree, and separate generated sidecars. Preserve package-relative paths and membership; generated output must not overwrite the preserved source tree. [Owner source](https://chatgpt.com/c/6ae5fc40-2c60-83ea-a945-821e00907be4?messageId=bacbf9c6-1c56-4480-aa2d-fc17f603de17).

## Inventory and independent discovery

- [ ] Inventory updates when sources change, with explicit freshness and failed/partial coverage. Prove the changed source appears correctly without replacing a complete inventory with a partial scan. [Owner source](https://chatgpt.com/c/6adf8104-c22c-83e9-bc46-5d12276ddd86?messageId=26188a7d-dcff-40ee-bf04-dd4f7b4f8cd4).
- [ ] SuperIndex remains independent discovery over everything stored, separate from the catalog of items admitted to the platform through intake. [Owner source](https://chatgpt.com/c/6adf8104-c22c-83e9-bc46-5d12276ddd86?messageId=2b5f0d97-23c4-4745-9a82-7a2ed144b926).
- [ ] Preserve image-index coverage and retrieval during the SurrealDB migration. Record the exact old/new scope, counts or representative identities, query behavior and source locators; healthy services alone are not preservation proof. [Owner source](https://chatgpt.com/c/6adf8104-c22c-83e9-bc46-5d12276ddd86?messageId=cc51fa61-a26a-43b0-9b7c-7e2333ced3f1).

## Current repository boundaries

Root `AGENTS.md` at `41c1f87a46fac3b1398689dadf5c003bcfc600ef`, independently read for this publication, records the newer 2026-11-02/03 exception: the `si` SuperIndex catalog stays in PostgreSQL `casebible` on `casebible-pg`; the case index moves to SurrealDB. Its tables use `si_` prefixes, omitted when projected to SurrealDB. SuperIndex's existing Weaviate data/code are explicitly left alone for the owner to handle later. Do not turn the generic SurrealDB migration direction into permission to retire this exception.

The same root contract requires main-only commits/deployment and no new infrastructure merely for tests. Validate through existing approved services. Source, deployment, runtime read/write proof, inventory freshness, and source preservation must be reported separately.

## Known live dependencies from this investigation

- `rclone-openlist` is still consumed by SuperIndex API/worker and intake-engine; preserve mount location, read/write intent and propagation before any replacement.
- Intake backup status updated 06:48 UTC: replacement deployed 06:15:50; run completed 06:19:55 with 16 exports and zero failures. Independent mounted readback at 06:48:05 verified all 16 SHA-256 values, totaling 1,352,773,937 bytes. Old service/timer are not-found/inactive. Direct B2 API durability and a restore test remain unverified; mounted-file hashes do not establish either. The host inventory retains the earlier failed-run history.
- Temporal archive-sync was still verified as the host timer at the observation time. Coordinate with its existing owner and avoid two concurrent movers.
- PostgreSQL consolidation must retain both distinct `casebible` datasets until an approved explicit mapping and tested cutover are ready. The separate SuperIndex store exception above matters before choosing a target.

See the companion host and PostgreSQL inventories for exact observations, versions and limitations. This checklist was not executed as part of publication.
