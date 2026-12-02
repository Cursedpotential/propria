# Reference and Analysis — executable schema contract index

**Scope:** exact schema artifact navigation, ownership and validation boundary. The semantic requirements are in the [Analysis graph design](../specifications/analysis-graph.md) and [shared data specification](../../../../../docs/specifications/PRP-003_Data_Knowledge_and_Storage.md). This index does not contain or replace executable DDL. Existing paths are preserved until readers, migration tools and ownership are reconciled. Do not run archived or historical DDL as a new migration.

## Existing exact schema artifacts

The following files are the existing versioned schema streams. Apply/approval status must be established per exact byte revision from its receipt and live metadata, never from a filename or a parser check. Earlier applied bytes remain immutable; reconcile changed requirements through a separately reviewed forward migration.

| Domain and contract | Executable artifact |
|---|---|
| Reference identities, identifiers, holder, parse keys and revisions | [Phase 4 01](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-01-reference-identity.surql) |
| Analysis identity projections and review | [Phase 4 02](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-02-analysis-core-identity-review.surql) |
| Native selected messaging and normalized projections | [Phase 4 03](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-03-analysis-selected-messaging.surql) |
| Knowledge, claims, event reconciliation, timeline | [Phase 4 04](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-04-analysis-knowledge-and-timeline.surql) |
| Normalization functions | [Phase 4 05](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-05-analysis-normalization-functions.surql) |
| Analytical run provenance and knowledge snapshots | [Phase 4 06](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-06-analysis-publication-inputs.surql) |
| Lossless identity import candidate | [Phase 4 07](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-24-07-identity-lossless-import.surql) |
| Native call-log contract | [Phase 4 08](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-24-08-analysis-call-log.surql) |
| Reference works, revisions and definitions | [Typed 01](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/typed-analysis-20261123/2026-11-23-01-reference-works-and-definitions.surql) |
| Analysis typed records and artifacts | [Typed 02](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/typed-analysis-20261123/2026-11-23-02-analysis-typed-records.surql) |
| Analysis relationships and constraints | [Typed 03](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/typed-analysis-20261123/2026-11-23-03-analysis-relationships.surql) |
| Definition seed candidate; verify actual approval/apply before use | [Typed 04](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/typed-analysis-20261123/2026-11-23-04-reference-existing-episode-definitions.surql) |
| Native Messenger candidate; verify exact current approval/apply | [Messenger 01](../../../../../docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/selected-messaging-20261123/2026-11-23-01-facebook-messenger-native.surql) |
| Empty SMS run registry in `analysis/main`, managed by SurrealKit | [SMS run registry](../../sql/surreal/analysis-main/database/schema/tables/run.surql) |

## Typed application contracts and storage mapping

Use the existing [31-form union](../../server/contracts/intermediate.py), [foundation payloads](../../server/contracts/intermediate_payloads.py) and [graph payloads](../../server/contracts/intermediate_graph.py). The [storage mapping](analysis-storage-mapping.md) specifies domain ownership and the required semantic mapping. The [work-product contract](intermediate-work-products.md) specifies revision and assembly invariants. These links do not authorize schema application.

## Contract verification and planned changes

Use the qualified namespace/database/table/field names and actual versioned artifacts. Preserve native values, source coordinates, referential constraints, events, indexes, enum/nullability and assertions. Check all readers and writers before changing an executable contract. PostgreSQL owns mutable operational state; analytical run/provenance references are not a duplicate operational journal.

The current target rejects mandatory record SHA keys, per-message AI context-row persistence and superseded domain labels; existing schema and writer dependencies require reconciliation, not silent DDL edits. Shared Reference identity and revision semantics, exact pack predicate mapping and held-candidate validation are mandatory design boundaries. Tasks 15–19 and 21–23 track the remaining source-to-schema and writer/reader crosswalk. Do not create another schema copy in Markdown or treat an obsolete prose DDL block as the latest executable definition.

Use existing schema/migration directories and tooling for future forward changes. Verify exact bytes, actual service version, target, permissions, rollback evidence and scoped owner authorization. Verify live metadata and actual record/readback tests separately from static validation. Historical apply receipts and audit comparisons are available from TASK-11 and the archive manifest; they are evidence, not automatic agent instructions.
