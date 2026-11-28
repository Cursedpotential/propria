---
title: "Propria — final decision reconciliation (external assistant)"
date: 2026-11-09
captured: 2026-11-09 12:39 EST
service: external assistant, not named by the owner (it cites "Chat — Muse.md" and "Chat — Muse (2).md")
shared_by: Matt Salem, pasted into Claude Code
saved_by: "Claude Code · Opus 5.5 · 2026-11-09"
status: verbatim paste. It is the other assistant's reading of Matt's decisions, not Matt's own words; check each claim against the Engram decision records before relying on it.
tags: [propria, architecture, unity, container-studio, superindex, surrealdb, definitions, boundaries, reconciliation]
related:
  - docs/receipts/2026-11-09-direction-reconciliation.md
  - "Engram conv_W8cOyDix_IfNtuinRn0Fh, conv_mwGO50xrdcV7DCoYiCuJ5, conv_qLhn3vQ3PXeYEdkGKmkCK, conv_3GuE0cMfI1gO9mzazDBOd, conv_GXOsZumYA-145Z3JTo28v"
---

> _Byline (front matter only): Claude Code · Opus 5.5 · 2026-11-09. The body below is verbatim, including its opening words "with me." The paste's own citation markers ("Unity Catalog +1") are kept as pasted._

with me.
Propria — final decision reconciliation
Source: The three Muse conversations, including your corrections through November 9, 2026.

The problem with the earlier plans was not simply missing implementation details. They repeatedly confused the responsibilities of Container Studio, Superindex, Unity Catalog, SurrealDB, Intake, and Probata. Those mistakes then became assumptions in later plans.

I’m rebuilding the architecture from your decisions, separating what you actually approved from what previous assistants inferred.

I am treating “Doc Studio” as Container Studio, because that is the original module discussed throughout the transcripts. No system changes, memory updates, or implementation approvals are being made here.

1. Decisions already established
These should not be reopened as though you never decided them.

Area

Governing decision

Primary objective

Consolidate the existing indexes, catalogs, and storage workflows through full adoption of Unity Catalog, while minimizing redundant systems.

Superindex

The existing Superindex is an application providing broad file/content indexing. Its indexing and catalog capabilities are being converted into the new unified architecture.

Probata Search

A function, not a second independent search application or another competing index.

Unity Catalog

The common catalog, metadata, governance, and volume-management layer. It encompasses discovery, container identity, membership, placement, and lineage.

SurrealDB

The selected destination for searchable vectors and platform analysis data. This supersedes the earlier tentative pgvector destination.

Container Studio

The original implementation to reintegrate properly as the single container/package creation and membership system. Do not reproduce it through parallel Intake/Go implementations.

Container

A top-level logical dataset, formed from selected physical files or directories. Not necessarily an export. No subcontainers.

Package

A file or coherent group of files/directories whose associated structure and dependencies remain intact. The processing unit.

Detection

Modular, replaceable detectors and schemas. Structure identification during assembly, not record-level parsing or normalization.

Storage

B2 holds canonical originals. Each container has one Unity-managed volume as its designated home, with .propria/ inside it for generated metadata.

Working lifecycle

Work starts immediately when the logical container exists. Closing and physical consolidation are separate, optional later operations.

Derived works

SurrealDB/SurrealFS holds the derived data; everything remains logically associated with its originating container, package, and managed home.

Table format

Delta Lake for new mutable catalog tables; inventory.parquet remains the chosen Container Studio inventory artifact.

Your final implementation direction was also explicit: Unity conversion, database migration, then retirement of the separate indexes and catalogs. 
Chat — Muse.md

2. Container and package boundaries
Container → Packages → Physical files
Container: one selected top-level dataset

Package A

One SMS XML export

Package B

HTML export + its attachments directory

Package C

Another related file or directory group

Illustrative structure, not a requirement that every container contain these specific package types.
The defining boundary is physical files and their dependencies, not records inside the files.

An SMS XML must not be split into packages for every phone number. A Facebook export may have multiple username-based packages. A surveillance-video collection or CubeACR recording collection can form a container without being an archive export.

Container Studio detects possible structures, the user selects the members, and accepted membership is versioned. Later rescans must not silently replace those decisions.

Your later corrections supersede the older export-only and record-range definitions. 
Chat — Muse (2).md

3. Intended workflow
DISCOVERY → ASSEMBLY → WORK → OPTIONAL CONSOLIDATION

