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
