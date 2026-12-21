# 02 · Contextual search, meaning and reusable ontology

Session: 01a296d6-98c0-70d3-b8b0-16a217638e15 · Propria · December 21, 2026

## Direction for the active chat

Continue Propria assignment 02 in this chat. Read docs/handoffs/HANDOFF-2026-12-21-recovery-02-search.md from current main or the attached copy. It updates the earlier brief. Keep your working changes. Prove the search Matt asked for, from plain language through retrieval and classification to the original words. Let the same definition drive extraction. Show what was searched, missed, excluded and uncertain. Preserve the working search dialog. Expand your plan against the original decisions and acceptance checks before more implementation. Show me missed requirements, current proof, and the next concrete fix. Use the listed plugins, then verify the result in the real Workbench. Carry forward unfinished items explicitly.

### First update, then build

Matt's direction was “Everything a plan before implementation.” He wanted each owner to expand the assignment so requirements survive the handoff. Treat the earlier two tasks as starting points. Work through your assigned requirements in useful increments. Keep this in your existing plan. No separate status application, new service or additional review committee.

1. Check current remote main, the shared checkout including uncommitted changes, and the deployed revision independently. Compare your branch and recent receipts. This review examined 7ef951aa4 and updates through b03c19043. Live releases can differ. Preserve other lanes' work.
2. Read the decisions below, current task bodies and recent comments, followed by the relevant callers, schema, writer and UI. Use primary framework docs for the versions actually installed. Seek the exact prior ruling before introducing a new design. Explain any genuine conflict and get Matt's decision on architecture or irreversible changes. Carry on with independent work.
3. Show one compact plan mapping each original requirement to what works, what is missing, the smallest change, expected result and owner. Identify what is already implemented but waiting for deployment or live proof. Describe what your previous plan missed. Do not rework verified paths just to fit this document.
4. Execute approved work in the existing app. Start with a real reproduction. Follow the same selection through storage, API and UI. Check a failure or ambiguous case too. A useful partial result can ship with its exact limitations. Maintain a short list of unsatisfied requirements, including dependencies on other chats.

### Scope and direct sources

