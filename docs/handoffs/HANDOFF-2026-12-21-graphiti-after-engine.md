# Assignment 05 · Graphiti after the Go agent handoff

Session: 01a29ad1-c074-7011-b31e-ecd811693a4d
Date: 2026-12-21 · Private transcript and Gemini notes in Engram conv_5cmK_VC2jD5_ZGd1a7xTL · Stele TASK-296 and TASK-316

## Stop point and scope

- **DEAD** — Manually driving individual windows in Codex, internal task-to-task HTTP, automatic suppression of conflicting accounts and assuming a stored statement proves an event. Do not revive the retired Graphiti deployment.
- **PIVOTED** — Matt paused 05 while another agent rewrites the Go engine and LangChainGo workflow. No release hold from 05. This is a documentation checkpoint only. Wait for the foundation handoff before implementation. Preserve the other agent's work, the original receipts and all pending reviews.
- **RULINGS** — Extend that engine after ingest, normalization and basic extraction work. Use reusable Go capabilities as scoped LangChainGo tools. Invoke bounded Python processes as needed. Integrate the Graphiti fork with native SurrealDB and the existing detection and behavioral tools. Graph first, then Timeline.
- **UNCOMMITTED** — No application changes in this checkpoint. Shared checkout contains other work. Use the authoritative remote revision and explicit paths. Preserve unrelated files and indexes.
- **BLOCKED ON OWNER** — No immediate question. Keep the dated-event decision deferred. No permission here to run new inference, decide identities, publish findings, change case data, migrate tables or release software. Additional work depends on the foundation handoff.

## What to inherit

