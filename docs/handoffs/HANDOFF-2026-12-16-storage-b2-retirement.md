# Storage first · TASK-330 · December 16, 2026

## DEAD

Backblaze is retired from active storage. No remount, B2 access, billing operation or fabricated replacement version is part of recovery. Preserve historical addresses, audit rows, associations and source versions.

## PIVOTED

[Dependency, storage and responsibility maps](../planning/TASK-330-unified-search-and-marmot-20261216.md) govern sequencing. Finish the storage layer before reconciliation, search and finally Marmot. The [Seafile migration](HANDOFF-2026-12-16-filestash-seafile-migration.md) covers Seafile libraries. The separate Studio Packages still need their own placement receipts. Leave the Seafile gateway and private block layout to the existing writer.

## RULINGS

Use the configured storage abstraction. Studio reads the active primary and upload registries. Workbench reads roots from the Platform API. Historical locations establish provenance. Only exact active placements or verified recovery receipts may authorize reads. Google Drive backs bulk storage. The existing Filestash gateway serves Seafile blocks. Linode Object Storage handles configured operational objects. Live databases belong on mounted block storage.

## UNCOMMITTED

The shared checkout has other sessions’ changes. Commits were built from the verified remote tip using an isolated index and explicit reviewed paths. Only the package-tree hunk was taken from the shared Studio API file. Preserve all other edits. Earlier unfinished Holdings lexical changes and the early local Marmot manifest are outside this release. An early private Marmot instance had already been started before the sequencing correction. No collections were onboarded in this lane. Leave it alone until prerequisites pass.

## BLOCKED ON OWNER

None for this storage change. Missing exact original bytes and version evidence block recovery of the outstanding files. Do not guess replacements.

## Objective and changes

Remove B2 access and correct the shared reader before touching downstream work.

- Host source `675b5c853` removed the B2 unit, provisioner and Docker boot dependency. The live unit was stopped and removed after checking open handles and the cache. The former mountpoint and link were empty. Underlying local mount directories reject writes. Active Drive and Linode mounts remained readable. No reboot or forced mount failure was performed.
- Unity startup `13fac5191` removed the B2 credentials mount and static S3 environment. The two catalogs and three schemas produced the same digest after restart. Withdrawn service credentials and old grant backups are outside runtime mounts. No source files, cloud accounts or buckets were deleted.
- Removed seven B2 grants, two legacy bindings, both stale catalog data paths and obsolete source bucket, prefix, alias and credential settings. The catalog path is explicitly empty pending verified recovery. The existing broker still browsed Salem85 after recreation. No replacement catalog was manufactured.
- `bc50b769c` fixes a blocked read of an already recovered file. The saved URI must match its relocation and publication before the shared resolver chooses an active store. The reader enforces version, size and available checksum evidence. Receipt reads are shared within one tree request. File streams and future requests remain independent.
- `4563911b2` removes the fixed Workbench reader bucket and misleading active storage labels. A source must resolve to one configured root. Bare names, missing locations and other copies’ sizes cannot authorize an open.

## Live verification

The first API deploy refused changed compiler inputs. The running service remained intact. Hetzner built revision `4563911b27eafbf8c6f079912c57a73397499a14` with the existing locked builder. The 2 GiB builder had zero OOM events before and after. The operator minimum was set to 2,560 MiB available for this build. The transfer to Linode matched SHA-256 `503a9b1f20d0192d29161181e2732cd5a3df8b4567046eb87248d85eecf59e76`. The Coolify build and runtime pins were read back before release.

- Platform API `pyhkktnh3qiwu7jmqn627m0j` finished on `4563911b2`. Worker `jl80jsve56txfnrfcopwvejg` finished on `5210f7bf1` for the environment change. No new worker code was deployed. Both containers reported zero restarts at the final check. Eleven waiting Temporal workflows had no pending activities, tasks or children at the checks.
- Inspected 23 running Linode containers and 17 on Hetzner. No active B2 unit, mount or matching bucket in the checked runtime commands and settings. Both application storage registries reported only Drive and Linode. The Workbench Sources trees listed 72 Drive entries and five Linode entries.
- A real browser opened Sources → Cells. The SMS Cell showed 73 Packages and 147 files. The Cell vault showed “Move selected Packages into this Cell.” The inspected view had no B2 label.
- Through the live Workbench host the previously blocked file opened in tree, text preview and download. All 3,852,202 bytes matched the SHA-256 in the verified Drive recovery and the version header matched the tree. The public SHA256SUMS file returned identical bytes in the Studio and Proffer readers. One request during startup returned 503. Subsequent route and content checks passed.
- Workbench returned nine committed Cells and 162 file entries. The live placement-status API with `verify=head` confirmed existence, exact revision and byte length for all 63 active placements (9 Drive and 54 Linode). The remaining 98 require recovery and one has no placement. These counts refer to file entries. Full content checksums were compared only on the two example reads. In the SMS Cell, 57 of 147 passed, 89 need recovery and one has no placement.
- The calls Package has 59 original files totaling 26,654,590 bytes. All 59 remain unresolved. The Drive folder contains only its metadata folder. The original placement and observations lack source SHA-256, and no matching upload-file receipts were found. A bounded workstation and Drive filename search found possible copies. Name or size alone is insufficient to relink them. A live read of the 59 entries returned 59 recovery notices in 1.88 seconds. On the same data inside the service, sharing receipts reduced tree time from 56.2 to 0.95 seconds.

## Remaining storage work

1. Recover exact original versions from preserved copies, using independently recorded hashes or equivalent verified provenance. Use the existing Studio Drive recovery tool only after proof and recheck current membership, actual bytes and sidecars. The original receipts stay intact.
2. The legacy toolkit validator and approved context graph worker still require the retired provider in their constructors. They were already unavailable. The disabled older source-placement path and historical copy canary also have provider assumptions. Replace their storage contracts through the existing registry before enabling them. Prevent a stale input from triggering any external read.
3. Holdings metadata refers to 309 missing historical Parquet parts. The local lexical index lacks the original file and revision identities required to reconstruct them. Recover or inventory from authorized roots before search work. No replacement catalog or database consolidation was attempted in this storage release.

## Operations and rollback

Private Linode journal under `/data/probata/run/TASK-330-retire-b2-20261216/`, including the `bucket-settings` subdirectory. Preserve preimages as confidential rollback material. Revert application code and its compiler pin together through Coolify if necessary. The previous runtime tag is `propria-platform-api-rollback:task330-pre-04b21b58d536` with compiled revision `5f8501ac2afac5c29012ecd794a765e6392105d4`. Keep retired access detached. Verify the active roots, exact revision and digest again before resuming dependent work.
