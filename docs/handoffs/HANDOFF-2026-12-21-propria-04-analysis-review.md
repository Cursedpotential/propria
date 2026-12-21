# 4 of 5 · Behavioral analysis, claim comparison and review

Session: 01a296d6-98c0-70d3-b8b0-16a217638e15 · Codex · December 21, 2026

## Assignment for the next chat

Let the owner inspect a candidate beside its conversation, understand conflicting model and source signals, and record a review decision that survives reload.

**Plan first.** Read this handoff, check current main and the matching Stele work in propria-bhian, then follow the real request from UI to storage. Research the current framework docs only where the implementation needs it. Give Matt a short plan with the first reproducible gap, files to change, steps and live proof before coding. Flag any design decision that needs him. Proceed with already approved work without reopening settled choices.

Start with the existing claim and SMS sample. Use 02 rules and 03 candidates as available. Give 05 the reviewed IDs, graph edges and unresolved questions. Use what is already available while another chat finishes its part.

**Starting point.** E:/AI_Workspace/Projects/Propria on main. Read the root and relevant module AGENTS.md. Paths in the task lists below are relative to modules/Probata/probata/. Reference snapshot 3013e5b12. The observations below are from Dec 20–21 and need a fresh check. [Live Workbench](https://workbench.tilapia-skilift.ts.net/) exposes /openapi.json.

Read docs/reviews/2026-12-18-message-analysis-and-sentiment.md and docs/handoffs/HANDOFF-2026-12-13-workbench-claim-comparison.md. Evaluate a single stretch before expanding.

## 4A · Evaluate specialists and contextual behavior

Related Stele work [TASK-317](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-317), [TASK-315](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-315). Check current scope and owner.

The Dec 18 SMS run reported 26 messages, two overlapping windows, seven stretches, nine overlap references and 26 pins. The newer BehavioralPipeline lacked an identified caller. It emitted observations with default span 0–1 before verification. Gate results did not control observation construction.

**Trace first.** Compare that working SMS route with 03 and 02. Check available model revisions and benchmark data. The four SamanthaStorm candidates are tether-multilabel-v6, tether-sentiment-v3, tether-darvo-regressor-v1 and healthy-boundary-predictor. Baseline is MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli. Evaluate CGA, lad-multiturn-adversarial, diplomacy_detection, Real-Life Trial Deception and MELD only for tasks their labels support. Names in code do not establish availability.

**Deliver.** Wire one real stretch end to end first. Preserve separate lexical hints and specialist scores. Use the recorded Nemotron Lightning segmentation and Nemotron 3.5 Decision 8B fixed choices where available. Preserve disagreement, preceding triggers, positive conduct, 24–48 hour warmth comparison and Scope 2/3 anchors for deception or gaslighting hypotheses. Apply reasoning then verify spans before publication. Treat classifications as review candidates.

**Expected result.** Show the stretch, source offsets, independent scores, disagreement, decision and resulting review item in Workbench. Report calibration per dataset, including skipped or unavailable runs. Free routine processing. The Dec 20 cheap verification and paid tie-break tiers are optional and do not authorize spend.

**Source entry points**

- `server/analysis/message_discourse.py`
- `server/analysis/behavioral/pipeline.py`
- `server/analysis/behavioral/decision_router.py`
- `server/analysis/behavioral/calibration.py`
- `server/analysis/behavioral/ontology_gates.py`

## 4B · Review claims and compare sources

Related Stele work [TASK-311](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-311), [TASK-313](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-313), [TASK-314](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-314), [TASK-315](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-315). Check current scope and owner.

A previous comparison used LangChainGo and the existing RAGFlow full-text path to return eight context relations. This was retrieval, without a corroboration verdict. The active chat client uses /v1/review/queue. The named P3 preview and planned route registry disagree with active code.

**Trace first.** Follow the production UI through queue, citation detail, decision signal, publish and comparison. Check which candidate types 03 and 4A produce. Inspect the existing propria-ragflow subprocess, real indexed sources and coverage. Preserve any working route.

**Deliver.** Use the active review surface to show the exact original and nearby turns, edit/accept/defer/reject, and resume Temporal. LangChainGo coordinates retrieval through RAGFlow for supporting, conflicting or contextual passages. Show original windows side by side. Separate an evidence lead from a reviewed finding. Avoid counting repeated copies as independent sources.

**Expected result.** Review a real candidate, reload it and reopen the cited text. Repeat the action without duplicate publication. Show the related passages and their individual source versions. Give 05 published IDs and unresolved conflicts.

**Source entry points**

- `modules/engine/agent/claim_pass.go`
- `modules/engine/agent/claim_sources.go`
- `modules/engine/agent/claim_candidates.go`
- `server/analysis/claim_assessment.py`
- `server/api/chat_claim_review.py`
- `modules/workbench/web/src/lib/chat-claim-review.ts`
- `modules/workbench/web/src/components/chats/chat-claim-review.tsx`

## Plugins and skills for this chat

Use these during the work. Load only the skill needed for the next step. If a tool is unavailable, use the existing repo or live service directly, note the gap and keep going.

For this assignment, pair Unified Thinking `debias` with `reasoning`. Use SurrealDB `surrealdb` for database discovery and `surrealql` for query work. Use Temporal `temporal-developer` for workflow changes and `temporal-observability` to investigate a failed or stalled run.

- **Unified Thinking** — Start before planning. Read `modules/think/skills/think/SKILL.md` and use `modules/think/skills/reasoning/SKILL.md` for decisions. Use sequential orchestration for the work list. For competing options or linked decisions, use a graph and check system-wide and second-order effects. Compare specialist disagreements, source dependencies and alternative explanations. Check how a wrong attribution would affect review and publication.
- **Implementation** — Use Matt Pocock Skills `research` for planning and `code-review` on the diff, Andrej Karpathy Skills `karpathy-guidelines` for the smallest effective change, Superpowers `systematic-debugging` for failures and `verification-before-completion` for delivery. Apply pstack `principle-prove-it-works` to the same live check.
- **SurrealDB** — Use the SurrealDB plugin and its relevant native skills for graph work. Discover skills with workspace search and consult `library/README.md` for the analyst or graph adviser role. Inspect real shapes first. Before writes, confirm the configured target with `RETURN [session::ns(),session::db()];`. Follow claim, context, contradiction and review links. Distinguish separate sources from repeated copies and verify the saved decision after reload.
- **Specialists** — Use Context7 for LangChainGo and RAGFlow APIs and backend-data-skills:using-vector-databases for retrieval issues. Use Infrastructure Drift Detector if model routes or running worker versions differ.
- **ReAct validation** — Keep `react_enabled` and `sequential_orchestration` on together. Run one real stretch, open related passages in Workbench and verify the review decision and linked source versions after reload. Record the action, expected and observed result, and any remaining difference. Correct failures and rerun. Keep private source text out of the thinking graph.

## Context and closeout

- **RULINGS** — Matt asked for “Everything a plan before implementation.” Keep the workflow simple. Use existing Temporal for durable steps and human review, LangChainGo for analysis orchestration and RAGFlow for source retrieval. Other tools can fill a demonstrated gap. Use existing configuration and the shared Platform API.
- **DEAD** — No retirement or deletion authorized by this handoff.
- **PIVOTED** — Start with one real selection and expand from working results. A new stack or full-corpus run is unnecessary.
- **UNCOMMITTED** — Planning only. Preserve unrelated checkout edits. No implementation is claimed here.
- **BLOCKED ON OWNER** — None to research and plan. Existing task references do not assign work to another session.

**Targeted Engram references** · read only if needed

- Dec 18 · Two-pass conversation sentiment · conv_edn3heXHjoqKhtlPNGfLx
- Dec 20 · Behavioral 4-layer stack, System One decision tiers & NL precision search · conv_k0fMcvurdLbnF1JRIxfRd
- Dec 13 · Workbench claim comparison · conv_vCKv5udhzqvSRjV3YcSo1

Finish with a short continuation note. Record the source commit, deployed revision if known, live UI steps and results, remaining gap and next action. Keep private case material outside Git. Use the existing authorized record references to reproduce the result.
