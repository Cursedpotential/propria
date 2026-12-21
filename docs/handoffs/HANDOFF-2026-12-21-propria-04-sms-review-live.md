# Assignment 04 · Same-thread SMS comparison and stretch review

Session: 01a29792-e37e-7220-8209-f32af9832243
Date: 2026-12-21

- **DEAD** — None.
- **PIVOTED** — Selected the two-message stretch at positions 21–22 of the completed December 18 discourse receipt after today's fresh five-message inference completed segmentation and stopped at the free decision provider. The saved receipt came from the same verified SMS thread. Its selected messages are source material for the observation. The older claim's context hits retain their existing links.
- **RULINGS** — Matt approved coordinating TASK-311 and TASK-314, fixing SMS comparison and proving one real review survives reload and request replay. Scope ordinary processing to the existing free routes.
- **UNCOMMITTED** — Source changes are on main. Other sessions' working-tree changes were preserved.
- **BLOCKED ON OWNER** — A fresh disposition on the separate pending AI-chat account still needs the owner's decision.

## Verified

- `55cde8123` opens only the saved assessment message at its recorded normalized revision. Workbench's **Open message in context** shows the selected turn and two nearest turns on each side in its own thread. All five displayed a source version. The real live comparison returned one selected row and HTTP 409 for a stale pin. It ran on the release that also served the SMS review schema.
- `1dadb7ed1` stages and reviews message observations through the existing candidate queue and Temporal decision workflow. `86a7d7856` selects an explicit boundary from a saved completed run, scoped by a verified message in the same thread. The saved receipt was `initial-message-discourse/v3`, 26 versioned messages and seven stretches. Both selected originals had readable text, RAW and version links, and sender revisions. Staging twice returned one pending candidate.
- The initial edit request returned HTTP 409. Analysis readback showed the candidate pending without a saved command. `ac696e554` executes the guarded UPDATE through the existing checked writer. The previous SDK call constructed a lazy builder without running it. A rollback-only check against the actual row established that the stored command can be written under the guarded predicate.

## Publication and replay

- Workbench API `fa8cf8b4b` persisted the existing edit command. The worker transaction rejected the protected SurrealQL variable `$event`. The candidate stayed pending. An Analysis read verified one queued command and zero decisions, observations or item revisions. A rollback-only diagnostic against the exact command reached the deliberate rollback after the rename.
- Main integrated the rename at `6d507e8ae`. Worker release `c35113c9c` used the unchanged compiled worker input `f6b4957fc464` and finished under Coolify deployment `g1dnonfpe4iuoseruuhflhj6`. API release `e74d89001` incorporated the shared SQL change and the earlier guarded write. The same saved command reached the live worker with one admission wait and completed successfully.
- The first retry returned HTTP 503 while the command waited for the worker. Candidate readback confirmed `edited`, published revision 2, and two exact source turns. Temporal reported `completed`. Replaying the original action, body and request key returned HTTP 200 with the one existing decision and the same observation record. A second Analysis read matched both IDs and found one decision and only revisions 1 (extraction) and 2 (correction). The observation retained two source spans and source revision references.
- Workbench's SMS stretch screen showed **Observation published · Revision 2** and two source references before and after a full reload. The reviewed edit describes the two visible turns. The initial model description remains in revision 1. The exact private candidate and review request live in the authorized session. No extra model run was needed to finish this proof.
- The historical AI-chat claim's candidate detail previously timed out and returned HTTP 502. On `fa8cf8b4b`, a fresh request returned HTTP 200 in 14 seconds with accepted state and its version pin. The separate pending AI-chat account returned HTTP 200 in 15 seconds with its own version pin. A later transient 502 overlapped an API rollout. A causal diagnosis for the earlier read failures remains unverified.

## Remaining assignment and acceptance checks

| Requirement | Current proof | Next check and owner |
| --- | --- | --- |
| P3 queue, comparison, source authority and durable review (IC07, IC14–16) | Workbench reopened the exact SMS thread and showed both source-versioned turns of the selected stretch. Repeated staging yielded one candidate. The historical AI-chat claim reopened on the shared release after earlier timeout and 502 reports. | 04 verifies the terminal result, browser reload, same-key replay, prior revision, exact-source link and unchanged record count. Verify Back, mobile and the full WaitingOnYou route before retiring any older queue caller. |
| AI-chat assertion, context and provenance (IC03–04) | 03 has a real pending account and linked pending event. 04 verified the account detail returned a version pin. The accepted historical claim establishes what was said. | 03 and 04 run the linked account through existing review controls when an owner decision is available. Preserve speaker, uncertainty and the distinction between account timing and event timing. |
| Comparison, independence and time resolution (IC05–06, IC13–14) | The stored comparison has candidate context leads, and exact same-thread SMS access is verified. This stretch is from the same thread and has not been judged to independently support or contradict the historical claim. | 04 uses 02's retrieval and 03's relative account to find independently dated original sources. Review competing intervals, reporting chains, materially incompatible propositions and alternatives side by side. Pass the reviewed source revisions and impact dependency to 05. |
| Behavior and context coverage (IC08–10, IC16) | A versioned two-turn description and its original model receipt are reviewable. The bounded edit excludes the model's reading beyond the selected turns. | 04 verifies the specialist branch on one supported episode, with exact criteria, abstention, alternative readings, and ordinary or positive counterexamples. Broader benchmark results and the Behavior & Patterns workflow are still unverified. |

The prior plan omitted the second, cross-source review and its temporal dependency. CAP-019, 036–037, 061–062, 066, 068 and 108 are central to that incremental check. Keep a candidate unresolved when the approved originals cannot distinguish the alternatives.

## Coordination

[TASK-311](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-311) and [TASK-314](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-314) retained their lane ownership. Lane 02 supplied the same-thread reader. Lane 03 delivered the combined API and worker. Lane 05 coordinated the shared server-only decision hotfix with its Timeline rollout. Use the exact saved private candidate, source versions and decision receipt from this chat for reproduction. Case identifiers and message bodies remain in the private workspace.
