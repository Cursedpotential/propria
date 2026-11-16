# Architecture — Container Studio 0.1

> _Byline: Vault layout without compressed/uncompressed or scan folders (owner 2026-11-13 08:22): Claude Code · Opus 5.5 · 2026-11-13_

## The central difference

A **logical container** contains *all associated files/representations*, not a physical archive alone. One container can be assembled from multiple ZIP volumes, directories, TXT/PDF renderings, exported HTML and attached media. SourceOriginal/ArchiveVolume and ExtractedCopy are separately provenance-linked objects. A **package** is an identifiable content unit within that container, potentially referencing one or more files, ZIP members, or only a subset of records in a shared JSON.

Example:

```text
CONTAINER: phone contact +19062044529
  +19062044529.zip [original export]
    index.html [ZIP entry, immutable]
    attachments/IMG_*.PNG [ZIP entries, immutable]
  +19062044529.txt [separate transcript]
  +19062044529.pdf [linked representation]
  +19062044529 - Jake/ [extracted/relocated companion]
    attachments/ [19 extracted PNGs]
    .trash/index.html [relocated copy candidate]
    BooBoo.pdf [unverified companion: do not assume thread content]
  PACKAGE: human_conversation, selected KEEP only by owner
    members: source ZIP + TXT + PDF + verified matching attachment sources
```

Do not invert that relationship by registering the ZIP as the container and the other files as unrelated containers. Matching basenames are candidate linkage signals; SHA-256 or verified record-level equivalence is needed to claim byte identity.

## Recognize before ingestion

1. Enumerate local, S3/B2/R2, Drive or existing catalog entries; record URI, original path, size, version, MIME if known, and status of any missing listing pages.
2. Group into candidate containers with exact source scope and native account metadata when available. A common folder name or file size is insufficient evidence of a shared account.
3. Provider plugin proposes package boundaries, index references, representations, participant identities and companion media. It does not alter source bytes.
4. Build a human-friendly roster. Bulk KEEP selects package(s) inside the original container; EXCLUDE changes only the working view; group participant selection requires a separate thread-level review/override.
5. Create package YAML/JSON manifests only for KEEP selections, container manifest for every recognized container, and Parquet/JSONL inventory of every physical occurrence including non-kept files.
6. Reconcile expected references against observed files/ZIP members, annotate found-elsewhere *candidates* with scope, and compare export generations without treating newer as canonical truth.
7. After explicit approval, source bytes can be **copied** into the container and verified by SHA-256 receipts; no automatic deletion or restructuring of originals. Each package lands under its own name at the container root (see Vault layout).

## Portable data model

- `InventoryRow`: source URI, path, size, version/ETag hints, SHA if verified, type (`file`, `archive_member`, `inspection_issue`), archive URI, record pointer, metadata.
- `Container`: stable opaque ID scoped to source root; provider, account candidates, export key, complete list of known members, original archive paths, confidence, evidence, source group.
- `Package`: stable opaque ID, `container_id`, `kind`, `group_key`, `representation`, `selection`, distinct members, identity signals, evidence, stats and unresolved links. A detector-made package is a candidate: one interconnected set of dependent files, a file plus the folders that depend on it (HARD RULES, Matt 2026-11-16 02:05, `docs/OWNER-RULES.md`: never split a file; dependent files stay with their file). Its members are whole files with no record or ZIP-entry pointers into them; record-level pointers exist only after processing. Matt reshapes candidates at approval.
- `PackageMember`: URI, original path, role, optional ZIP/JSON pointer and metadata. `same path` in another export is a distinct source occurrence.
- `Relationship`: typed evidence-backed `SAME_CONVERSATION`, `OVERLAPS_WITH`, `FOUND_ELSEWHERE`, `REPRESENTATION_OF`, etc. A candidate relation is not a verified content merge.
- `DetectorDraft`: scoped positive/negative examples, suggested regex/structural conditions, version, approval. Not globally active without owner authorization.

## Confidence and completeness

