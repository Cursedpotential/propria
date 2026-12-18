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

## Verified progress on revision 68

The Hetzner writer at ce5fa4715 completed June 25. All 17 old Drive objects were retired to recoverable trash. The SMS lane verified 211 distinct RAW IDs across five preview pages and 11 attachment hashes. November 2022's smaller move also passed the full 231-ID comparison.

Writer 9e95d0456 now checks Linode versioning before retirement and verifies that each prior version remains addressable after its active path disappears. May 24 02:09:58 and June 9 17:30:28 both passed completed journal and public Studio placement HEAD, with 12 source removals and 12 delete markers between them. Five completed Packages total at this checkpoint. The same single writer continues July 3 04:34:27, March 10, March 12 and July 9 20:56:41 on Hetzner. Check the live journal before any restart or release. No membership changes or message imports.

Forty-four of 46 object storage folders matched a single XML and the selected import. Two contain both XML and repaired XML. The three inventories with retained parts match 114 relative paths and sizes and all three RAW digest sets. Reconcile repairs before moving them. Leave the seven historical Drive sources in place. Four require recovery of 966 retained parts. SBV has verified 786 in two sources, plus 16 empty XML parts. The writer integration a604008be is on main and syntax checked only. It requires the SMS lane's retained_sms inventory projection and PROPRIA_SBV_RETAINED_COMMAND on Hetzner. Verify staging, manifest and consumer before source removal. No release while the current batch is active.

## 20:24 UTC checkpoint, superseding the earlier counts

Live source listing for Matt's SMS Cell at revision 68 returned 13 of 56 ready through Seafile, 37 pending on object storage and six pending on Drive. The first 13 have completed receipts and public Studio HEAD confirmation. Across those receipts 118 old working paths were retired, 64 to recoverable Drive Trash and 54 via versioned object markers. No new imports. The SMS lane verified consumer reads including actual full-size RAW and normalized images for November 10, after recovery of 18 media parts with 5,886,926 bytes. Their exact paths, record hashes and SHA-256 matched. All 966 historical retained parts passed a read-only check across four XMLs. The 16 additional descriptors had empty payloads.

The sole writer is running on Hetzner in the existing vault-writer directory. Inspect linchecked81.log and the active vault_transfer process before taking any action. The 29 selected object-storage inventories matched holder, saved runs, XML versions and metadata. Three have finished. The next 26 total 30,174,760,086 original XML bytes and started with October 23. The command uses --move-at-revision 68, three concurrent transfers and explicit Package arguments. It stops on errors. Read the live journal and coordinate with the SMS chat before any rollout. Preserve revision 68. No parallel writer.

Production writer at 947e7b79e includes the retained-media pipeline, uncached ranges, concurrent publication and separate reviewed retirement. Platform projection is on 7a13d47e5. Native SBV command digest matches that build. For held Drive sources use the same worker with PROPRIA_SBV_RETAINED_COMMAND, PROPRIA_VAULT_RANGE_BYTES, --retained-sms and --publish-manifest. Recheck the manifest through the consumer before --retained-sms --retire-manifest. The next live recovery must confirm bounded memory and concurrent part handling. The earlier successful November 10 used serial part writes. Remaining Drive work includes 948 paths, with 4 on December 6 suitable for the next check. Eleven other object storage Packages require handling three media inventories and eight repairs, including original .bak objects. Preserve .CELL histories until reconciled. The additional unresolved inventory outside the 56 still needs recovery. No new Workbench build or general Apply claim.

## Hold at 23:58 UTC, superseding previous continuation instructions

The owner stopped transfers in the coordinated SMS thread. The waiting launcher and its watcher were terminated without resuming the writer. Confirmed no child or launcher remains. The old Hetzner writer remains suspended, with stale service state. Do not send SIGCONT. No queued Drive start. No release or normalization window. Coordinate before any future operation.

The current batch has 13 of 29 completed moves. The live source listing shows 23 of 56 ready, 27 pending on object storage and 6 pending on Drive. November 11 has five verified copies and one XML intent, zero removal markers and no completion. The SMS lane verified that the destination revision of the interrupted XML matches the source SHA. Reconcile the existing revision through the normal workflow when cleared. See fe7e92fbd for performance work.

The six Drive inventories were confirmed against their current source versions and 948 retained paths. No move or media recovery on those six started. The SMS lane found 913 normalized references and 35 requiring 13 exact parent messages. Keep the four conversations outside automatic selection. The scope must be checked again after the moves. No new processing, normalization or browser acceptance claimed.

Summary — TASK-68, December 17 evening. Owner directed resumption. The old suspended writer was retired. November 11 completed after the standard writer recovered the existing XML in place and verified six source removals. The 21 historical rows absent today match six Always Remove decisions. December 6 completed. The consumer verified all four retained images through the actual Workbench RAW viewer. 25 of 56 owner Packages ready at this checkpoint. Other holder untouched.

November 2 stopped on a journal 503 during an unrelated Platform replacement. Six verified copies, three intents, no retirements at restart. The authenticated journal returned 200 before resumption. Hetzner writer dabb0dc29 groups same-directory retained files into one upload and checks each committed file before retirement. The remaining five Drive Packages are in this command. Verify all receipts before releasing the scoped normalization of 13 messages for 35 parts. Another 26 object-store Packages remain. Confirm both views before claiming completion.

