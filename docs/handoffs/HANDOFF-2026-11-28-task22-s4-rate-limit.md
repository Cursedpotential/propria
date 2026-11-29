# TASK-22 S4 held-candidate rate limit

## DEAD

Superindex and the standalone dataset reader remain retired.

## PIVOTED

The exact adopted package completed Brain ingestion. Its held-candidate read failed on the Brain throttle before Workbench could open P3. The corrective path uses the completed Brain receipt and waits through the server's rate window on the individual read.

## RULINGS

The owner asked to stay with the same run through P3 and check native Brain pack versions, held candidates and original source spans in VPS Workbench. The applied P2 approval covers its exact source generation and approved plan. P3 publication requires its separate owner decision.

## UNCOMMITTED

The targeted Brain client change is on main in `7265e09689232f1873e4180a42d57a4c8a029b96`. The Proffer worker release `kl9ssay8unehwi4szmuro6ch` was healthy at that revision before resumption. Platform API release `ga1ferh1z2howchbommqqlht` finished at descendant `881340b2658791b19f0a005af259c221d9e06bd1` and was healthy before the browser check. Other working tree edits were preserved.

## BLOCKED ON OWNER

The original Temporal execution closed `completed_with_issues`. Workbench's existing restart update only accepts a file parked after a rejected review. The owner approved resuming from the recorded receipt. The continuation preserved the workflow ID and P2 approval and has a new Run ID. A P3 disposition or Analysis publication still requires a separate owner decision.

## Objective and live evidence

- Monitored the exact run from 17 indexed documents through all 63 on the VPS. Brain reported every document indexed by the end of S3c.
- At 19:38 Eastern, temporal progress reported `completed_with_issues`, member stage `failed`, and `S4 held extraction` failed after Brain returned HTTP 429. No P3 pause or batch key was recorded. No creative content or candidates were submitted to Analysis by this follow-up.
- Temporal history event 137 completed the Brain document activity scheduled at 135. Workflow task 140 processed that receipt and scheduled the held-candidate activity at 141. This is the boundary to verify before any approved reset.
- The Brain client now retries a held read in place on HTTP 429, honoring `Retry-After` and the server's suffixed throttle headers. The same batch keeps its place across rate windows. The completed documents and approved plan remain the input.
- A live read-only S4 pass over the recorded 63 document IDs completed across six rate waits and found 5,954 held candidates. A separate native pass joined all 5,954 distinct candidates to their actual runs. Counts were `_general` version `3` (4,325), `ai_legal_strategy` version `0.1.1` (662), and `ai_personal_history` version `0.2.0` (967).
- The same source mapper checked 5,488 candidates with source text against native IDs and exact offsets in the 225-record generation. All 5,481 comparable single-turn quotes matched. Another 391 candidates had unresolved spans and 75 had no source-text pieces. The original ZIP comparison from the P2 handoff matched all 153 source text turns.
- Reset at workflow task 140 after the owner's approval. The new run ID is `aaa8cbb5-48a8-496c-8f53-e201f16b6f99`. The event 137 Brain receipt was byte-identical to the original. The only running activity on the continuation was `package_extract_held_activity`, so the completed indexing was replayed from history rather than submitted again.
- At 20:00 Eastern, the same workflow reached `awaiting_candidates`, P3 revision 1, with 5,954 held candidates. Workbench in VPS Chrome rendered the candidate review with no alerts. Its actual held-batch response was HTTP 200 and matched exact workflow, package, file, batch, occurrence, version and generation pins.
- Workbench supplied 5,000 candidates with an actual Brain pack and version, and reported its truncation. The rendered batch included `_general` version `3` (3,562), `ai_legal_strategy` version `0.1.1` (571), and `ai_personal_history` version `0.2.0` (867). The remaining 954 were verified in the native read. All 4,659 Workbench source-text spans matched the pinned original ZIP. All 4,652 comparable single-turn quotes matched. Another 341 Workbench candidates had no exact text span available.
- Clicked the ordinary candidate source link in Workbench. It preserved the package, occurrence, version, generation, conversation and ordinal, opened the selected source record, and matched the displayed offset slice to the candidate quote. No P3 decision was submitted.

## References and resumption

- [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22)
- [P2 approval and Brain handoff](HANDOFF-2026-11-28-task22-p2-approval-brain.md)
- [Temporal reset semantics](https://docs.temporal.io/develop/go/workflows/cancellation#reset-a-workflow-execution)

The owner-requested P3 verification is complete. TASK-22 remains in progress for reviewed publication. The 954 candidates beyond Workbench's current response cap remain held and cannot be individually reviewed in that view. Publish typed Analysis records only after a separate P3 decision and exact native commit reference readback.
