# Storage layer repair

2026-12-18 · [TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68) · [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21)

## RULINGS

The owner put storage ahead of other work. Active data belongs on attached storage or the approved external storage provider. The existing writer is responsible for the single authorized Package check. The earlier priority batch already has a [separate verification record](HANDOFF-2026-12-18-seafile-sms-readback.md).

## DEAD

The optional Filestash S3 listener is disabled in the managed gateway configuration. With it enabled, the new image registered two routes for the same signed requests. The optional route rejected real Seafile block reads with 403. The managed vault route continues to authenticate signed S3 requests.

## PIVOTED

Filestash's writable state is on the Hetzner block volume. Seafile's database, metadata and upload staging were already there. The file blocks remain on Salem85 Drive through native Filestash. The gateway state copy verified all 18 files and 1,282,673,224 bytes with SHA-256, owner and mode checks. The old gateway state remains inactive at its original path for rollback. The private record is `operations-ledger/filestash-state-cutover-20261218.jsonl` on the attached volume.

## Live verification

| Check | Observed result |
| --- | --- |
| API release | `4dd4ee14`, Coolify `uomgpr8ubkyphkok8cylhprt`. |
| SMS sources | Same 58 backups and 30 ready before the single test move. Full list took 27.67 seconds before skipping unrelated Cells. Follow-up reads took 6.11 and 11.56 seconds. |
| Cell reads | The 73-Package SMS Cell returned in about 2.5 seconds. All ten Cells returned in 14.29 seconds in the verified full-list request. |
| Attachment lookup | Workbench took 14.26 and 18.86 seconds to issue the initial download links. With the corrected gateway, the real RAW and Timeline link checks took 5.51 and 4.91 seconds, and delivery took another 1.85 and 1.71 seconds. The exact bytes, SHA-256 and Workbench origin all matched. |
| Source and vault reads | The configured Linode source HEAD and 64-byte range matched the exact old XML. An exact native Google Drive range returned the saved revision and digest. A separate signed Seafile GET matched the full saved JPEG and SHA-256. |
| File worker | `propria-sms-vault:storage-read-932d49857625`, preserving the live native preview worker and the manifest checks needed for later derivative publications. |
| Gateway read and write diagnostics | `5a575e130`, Coolify `fu7a6kgf0c0qw3nwzdo0d3ui`. Build on Linode devbox. Binary SHA-256 `b47be170184b71b1a34cebaaec7d73daee6dedd17c6ed05aa713a2b0b4fe6825`. No credentials or object paths in the new write error log. |

The first November 12 trial verified five small files and sent the 1,089,618,953-byte XML. At 11:05:52 UTC Seafile returned 500 after 131.083 seconds. Two distinct blocks failed to commit and were missing at their expected signed keys. The XML was absent at the linked Seafile revision. A provider inventory showed 59 newly stored blocks totaling 453,010,373 bytes during that attempt. Salem85 had 2.9 TB of free quota. There was no host out-of-memory event during the failure. The source files remained in place and all five verified receipts were preserved.

Only the existing writer may make another move. Keep Workbench and the shared gateway stable while it is active. Check the exact operation receipt and the final member revision rather than interpreting a staged copy as completion.

## Completed real move

At about 11:28 a.m. UTC, the existing writer completed the November 12 Package move at Cell revision 68. The retry reused the five verified objects. Seafile accepted the exact 1,089,618,953-byte XML in 141.463 seconds. The committed readback took 329.768 seconds and matched the saved size and SHA-256. The final move is `6e67c0892c84bf5955024f8061e8fb64`. The verified manifest operation is `5bbf524c3cf71904899bb0e7fb60e430`. All six old source retirements were verified after the destination check.

Independent Workbench readback returned 200 for the current placement, processing input and filesystem. The original's Workbench link redirected to Seafile and returned the first 4,096 bytes with HTTP 206 and the exact total length. The SMS list returned all 58 backups, with readiness rising from 30 to 31. The writer exited after this Package. No new SMS processing was started.

## UNCOMMITTED

None for the storage changes described here. The shared checkout still contains unrelated work.

## BLOCKED ON OWNER

None. The first large-write 500 remains unexplained. The controlled retry completed without the failure, and the gateway can now record the provider error if it recurs. The rest of the migration was left idle after the single verification move.
