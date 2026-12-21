# 5 of 5 · Timeline, graph and work products

Session: 01a296d6-98c0-70d3-b8b0-16a217638e15 · Codex · December 21, 2026

## Assignment for the next chat

Open a person or event, follow its claims and supporting words, and see the resulting intermediate work in the eight living outputs.

**Plan first.** Read this handoff, check current main and the matching Stele work in propria-bhian, then follow the real request from UI to storage. Research the current framework docs only where the implementation needs it. Give Matt a short plan with the first reproducible gap, files to change, steps and live proof before coding. Flag any design decision that needs him. Proceed with already approved work without reopening settled choices.

Start with the existing claim and timeline read path. Use 03 and 04 results for the complete walkthrough. Return a short record of what the owner can open today. Use what is already available while another chat finishes its part.

**Starting point.** E:/AI_Workspace/Projects/Propria on main. Read the root and relevant module AGENTS.md. Paths in the task lists below are relative to modules/Probata/probata/. Reference snapshot 3013e5b12. The observations below are from Dec 20–21 and need a fresh check. [Live Workbench](https://workbench.tilapia-skilift.ts.net/) exposes /openapi.json.

Start with GET /v1/analysis/timeline?view=claims&axis=said. The Dec 21 accepted claim appeared there. Avoid double counting it in undated.

## 5A · Build the chronology from the graph

Related Stele work [TASK-316](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-316), [TASK-315](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-315). Check current scope and owner.

A live Dec 21 claim matched the accepted ID and quote under claims by said time and undated claims. Default events, undated events and claims by occurrence returned zero. One claim appeared twice for different purposes. The place view needs a subject.

**Trace first.** Follow the deployed /v1/analysis/timeline graph query from the selected Workbench view. Compare the actual event and person links from 03 and 04. The separate PostgreSQL projection cannot demonstrate this read path.

**Deliver.** Connect dated events, undated candidates, claims, people and places to the existing UI. Show competing accounts, uncertainty and date ranges. Preserve distinct occurred, said and discovered dates. Link each entry to the original conversation and exact span.

**Expected result.** Verify view=events, view=claims with each axis, view=undated and a subject-scoped place query. Reconcile counts and IDs to graph reads. Reopen a real dated event and a separate undated account without inventing a date. Pass the verified selection to 5B.

**Source entry points**

- `server/studio/__init__.py`
- `modules/workbench/api/app/runtime/analysis_timeline.py`
- `modules/workbench/api/app/service/analysis_timeline.py`
- `modules/workbench/web/src/lib/analysis-timeline.ts`
- `server/timeline/projector.py`

## 5B · Deliver the intermediate artifacts and living outputs

Related Stele work [TASK-318](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-318). Check current scope and owner.

The work-products handler passes an empty package set to a subset check. It suppresses exceptions, treats first ID as latest, uses a digest as updated_at and leaves open counts at zero. Read the working selected-bundle renderer first.

**Trace first.** Trace the real authorized matter, container, adopted packages, revisions and selected publications. Compare route counts to actual bundles and inspect existing Workbench consumers. Determine which artifacts have required inputs.

**Deliver.** Wire the Conversation Analysis Packet, Event Reconciliation Record, Evidence Assessment Card, Issue Analysis Card, Investigation Gap Ticket and Change Impact Record to their existing stages. Feed Evidence and Assertions, Chronology and Events, People and Witnesses, Parenting and Orders, Issues and Proof, Investigation and Discovery, Case Strategy, and Litigation and Hearing Package. Keep contextual AI-chat leads distinct from assessed evidence.

**Expected result.** Show a real nonempty output and trace it back through a typed artifact, reviewed candidate and exact original. Reconcile all eight counts and actual timestamps. Distinguish empty, unavailable and partial views. Replay one full selection from Studio through Workbench, report the first remaining failure and preserve working partial results.

**Source entry points**

- `server/api/intermediate_routes.py`
- `server/analysis/intermediate/store.py`
- `server/analysis/intermediate/views.py`
- `docs/specifications/analysis-graph.md`

## Plugins and skills for this chat

Use these during the work. Load only the skill needed for the next step. If a tool is unavailable, use the existing repo or live service directly, note the gap and keep going.

For this assignment, pair Unified Thinking `evidence` with `reasoning`. Use SurrealDB `surrealdb` for database discovery and `surrealql` for query work.

- **Unified Thinking** — Start before planning. Read `modules/think/skills/think/SKILL.md` and use `modules/think/skills/reasoning/SKILL.md` for decisions. Use sequential orchestration for the work list. For competing options or linked decisions, use a graph and check system-wide and second-order effects. Map claims, people, events and publication revisions. Check how date uncertainty or one revised claim changes the displayed counts.
- **Implementation** — Use Matt Pocock Skills `domain-modeling` for planning and `code-review` on the diff, Andrej Karpathy Skills `karpathy-guidelines` for the smallest effective change, Superpowers `systematic-debugging` for failures and `verification-before-completion` for delivery. Apply pstack `principle-prove-it-works` to the same live check.
- **SurrealDB** — Use the SurrealDB plugin and its relevant native skills for graph work. Discover skills with workspace search and consult `library/README.md` for the analyst or graph adviser role. Inspect real shapes first. Before writes, confirm the configured target with `RETURN [session::ns(),session::db()];`. Trace a real claim through its event or undated branch to its source. Compare graph results with the selected publication and timeline counts.
- **Specialists** — Use backend-data-skills:using-timeseries-databases when reviewing time axes and Geospatial Intelligence for subject-scoped place checks. Use Infrastructure Drift Detector for API or projection mismatches.
- **ReAct validation** — Keep `react_enabled` and `sequential_orchestration` on together. From a living output open a dated event and its source. Check an undated claim separately. Compare visible counts with the authorized records. Record the action, expected and observed result, and any remaining difference. Correct failures and rerun. Keep private source text out of the thinking graph.

## Context and closeout

- **RULINGS** — Matt asked for “Everything a plan before implementation.” Keep the workflow simple. Use existing Temporal for durable steps and human review, LangChainGo for analysis orchestration and RAGFlow for source retrieval. Other tools can fill a demonstrated gap. Use existing configuration and the shared Platform API.
- **DEAD** — No retirement or deletion authorized by this handoff.
- **PIVOTED** — Start with one real selection and expand from working results. A new stack or full-corpus run is unnecessary.
- **UNCOMMITTED** — Planning only. Preserve unrelated checkout edits. No implementation is claimed here.
- **BLOCKED ON OWNER** — None to research and plan. Existing task references do not assign work to another session.

**Targeted Engram references** · read only if needed

- Dec 13 · Workbench claim comparison · conv_vCKv5udhzqvSRjV3YcSo1
- Nov 24 · Manual AI-chat typing test · conv_NwIu9Y0lOAM3qXqx6jwUn

Finish with a short continuation note. Record the source commit, deployed revision if known, live UI steps and results, remaining gap and next action. Keep private case material outside Git. Use the existing authorized record references to reproduce the result.
