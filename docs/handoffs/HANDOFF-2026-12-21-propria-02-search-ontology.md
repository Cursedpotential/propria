# 2 of 5 · Contextual search and SurrealDB ontology

Session: 01a296d6-98c0-70d3-b8b0-16a217638e15 · Codex · December 21, 2026

## Assignment for the next chat

Find every supported instance of a directed statement without treating an unrelated use of the same keyword as a match. Let the owner save that definition for extraction.

**Plan first.** Read this handoff, check current main and the matching Stele work in propria-bhian, then follow the real request from UI to storage. Research the current framework docs only where the implementation needs it. Give Matt a short plan with the first reproducible gap, files to change, steps and live proof before coding. Flag any design decision that needs him. Proceed with already approved work without reopening settled choices.

Start with existing indexed messages. Give 03 and 04 the saved class reference, context lookup and coverage limits. Use what is already available while another chat finishes its part.

**Starting point.** E:/AI_Workspace/Projects/Propria on main. Read the root and relevant module AGENTS.md. Paths in the task lists below are relative to modules/Probata/probata/. Reference snapshot 3013e5b12. The observations below are from Dec 20–21 and need a fresh check. [Live Workbench](https://workbench.tilapia-skilift.ts.net/) exposes /openapi.json.

Owner example from Dec 20, message 2, clarified Dec 21 — distinguish “she told me to die” from “did the phone die?” Apply the same mechanism to topic-specific arguments or expressions of sadness. Check docs/handoffs/HANDOFF-2026-12-21-in-window-search.md.

## 2A · Repair retrieval and message context

Related Stele work [TASK-330](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-330), [TASK-315](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-315). Check current scope and owner.

December 21 shipped in-window search with partial Holdings, Cell and message-body coverage. Three ordinary SMS hits reopened exactly. The newer hybrid and precision paths have independent failures.

**Trace first.** Inspect the deployed OpenAPI and actual results by scope. query_sql_sync at line 405 accepts one positional argument. unified_search lines 204/241 and precision_search lines 449/496/535 pass two. Locate a supported bound-query client. Check vector syntax, response shape and actual service configuration.

**Deliver.** Own the five database call fixes, shared result fields and context lookup. Preserve sender, recipients, time, full source pins and open URL. Retrieve 2–4 neighboring turns around the exact hit in its own thread. Remove the first-page fallback. Distinguish unavailable retrieval from zero matches. Coordinate precision_search.py with 2B.

**Expected result.** Reopen a late real message and compare IDs, attribution and adjacent turns to the reader. Show a working lexical hit plus independent vector and graph results where configured. Report missing coverage explicitly. Hand 2B the working result shape.

**Source entry points**

- `server/analysis/surreal_client.py`
- `server/api/unified_search.py`
- `server/api/precision_search.py`
- `server/api/sms_routes.py`
- `modules/workbench/web/src/app/search/workspace-search.tsx`

## 2B · Make contextual search rules reusable in SurrealDB

Related Stele work [TASK-315](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-315), [TASK-330](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-330). Check current scope and owner.

Owner intent on Dec 20 was to find directed statements while excluding other senses of the same word. The Dec 21 dialog already exists. Search and extraction should use the same saved meaning. The source registry is lightweight and SCHEMAFULL. Runtime schema and loaded rules need checking.

**Trace first.** Read the live definitions and a real class, relation, rule and pack before proposing schema work. The current writer appends JSON to prose and the reader parses the whole description. Only list/create routes were registered. A computed fuzzy flag was ignored. Coordinate file edits after 2A.

**Deliver.** Implement reusable class creation, editing, listing, removal and reloading through the existing search surface. Preserve description, positive and exclusion criteria, speaker/recipient/date scope, aliases, spelling variants and relevant references. Combine actual lexical and fuzzy retrieval with configured semantic retrieval, then classify in context via LiteLLM System One. Expose matched_items, unclear_items and excluded_items with reasons, original text and reopen links. Let extraction reuse the class.

**Expected result.** Use real messages. A directive aimed at the recipient is a match. A phone dying is excluded. Reported speech, quotation and third parties need attribution. Leave ambiguous cases visible. Demonstrate a misspelling that initial exact retrieval missed. Save, reopen, change and rerun the same class. Report which examples actually exist in the corpus.

**Source entry points**

- `sql/surreal/analysis-main/database/schema/tables/ontology_class.surql`
- `sql/surreal/analysis-main/database/schema/tables/ontology_relation.surql`
- `sql/surreal/analysis-main/database/schema/tables/lexicon_pack.surql`
- `sql/surreal/analysis-main/database/schema/tables/lexicon_entry.surql`
- `scripts/load_lexicon_rules.py`
- `server/api/precision_search.py`
- `server/api/search_routes.py`
- `modules/workbench/web/src/app/search/workspace-search.tsx`

## Plugins and skills for this chat

Use these during the work. Load only the skill needed for the next step. If a tool is unavailable, use the existing repo or live service directly, note the gap and keep going.

For this assignment, pair Unified Thinking `diagnose` with `reasoning`. Use SurrealDB `surrealdb` for database discovery and `surrealql` for query work.

- **Unified Thinking** — Start before planning. Read `modules/think/skills/think/SKILL.md` and use `modules/think/skills/reasoning/SKILL.md` for decisions. Use sequential orchestration for the work list. For competing options or linked decisions, use a graph and check system-wide and second-order effects. Trace lexical, fuzzy, vector and graph hits into one ranked list. Compare the effects of filtering before and after retrieval.
- **Implementation** — Use Matt Pocock Skills `diagnosing-bugs` for planning and `code-review` on the diff, Andrej Karpathy Skills `karpathy-guidelines` for the smallest effective change, Superpowers `systematic-debugging` for failures and `verification-before-completion` for delivery. Apply pstack `principle-prove-it-works` to the same live check.
- **SurrealDB** — Use the SurrealDB plugin and its relevant native skills for graph work. Discover skills with workspace search and consult `library/README.md` for the analyst or graph adviser role. Inspect real shapes first. Before writes, confirm the configured target with `RETURN [session::ns(),session::db()];`. Inspect the existing class, relation and lexicon records. Read back a saved exclusion rule and its links after editing.
- **Specialists** — Use Context7 for the installed search client’s parameter binding. Use Infrastructure Drift Detector if deployed routes, index coverage or vector settings differ from source.
- **ReAct validation** — Keep `react_enabled` and `sequential_orchestration` on together. Run the saved rule in Workbench. Open a directed hit and an excluded unrelated use, check neighboring turn IDs, and repeat after reload. Record the action, expected and observed result, and any remaining difference. Correct failures and rerun. Keep private source text out of the thinking graph.

## Context and closeout

- **RULINGS** — Matt asked for “Everything a plan before implementation.” Keep the workflow simple. Use existing Temporal for durable steps and human review, LangChainGo for analysis orchestration and RAGFlow for source retrieval. Other tools can fill a demonstrated gap. Use existing configuration and the shared Platform API.
- **DEAD** — No retirement or deletion authorized by this handoff.
- **PIVOTED** — Start with one real selection and expand from working results. A new stack or full-corpus run is unnecessary.
- **UNCOMMITTED** — Planning only. Preserve unrelated checkout edits. No implementation is claimed here.
- **BLOCKED ON OWNER** — None to research and plan. Existing task references do not assign work to another session.

**Targeted Engram references** · read only if needed

- Dec 20 · Behavioral 4-layer stack, System One decision tiers & NL precision search · conv_k0fMcvurdLbnF1JRIxfRd
- Dec 21 · In-window Workbench search · conv_aMAJkTHI_cN6H1_TF6VZZ
- Dec 19 · Phase 1 and analysis walkthrough · conv_B6IDXSsvyUJzhSwmIJtch

Finish with a short continuation note. Record the source commit, deployed revision if known, live UI steps and results, remaining gap and next action. Keep private case material outside Git. Use the existing authorized record references to reproduce the result.