Access change 0695be6bd. The platform and existing devbox read the same December 6 manifest through read-only mounts as confirmed by matching SHA-256. Windows SeaDrive installer awaiting local consent. The existing owner login worked via token exchange. Logto protects MCP and is not configured for Seahub sign-in.

A second operator-triggered API replacement interrupted the first batch intent POST. Verified the three pending files against their exact journal sizes and SHA-256 under one unchanged Seafile head. No November 2 source was removed. Check the authenticated journal and active release queue before continuing. The PID that received 502 exited. Do not start a parallel writer.

Summary — December 17, 20:46 Eastern. Supersedes earlier resume notes. Owner stopped the writer until the storage stack is finished. November 2 reached 90 verified retained attachments plus three original/metadata files. Eighteen more attachment operations have intent only. No November 2 source removals. The interrupted writer and SBV child are suspended. The termination watcher was disarmed. No automatic launcher. Do not continue the stale processes. Reconcile exact journal and target state with a fresh writer only after the maintenance hold clears.

The Platform owner released the grouped receipt route and confirmed identical replays without changing the journal. Hetzner writer b2809d2a4 and 37cea10a4 installed and verified by file hashes. The production Filestash image native94 includes the revision handler. Existing native Drive credentials and separate source and block roots. The writer needs the existing Filestash S3 environment and PROPRIA_FILESTASH_ORIGIN from the published loopback port of the existing gateway. Authenticated live tests verified all three DAV roots, an exact salemnet source range, and three salem85 November 2 source ranges including the XML. Installed writer accepted all three pins and rejected a mismatched revision with 409. No source mutation or new processing in this check. Trash handling is untested pending clearance.

Open work — Seafile maintenance and DB colocation with the other TASK-68 lane, Windows installer approval, remaining 31 Packages, scoped 13-message normalization, and RAW and normalized attachment verification. December 6 RAW four verified, 90 additional staged, 854 remaining out of 948. No deployment of the new writer into a running transfer yet.

## Seahub and SeaDrive sign-in

Matt directed using the existing Logto account for both clients. The Traditional Logto application is registered with the Seahub OAuth callback at the existing Seafile hostname. Logto accepted its authorization request and authenticated its backend client. The existing owner email matches one active Logto user. The native Seahub settings preserve the existing account mapping and allow SeaDrive's browser login. Staged settings and credentials are protected under the existing Seafile configuration directory on Hetzner. See d81ea0e7f for the non-secret settings.

Activation waits for the maintenance owner to verify MariaDB and shared state on Hetzner. Install the staged settings in the active Seahub configuration directory, retain the current settings for rollback and restart Seahub. Verify the browser login opens the existing Cell vault and the SeaDrive client reports browser sign-in and opens the same library. Owner sign-in or consent may require interactive participation.

Activated after the Hetzner storage baseline passed. The live Logto callback returned successfully and the existing SMS Cell listed its Package folders. The SeaDrive feature is advertised and the production handoff link reaches the same sign-in page. Windows client mounting remains unverified. The first Seahub restart stopped the worker but returned a failed stop status. A normal service start restored the HTTP service. The storage lane independently verified the vault manifest and tree after auth activation.

November 2 completed and an exact recovered attachment opened through both Workbench views. November 4 initially stopped because Drive streamed two source pins without a Content-Length header. Fix 381119be9 requires the exact length and SHA-256 inline on the chunked GET and preserves strict HEAD. Tested the real chunked JSON end to end, deployed the precise file on Hetzner, and resumed the workflow from the journal. The previously failed JSON has a verified receipt. The large original uploaded and the live worker is reading back the committed Seafile revision. The remaining authorized Drive Packages are queued in that sole writer. Verify each completed receipt separately before normalization.

All six priority Drive moves completed and independently passed authenticated journal and Studio current HEAD verification at membership revision 68. The per-Package retained counts were 4, 176, 768, 0, 0, 0. All 18 source files had verified retirement entries. November 4's one malformed staged JPEG matched the original plus a trailing CR from the Seafile multipart parser. The explicitly scoped repair in 85848859f preserved the previous commit, replaced the correct file and recorded success only after the new revision passed. The consumer separately checked that same image in RAW and normalized. September 7's upload was preserved across a Filestash container replacement. After native source, authenticated range, and target tree checks passed on the Coolify-managed gateway, the same workflow verified the existing complete staged file and finished it. May 24 completed last. The writer exited and the Platform owner was given an idle release window. Remaining work is the scoped 13-message normalization, 948 paired links, and the other previously selected object-storage Packages. Wait for release clearance before another transfer.

Platform fec49e939 was deployed in the idle window. The exact scoped Temporal workflow added 13 Timeline messages (97,204 to 97,217). Previous Timeline IDs, RAW rows, existing tracked threads and all 319 Keep/Always Remove decisions matched the pre-run comparison. All 948 attachment references matched between RAW and normalized by path, size, MIME and digest. Four actual December 6 files opened at full size in both views. The exhaustive inspection of 1,896 delivery endpoints stopped after 197 successful file reads due to low available Hetzner memory; it reported no file errors. The storage writer remains idle while the consumer lane resolves read verification and before any remaining object-storage transfers.