Search all discoverable B2 and available local/cloud files

Pre-intake search index

Preview physical files and choose members

File tree and split-screen interface

Create container or add to existing

Container Studio + modular package detectors

Create managed home and register container

Unity Catalog + .propria/ metadata

Work inside the logical container immediately

Only its selected files and packages

Generate and inspect derived works

SurrealDB / SurrealFS, container-scoped

Close assembly and consolidate if chosen

Verified B2 relocation and receipts

The final consolidation action is optional. The container can still be modified afterward; closing does not permanently seal it.
Crucially, the indexed messages and other pre-intake search derivatives are not imported as platform records. Superindex finds the real source files. Propria processes those files using its own parsers after container creation.

The container’s logical file view also exists before original bytes have been relocated.

4. The technical boundary that needs to be correct
The earlier plans repeatedly treated Unity Catalog as if it could store vectors, run semantic searches, process files, and manage SurrealFS directly. Those are different responsibilities.

Component

Intended responsibility

Unity Catalog

Authoritative registry for containers, packages, file locations, managed volumes, and lineage.

SurrealDB

Vector search execution, graph relationships, working package data, and derived records.

SurrealFS

Filesystem projection and access to derived artifacts, logically assigned to their container.

B2

Physical canonical storage of originals, manifests, inventories, and consolidated files.

Container Studio

Detector proposals, file selection, membership decisions, revisions, and consolidation planning.

Probata

Container-scoped parsing, extraction, analysis, review, and search functions.

This is consistent with Unity's technical role as a catalog and SurrealDB's native vector-index capabilities. Unity does not itself execute semantic search; a service must resolve the relevant catalog information and query the appropriate data engine. 

Unity Catalog
+1

There is also one important storage implementation constraint, not a reopening of your storage decision: Unity-managed volume paths are allocated by Unity under its configured storage root. An external Unity volume cannot point directly at a bucket root. Therefore, whole-B2 discovery should be provided through a bucket-level external location or discovery connector, while each container receives its own named managed volume under the containers-home storage root. 

Unity Catalog
+1

The Container Studio layout remains:

Logical contents of each managed container volume

container/
├── compressed/
├── uncompressed/
└── .propria/
    ├── container.yaml
    ├── manifest.json
    ├── inventory.parquet
    ├── verification.json
    ├── transfer-receipt.json
    └── packages/
        └── {package_id}/
            ├── package.yaml
            └── manifest.json
The transfer receipt is created when an actual verified transfer occurs. Original extraction trees remain untouched.

---

## Part 2 — confirmation (pasted by Matt 2026-11-09 12:40 EST, verbatim)

Confirmed. These are now the four governing architecture decisions for Propria. They supersede the conflicting alternatives in the earlier plans.
Area	Approved decision
Go / Temporal	Integrate the existing Go and Temporal workflows into Container Studio as its execution and orchestration mechanisms. One unified implementation, not a second Intake process.
Vector index	Prefer one shared SurrealDB index for discovery and accepted containers, provided permissions can be enforced and Propria's own parsing remains independent.
Authority	Unity Catalog governs registration and placement. Container Studio governs membership decisions and revisions. SurrealDB/SurrealFS holds linked working and derived data.
Container identity	Container Studio assigns one stable, deterministic ID at creation. Verify the existing ctr_ implementation before adopting its encoding.

What this means architecturally
Unity Catalog

Unified catalog, index registration, volumes, placement, lineage


Container Studio

One container creation, assembly, membership and lifecycle implementation

Integrated Go / Temporal workflows

Durable execution, retries, processing orchestration, placement



SurrealDB / SurrealFS

Shared vectors, container-scoped working data, derived artifacts


What still requires technical verification
These are implementation checks, not requests to decide the architecture again.
1. Verify that the existing ctr_ identity scheme is deterministic, created at the correct time, and stable across rescans.
2. Demonstrate that discovery and accepted-container access restrictions work against the shared Surreal vector index.
3. Inventory the existing Go/Temporal workflows and integrate their useful execution functions into Container Studio without duplicating business logic.
4. Validate the Unity registration, membership-revision, and Surreal data-linkage contracts end to end.
Decision status: Architecture approved. Implementation not yet verified or completed. No code or production changes were made by this confirmation.

These decisions can now serve as the foundation for the consolidated implementation plan, without reopening the same architectural questions.