- Repository E:/AI_Workspace/Projects/Propria. Read relevant AGENTS.md and local AGENT_MEMORY.md where present. Relative module paths in this handoff start at modules/Probata/probata/. Top-level docs/handoffs, docs/decisions and docs/specifications/PRP files start at the repo root.
- [Workbench](https://workbench.tilapia-skilift.ts.net/) · [served OpenAPI](https://workbench.tilapia-skilift.ts.net/openapi.json). Trace actual responses and retain exact existing version pins privately. No additional case material belongs in Git.
- Stele project propria-bhian. [TASK-330](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-330) · [TASK-315](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-315) · [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22). Read related items for context. Respect existing ownership. These links do not reassign them.
- Read Probata docs/specifications/analysis-graph.md, especially §§2–6, and the relevant rows in docs/contracts/intermediate-work-products.md. Use docs/specifications/work-product-capabilities.md IDs 006, 041, 046, 049, 107 for relevance, episode and topic retrieval, incomplete context and coverage. These are suggested starting rows. Follow affected dependencies beyond them. Record what is deferred, who owns it and the applicable boundary. Respect existing limits on substantive forensic and legal action.
- Dec 14 owner's integration decision at root docs/specifications/donors/adoption-contract.md, commit 44c673ce2. Carry one investigation across the existing RAGFlow Go fork, native SBV conversation and attachments, Timesketch comparison and source-linked output in Workbench. Use the shared Platform API, Temporal for durable steps and review, LangChainGo for analysis orchestration and SurrealDB for the typed graph. Existing PostgreSQL operational state, native storage and the graph have distinct roles.

### Engram retrieval keys

Read the relevant messages, prioritizing owner language over summaries. Skip copies of the old assignment inside the conversations.

- Dec 21 · Contextual search and saved SMS rules · conv_ggvJ5P3MnNZvy5cex4Dde
- Dec 21 · In-window Workbench search · conv_aMAJkTHI_cN6H1_TF6VZZ
- Dec 20 · Behavioral 4-layer stack, System One decision tiers & NL precision search · conv_k0fMcvurdLbnF1JRIxfRd
- Dec 19 · Phase 1 and analysis walkthrough · conv_B6IDXSsvyUJzhSwmIJtch
- Oct 18 · Workbench rebuild · conv_xssJlRjuVdQGKp5FK2658, opening handoff. Relative time, side-by-side conflicts and reversible correction.
- Nov 16 · conv_ijQJ3txhfp5dMcu3t5Sov, messages 68 and 70 in the Oct 30 donor thread. Recover approximate dates from AI chats and check contemporaneous conversations and SMS. Preserve original statements.

## Start with Matt's actual question

Read Dec 20 Engram message 2 in conv_k0fMcvurdLbnF1JRIxfRd. Matt wants to ask in ordinary language for every time a particular person told him to die, while excluding messages about a phone dying. He also asked for topic-specific fights, sad exchanges and spelling variants. A match on “die” only supplies a lead. Identify who said what to whom, in which sense, at what time and with which surrounding exchange. Let the owner inspect exclusions, correct the meaning and reuse it for extraction.

First reproduce this in the normal signed-in Workbench, from the existing search box. Write down exactly which controls, extra fields, IDs, or configuration steps the owner must understand. If the owner has to invent a rule before trying the question, the primary workflow is incomplete. Do not tune to one word, one relationship or one corpus.

## What changed and what to inspect first

The Dec 21 search dialog, structured search_rule and additive registry work exist. TASK-315 records real rule readback, five-turn context and two additional spelling hits. A prior System One request failed with an upstream 401. Later commits changed authentication, decision-model selection and saved-class listing. A recent GET /v1/search/ontology-classes returned one item. Reproduce the full current query and examine receipts before attributing any remaining problem to credentials.

New development during this audit changed the UI and model routing. b03c19043 adds question-only submission and dd6a4ef0c adds configurable direct OpenRouter alongside LiteLLM. Verify the active provider, approved data handling and cost, model pin, supported response format and UI release. A submit button does not demonstrate that the engine understood the question. Do not send private material to a new provider for a test.

At the audited snapshot, read these specific paths rather than relying on the first review.

| Observation | Required check or correction |
|---|---|
| modules/workbench/web/src/app/search/context-search.tsx previously required a saved rule. b03c19043 now allows a question alone, while dirty edits still block submit. | Run a question immediately. Make saving optional and support revising a meaning without losing results. Check both UI and API. |
| server/api/precision_search.py around 191–234 sends the whole query into retrieval, keeps message IDs for classification, and sets related non-message rows aside. | Trace natural language → target, terms and filters → actual returned records. Separate the instruction from what must occur in the source. State exactly which sources receive sense classification. |
| Automatically generated variants require tokens of length 4–24, so “die” gets none. Only 24 additional terms are queried. Generation uses limited edits despite the distance setting. | Verify short terms, morphological forms, misspellings, phrases and user aliases against real hits. Check whether a promising variant was skipped. Show actual recall gain and preserve intentional spelling. |
| Windowed retrieval is capped before sender/date filtering. Additional queries can truncate independently. Offset pages depend on recalculating a changing pool. | Check a rare targeted hit beyond the first pool. Push scope filters down or reliably continue retrieval. Deduplicate by pinned occurrence across lanes without merging independent repetitions. Surface truncation and test stable pagination. |
| Filters around 153–188 use substring matching and parse zone-less dates as UTC. | Resolve the actual people, aliases, group recipients, holder, direction and address roles. Test an inclusive owner-facing end date late in the local day. Show ambiguous or unresolved attribution. |
| Stage two calls decide per row. An LLM error marks subsequent rows unavailable. Quoted speech or third-party targets have their own class. | Compare actual request, model response, label and UI reason. Distinguish abstention, provider failure and wrong meaning. Quote attribution depends on the requested meaning. A search for reports may specifically want quoted speech. Inspect latency before selecting bounded batching. |
| load_search_class was referenced by search-module callers only in the inspected Python server. | Trace the actual extraction request and receipt. Demonstrate 03 or 04 consumes the same saved definition, rather than copying a prompt. Check alternate clients and newer code before declaring a missing caller. |

## 2A · Complete the real search

1. Preserve a single search surface. Retain Holdings pre-intake, Cell files, selected ingested messages and chats, and available graph records with clear scope. Check the adopted search backend and indexing coverage first. Identify which sources are absent, unindexed, unavailable, searched only lexically or fully classified. An empty result cannot stand in for an unavailable index.
2. Build a compact, editable interpretation of the question. Include speaker, recipient, topic/action, positive meaning, explicit exclusions, time basis and source scope. Use the configured lexical/fuzzy, vector and graph paths for complementary recall. Check actual embedding model, dimension, authenticated client, query syntax and returned shapes. Preserve exact paths and match reasons. Verify a literal match and a paraphrase through the shared Platform API and existing Chats agent.
3. Open the exact hit with its own thread, version and neighborhood. Use the repaired message_context helper. Check both ends of a thread, late hits, identical timestamps, group conversation and attachment-only turns. Use two to four surrounding turns as the initial context, with a clear route to the full exchange. For chats carry the original question, reply and correct branch. A surrounding statement cannot become the target.
4. Expose matched, excluded and unclear groups with understandable reasons, individual links and counts. Keep provider or scope failures visible in coverage. Preserve query, filters, selected hit, scroll and return route across opening the original, SBV and timeline. Explain the limit if “all” cannot be established.

## 2B · Share one saved meaning across search and extraction

Read the configured SurrealDB target and actual ontology_class, ontology_relation, lexicon_pack, lexicon_entry and structured rule records. Check behavior definitions, deployed schema and rule loader output. The owner approved additive tables and a structured field in the Dec 21 thread. Do not revert to JSON hidden in description or create a parallel ontology.

Use the existing class and rule lifecycle. Preserve human-readable definition, positive and negative examples, aliases, variants, lexicon and relationship references, applicability, subject, temporal scope and rule revision. Reopen, edit, rerun and retire an authorized rule without breaking the meaning of historical runs. Pin the applied criteria or version in the result and extraction receipt. Provide 03/04 a callable interface and actual readback. Make it usable when a question is asked before a class exists.

Dates need an explicit basis. “Messages sent in March” differs from “events in March described in later chats.” Use message time for the former, event intervals and pinning from 03–05 for the latter. Let a user find exchanges near an uncertain event and inspect the chosen window. Preserve unresolved alternatives, especially for before/after and same-day references.

## Evidence and demonstration

- Root docs/handoffs/HANDOFF-2026-12-21-in-window-search.md and docs/planning/TASK-330-unified-search-and-marmot-20261216.md. Compare commits 9162eada6, d10a942c9, ad7017767 and 6c38f4647 with the running build.
- server/api/{unified_search,precision_search,search_routes,sms_routes}.py, server/core/llm.py, server/analysis/surreal_client.py, modules/engine/contextsearch/object.go, scripts/load_lexicon_rules.py and modules/workbench/web/src/app/search/{workspace-search,context-search}.tsx.
- On authorized real data, show a directed use, unrelated device sense, reported speech, ambiguity, misspelling and another topic where available. These categories are expectations, not invented case facts. If a class is absent, record it untested. Compare returned IDs with a small independently inspected source range. Count missed, wrong, duplicated, unclassified and skipped items separately. Compare plain question versus saved-rule replay and demonstrate at least one hit reopened from extraction. IC03–05, IC08, IC14, IC16 apply here.
- Hand 03 and 04 the actual rule reference, interpretation, span schema, coverage and supported scopes. Hand 05 a reproducible saved investigation and time window. TASK-315 still includes the reviewed human-message to AI-chat relationship in 04.

## Tools and validation

Use Unified Thinking from the start. Read modules/think/skills/think/SKILL.md and reasoning/SKILL.md under the same skills directory. Use sequential orchestration for the task, systems for the specific question and a graph for linked alternatives, dependencies or cross-source disputes. Examine system and second-order effects. Use ReAct for live validation with react_enabled and sequential_orchestration on. For each deliverable, take a real action, observe its result, compare with the expectation, correct a failure and repeat. Keep concise test findings, references and decisions in the run, with private case content outside hosted reasoning graphs.

Use Matt Pocock diagnosing-bugs and code-review, Karpathy Guidelines for simplicity, Superpowers systematic-debugging and verification-before-completion, and pstack principle-prove-it-works. Use Engram, Stele and Propria Search for context. On graph work use SurrealDB workspace with surrealdb and surrealql skills. Inspect actual data shapes and use the analyst or graph adviser for a modeling question. Resolve the configured target and verify session namespace and database before authorized writes. Use Context7 for actual client binding and search APIs, vector-database skills for retrieval, and Infrastructure Drift Detector for index, model and released API discrepancies. Load specific tools when needed. If discovery fails, use the existing authorized client, code and live reads and say exactly what could not be tested.

## Leave the next chat a reproducible result

Record the smallest exact user journey, previous failure, current result, tested scope and limits. Distinguish source, commit, deployed revision, live behavior and owner decisions. Use authorized reference IDs or receipt locations instead of case text. Keep a short requirement-to-proof list and identify the next unresolved step. Update the existing Stele item and exact session handoff. Before compaction preserve the last good selector, current blocker, files under edit and next check. No new bulk runs, provider charges, destructive changes or evidence promotion are implied.

- **DEAD** — No new retirement directed by this handoff.
- **PIVOTED** — Preserve verified progress. Restore the omitted workflow obligations and extend the active plan.
- **RULINGS** — Recover the original decisions above. Proposed task sequencing and diagnostic checks here are implementation guidance.
- **UNCOMMITTED** — This document changes no application behavior. The shared checkout had concurrent edits at review time. Recheck before writing.
- **BLOCKED ON OWNER** — None for research and planning. Use existing decisions for verification and keep any genuinely new owner disposition separate.
