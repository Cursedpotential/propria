# Failure modes to test

**Design review checklist · 21 December 2026 · Codex**

| ID | Failure | Observable safeguard |
|---|---|---|
| G1 | Identical text collapses different disclosures or chunk overlap duplicates one occurrence | Compare native branch, turn and intervals. Replaying preserves IDs. A new source occurrence remains distinct. |
| G2 | An exact quote receives the wrong speaker, sentiment, negation or role | Inspect surrounding words, speaker, target and an adjudicated correct and incorrect reading. Preserve unsupported or unavailable checks. |
| G3 | A classifier always agrees or always disagrees | Measure both missed errors and false alarms on held-out real readings. Count absent checks separately. |
| G4 | Names split by capitalization or unrelated people merge under one spelling | Use scoped alias choices and genuine collision cases. Keep identity, label and alias separate. |
| G5 | The common topic, participant or address merges recurring events | Compare distinct instances, hierarchy, timing, denied and planned actions. Allow an unresolved outcome. |
| G6 | A later discovery contaminates an earlier knowledge view | Reopen the same report as of both times and inspect the supporting statements. Preserve unknown dates. |
| G7 | An identity and event appear to confirm one another or copied stories count as independent evidence | Trace source dependencies, suppress circular reinforcement and show independent source groups. |
| G8 | Undo breaks historical URLs, drops relationships or erases subsequent edits | Compare every membership and source path before and after merge, replay, split and reversal. Surface conflicts. |
| G9 | A partial run appears complete or an unavailable source is silently substituted | Show incomplete coverage and pinned failure. Verify version, exact source and replay on recovery. |
| G10 | A model run publishes findings, leaks material or silently changes provider | Check task settings, review history, provider receipt and source boundaries. Keep publication owner-controlled. |
