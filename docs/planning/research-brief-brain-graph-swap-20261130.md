# Research brief: replacing the Brain, ELT, graph, vector and search (2026-11-30)

> _Byline: Claude Code · Opus 5.5 · 2026-11-30. Owner request 03:17 EST: "Give me a research[brief] for swapping in cognee or basic-memory and helixdb and helix foundry to replace the brain most the elt the graph. Vector and search. Surreal can stay for docs maybe"_

STATUS: RESEARCH ONLY. Do not change code, deploy anything, or create Stele tasks. Recommend; the owner decides.

## Question

Can **Cognee or basic-memory**, together with **HelixDB and Helix Foundry**, replace these parts of Propria?

- the **Brain** (forked `inite-brain`: domain-pack routing, extraction, held candidates and review)
- **most of the ELT** (parsing, chunking, embedding and loading into tables)
- the **graph**, **vector store** and **search**

SurrealDB might stay for documents only. Treat that as an open option, not a decision.

## What exists today (verify each item; do not trust this list)

- **Brain fork:** `modules/Probata/probata/modules/forks/inite-brain/`, upstream pin `5ee96b15`, with `propria/pack-mapping.json` (47 predicates). Known defect: 73% of chunks are routed to `_general`, because the NVIDIA embedder scores 0.06–0.46 against a 0.30 threshold. Codex is auditing the fork (`docs/handoffs/HANDOFF-2026-11-30-brain-fork-override-audit.md`).
- **Engine:** a Go Temporal worker (queue `proffer-desktop-v1`) runs every step. Python steps run as child processes.
- **Stores:** SurrealDB holds data, vectors, graph and evidence (namespaces intake, analysis and evidence). PostgreSQL holds process journaling only. Originals are in B2.
- **Models:** LiteLLM for chat, and `nvidia/nemotron-3.5-embed-1b` for embeddings (one shared definition).
- **Parsers:** SBV is the only full SMS parser. AI chats use Chonkie's neural chunker and get no metadata step.
- **Hosting:** Coolify on OVH VPS servers, with a tailnet boundary. Go services prefer mcp-go plus tsnet.

## Owner constraints any candidate must meet

1. **The goal is the intermediate work products.** These are typed objects tied to their source words: assertion, event candidate, observation, recollection, thought, question and evidence lead. They feed the six artifacts and the eight living outputs (root `AGENTS.md`). A candidate that cannot keep each object linked to its exact source span is disqualified.
2. **Tri-temporal records.** Hindsight is a query filter over accurate times, not walks.
3. **Review before publication.** Only Matt approves P3 candidates. Created works stay correctable and are never evidence.
4. **Packages stay whole.** Detectors only detect; nothing splits a source file.
5. **One of each thing.** One schema, one parser per format, and no parallel stacks or trial deployments.
6. **No hardcoding.** Shared values come from Coolify shared variables.
7. **Self-hosted** on Coolify. A cloud-only product is disqualified.
8. **Keep it simple.** Fewer moving parts than today, not more.

## For each candidate (Cognee, basic-memory, HelixDB, Helix Foundry), find out

- **What it is:** current version, release date, licence, maintainers, activity in the last 90 days and production users. If "Helix Foundry" is ambiguous, say which product you mean and cite it.
- **Data model:** whether it is graph, vector, document or a mix. Typed schema? Edges with properties? Time on edges and nodes, with more than one time axis? Source-span provenance?
- **Pipeline:** what it does with ingestion, chunking, extraction, entity resolution and deduplication. Can extraction be customized per domain, as our packs do? Is there a human-review hold before commit?
- **Models:** can it use LiteLLM (OpenAI-compatible) and our NVIDIA embedder? Does it call any hosted service on its own?
- **Search:** hybrid (BM25, vector and graph), reranking, filters by time and source.
- **Interfaces:** Go, Python and TypeScript SDKs; MCP server; whether it runs as an embedded library or a server; whether it fits as a Temporal activity.
- **Operations:** Docker image, memory footprint, backup, migrations and scale. Our corpus: tens of thousands of messages and thousands of AI-chat turns now, growing to millions.
- **Weaknesses:** open issues, data-loss reports, breaking changes and lock-in.

## Owner's direction (2026-11-30 03:27–03:29 EST). Verify each claim; these are not yet facts.

- **Cognee leads.** basic-memory is the alternative.
- **HelixDB** is a community adapter, but a supported one.
- Cognee "100%" offers temporal awareness, graph, vector, full-text and hybrid search. basic-memory probably does too.
- **All candidates are open source and self-hostable** (owner, 03:29). Confirm the licence and that no feature is cloud-only.
- **Both handle the ELT,** so they could take in everything with no chunking step.
  - This would replace the earlier Chonkie neural-chunking ruling. That is not decided until the research confirms it.

**Owner findings, 03:32:**

- **Cognee is bi-temporal, not tri-temporal.** Its "Temporal Knowledge Graphs" article (cognee.ai, about a month old) covers valid time and transaction time. GitHub issue #3700, "Temporal awareness in the Cognee brain" (about five months old), is still to be read: is it open, merged or on the roadmap?
  - **Check:** can the third axis, when a thing was said, be carried as a typed edge property and filtered on?
- **Helix Foundry and basic-memory both address context management across datasets** (owner, 03:32). The owner calls this possibly our largest unaddressed problem.
  - **Research, for each one separately:** what it does here, how it scopes and joins context across datasets, and whether it fits alongside Cognee or replaces part of it.

**Must-check for the lead option:**

- **Time.** Does it keep three time axes (event, said, recorded), or only one?
- **Source link.** Does each extracted record link to its exact source span, with no chunks?
- **Review hold.** Can candidates be held for owner review before commit?
- **Models.** Does it run with LiteLLM and the NVIDIA embedder?

## Combinations to compare

- **A (lead).** Cognee on HelixDB, with Surreal for documents.
- **B.** basic-memory plus HelixDB, with Surreal for documents.
- **C.** HelixDB plus Helix Foundry only, using our own pipeline code.
- **D.** Keep Surreal, and fix the Brain instead. This is the baseline every option is measured against.

## For the top option only: migration cost

- What moves: the analysis tables, existing claims (~578) and events (~64), the held Brain candidates (5,954), and the vectors (no re-embed if the model is unchanged).
- What code is deleted, and what code is new.
- What breaks: the Workbench P3 review, S5 publication, Holdings and the MCP tools.

## Deliverable

- `docs/planning/research-brain-graph-swap-20261130.md`. Include a comparison table with one row per criterion and one column per combination. Every claim needs a dated source link. Mark anything unverified as UNVERIFIED.
- A ranked recommendation, one paragraph per option, with the reason the top option beats baseline D.
- A list of the questions only Matt can answer.

## Out of scope

Implementation, deployments, schema changes and Stele task creation. Do not resurrect any system in `docs/DEAD-PIVOTED.md` (Neo4j, Weaviate, Superindex and the others).
