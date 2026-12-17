# Native Filestash storage | 2026-12-17

DEAD — The old Linode transfer worker and mounted Drive gateway are superseded for Cell file traffic. Do not restart the old writer. The earlier Linode gateway deployment has not been decommissioned.

PIVOTED — [PRP-003 §7](../specifications/PRP-003_Data_Knowledge_and_Storage.md) and TASK-68. Existing Hetzner carries file traffic. Linode compute hosts metadata. The private DB and Elasticsearch relay endpoints were verified after redeploy.

RULINGS — Search, Container Studio, Storage, Intake, Process. The source account and managed storage are distinct. A verified copy with a present source remains incomplete.

UNCOMMITTED — Storage changes published on main. Shared checkout changes from other work were left alone.

BLOCKED ON OWNER — None.

## Storage and Studio

Hetzner runs Seafile and Filestash. Private DNS and the MariaDB and Elasticsearch connections were verified. Seafile uses the existing metadata service and the native Drive block gateway. See da7fd74dc, e1c5dabf1, df767519f, 9c94825ef, 51aacc215, 01360f1ab. The updated gateway reopened an existing PNG with matching SHA-256. WebDAV returned 207 on all three profiles. One cold salemnet listing contained an error after the XML and needs investigation.

The transfer writer and manifest logic are in 3547089b6 and 5df7b1377. The Platform release at 09b8d4e71 includes 6ee8cdac6, 075e30f48 and 3cebdf2f1. Before completion, Workbench showed placement required. The public placement endpoint reported not_placed, processing was refused and the filesystem omitted the staged Package.

## First Package

The full XML revision read returned 2,827,693,694 bytes with the source digest. All 40 source objects were verified. The superseding manifest identifies the original by its vault revision and preserves the former location under provenance. The 39 listed objects and the manifest matched the current tree. All 34 attachments matched the existing RAW digests. All three Cell metadata files matched the current tree and revision 68 was selected over 67. Preserve both shared external metadata sets during reconciliation. No other Package is covered by this result.

## Completion and next work

After the queue release b8ad20c28, the single Hetzner writer confirmed removal of all 40 exact source versions to Drive Trash and read back the completed move at revision 68. See the authenticated Platform journal for the move ID and private details. No folder removal, permanent deletion, or new SMS import. Workbench changed from placement required to Check and process. The XML showed its exact revision prefix and the SMS Backup & Restore preview displayed two successive message pages. Sender labels were missing on some messages. The SMS owner is handling the viewer. Commit 94f9d78e2 adds shared preview roles and optional operation checks for the next coordinated release.

This was a hosted writer invocation for one previously adopted Package. Remaining work includes integration into ordinary Studio Apply, the other Package inventories, logged empty folder cleanup, and checking how completed moves survive unrelated Cell membership changes. Reconcile each existing inventory before moving it. Do not infer permission to discard divergent metadata or transfer arbitrary search results.

Engram conv_-CvPejd1Agcpd9IL53OLZ. Stele TASK-68.

## Second Package and release

The coordinated release at 587311eed includes 94f9d78e2. A second XML Package had four verified source objects totaling 3,854,609 bytes. The generated manifest and all three members matched the current Seafile tree. All four prior versions were moved to recoverable Drive Trash. Authenticated journal readback confirmed the completed move. Both Packages passed public placement-status with verify=head on revision 68 after the second move. Both reported processing_ready with matching versions and sizes. The SMS lane confirmed the first Package image rendered full size in normalized view.

The live SMS source list before this second move contained 56 XMLs for the selected holder and Cell. One was complete, nine were on Drive and 46 in object storage. An additional November Package returned incomplete inventory and still needs source recovery. Do not use the number of XMLs as the count of all Packages. No new imports or Cell membership changes were made by the storage writer.
