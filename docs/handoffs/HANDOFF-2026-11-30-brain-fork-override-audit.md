# HANDOFF 2026-11-30 — Brain fork override audit (for Codex)

Written by Claude Code (Opus 5.5) at the owner's request, 00:50 EST. Stele TASK-22 (project `propria-bhian`).
Engram: `conv_0vJmrj0toHs9M5QK5e0ic`, which holds the owner's words for 2026-11-29 and 2026-11-30.

## DEAD

- Superindex
- Weaviate
- Neo4j
- Agno and AgentOS
- Xplorer
- walks
- Portkey
- Authentik
- Keycloak
- Infisical
- n8n

Removal of the last five landed 2026-11-30 under TASK-298, apart from the engine couplings. See `docs/DEAD-PIVOTED.md`. Do not revive any of these.

## PIVOTED

AI chats get no metadata step. They are split with Chonkie's neural chunker, the owner's choice, and then sent to the Brain so its domain packs can pick them up.

## RULINGS (owner, verbatim where quoted)

- "there was code that was written... a second layer of code on top of the original upstream code that overrode good code with half-written code. Some of that may have been removed. But it was there."
- "this is the ideal thing for codex to look at."
- Root `AGENTS.md` HARD RULES apply:
  - Cross-reference Engram and Stele.
  - Commit when settled.
  - No temporary deployments.
  - No extra guardrails.
  - Keep it simple.
- The workstation is for editing and git only. Analysis, builds and tests run on the VPS devbox.
- Use real files through the real workflow. Test runs are recorded so they can be cleared later.
- Only Matt makes P3 review decisions. Do not press Approve. Do not publish.

## UNCOMMITTED

Nothing from this lane. The P3 speed fix landed as `4e260ee41` and is deployed.

## BLOCKED ON OWNER

- Choice of routing fix: classifier, threshold, or pack descriptions. The audit below should decide this first.
- Brain admin key for S5 publication: mount the existing key or mint a new one.
- The worker image build fails on a test that still expects the literal bucket `salem-data`.

## Objective

Analyze our Brain fork against its upstream pin and find where our layer overrides working upstream code with incomplete code. This is read-only analysis. Change nothing; recommend.

## Evidence so far

- **Routing defect.** 73% of candidates went to `_general`: 4,325 of 5,954 (strategy 662, personal-history 967). Run on 11-28, package `pkg_b0acbecdf0d6dcf6ec5f3edd`, 63 chunks, 153 turns.
- **The defect reproduces.** A loop over the 63 real chunks, using the Brain's own embedder and rule, matches live routing exactly.
  - Our fork's NVIDIA embedder scores chunks against pack descriptions at 0.06–0.46.
  - The pass mark is 0.30, so 45 of 63 chunks get no domain pack. Many of them are clearly custody or court material.
- **Ranked hypotheses:**
  - H1: the embedder and threshold mismatch above.
  - H2: `_general` runs on every chunk regardless of routing.
  - H3: the pack descriptions are too narrow.
- **Ruled out:** a parallel Propria-side router. Only the Brain chooses packs, and the pilot extractor is never called.
- **The Brain supports more than one pack per chunk.**

## The task

1. Diff `modules/Probata/probata/modules/forks/inite-brain` against its recorded upstream commit (`5ee96b15`; see `UPSTREAM.md`) and its git history. List every file and function our side added or replaced, with the commit and date.
2. Classify each one:
   - restores or extends upstream correctly
   - overrides working upstream code with something incomplete (stubs, TODOs, hardcoded values, skipped steps, swapped components)
   - dead, with no callers
3. Look hardest at routing, embedding, pack matching, extraction and review. In particular: did we replace upstream's embedder or matching method? What does upstream use, and with what threshold?
4. Find override code that was later removed but left residue behind: config, thresholds, pack descriptions.
5. For each override, recommend keep, fix, or revert to upstream. Prefer reverting to working upstream behaviour.
6. State whether reverting the embedder or matching layer alone would likely fix routing. Test it on the 63-chunk loop on the devbox.

## Deliverable

- `docs/planning/brain-fork-override-audit-20261130.md`, committed.
- A comment on TASK-22 with the top findings.
- A labelled summary in Engram `conv_0vJmrj0toHs9M5QK5e0ic`.

## References

- Brain fork: `modules/Probata/probata/modules/forks/inite-brain/` (the `propria/pack-mapping.json` file maps 47 predicates)
- Brain activities: `server/temporal/package_brain_activities.py`
- Publish (S5): `server/temporal/package_analysis_publish.py`, `package_brain_commit.py`, `package_analysis_mapping.py`
- Held review: `server/review/held_batch.py`
- Contracts: `modules/Probata/probata/docs/contracts/brain-reviewed-publication.md`
- Earlier handoffs:
  - `docs/handoffs/HANDOFF-2026-11-28-task22-*.md`
  - `docs/handoffs/HANDOFF-2026-11-29-task22-p3-paging-native-commit.md`

## Resumption

The audit decides the routing fix. The owner then picks the fix. After that, the fix is proven on a real AI-chat test run through the full workflow, with the pack distribution before and after.