Read [the other agent's plan](HANDOFF-2026-12-21-langchaingo-processing-plan.md) at d5ff59585 and its later receipts first. It supersedes the earlier single-queue interpretation. The following is the target. Verify what shipped.

1. One Platform API accepts Workbench tasks, progress requests and human decisions. Carry the caller's authority to direct Go calls, RPC or private pipes. Multiple agents and concurrent instances share libraries. Separate durable jobs, histories, authorizations and budgets. Keep model and tool I/O outside Temporal replay. Avoid model calls for deterministic transitions.
2. Ingest ends with a committed, reopenable source/version and explicit coverage or failures. Pass its receipt to extraction without ingesting again. Start with AI chats and native messages. Other inputs should implement the same source contract.
3. The plan routes extraction to `PROFFER_PROCESSING_QUEUE`, interactive decisions and explicit assessment to `PROFFER_INTERACTIVE_QUEUE`, older histories and background jobs to the existing queue. Five windows total across conversations share one memory budget. One Temporal activity per window calls extract, check omissions, save. Reuse verified Dragonfly snapshots, persistent model and database connections and a loaded NLP model. Keep retries idempotent and checkpoint by source and recipe.
4. Extraction ends at the database commit. Pending drafts remain visible. Decisions persist independently. Assessment has its own explicitly invoked agent. Preserve old decisions and replay. Verify no new review waiters, legacy queries, source return, timings and retry safety before retiring polling. Audit embedding and search writes separately.

## Library and design inventory

- **Base** — Go, LangChainGo, Temporal Go SDK, existing Proffer worker and step runner, Platform API, Workbench, SurrealDB 4 with established SDK and SurrealQL patterns. Reuse Studio, SBV, Chonkie and the approved reader for exact materialization. At the version check the engine pinned LangChainGo v0.1.15 and v0.1.18 was the upgrade target. Check the new owner's go.mod, toolchain and build receipts. No upgrade was performed by 05.
- **Four capabilities Matt selected** — agents and tools, chains with bounded parallelism, structured output parsers, callbacks for timing, calls, errors and progress. Preserve Temporal's concurrency budget. A parser checks structure. Validate meanings, actor roles, dates and spans independently.
- **Extraction candidates** — use the existing LangExtract adapter for grounded spans and evaluate Outlines for constrained generation where supported. Use Pydantic for typed payloads. Review spaCy omissions, existing ONNX Runtime, NLI, discourse, sentiment, role, behavior and detection specialists with 03/04. Keep model and prompt versions, parameters, ordering, modes, warnings and cost visible. LiteLLM routing and ContextForge MCP output repair are options for malformed replies. Keep originals, log repairs, validate again and retry only failed units. No plugin installation or model selection was established here.
- **Graph donors** — Graphiti / graphiti-core is the intended adaptation. Locate the maintained fork, pin its upstream revision and inspect real writers before changing it. No active fork location was verified in this lane. Mem0 is a comparison for entity linking. Neo4j Bloom and Obsidian local graph are interaction references. Timesketch informs timeline investigation. These references imply no additional production datastore.

## Gemini's Graphiti advice and the decisions still open

The Gemini discussion concerned adapting Graphiti. No Gemini model fork was confirmed. Preserve these four proposals and check them against the actual fork.

1. Implement or reuse a SurrealDB GraphDriver for episodes, entities, edges, traversal, retrieval, filters and persistence. Map to existing records and relationships. Inspect greentic-chronicle-ext only as a possible reference. Verify driver support and version before committing to maintenance.
2. Extend typed nodes and edges with the original source/version, episode and turn or message identity, exact quote spans with explicit offset units, role, review status, known_by and known_at plus the supporting disclosure. Round-trip reference_time and filter by recorded time and actor knowledge. Recheck the projection concern raised as Graphiti issue 1661 on the selected version.
3. Intercept both deduplication and invalidation. Inspect decide_edge_against_candidates, apply_temporal_invalidation and resolve_edge_contradictions. Matching endpoints and reworded facts may describe distinct occasions. Preserve all statements, competing explanations, revisions and qualifiers. Propose duplicates, corrections, repetition and conflicts for review. Never silently expire or overwrite an earlier account because a later one differs. Gemini's quoted benchmark was unverified.
4. Let specialist tools emit structured, source-linked candidates. Evaluate JSON episodes versus a direct typed write adapter. EpisodeType.json may still invoke extraction. Check for duplicate inference, altered quotes and silent merges. Limit stronger resolution calls to unresolved cases. Test retrieval using candidate blocking, lexical and vector search, reciprocal rank fusion and cross-encoder reranking. The alternative discussed was selectively porting typed extraction, resolution and ranking into native SurrealDB if maintaining a full driver proves unsuitable. Keep that as a comparison, not a simultaneous second implementation.

## Time, sources and normalization

- Occurred is the event or validity interval. valid_at and invalid_at can describe applicability. Recorded is the source creation or sending time. reference_time can anchor relative wording. Known is when a particular person demonstrably learned a particular proposition, with source, range and confidence. created_at and expired_at track system history separately. A backfill, recipient field or later discovery does not establish earlier knowledge.
- Preserve literal relative dates, precision, fuzzy intervals, unknown dates, time zones and provenance. Do not invent a day or assign the statement time as the event time. Compare strict contemporary records, retrospective disclosure and hindsight without leaking later aliases, summaries, embeddings or memberships.
- AI chat is personal narrative, disclosure, emotional context, questions, allegations, recollections and leads for evidence to locate. Keep assistant context separate. Independently extract native messages, concrete actions, plans, cancellations, speakers, targets, recipients, referenced people and transmission paths. Distinguish a recorded message from proof of what it asserts. Compare only after source-specific extraction. Context and repetition do not establish independent corroboration.
- The current default is the owner's selected counterpart, identified privately in Engram. Resolve it through configuration and reviewed identities. Provide an explicit selection for others and separate normalized tables per configured scope when requested. Keep RAW retention, reviewed Keep decisions, identity resolution, clock approval, normalization and downstream analysis distinct. Reuse the same parameterized library. Keep deployment settings and credentials in runtime configuration and secrets. No names, phone numbers, table destinations or server addresses embedded in reusable logic.
- The observed trackedSMS query in smsraw/thread_selection.go used a single distinct person across tracked threads. A read found two threads with one counterpart. Adding another could make the existing scope ineligible. Inspect native_normalize.go, retained.go, fn::normalize_run and readers before extending. Do not conflate backup holder with conversation counterpart. Verify isolation, aliases, ambiguous identities, group exclusions and replay before any additional person is processed.

## Acceptance and resumption

- Reconcile [assignment 05](HANDOFF-2026-12-21-continuation-05-timeline.md), receipt P5-05-694d94298 and all 45 assigned capabilities against the updated releases. Follow TASK-316, TASK-317 with 04, then TASK-318 after both. Keep TASK-22, TASK-314 and TASK-315 source contracts. Verify the actual Graph, Timeline, People and exact-source return in Workbench.
- First compare a saved real passage and a native message against the new tool contract without submitting a new run. Confirm the original text reopens. Then check atomic claims, feelings, needs, reflection, intention versus occurrence, attribution, repeat disclosures, missing details, contradictions, alternate readings and source independence. Treat triangulation or gaslighting signals as reviewable hypotheses with contrary material. No automatic diagnoses or findings.
- Start Graph from a person, proceeding, subject or event. Use readable complete captions, type and review status, selective expansion across pages, accessible full text and exact source plus neighbors. Avoid clipped sentence fragments, raw IDs and false event labels. Verify UUID person selection, Discovery, actor-specific as-of views, conflict preservation and correction impact. A correction should identify affected outputs and preserve older versions.
- Six intermediate artifacts feed eight living products. Track the Conversation Analysis Packet, Event Reconciliation Record, Evidence Assessment Card, Issue Analysis Card, Investigation Gap Ticket and Change Impact Record. Carry traceable revisions to Evidence and Assertions, Chronology and Events, People and Witnesses, Parenting and Orders, Issues and Proof, Investigation and Discovery, Case Strategy, and Litigation and Hearing Package.

## Evidence and unfinished work

- Historical baseline only. Main d004339f1 and 97f2a45b2, worker c7fd86c1e and API 6e203a0d5. Six histories replayed. The private Go command reopened an existing two-window receipt. The Workbench request instead expanded to seven and returned 500 after submission. The test was canceled and cancellation confirmed. Some work may have run. The correction returned 409 on changed pins. A clean new end-to-end run remained unverified. Avoid automatic retries or a new cost merely to prove a point.
- Keep the paused 15/34 comparison separate from the older whole-chat parent. [Recovery receipt](HANDOFF-2026-12-21-studio-window-recovery.md) records the original 33/34, 277 drafts and recovered projection of 34/34, 278 distinct drafts. Do not rerun the recovered window. Distinguish queue delay from provider time.
- The two compiled artifacts were verified in private Docker Hub. Sanitized runtime backup and restore proof remain open. The API image contained sensitive build metadata and a filesystem match. Keep raw layers private and coordinate remediation. No runtime upload by this lane. No new work on that during the pause.

## Resumption update · embedding coverage · December 21 evening

Matt reported the other agent finished and authorized a small, efficient follow-up. This supersedes the wait above for this check. [The live handoff](HANDOFF-2026-12-21-langchaingo-processing-plan.md) at 43f4e7295 records five concurrent processing windows, 118 cited drafts and zero new review waiters. It leaves embedding coverage open. No new extraction, provider call, deployment, schema change or backfill was made for this check.

**Live result.** Workbench had vector search enabled. The deployed unified search queried chat_passage. The registry selected Nemotron 3.5 Embed 1B with 2,048 dimensions and its configured compatible cache identity. Analysis held 63 passages in one package and 63 window rows. Of 943 cited AI-chat candidates, all 44 distinct source chunk pins matched. There were zero vector length and window byte-count mismatches. Five neighbors came back and included the stored seed. This checks index access and source identities. It cannot establish fresh query embedding, semantic quality, exact span correctness, complete corpus coverage or cross-source recall. The live message, claim and analysis_candidate schemas had no direct vector fields. A separate index elsewhere remains possible.

**Next integration.** Reuse the existing index and agent infrastructure. Inventory native-message retrieval and current writers before adding any persistence. First measure one reviewed message against its multiple RAW occurrences. Key reusable embedding computation by authorized scope, exact input bytes and full embedding configuration including model revision, query versus passage role, dimensions and preprocessing. Reference its result from every source occurrence and version. Recheck permissions, corrections and as-of dates per occurrence. Fourteen backups of one statement still represent one statement. Keep independent corroboration separate.

Add segments, summaries, claims, events, document sections, entity descriptions and attachment content as their source contracts are ready. Join lexical, vector, relationship and timeline matches before reranking and verifying original sources. The current graph search in unified_search.py searches claim quotations. It cannot alone demonstrate who knew about an appointment before denying notice. Test that question across sources with cited earlier knowledge, the later account, contrary context and unknowns. Reuse deterministic Go functions where possible. Treat the suggested agent list as roles on shared infrastructure. The supplied cross-conversation section ended mid-sentence.

### Repeat the check

Run this in an authorized Analysis session. A match checks the complete chunk pin. Counts exclude candidates without a citation chunk. The binary length check assumes the current float32 window encoding.

```surql
-- Read-only coverage check for the authorized Analysis database.
-- Returns aggregate counts only. No provider requests or writes.
-- Run for the current corpus. For large deployments, scope both sources to the same authorized package.
LET $p = SELECT package_id, occurrence_id, version_id, generation_id, plan_ref, plan_revision, plan_digest, archive_member, chunk_id FROM chat_passage;
LET $c = SELECT VALUE payload.citation FROM analysis_candidate WHERE source_kind = 'ai_conversation' AND payload.citation.chunk_id != NONE;
LET $refs = array::distinct($c.map(|$r| {package_id:$r.package_id, occurrence_id:$r.occurrence_id, version_id:$r.version_id, generation_id:$r.generation_id, plan_ref:$r.plan_ref, plan_revision:$r.plan_revision, plan_digest:$r.plan_digest, archive_member:$r.archive_member, chunk_id:$r.chunk_id}));
LET $bad = SELECT VALUE id FROM chat_passage WHERE array::len(embedding) != embedding_dim;
LET $bad_windows = SELECT VALUE id FROM chat_passage_window WHERE window_count < 1 OR bytes::len(window_vectors) != window_count * embedding_dim * 4;
LET $seed = SELECT id, embedding FROM ONLY chat_passage LIMIT 1;
LET $nearest = IF $seed != NONE {
    SELECT id, vector::distance::knn() AS distance FROM chat_passage
    WHERE embedding <|5,100|> $seed.embedding ORDER BY distance
} ELSE { [] };
RETURN {
    cited_candidates: array::len($c),
    distinct_cited_chunks: array::len($refs),
    matched_source_pins: array::len(array::intersect($refs,$p)),
    unmatched_source_pins: array::len(array::complement($refs,$p)),
    indexed_packages: array::len(array::distinct($p.package_id)),
    stored_passages: array::len($p),
    dimension_mismatches: array::len($bad),
    malformed_window_rows: array::len($bad_windows),
    neighbors_returned: array::len($nearest),
    self_in_top_five: IF $seed != NONE { $seed.id IN $nearest.id } ELSE { NONE }
};
```
