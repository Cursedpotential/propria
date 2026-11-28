---
status: proposed-for-owner-approval
version: 1.0.0-rc.1
---

# Container, SurrealFS workspace and catalog

The owner clarified on November 5 at 14:15–14:17 EST: a SurrealFS area associated with the managed logical container holds **extractions and derived works, not originals**, and those outputs must also be indexed into the catalog. This document specifies the proposed link and visible behavior. It does not claim a mount or publication adapter is already implemented.

## One container identity, linked storage roles

| User-facing section | Storage/identity contract |
|---|---|
| Originals | Preserved B2 bucket objects and exact versions; source/member/native record locators |
| Extractions | Normalized records and extracted text/metadata/transcripts in the existing approved Surreal/SurrealFS model; files or readable projections link to their underlying record identities |
| Derived works | Retained chunks, created works, analyses, reference documents and other products, with output generation and source links |
| Processing history | Proposals, configurations, validations, runs, receipts and revision relationships; never relabel a proposal as completed output |

The Sources container view presents these as related sections. “Inside the container” means belonging to the same logical identity and permissions, not placing a new Surreal database into each source folder or Docker container. Use a scoped root in the existing approved SurrealFS store and link it from the container record. A conceptual path is `/containers/<container-id>/packages/<package-id>/derived/<generation>/...`; this is a proposed logical convention, not an existing storage path or migration instruction.

Keep record identity independent of display names and paths. A container rename or verified B2 placement changes its location metadata without severing the derived-work links. A package retains its container identity. A work derived from several packages keeps all source relationships; a shared work has one retained identity and appears through references in contributing containers rather than duplicated payloads.

The current [placement-volume proposal](../../planning/unity-duckdb-surreal-buildkit-20261104/PLACEMENT-VOLUME-PROPOSAL-2026-11-05.md) describes one shared B2 destination volume with container-relative directories, technically registered as a Unity EXTERNAL volume and managed by Propria's placement workflow. It explicitly rejects automatically provisioning one volume per logical container. Its synthetic storage checks and live registration do not establish a deployed complete placement/UI flow.

SurrealFS supplies a database-backed filesystem model; Unity's volume model governs a directory/storage location. Linking them needs Propria's adapter, catalog mapping and permission enforcement. Do not claim a native SurrealFS-backed Unity volume, FUSE mount or automatic S3 compatibility without a verified implementation. Primary references: [SurrealFS](https://github.com/surrealdb/surrealfs), [Unity volumes](https://docs.unitycatalog.io/how-to/manage-volumes).

## Catalog each retained output

The catalog must represent the derived workspace and its discoverable retained outputs as first-class entries, not just catalog the B2 originals. A proposed/draft output can be represented with its actual state; it cannot appear as completed output. The catalog holds discoverability/identity metadata and references, while the work remains in its canonical store.

Use the existing **Propria source catalog** for this registration and **SuperIndex plus the approved processed-content search adapters** for supported content discovery. Docstore is not a provider for this product workflow. Exact catalog projections and index endpoints remain bindings to verify; the named source boundary is settled.

Minimum metadata: stable output identity, kind, title, source/container/package links, SurrealFS logical locator or record projection locator, generation/revision, processor run, created/updated time, lifecycle state, source-origin type, working/reference role, content availability, content-index state and last verified time. Hashes may be recorded when available; a hash is not a new gate to context access.

“Cataloged” and “content indexed” are different. Catalog name/path/type lookup should work before content embedding/indexing finishes. Processed content search should resolve a hit to the retained exact generation through the same source-aware viewer. Catalog metadata is not a second copy of transcript/chunk/document payload.

## Publication state and recovery

Proposed logical sequence, implemented through the existing durable workflow rather than a browser promise:

1. Persist the extraction/derived output to the approved store and read back its exact identity/revision.
2. Register or update its catalog metadata by stable identity/generation; retain source relationships.
3. Submit supported content indexing and track its receipt/freshness independently.
4. Read back catalog resolution and searchable content coverage. Report per-step outcomes accurately.

This is not a cross-service atomic transaction. A retry reuses the same output/catalog identity. Catalog failure must not cause duplicate extraction or discard a retained output. Indexing failure must not hide a cataloged/readable work. Show states such as **Saved · Catalog pending**, **Cataloged · Content indexing**, **Cataloged · Content indexed**, or **Index out of date**, with the exact affected scope. Catalog name/path search is already available when catalog registration succeeds; content-index status describes a different capability. Partial work stays inspectable when permitted.

Corrections produce new derived revisions. Superseded generations remain traceable; Search defaults to the current generation while permitting explicit historical scope. A source change marks dependent outputs as stale without modifying original bytes or silently declaring a new processing completion.

## Access and interface

Apply existing actor/case/container permissions through Propria APIs to both original and derived views. A path prefix alone is not access control. Catalog visibility and opening the underlying work must agree; no client credentials, private database endpoints or raw storage secrets are exposed. Human and agent actions use the same permitted artifact identities and revision/conflict behavior.

Processing can create and expose the derived workspace before originals are physically placed in their final container directory. The Sources view therefore shows membership, original placement, retained-derived availability, catalog registration and content-index coverage separately. Search can find a derived work and navigate to its source even while physical placement is pending.

The expanded Metadata/Provenance views reveal these links. Context's References view shows created works whose role is reference. Knowledge Processing's Completed view reads the same retained output identities. No card maintains its own competing copy.

## Acceptance requirements

- Save one authorized derived work, read it back through the approved API, find its catalog entry, then find its indexed content and open the exact revision.
- Verify an output remains visible/readable with catalog or index publication pending, and retries do not duplicate it.
- Follow derived output → package/member/span → original bucket version, and original → current derived outputs.
- Verify a container display-name or placement change preserves identities and lineage.
- Verify source revisions, access checks and corrected output generations; current/historical results are distinguishable.
- No original source payload is copied into SurrealFS by this feature, and no per-container infrastructure is provisioned by default.

The selected current Surreal schema, namespace, API version and permissions must be checked before implementation. This specification neither upgrades SurrealDB nor recreates its stores. The exact provider/catalog projection and publication adapter remain an implementation binding to verify, not a missing user-visible design decision.
