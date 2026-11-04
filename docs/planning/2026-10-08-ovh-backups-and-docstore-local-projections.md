# OVH recovery backups and Docstore local document projections

Authority: direct owner messages in the current Codex chat on 2026-10-08, America/New_York. Recorded by Codex on 2026-10-08.

Status: owner requirements recorded locally. Hosted Docstore registration and revision read-back are pending because the service is unavailable. This file is a pending source document, not proof of a successful database projection or cloud backup.

## Every Docstore write has a local document

The owner reaffirmed the existing requirement: every write to the Docstore database must be projected to a local document in Propria's or Probata's docs folder. This is not satisfied by a cloud-only database record, a file inside a container, or a count of pre-existing Markdown files.

The local destinations are the existing owning documentation roots:

- E:/AI_Workspace/Projects/Propria/docs/
- E:/AI_Workspace/Projects/Propria/modules/Probata/probata/docs/

Use the existing projection and synchronization machinery. Preserve record identity, revision and source traceability in the projected document. Verify the actual local file and its content against the written record. When the database or desktop is unavailable, preserve the pending work and report it as pending; do not report projection completion without local read-back. Preserve previous content and concurrent edits instead of silently replacing them.

Inspected evidence, limited to the current checkout:

- modules/Probata/probata/scripts/docstore/adr.py, refresh_projections: existing ADR-to-Markdown rendering and materialization. The materialized path is resolved from DOCSTORE_PROJECT_REGISTRY, under Probata's docs/adr/generated folder. ADR create/update invokes this path.
- modules/Probata/probata/scripts/docstore/worker_sync.py, _sync: invokes ADR materialization before indexing.
- modules/Probata/probata/scripts/docstore/source_sync.py, read: bounded retrieval of exact Markdown source copies, with SHA-256 and project/path identity. Its presence does not prove an automatic desktop pull is running.
- modules/Probata/probata/deploy/docstore.yaml: the checked configuration points the registry at /app/docs and describes sources in the image. It does not prove persistent host projection or synchronization into the Windows docs folders. Do not redeploy this dated shape as though it implements the owner's requirement.

Remaining verification: reconcile the actual deployed release and all governed write paths, locate the existing local delivery mechanism, and prove an actual record revision reaches its owning local docs file. No claim is made here that every write type is currently covered. Do not redesign the ingestion schema or manufacture new temporal fields for this task.

## Nightly backups after OVH returns

When billing is resolved and OVH is reachable, implement and verify nightly backups of Propria persistent data to private object storage outside OVH. Inspect existing backup jobs and the actual service inventory first.

Include PostgreSQL/catalog, SurrealDB Docstore and case stores kept distinct, Weaviate, Temporal persistence, authoritative source documents and the local document projections of governed notes, decisions and revisions. Include necessary configuration and secrets through encrypted, restricted handling. Document projections complement database backups; neither substitutes for the other.

Use application-consistent backups, unique or versioned object paths, checksums and manifests naming the service, database and snapshot time. Reuse bounded incremental paths where supported. Preserve originals and previous backup versions. Establish retention from existing owner decisions before introducing expiration or deletion.

Completion requires the actual nightly job and time zone, a successful upload and object-version/checksum read-back, an isolated restore verification, and tested failure reporting. A schedule alone is not completion.

## Current evidence and handoff

The 2026-10-08 bounded local audit found 1,166 Markdown files across seven registered local roots. Some wiki documents exist in B2. The inspected database-backup directories contained August 1 backups. These observations do not establish complete current Docstore cloud/local parity or recoverability.

Related local artifacts:

- D:/WSL/handoffs/docstore-local-source-check-2026-10-08.json
- D:/WSL/handoffs/OVH-RECOVERY-NIGHTLY-BACKUPS-2026-10-08.md
- D:/WSL/handoffs/TEMPORARY-SURREAL-CLOUD-AGENT-2026-10-08.md

Register this source through the governed Docstore tools when available, verify its returned revision, and verify that the resulting local projection fulfills the requirement above. No GitHub publication is authorized by this note.
