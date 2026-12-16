# SMS review and Cell approvals, December 15

- DEAD — A thread count alone cannot support a Keep or Drop decision.
- PIVOTED — SMS uses the Cell workspace frame. Failed moves are separate from approvals.
- RULINGS — Review needs the actual messages before deciding. Keep device holders separate. Do not infer decisions or broaden normalization.
- UNCOMMITTED — Other sessions have concurrent edits. Consult origin/main and leave unrelated work intact.
- BLOCKED ON OWNER — Remaining undecided threads require the owner's review.

## Objective and evidence

TASK-21. Commits 9b1ef0072 and d67025279 on main. The November 22 backup returned 42 undecided threads with 144 messages and 23 global saved Keep rules. Browser readback verified text on 42 decision rows and opened 23 more messages on one. September 20 returned 8 undecided threads with 21 messages. No decision was submitted by the UI verification.

The read-only cache mount serves only the owner and the exact source version, own lines and build timestamp. See server/api/sms_preview.py and server/decider.py under modules/Probata/probata. No message bodies in this handoff.

## Recovery

The previous Proposals screen offered a fresh approval even for a committed membership. See 159f996c9 and the shared proposal helpers. Of seven failed proposals, three had stale revisions, two had changed files, one had a previous storage root and one had a workflow error at last read. Check current membership, exact selected version and placement receipts before any move. Do not replay historical proposals blindly. Check Temporal before resuming any Process or Copy interrupted by a deployment.

Engram conv_fWOQixxoT35D_VUiMxbRe. Check the running revision in Coolify and verify the owner-facing pages again after other releases. Avoid concurrent devbox and production web builds on the same constrained host. An overlap caused a memory outage during this session.

## Direct review

03c69f6b2 deployed. The owner review page opens the newest available backup from /v1/sms/review. Browser readback showed 42 message previews with Keep and Drop on first load, no run IDs or horizontal overflow. Save progress records partial decisions. Save and export uses the existing workflow when all threads are decided. No decisions or export were submitted in this browser check.

## Source coverage and review before export

TASK-21. Workbench f3a798b9a, HTML f4ab5072f, shared media ec894bf8e pushed to main. Platform deployment xdylbhvldjf8klbsaxz7su32 finished. Browser preview on a real cache changed from 16 selected / 0 new / 4149 present to 17 / 1 / 4149 and back without saving. Eight prior exports selected 20792 occurrences and added zero. Two pinned photos returned 404 in RAW and normalized before the change. All four requests now return 200 with SHA256 matching the records. Unpinned missing 2022 objects still need recovery. Deployed SBV preview read 49393 iMessage and 703 Voice records on seven owner sources, zero rejected. No new platform RAW tables or publication. The full worker cutover remains unverified. Two additional truncated XML backups went through repair, protected originals and verified flush with zero additions. Do not mistake XML declared counts for available records. Keep holder boundaries.

The preview uses the worker's rawMessageID through WalkSMSIdentities. It deduplicates within the cache and queries the holder's existing RAW ids before selection. The export receipt remains authoritative if a second writer finishes between preview and Save. The real November 17 preview was reversed without saving a decision. Four November sources were waiting for review at that check.

The HTML parser now excludes void tags from nesting depth. The same five Google Voice files previously emitted 384 rows. Seven owner sources now give 50,096 total source records, no rejected or undated records. The HTML clocks in the iMessage files lack an explicit zone. Preserve this uncertainty before publication. No separate PDF or TXT representation was counted. Deployed API command sms-preview --format uses SBV parseonly. This verifies the decoder, not extraction into a new RAW table. Pending owner decision on destination. Confirm the corresponding engine and Intake parser version before processing via Context.

For the two January repairs, the original bytes are preserved under .bak. Repaired copies passed strict lint. The cache was flushed after completed exports. Truncated sources still need complete backups. The November 2022 comparison stopped returning output after the heavy deployment, so there is no coverage claim from it. A retained local photo matched an older attachment digest. No verified restore route has been identified for unpinned missing originals. Keep recovery separate from the verified Drive pin fix. See TASK-21 and Engram conv_fWOQixxoT35D_VUiMxbRe.

## Process, placement status and runtime recovery

Platform d9489e755 starts the existing copy workflow when Process sees no remaining Matt decisions. Verified three Process-only requests with completed RAW receipts and SQLite flush on January 14 (182 already present), November 22 and November 23 (4146 each already present). Zero additions. November 17 stopped with two decisions, no export. Four remaining November backups had five distinct undecided threads in total and zero new kept messages. This is a per-source trigger, not a folder watcher. The closed proposal now distinguishes listing from placement in the live UI.

Go bf23c18a9 deployed via vxgthgmtxj9lziqwwe0mlr0w, then included in 446177cad. Reads iMessage HTML from the pinned ZIP in the existing Package Process. Devbox build passed. Full Package Process, attachment playback, RAW publication and normalization of these sources remain unverified. The two normalized conversations returned 40909 and 4271 rows via the Platform API. Direct RAW lookup for the missing line returned no rows.

Concurrent Platform release 446177cad broke Studio startup. 455eee59a moves Workbench library path initialization ahead of Studio registration. Coolify 9ckpiokwtv8pimggcfpxcetj deployed the fix. Verified live SMS review and normalized conversation lists, and resumed the same open Studio upload batch after confirming it was empty.

November 24 2025 and November 6 and 15 2026 completed through Studio uploads, placement, lint and Process. RAW receipts show 4146, 31 and 31 already present respectively, zero added, SQLite flush confirmed for each. Four backups still in review. Normalized conversation totals still 40909 and 4271. No change to the other holder. No approved RAW destination for iMessage or Voice found in current contracts. See TASK-21 and Engram conv_fWOQixxoT35D_VUiMxbRe.

## Native message readback

TASK-21. Live API 687f55291 and worker 30f4d73e5, schema f2473ed2a, import 68c1f1c63. Studio placement and seven reviewed Process receipts verified. Google Voice added and normalized 703. iMessage added 49,393 RAW records including nine labeled calls. The original printed timestamps remain unconfirmed. Read back each conversation and message page via Workbench API and matched 16 day-boundary samples by source hash, ordinal, text and direction. Counts are records per source, without cross-export identity claims. No changes to the other holder.

BLOCKED ON OWNER — Confirm the zone for each ZIP after the local day comparison. Add a reviewed timezone resolution step for existing unzoned runs before publication. Changing inputs on an existing Process run is rejected. Check media independently. Keep original files intact. Source removal and recoverable duplicate handling in the Platform API specification are outstanding. The seven placements are verified copies. Private transfer ledgers remain outside Git. Engram conv_fWOQixxoT35D_VUiMxbRe.
