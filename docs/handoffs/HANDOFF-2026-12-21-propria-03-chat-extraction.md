# 3 of 5 · Multi-pass chat extraction, entities and events

Session: 01a296d6-98c0-70d3-b8b0-16a217638e15 · Codex · December 21, 2026

## Assignment for the next chat

Turn one approved conversation into individually reviewable claims, people, event candidates and evidence leads. Preserve the details missed by a summary.

**Plan first.** Read this handoff, check current main and the matching Stele work in propria-bhian, then follow the real request from UI to storage. Research the current framework docs only where the implementation needs it. Give Matt a short plan with the first reproducible gap, files to change, steps and live proof before coding. Flag any design decision that needs him. Proceed with already approved work without reopening settled choices.

Use an existing approved conversation or 01’s selection. Reuse 02 when available. Give 04 the run, candidates and source links. Use what is already available while another chat finishes its part.

**Starting point.** E:/AI_Workspace/Projects/Propria on main. Read the root and relevant module AGENTS.md. Paths in the task lists below are relative to modules/Probata/probata/. Reference snapshot 3013e5b12. The observations below are from Dec 20–21 and need a fresh check. [Live Workbench](https://workbench.tilapia-skilift.ts.net/) exposes /openapi.json.

Read docs/handoffs/HANDOFF-2026-12-13-free-multipass-ai-chat-extraction.md for the real comparison and private example location. Two readers once agreed on an incorrect role despite an exact quote. Verify meaning as well as text.

## 3A · Extract the details from AI chats

Related Stele work [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22), [TASK-314](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-314), [TASK-311](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-311). Check current scope and owner.

The existing Temporal workflow ExtractApprovedChatClaims calls one Python activity. It selects first-person sentences, skips questions and emits assertions with zero model calls. Qwen2.5 0.5B and 1.5B copied whole windows but recovered 0/10 and 0/7 annotated units on different samples.

**Trace first.** Recover the private November 24 annotated examples via the December 13 handoff. Compare the existing LangExtract adapter, available zero-cost models and LangChainGo call path on one approved window. Identify what the current assertion-only review model can persist.

**Deliver.** Extend the existing Temporal path. Pin speakers and overlapping target/context turns. Detect mentions with spaCy or Presidio, then extract individual assertions, event candidates, observations, recollections, thoughts, questions and evidence leads. Give an independent omission pass the original and first results. Preserve qualifiers, speaker, reported speech, exact offsets and alternate interpretations. Keep assistant suggestions distinct. Hand 3B typed spans and 04 pending candidates.

**Expected result.** Show the original, first-pass units, second-pass additions and remaining misses against the annotated units. Publish real candidates to the review queue. Reopen one and replay without duplicates. Count wrong roles, missing details and fabricated units. Keep unknown facts unknown.

**Source entry points**

- `modules/engine/chatshistory/claims_workflow.go`
- `server/analysis/chat_claim_runs.py`
- `server/api/chat_claim_review.py`
- `modules/engine/agent/claim_pass.go`
- `server/tools/extractors/entity_events/langextract_extractor.py`

## 3B · Link people, places and events

Related Stele work [TASK-315](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-315), [TASK-316](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-316), [TASK-340](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-340). Check current scope and owner.

The separate normalized-message extractor stages comparison results. The approved-chat path produces assertions. Two registry entries existed, yet the accepted claim had zero mentions and zero describes_events links. Check whether its words support any before adding them.

**Trace first.** Trace an actual mention and a supported event from 3A or a separate annotated conversation. Identify the authoritative registry and Analysis graph writer. Compare staged results with typed record contracts. Inspect stored fields and relations before proposing DDL.

**Deliver.** Connect source mentions to reviewed identities, retaining unresolved aliases and competing interpretations. Draft separate event candidates with participants, place, time expression, supporting claim and exact source. Preserve occurrence time or range, statement time and discovery time. Keep separate accounts of one event linked.

**Expected result.** Show a person from two actual mentions, an unresolved name and a supported event. Reopen each span, retain uncertainty and verify graph edges by readback. Give 04 and 05 the record selectors and relation names.

**Source entry points**

- `server/temporal/entity_event_activities.py`
- `modules/engine/extraction/flow/conversation_workflows.go`
- `server/tools/extractors/entity_events/langextract_extractor.py`
- `server/api/entity_routes.py`
- `server/analysis/chat_claim_runs.py`

## Plugins and skills for this chat

Use these during the work. Load only the skill needed for the next step. If a tool is unavailable, use the existing repo or live service directly, note the gap and keep going.

For this assignment, pair Unified Thinking `systems` with `reasoning`. Use SurrealDB `surrealdb` for database discovery and `surrealql` for query work. Use Temporal `temporal-developer` for workflow changes and `temporal-observability` to investigate a failed or stalled run.

- **Unified Thinking** — Start before planning. Read `modules/think/skills/think/SKILL.md` and use `modules/think/skills/reasoning/SKILL.md` for decisions. Use sequential orchestration for the work list. For competing options or linked decisions, use a graph and check system-wide and second-order effects. Map a turn to its distinct candidate types, speakers and shared spans. Compare extraction recipes on the same annotated window.
- **Implementation** — Use Matt Pocock Skills `domain-modeling` for planning and `code-review` on the diff, Andrej Karpathy Skills `karpathy-guidelines` for the smallest effective change, Superpowers `systematic-debugging` for failures and `verification-before-completion` for delivery. Apply pstack `principle-prove-it-works` to the same live check.
- **SurrealDB** — Use the SurrealDB plugin and its relevant native skills for graph work. Discover skills with workspace search and consult `library/README.md` for the analyst or graph adviser role. Inspect real shapes first. Before writes, confirm the configured target with `RETURN [session::ns(),session::db()];`. Inspect candidate, mention, identity and event records with their actual edges. Check that replay keeps distinct interpretations and does not duplicate records.
- **Specialists** — Use Context7 for LangExtract and Temporal integration. Use People Discovery only for existing authorized identity-resolution work when a mention is ambiguous.
- **ReAct validation** — Keep `react_enabled` and `sequential_orchestration` on together. Compare both passes to the annotated units. Reopen a candidate from the queue, verify its exact offsets and speaker, then replay and compare IDs. Record the action, expected and observed result, and any remaining difference. Correct failures and rerun. Keep private source text out of the thinking graph.

## Context and closeout

- **RULINGS** — Matt asked for “Everything a plan before implementation.” Keep the workflow simple. Use existing Temporal for durable steps and human review, LangChainGo for analysis orchestration and RAGFlow for source retrieval. Other tools can fill a demonstrated gap. Use existing configuration and the shared Platform API.
- **DEAD** — No retirement or deletion authorized by this handoff.
- **PIVOTED** — Start with one real selection and expand from working results. A new stack or full-corpus run is unnecessary.
- **UNCOMMITTED** — Planning only. Preserve unrelated checkout edits. No implementation is claimed here.
- **BLOCKED ON OWNER** — None to research and plan. Existing task references do not assign work to another session.

**Targeted Engram references** · read only if needed

- Dec 13 · Free multipass AI-chat extraction · conv_7O6QDT_QUJ32MKrEQ9fDJ
- Nov 24 · Manual AI-chat typing test · conv_NwIu9Y0lOAM3qXqx6jwUn
- Dec 13 · Workbench claim comparison · conv_vCKv5udhzqvSRjV3YcSo1

Finish with a short continuation note. Record the source commit, deployed revision if known, live UI steps and results, remaining gap and next action. Keep private case material outside Git. Use the existing authorized record references to reproduce the result.