Valid confidence levels: `verified`, `probable`, `candidate`, `needs_review`. Integrity should be independent of these. Important statuses: `present_by_path`, `present_in_archive`, `found_elsewhere_candidate`, `unresolved_in_scoped_inventory`, `not_inspected`, `malformed_or_unreadable`, `hash_verified`, `archive_not_inspected`. Never turn a partial Google Drive listing into a claim of global absence.

The current detector uses explicit `code`/`scoped` findings and `verification.json`; some of the finer status taxonomy remains an integration schema expansion. It does not perform a general archive repair or evidentiary-admissibility gate.

## Storage adapters and limits

- `LocalStorage`: read-only listing/stat/open; exclusive write only if explicitly called. Prevents traversal/symlink reads.
- `S3Storage`: boto3-compatible AWS S3, Backblaze B2 and Cloudflare R2. Paginates complete object listings and supports a bounded-memory, cached Range-seek reader for remote ZIP central-directory access. ETag is not SHA-256. Remote bulk promotion is not part of CLI 0.1.
- `GoogleDriveStorage`: optional ADC/Drive API read-only folder walker, preserves provider file IDs and paginates. Small content hydration only (bounded); huge archives stay catalog-only until staged or range capability is added. Adapter not live-verified against personal Drive credentials in the build environment.
- `PostgresIndex`: read-only server-side cursor over a user-configured, approved SELECT with column mapping, rather than assuming the current Propria schema. Not live-verified.
- `ParquetIndex`/`DuckDBIndex`: optional Parquet source catalogs, DuckDB read queries; `MemoryIndex` for pre-existing tool/catalog data. The detectors' file list is a read-only directory walk of the mounted root (`mount_listing.VaultListing`); copies and expected files elsewhere come from the platform's one search module (`WorkbenchSearchClient`, `/v1/search`). No Superindex reader exists (Matt 2026-11-16).

### Vault layout

```text
vault/containers/{container_id}/
    export_2025-12-20_hash.zip   # a one-file package (a ZIP with its record entries): the file's own name
    jane_123/                    # a package of several files: its own folder, nothing above it
        message_1.json
        photos/x.jpg
    .propria/            # generated metadata, no source files here
        container.yaml
        manifest.json
        inventory.parquet | inventory.jsonl
        verification.json
        transfer-receipt.json  # only after COPY
        packages/{package_id}/{package.yaml,manifest.json}
```

Owner, 2026-11-13 08:22: "You're supposed to just extract the package. No subfolders." The scan folders a package
was found in (`chatgpt/_TO_SORT/`, `fb/messages/inbox/`) are never reproduced, and there are no `compressed/` or
`uncompressed/` folders. One function decides every container path: `membership.container_path`, used by adoption,
the proposal's placement preview and the local copy (`vault.py`). Two different sources with one container path are
kept at adoption, flagged on the proposal, and refused by placement (`destination_collision`) until one is renamed
with `set_relative_path` (design record `MEMBERSHIP-API-CONTRACT-2026-11-05.md`, line 275).

Use a separately scoped external output for sidecar-only discovery. Do not create `.propria` inside a source extraction tree.

## Integration target (NOT implemented)

Propria stays separate during the rebuild. Integration (owner, 2026-11-04, plan `docs/planning/container-studio-20261104/PLAN.html`): accepted containers and packages go into the platform catalog in SurrealDB `intake/context`; PostgreSQL holds run and receipt journals only; DuckDB handles cleaning/projections; SurrealDB intake/analysis also holds graph, vectors and agent memory; SurrealFS agent workspaces. Existing Go/Temporal and Workbench reader contracts are honored. This module never replaces actual ingestion or starts a new background service.

Historical code inventory entrypoints to inspect then: `modules/Consignatio/casebible/tools/source_placement_catalog.sql`, `modules/Probata/probata/modules/engine/runtimeapi/source_placement.go`, `modules/Consignatio/Intake/backend/src/casebible_index/investigation/unit_catalog.py`. They are not mutated by this kit.
