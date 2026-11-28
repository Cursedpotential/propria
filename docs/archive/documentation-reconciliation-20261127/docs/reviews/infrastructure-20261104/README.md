# Infrastructure investigation handoff, 4 November 2026

By dot, 2026-11-04. Documentation-only publication of completed read-only investigations. Observation times are recorded in each report; findings may predate subsequent repairs. No live service, database, source corpus, credential, firewall, deployment or schedule is changed by this handoff.

## Dated delta: 06:48 UTC

The Intake backup replacement was deployed at 06:15:50 UTC. Run 20261104T061551Z completed at 06:19:55 UTC with 16 exports and zero failures. Independent mounted readback finished at 06:48:05 UTC: all 16 SHA-256 sidecars match, totaling 1,352,773,937 bytes. Direct B2 API durability and restore testing are not yet verified. The old host service and timer are not-found/inactive. The companion host inventory preserves the earlier failed-run snapshot as history.

## Reports and decisions they support

1. [Download pin audit](propria-download-pin-audit-2026-11-04.md): confirms the DuckDB `latest` asset 404, independently verifies the 2.0.0 archive SHA-256/member, identifies rolling inputs and private-fork provenance requirements. Existing repair `1f8e207b89dd3af78247dfcddf382ec3da4c4b53` is recognized, not duplicated. Runtime build acceptance remains distinct from artifact verification.
2. [Host services inventory](host-services-inventory-20261104.md): identifies unmanaged/host-native services, current OpenList consumers and backup/Temporal migration dependencies. The 06:48 update records the repaired backup run: 16 exports, zero failures, all 16 mounted-file hashes matching (1,352,773,937 bytes), and old units not-found/inactive. Direct B2 API durability and restore testing remain unverified. Other proposed destinations are not completed migrations.
3. [PostgreSQL consolidation inventory](postgres-consolidation-inventory-20261104.md): two populated PostgreSQL 18.1 clusters, distinct `casebible` datasets, about 1.32 GiB versus 52.24 GiB, n8n on casebible-pg, FDW and tailnet-forwarding dependencies, extension/role collisions, and five migration options. No migration choice is made. The newer SuperIndex PostgreSQL exception is preserved.
4. [Coolify description review](coolify-description-review-20261104.md): application SQLSTATE 22001 verified; both description repairs independently read back. Source guard exists but the hosted 256-character dry run still accepted a diff. A universal 255-character cap may reject valid service descriptions.
5. [Storage and deployment checklist](storage-deployment-checklist-20261104.md): source-linked acceptance requirements for writable storage, object-store originals, change-updated inventory, independent SuperIndex, image-index preservation, untouched extracted trees and separate sidecars.

## Immediate owner checks

- Complete direct B2 API durability verification and a restore test for the repaired backup. The successful 16-export run and mounted-file hash readback are verified; the old service/timer are already not-found/inactive.
- Preserve OpenList consumers and Temporal mover ownership during any host-to-Coolify migration.
- Decide PostgreSQL consolidation only after reconciling SuperIndex's approved store role, both `casebible` names, extension requirements, roles, backups and measured restore windows.
- Verify the hosted Coolify guard separately from the successful metadata repair, and scope resource-specific limits correctly.
- Complete checksum/version pairing and private-fork provenance in the existing devbox build lane, then validate the actual image and workload.

These are findings and acceptance checks. They do not authorize a new migration, deployment, data deletion, purchase or security change.

## Source and publication boundaries

The three original investigation reports were retained separately; their SHA-256 values are recorded in each publication copy. Underlying raw host/database dumps, credentials, private email/billing evidence and source corpora are not part of this documentation package. The host inventory's unrelated billing section is omitted; service findings are preserved. Owner requirement links remain exact private conversation locators rather than invented public references.

Current repository guidance was independently read from origin/main `41c1f87a46fac3b1398689dadf5c003bcfc600ef`. It includes the 2026-11-02/03 SuperIndex exception and 2026-11-04 main-only deployment/commit direction. Earlier report snapshots are not authority to override those directions.

Docstore source delivery, indexed-record verification and Git commit are separate publication steps. A source write or successful job receipt alone must not be reported as verified indexing. No existing Docstore record is intentionally retracted or superseded by this package.
