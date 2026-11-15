# Intermediate intelligence: re-evaluation of the plan

> _Byline: Claude Code · Opus 5.5 · 2026-11-15. Owner request 13:56–14:04 EST: "reevaluate. And tweak the plan." This is a review and a revised plan. No code, deployment or rewrite of the other files in this folder happens until Matt picks the options in section 4._
>
> **Labels.** **[owner]** = Matt's words or rulings, with date. **[code]** = checked in the repository on 2026-11-15, with path. **[Claude]** = my finding or proposal; Matt can veto it.
>
> Brain paths are relative to `modules/Probata/probata/modules/forks/inite-brain/`. Python paths are relative to `modules/Probata/probata/`.

## 0. Answer first

- **[Claude] The plan built the intermediate layer beside the Brain, not inside it.**
  - Matt's rulings make the Brain the extraction engine, with custom logic going in as packs.
  - The earlier plan instead made a separate Python store with 31 record types the main home of extracted knowledge, and treated the Brain as a place to copy results to later.
- **[code] Nothing intelligent has run yet.**
  - The live result is 153 "source accounts", 61 recovered drafts and 4 packets, with zero model calls.
  - The source accounts are the text turns, copied.
  - This layer has extracted no assertion, recollection, event, conflict or behaviour label from real data.
- **[code] Two Nov 14 documents claim more than exists.** See F5.
- **[code] "LangExtract integrated directly into the Brain" is not true in code today.**
  - The Brain's extraction stages are hard-wired, with no plug-in point (`src/ai/extractor-runner.service.ts`).
  - Its one supported door for an outside extractor is a pack whose indexer runs in `external` mode (`src/ai/domain-packs/manifest.ts:155-185`).
  - The earlier plan already aimed at that door (`server/analysis/intermediate/brain_adapter.py`). What it got wrong is not the door. It is who owns the records, which vocabulary is used, and that nothing reached the Brain.
  - I found no record of who said LangExtract could run inside the Brain. The nearest is Codex on 2026-11-13: LangExtract before the Brain, with the Brain's packs extended so the results share its vocabulary. Lanes searched: Engram, the Claude and Codex session logs. The Docstore and memsearch were not searched; both need sign-in here.
- **[Claude] Keep:** the ELT path, the 225 canonical records, the 61 exact draft revisions with source spans, and the conversation readers and cards. These are real and were checked live.
- **[Claude] Change:**
  - Extraction, knowledge records, conflicts, the timeline and the review state move into the Brain, through packs plus a few Brain code changes.
  - The Python layer shrinks to what the Brain cannot hold: full created-work text, and the legal-side deliberation and draft branches.
- **Decided [owner 2026-11-15 14:17]:** option B, with the Brain's own extractor also running for comparison, plus model reviews and multipass extraction (sections 4 and 5).

## 1. What the new requirements are for

The handoff's eight "queries that define successful behavior" (`Graph_Semantics.md`) state the purpose better than its 31 type names. Each row below gives what the query is for, what answers it today, and whether it has ever run on real data.

| # | The question it must answer | What it is for (in this case) | What answers it today | Run on real data? |
|---|---|---|---|---|
| Q1 | Every statement about one event, including incompatible accounts and how each speaker knew | Comparing Matt's recollections, Katrina Kinzel's messages and filings about the same exchange | Brain: ai_chat `recollects`, `event_occurred`, `recalls_uncertainly`, `asserts`, `reports`; competing facts (`src/ingest/conflict-resolver.ts`). The Python layer has types only | No |
| Q2 | A behaviour hypothesis with supporting and contrary episodes | The approved `ep_*` labels (love bombing, parental blocking, cooperation, repair…), symmetric, per episode | Brain ai_chat v0.2.0 `ep_*` predicates [owner 2026-11-12 13:37 approved]. "Hypothesis" is guidance text, not a stored state | No; ai_chat eval 3 of 6 (`propria/RUNTIME.md:42`) |
| Q3 | Affectionate messages against adverse events, without turning overlap into motive | The comparison Matt asked for, with counterexamples kept | Brain valid-time facts and `event_before`/`event_after`. Nothing stores the comparison itself | No |
| Q4 | How an allegation travelled, showing unknown links | Who said what to whom, before it reached a filing | Brain `reports`, `quotes`, `attributes_to`, `interacted_with` | No |
| Q5 | Strategies that are viable, conditional or dormant, with prerequisites, decisions and draft branches | Keeping two years of legal thinking without the latest idea erasing older ones | Python layer types only; Legal-desktop `StrategyNote` (`modules/Legal-desktop/api/legal_workspace/domain/strategy.py`) | No |
| Q6 | What a report depended on at its knowledge snapshot | Reproducing an older conclusion exactly | Brain `knownAt`/`atInstant` reads (`propria/TEMPORAL.md`), not yet verified on the hosted server. Python layer: captured-input manifest | Python manifest yes (4 packets); Brain no |
| Q7 | Which reports or draft paragraphs need review after a source correction | Stopping stale conclusions from staying in drafts | Python layer: exact-revision dependency traversal (`server/analysis/intermediate/views.py`). Brain: supersession journal | Tests only |
| Q8 | Why an item is source-checked without claiming it is true | Keeping "extracted correctly" apart from "established" | Python layer review overlay; Brain candidate status and commit | Python tests only |

### 1b. Terms that must never be mixed up

Matt, 2026-11-15 14:33: "make sure you understand the difference between what's potentially evidence and what's a claim. What's an event? What is going to be looked for in the evidence? What has to be testified to… make sure you don't fuck that up."

| Term | What it is | What it is not | Example |
|---|---|---|---|
| **Source** | The original thing as it exists: an AI chat export, a phone backup, an email, a filing, a photo | Not a finding. Its existence proves only that it exists | Katrina Kinzel's phone backup |
| **Potential evidence** | A primary source (an actual message, document, photo, recording or record) that Matt may later promote **[owner rules: context, then analysis, then evidence; evidence is its own namespace and empty until he flags something]** | **Never an AI chat or anything derived from one [owner]**. Nothing is evidence until Matt promotes it | An actual text message from Katrina Kinzel |
| **Claim (assertion)** | What someone said is true: speaker, exact words, when they said it, how they knew | Not a fact. A claim being made is not the claim being true. A filing "proves the statement was made, not that it is true" (handoff) | "Parent A voluntarily declined the visit" in a filing |
| **Recollection** | A claim from memory: what is remembered, when it was remembered, and the stated certainty | Not an event. The date it was remembered is not the date it happened | "I remember waiting almost an hour" |
| **Event** | The real-world occurrence being reconstructed, with its time (often uncertain), people and place | Not any one account of it. Several claims and records point at one event, and they can disagree | The June 17 exchange |
| **Support / contradiction** | What is looked for in the evidence: a scoped link saying this source supports or contradicts this exact claim or event, and why | Repeating a claim is not support. Several retellings by one narrator are one origin. AI retellings are never independent | A later message showing the exchange happened two hours late |
| **Testimony** | What a person must say under oath from their own knowledge. **[Claude, general explanation, to be checked against Michigan law in the legal phase]** That covers Matt's own recollections and observations, and laying the foundation for an exhibit (who made it, how it was obtained, that it is what it claims to be) | An AI chat where Matt recounts events is not testimony and not evidence. It is context that shows what he could testify to and points to originals that may corroborate it **[owner 2026-10-18: AI clues may retrieve independent human-message originals]** | Matt testifying he waited at the exchange, plus the message log that corroborates it |

What follows for the build **[Claude]**:

- Extraction records claims and recollections with the speaker and the source. It never records them as events or facts.
- Event candidates link to the claims and records that describe them. They are separate records.
- Support and contradiction are always about one exact claim or event, and they never promote anything.
- Promotion to evidence is Matt's action on a primary source only. An AI chat can never be promoted.
- **[owner 2026-11-15 14:34]** "Claims and stories and events can still be relevant or irrelevant to be pushed through the system. To the next phase, but there's always that that barrier. That distinction."
  - Claims, stories and events get the same relevance checkbox and can move on to analysis.
  - Moving forward never makes them evidence. That barrier stays: evidence is only a promoted primary source, in its own namespace.
- **[owner 2026-11-15 14:35, partly cut off in transcription]** "All of the things created in. Transitional things. That are needed for the legal analysis… that is heavily related to what we're discussing right now."
  - **[Claude, my reading]** The intermediate products the legal analysis needs sit on the analysis side of the same barrier. They are built over claims, events and promoted evidence, and they never become evidence themselves.
  - Those products are the six intermediate artifacts (conversation analysis packet, event reconciliation, evidence assessment, issue analysis, investigation gap, change impact) and the eight living work products.
  - Each one must show, for every item it uses, which kind it is: a claim (with speaker), an event, a promoted primary source, or something that needs testimony.
  - Example: an evidence assessment card lists the claim, the sources that support or contradict it, and whether each source is promoted evidence or only context. The Litigation and Hearing Package draws only on promoted evidence plus the testimony each item needs.
- The labels must keep three times apart: when it happened, when it was said or recorded, and when it became known.

**Created works** come before all of these **[owner 2026-11-11 22:18]**. They are the one item that has run: 61 exact draft revisions, checked against the source.

### 1c. Does the system extract what the eight work products need? No, not yet

**[Matt 2026-11-15 14:35]** "But does our system properly? Extract what's necessary to populate those works."

Status from the live receipt (2026-11-14) and the Brain map (2026-11-15). "Not checked" means I have not verified it either way.

| Work product | What it needs extracted | What exists today | Gap |
|---|---|---|---|
| 1 Evidence and Assertion Ledger | Claims and recollections with speaker, exact words, hedge, how they knew, statement time; source spans | Canonical turns (225 rows) with roles; 61 created works with exact spans. No claims or recollections extracted | All claim and recollection extraction (phases 3a and 3b). The Brain has the predicates (`asserts`, `reports`, `recollects`, `recalls_uncertainly`) but no character offsets or typed qualifiers (Brain changes 1 and 2) |
| 2 Chronology and Event Dossiers | Event candidates, with time and its precision, people and place; links to the claims describing them; identity reconciliation | Nothing extracted. The Brain has `event_occurred`, `event_before`, `event_after`, `participated_in` and valid time | Event extraction; event identity rules for recurring exchanges; Timesketch choice (question 4) |
| 3 People, Witnesses and Knowledge | Named people per ADR-0101 (device holder, senders, `unresolved: <raw id>`); who knew what and when; who reported to whom | AI-chat roles only (user/assistant/tool). The Brain has entities and `interacted_with`, `reports`, `quotes` | Person naming for AI chats and messaging; the messaging lane (SBV fork, G20) is not finished |
| 4 Parenting Time and Court Orders | Order terms, obligations, effective dates; scheduled, offered, exercised and made-up time | Not checked. No order-extraction recipe or pack predicates found in this review | An order and obligation extractor and vocabulary (the Brain `legal` pack has 5 predicates, not checked for fit) |
| 5 Issues, Allegations and Proof | Issues; allegations and responses; support and contradiction per claim; contradiction candidates | The Brain has competing facts, `contradicted_by` and `memory_support`. Nothing extracted | Scoped support links per exact claim (analysis phase) |
| 6 Investigation and Discovery | Open questions, leads, missing information, custodians | Nothing extracted | Questions and leads as pack predicates or analysis records |
| 7 Case Strategy | Each theory, strategy, condition, assessment, decision and draft branch from two years of chats | 61 created works recovered; no strategies, theories or decisions extracted. Python types exist only as contracts | Strategy extraction from AI chats (context) and their Legal-desktop home (phase 7) |
| 8 Litigation and Hearing Package | Promoted evidence, the testimony each item needs, foundation details, exhibits | Evidence namespace empty by design; no testimony or foundation fields anywhere | Comes last; needs promotion and the legal phase |

**[Matt 2026-11-15 14:36]** "Does everything move through the pipeline in a way that will feed those things?" Not yet. The path breaks at six points **[code / receipts]**:

1. **Intake.** Only one AI-chat package has reached canonical records. Human messaging is in the SBV lane and unfinished (G20). Geo sits apart in `analysis.geo`. Documents, images and court orders have not been run on this path (not checked further).
2. **Chunking.** There is no chunk step after canonical records (G18 open, no chunk receipt).
3. **The Brain.** It is not connected. Document ingest is switched off, and no package has been sent to it.
4. **Review.** There is no review surface for Brain candidates yet, no relevance checkbox and no per-file metadata approval.
5. **Views.** The eight living views read the Python intermediate store (`server/analysis/intermediate/views.py`), not the Brain. In option B they must read the Brain.
6. **Analysis and evidence.** There is no analysis step and no promotion step. The evidence namespace is empty by design.

Phases 1–5 in section 5 close breaks 2–5, in that order. Break 1 needs the other source lanes (messaging, documents, court orders) brought onto the same path; break 6 comes after review works.

**[Claude]** What exists today is the base layer: exact source text, roles and created works. Everything the work products are made of starts at phases 1–3b. Human messaging, documents and court orders have not been run through this path at all.

## 2. Where the existing plan went wrong

### F1. It reconciled against the Python server code instead of the Brain

The owner quotes below come from the decision records and plans, as recorded there; several are the recorder's wording of what Matt said.

- **[owner 2026-11-09 14:43–14:59]** The work step uses the INITE Brain "modified with the custom domains… mostly as custom domain packs or changes to existing Brain packs." An API is wired to Brain functions, "each step and each result previewable."
- **[owner 2026-11-09 18:32]** "R1 FIRST: reconciling the design against the SurrealDB layout and the Brain is done before anything else." "The Brain holds most of the logic."
- **[owner 2026-11-10 05:12]** Extraction is "parse, then chunk, then send to the Brain, which does the actual extraction."
- **[owner 2026-11-11 13:17, `docs/OWNER-RULES.md`]** "The Brain is the extraction engine for this pipeline… its output fills Claims & Knowledge, the Context and Knowledge workbenches, the Timeline and the Graph tab."
- **[owner 2026-11-13, `docs/planning/context-card-20261113/PLAN.md`]** The Context card order: "extract and normalize; chunk; ingest; then extract through the Brain, which only takes small chunks."
- **[code]** `RECONCILIATION.md` maps every one of the 31 types to Python code (`atoms.py`, `ai_context.py`, Legal-desktop). The Brain appears only as an "ingress" with limits.
  - `IMPLEMENTATION.md` made `propria.platform` the home of every record.
  - It made LangExtract plus a LangGraph planner the extractor.
  - It treated the Brain as an optional later copy.
- **Rulings that point the other way, which F1 must weigh:**
  - **[owner 2026-11-11 22:22, as recorded]** "probably a": the Brain receives the Tier 1–2 output and "does not re-extract raw text."
  - **[owner 2026-11-13 12:15]** "make the Go engine into a LangChain agent." Codex also recorded Matt's direction that preprocessing and recovering created works happen before the Brain.
  - So running LangExtract outside the Brain is not itself the fault.
- **[Claude] The fault is narrower:**
  - the Python store became the home of extracted knowledge instead of the Brain;
  - a second vocabulary was made;
  - the Brain owns neither the documents nor the review;
  - nothing ever reached the Brain.
- **[Claude] The rulings also disagree with each other.** 2026-11-10 and 2026-11-13 say the Brain does the extraction; 2026-11-11 22:22 says it does not re-extract. That is the decision in section 4.

### F2. A second vocabulary beside the approved one

- **[code]** The approved, installed pack is `packs/ai-chat.pack.json` v0.2.0: 37 predicates per its install receipt (17 kept and 20 added), plus guidance and fixtures **[owner 2026-11-12 13:37]**.
- **[code]** The earlier plan generated a second pack, `packs/intermediate-context.pack.json`, with 19 predicates. Each one is just "source passage: X" for a record type (assertion, strategy, question…): no guidance, no examples and no entity types.
- **[code]** It also re-implemented behaviour observations and annotations as Python types, although the approved `ep_*` predicates already cover them.
- **[code]** An uncommitted `server/analysis/intermediate/recipes.py` (1,900+ lines) hand-writes prompts, examples and held-out sets outside the pack. That is the job of a pack's `extractionProfile.fewShot` and `evalFixtures`.

### F3. The run produced copies, not knowledge

- **[code]** `LIVE-READBACK-20261114.md` records "zero model calls." The 153 `source_account` records are the 153 text turns, which already exist in the 225 canonical rows.
- **[Claude]** The live milestone proves the plumbing: transport, B2 storage, canonical rows, the readers and the 61 drafts. It does not prove any intermediate intelligence.

### F4. Existing pieces left out of the mapping

| Existing piece | What it already does | In the earlier plan? |
|---|---|---|
| Brain conflict and supersession (`src/ingest/conflict-resolver.ts`, `fn::resolve_fact`, `contradicted_by` edges, `get_competing_facts` and `detect_contradiction` MCP tools) | Competing accounts and candidate contradictions | No |
| Brain entity resolution (`src/ingest/entity-resolver.service.ts`, LLM judge, `entity_merge_log` with review state) | Identity reconciliation for people and events | No |
| Brain support graph (`memory_support`, migration 0116; `GET /v1/facts/:id/provenance`) | Support and contradiction links with provenance | No |
| Brain temporal reads (`asOf` valid time, `knownAt`, `atInstant`; migration 0173) | As-of queries and snapshots | Mentioned as a limit only; the earlier plan built its own snapshot envelope |
| Brain timeline and connections (`/v1/entities/:id/timeline`, `/connections`) | Timeline and graph reads | No |
| Split extraction design (`docs/planning/unity-conversion-20261109/SPLIT-EXTRACTION-DESIGN.md`) **[owner 2026-11-11 22:18 "we need a split system"; 22:22 "probably a"]** | Tier 0 rules, Tier 1 router and NER, Tier 2 LangExtract, Tier 3 reasoning; cost filtering | No |
| Context-card plan (above) | The owner's stage order | No |
| Timesketch | Primary timeline application **[owner 2026-10-18, P1]**. Open owner choice: whole (A) or part plus likeness over Surreal (B) | No |

### F5. The Nov 14 documents are not accurate

**[code]** These are all uncommitted:

- `docs/planning/brain-consolidation-plan-20261114.md` says "Status: Implementation complete." In its own section 11 it lists the Brain client, document creation, pack install, candidate submission, indexer and consolidation as "Stubbed."
  - It cites `server/analysis/intermediate/brain_consolidation.py` and `server/temporal/intermediate_brain_consolidation.py`. Neither file exists.
  - It labels G18 (chunking) "✅ COMPLETE." `GAPS.md` and the live receipt say G18 is open, and no chunk receipt exists.
  - It names namespaces `propria_platform` and `analysis` as outputs. `docs/OWNER-RULES.md` has `propria` (with databases `index` and `platform`), `brain` and `evidence`; `analysis.geo` is only a holding spot.
  - It maps the Brain tenant to the matter in one table and to the container in another. Live, the tenant is `context`.
  - It records an unsourced "owner signal" for a context-to-analysis flag.
- `docs/planning/reconciliation-map-20261114.md` restates the earlier plan. Its own section 7 says the blueprint it produced is "my synthesis, not the required reconciliation."
- `docs/blueprint/` holds three synthesized files, and the root `AGENTS.md` (uncommitted) now tells every agent they "**must** read" them before any work.
  - That makes an agent's unverified synthesis a standing rule.
  - Its links use `../docs/…` from the repo root, which points outside the repository.

### F6. The stage order was flattened

- **[owner 2026-10-31; 2026-11-11 13:47, `docs/OWNER-RULES.md`]** Context comes first, with no gate. Then "the owner approves items into analysis, where agents cross-reference, the knowledge graph is built, and timelines and all analysis work happen." Evidence is a separate later approval.
- **[code]** The earlier plan put all 31 types in one store under a "phase" field and never designed the owner's approval into analysis.

## 3. What the Brain can and cannot hold today

From the Brain capability map of 2026-11-15, read-only:

| Need | Brain today | Gap to close |
|---|---|---|
| Register a source, chunk it, keep offsets | Yes: documents up to 512K characters, chunks of 12K target and 16K max, with document character offsets (`src/documents/chunker.ts:12-51`) | Pre-chunked text must go in as one document per chunk (16K or less) |
| Extraction shaped by our vocabulary | Yes: pack predicates, guidance, few-shot examples, eval fixtures | — |
| Outside extractors (LangExtract, GLiNER) | Yes, through an `external`-mode pack indexer: work items, `POST /v1/documents/:id/candidates`, a run ledger per document, pack and version | No in-process plug-in point; runs outside, as a Temporal Activity |
| Exact character offsets on each fact | **No.** Facts keep the verbatim `clause` and `valueSpan` strings only. `EvidenceRef` has a `span {start,end,exact}` type (`src/common/evidence-ref.ts:41`); whether anything fills it is not confirmed | **Brain change 1:** accept and store spans on candidates and facts |
| Speaker role, hedge, knowledge basis, stance | **No typed fields.** The fact `object` is a string capped at 2,000 characters and must match the source verbatim. `objectMeta` exists on the fact row but the submission DTO cannot set it | **Brain change 2:** accept `objectMeta` qualifiers on submitted facts |
| Human review before commit | **No.** Commit happens automatically once runs finish (`external-candidates.controller.ts:46`). A manual commit route exists | **Brain change 3:** a hold-for-review mode, so the Context card previews candidates and Matt approves or corrects them before commit |
| Competing accounts, contradictions, supersession | Yes | — |
| Entity and event identity, reversible merges | Yes; merges are logged with review state | Event-specific identity rules (recurring exchanges) are not built |
| Valid time and record time | Yes | — |
| "When it was discovered" | `knownAt` = when the Brain recorded it. `propria/TEMPORAL.md:3` says no actor-discovery time is inferred | **Question for Matt** (section 6) |
| Relations with their own attributes (evidence relations) | **No.** Edges carry only kind, weight, source and times | Analysis stage; section 5, phase 6 |
| Created-work full text | Too long for a fact. A work can be its own Brain document of up to 512K characters | Keep the exact revision in the platform store; also register each work as a Brain document so it gets extracted |
| Strategy, decision, draft branches | Only as passage predicates. The Brain's `strategy_memory` is about agent behaviour, not case strategy | Legal side (Legal-desktop) |

## 4. Where extraction runs

**[owner 2026-11-15 14:17, answering this plan]** "the Brain contract changes, then chunking the canonical turns into Brain documents, then running the router and LangExtract alongside the Brain's own ai_chat indexer so their candidates can be compared before review. — This would be the direction I would want to go. Plus we have like some model reviews to do. Somewhere in that process also it's multipass process."

- **Decided:** option B, with the Brain's own ai_chat extractor also running, so both sets of candidates can be compared before review. That settles questions 1 and 6.
- **Added by Matt:** model reviews and a multipass process. Phases 3a and 3b below.

The options as they were laid out, for the record. The Brain is the knowledge store in options A, B and D; they differ in who extracts.

- **A. The Brain's own extractor only.**
  - The ai_chat pack drives the Brain's built-in LLM extractor. LangExtract retires.
  - One extractor, simplest.
  - The cost: no character offsets until Brain change 1, and its quality is unproven (ai_chat eval 3 of 6; 10 of 22 pack fixtures on 2026-11-11).
  - It goes against the 2026-11-11 22:22 ruling that the Brain does not re-extract raw text.
- **B. LangExtract and GLiNER as Brain external extractors (default).**
  - It uses the same Brain door as the earlier plan, with three differences:
    - The Brain owns the documents, chunks, run ledger, candidates, grounding, conflicts, commit and review.
    - The extractors write in the approved ai_chat vocabulary, not a second one.
    - Brain changes 1–3 let offsets, qualifiers and review survive.
  - LangExtract runs as a Temporal Activity on the Python worker. The Brain does not re-extract, which fits 22:22.
  - The Python store keeps only created works and their revisions.
- **C. Keep the current design.**
  - The Python store is canonical, and the Brain gets copies under a second vocabulary.
  - Not recommended (F1, F2).
- **D. Edit the Brain's extractor to call a LangExtract service as one of its own stages.**
  - This is literally "inside the Brain."
  - It means editing the hard-wired extractor and adding a sidecar service the Brain calls.
  - That is more Brain code to maintain than B, for the same result.

**B's prerequisites** **[code]**:

- Document ingest is switched off by `DOCUMENT_INGEST_ENABLED`.
- No `indexer:write` key has been minted.
- The Brain's job workers are paused (`WORKER_LOOP_ENABLED=0`), so check that the external work-item pull works at all.
- Throttles are 10 per minute on ingest and on candidate submission, and at most 200 items of each kind per batch.
- The Brain normalizes text before chunking, so spans need a map back to the canonical turn coordinates, not only a code-point to UTF-16 conversion.

## 5. Revised plan (for option B)

The phases below were the first draft. The working phases are `PHASES.backend.md` (B0–B13) and `PHASES.frontend.md` (F0–F4), rebuilt 2026-11-15 from this record and reviews A–F.

Each phase ends with a check on real data, run on the VPS devbox or the live service, with test rows purged afterwards.

| Phase | Work | Done when |
|---|---|---|
| 0. Truth and clean-up | Matt decides what happens to the uncommitted Nov 14 documents, `docs/blueprint/` and the root `AGENTS.md` block (F5). This file and the build plan's `README.md` record the corrected state | The other files in this folder no longer claim intelligence that has not run |
| 1. Brain changes | In the fork: spans on submitted facts (code points converted to the Brain's UTF-16 units, both stored); `objectMeta` qualifiers on submission; hold-for-review commit; fix the two failing ai_chat fixtures; decide the "discovered" clock (section 6); retire the `intermediate_context` pack | Brain unit tests pass on the devbox; one synthetic submission to the hosted Brain reads back with spans, qualifiers and held status, then is purged |
| 2. Chunk and register | The `chatgpt` package's canonical turns become neural chunks of 16K characters or less, each with turn headers (`[#n · date · role]`). Each chunk is one Brain document in tenant `context`, with `meta`: container, package, generation, conversation and turn range | Chunks cover all 153 text turns; every Brain document reads back with its `meta` |
| 2b. Per-file metadata review **[owner 2026-11-15 14:21]** | Before extraction, each file shows Matt the details that drive labels, graphs and metadata, with the value proposed and where it came from. These include: the file's creation date (from the catalog, the B2 object and the archive member), the source's own dates (conversation and message times), the proposed discovered date, the source type, and the people and device holder. Matt approves, corrects or changes each one. Corrections are saved as his, beside the proposed value, and carried onto every Brain document and fact from that file | Every file in the `chatgpt` package has had its metadata shown and approved or corrected by Matt. A corrected date shows on the file's Brain documents with both the proposed and the approved value. No file goes to extraction without that approval |
| 3a. Model reviews | Pick the model for each task by measuring, before any full run: the router, GLiNER or spaCy NER, the LangExtract model and the Brain's `brain-extract` route. Reuse the existing reference labels and Matt's verdicts (`docs/receipts/jev-eval/`, decision tests of 2026-11-12, the ai_chat pack fixtures). Keep held-out samples apart from prompt examples | Each task has a named model with its miss rate on held-out samples. Matt has seen the misses. Nothing is chosen on aggregate agreement alone |
| 3b. Extract through the Brain, multipass | The Tier 1 router labels chunks; coding is left behind **[owner 2026-11-11 11:09]**. Then several passes run on the same chunks: (1) NER and dates; (2) LangExtract extraction with more than one pass (`extraction_passes`); (3) the Brain's own ai_chat extractor with its self-consistency passes (`scPasses`); (4) a later episode-level pass for the `ep_*` behaviour hypotheses, on whole episodes. Each of the 61 created works also goes in as its own Brain document. Candidates are held, not committed | Both extractors' candidates sit side by side for the same chunks: recollections, events, assertions and `ep_*` hypotheses, each with speaker role, offsets and its chunk, turn, package and container. No assistant turn is credited to Matt. Each extractor's misses are counted against the reference labels |
| 4. Midpoint review (section 5b) | Chunks, claims, recollections, events, entity associations, the Conflicts queue, the flags, over the held candidates from both extractors side by side. Approve adopts only what is ticked; corrections are saved as Matt's and survive re-extraction (Brain change 4); approved items commit | Matt has reviewed one conversation's candidates; corrections persist after re-extraction |
| 5. Views | Claims, People, Timeline and the Graph tab read from the Brain (facts by predicate, competing facts, provenance, timeline). The eight living homes are views over Brain facts, the created works and Legal-desktop | Each view opens a fact's exact source turn; no view needs a model to render |
| 6. Analysis stage | After Matt approves items into analysis: event identity proposals, evidence relations, contradiction candidates, behaviour patterns across episodes, assessments | Designed after phase 4, from what real extraction shows |
| 7. Legal side | Theories, strategies, conditions, decisions and draft branches in Legal-desktop, linked to Brain facts and the exact created-work revisions | Later, owner-directed |

**What happens to the existing Python layer** **[Claude]**. Nothing is deleted without Matt's yes; anything not yet decided is left as it is. The old engine workflows are decided by his 16:59 ruling (section 5d).

- **Keep:**
  - `loaded.py`
  - `extraction.py` (created works and spans)
  - `source_reader.py`
  - the canonical readers and cards
  - the immutable revision store, for created works
- **Narrow:**
  - The 31-variant contracts stay as the semantic specification. Only the types the Brain cannot hold (created works, packets as run receipts and, later, the legal-side types) stay as stored platform records.
- **Left as it is until Matt says yes:**
  - `source_account` publications (copies of turns)
  - the `intermediate_context` pack
  - the uncommitted `recipes.py` (its examples move into pack `fewShot` and `evalFixtures` if Matt wants them)
- **Ask:** the LangGraph planner (`agent.py`). It makes no model calls today. The LangChain-front ruling (2026-11-13 12:15) may want it as the front door. Question 7.

## 5b. Human review: what Matt has already decided

From Engram, searched 2026-11-15 at Matt's request. The earlier plan used none of this. Each line carries its date and record.

**Where review happens**

- **The midpoint review workspace** **[owner 2026-10-24, `conv_JpvFMxKUh2_pA0GJW-ivq`]**. "This is kind of the midpoint in the process… where we have to validate and correct any entity associations, any events, some dates, you know, context, metadata."
  - Select a container or package, preview its chunks in the chunk viewer, then view its entities, events and extractions.
  - Corrections are tied to the source, scoped, and survive reruns and rechunking. Later processing uses them.
- **The Context card is the processing station** **[owner 2026-11-13, `context-card-20261113/PLAN.md`]**. A package is processed, previewed, checked and corrected there, and its workflows verified. Each stage's output shows.
- **Every Brain step is previewable** **[owner 2026-11-09 14:43]**. "Each step and each result previewable," agent- or UI-driven, with a human in the loop.
- **Per-file metadata approval** **[owner 2026-11-15 14:21]** (phase 2b).

**How the cards behave**

- **Nine-card workspace** **[owner 2026-10-30, ADR-0101 addendum, `conv_LIAW0tr3UuqP0gOifEKEg`]**. The cards are Source Package, Metadata, Provenance, Conversation/Viewer, RAGFlow Chunks, Timeline, Claims & Knowledge, Graph Relationships and Activity/Workflow. All show real data, with no placeholders.
- **Compact cards show the common items; clicking expands the full domain** **[owner 2026-10-26, `conv_1NThjqJ8u8oYTRn1Dok2F`]**.
- **Compact cards are read-only; editing happens in the expanded view.** This is recorded as an owner decision in the 2026-11-05 workspace research (Engram default memory).
  - That research proposes the Metadata card summary show source type, acquisition details and missing or conflicting fields, with full fields and explicit corrections with history when expanded.
  - It proposes the Claims & Knowledge summary show claims by review state and contradictions needing attention.
  - These card contents are the research's proposal, not rulings.
- **Approval checkboxes** **[owner 2026-11-13 02:17, `conv_D8bXc5oWaziGBig0XiZJS`]**. "The point in the check boxes is to be able to modify and approve." Approve adopts only what is ticked. It may narrow a proposal, never widen it. All-or-nothing approval is rejected.

**What metadata must be shown and named** **[owner 2026-10-30, ADR-0101 §7–9]**

- **Per package:**
  - device holder as a named person
  - device identifier
  - platform
  - export tool and format
  - source party
  - acquisition date and method
  - the device's own timezone and clock
- **Per message:**
  - sender and every recipient as named persons, with their raw identifiers
  - communication party
- **Naming rules:**
  - Never "me", "them", "other" or "receiver".
  - An unresolved identity is written `unresolved: <raw id>`, never guessed.
  - Sent and received flags are converted using the device holder.
  - Conflicts are escalated to Matt; otherwise values are inferred.
- **Metadata captured at detection** **[owner 2026-11-10 05:14–05:19]**: whatever is needed to put the package together. It lands in the container's `.propria/` folder.

**Review flags**

- **Saved flags** **[owner 2026-10-18, `conv_xssJlRjuVdQGKp5FK2658`]**:
  - **Known original.**
  - **Evidence candidate.** AI chats are never eligible.
  - **Hindsight.**
  - All three are single-click, with an optional note, a flagged-only filter, bulk set and clear, and a binding to the exact version. No required form.
- **Hindsight** **[owner 2026-11-15 14:26]**.
  - "We have a Tri temporal system that will allow us to run agents. With or without hindsight, based on a query filter, that's fucking it."
  - The hindsight flag exists so that later an agent, a filter or a DuckDB query can pull together every item Matt flagged as "that's a thing for down the road."
  - It is a quick flag with an optional note, not a long form. The source card can also carry observations, possible graph edges, schedule and event mentions, timeline additions or corrections, and relationship significance **[owner 2026-10-17]**.

**Conflicts**

- **Conflicts are reviewed at the midpoint, not in a later cleanup** **[owner approved 2026-10-24 16:25]**. The rest of this list is from the 2026-10-18 handoff.
  - There is a Conflicts queue, with dates, details and sources side by side.
  - Alternatives can stay unresolved. Matt can split, correct or make a reversible working resolution.
  - No invented timestamps and no majority-vote truth.
  - Repeated AI retellings are not independent corroboration.

**Extraction review rules already stated**

- **Every telling counts** **[owner 2026-08-30, `conv_wji4ArnW2KVBLXUZyt-24`]**. "Every mention emits its own record; the fortieth telling is as important as the first." There is no deduplication of accounts.
- **Pattern labels start "uncertain" and need review** **[owner instruction 2025-12-09, Engram memory export]**. A pattern is recorded as present only with evidence.
- **Two review modes** **[2026-07-26 session record]**. Structural problems are raised at once. Adversarial red-teaming of legal strategy stays off until Matt opens it.

**Existing code to reuse, not rebuild** **[code / Engram]**

- **The message data editor beside the SBV reader** (`conv_GRzCzTMBMHEj0ReRLRUF4`, built 2026-11-14, uncommitted).
  - It saves attributed revisions, rejects stale edits, keeps history, keeps reviews across reruns and preserves the originals.
  - Its incoming-table schema was rejected by Matt on 2026-11-14 06:27. The editing pattern survives; the generic schema does not.
- **The source-review and foreshadowing pieces:** `context-review.tsx`, `context_review.py`, the `record_foreshadowing_flag` design (`conv_dErAdxOa7IYLPjbhcdpLp`).
- **Container Studio's tick-to-approve membership** (commit `f587b8dcb`).

**What this changes in the plan** **[Claude]**

- **Phase 2b** lives in the Metadata card's expanded view. It shows the ADR-0101 fields above, plus the file creation date and the proposed discovered date.
  - Each value shows where it came from.
  - Ticking approves it, and editing corrects it.
  - The compact Metadata card shows only what is missing, conflicting or unapproved.
- **Phase 4** is the midpoint review over the Brain's held candidates:
  - chunks in the RAGFlow Chunks view;
  - claims, recollections and events in Claims & Knowledge, with both extractors side by side;
  - entity associations;
  - the Conflicts queue;
  - the flags (Known original, Evidence candidate, Hindsight).
  - Approve adopts only what is ticked.
- **Brain change 4, added:** Matt's approvals and corrections must survive Brain re-extraction.
  - `DocumentReindexService` re-reads documents after a pack upgrade, so a correction must be stored as Matt's, tied to the source, and reapplied, never overwritten.
  - Entity association fixes go through the Brain's merge log with its review state.
- **"Send to Surreal" (2026-10-18) is retired.** **[owner 2026-11-15 14:30]** "The brain should be working on surreal also already. It'll be a separate namespace. In surreal."
  - The Brain already works in SurrealDB, in its own `brain` namespace, so there is no separate send step.
  - How items move from context to analysis is question 3; the means is the checkbox below.
- **A relevance checkbox on every review surface** **[owner 2026-11-15 14:32]**.
  - "All of the review surfaces. After it bakes it through intake, after it settles into where it's at, all of the review surfaces should have a check box that allows me to either select it as relevant evidence or irrelevant remove. I don't know. We'll figure that out, but that's going to be the the means for that."
  - Decided: it appears on every review surface once intake has finished, and it is the means of selection.
  - Still open, by Matt's own words: what "relevant" and "irrelevant / remove" each do afterwards, and how this relates to the existing Evidence candidate flag (AI chats are never evidence).

## 5c. One Go engine, and how LangChain fits

**[owner 2026-11-15 14:41–14:43]** "I was referring to the SBV derived. Temporal enriched fucking goddamn go engine. Fucking parsing and extracting. And. ingest." "It's all supposed to be the same fucking thing." "We don't have two. We have one."

- **[code] It is one engine.**
  - The engine is `modules/Probata/probata/modules/engine`, with one `go.mod`.
  - It imports the SBV fork as a library (`go.mod`: `replace github.com/lowcarbdev/sbv => ../forks/sbv`, used through `engine/adapters/sbv/`).
  - "Proffer" is only the name of its Temporal worker (`cmd/proffer-worker`) and of its oldest workflow package.
- **[code] Two ingest paths inside that one engine still have to become one path.**
  - One is the older `proffer` workflows (context-first, AI-content resume, chunk backfills).
  - The other is `PackageProcessWorkflow`, which processed the `chatgpt` package and stops after SBV/DuckDB.
  - This is the "fixing Proffer" refactor **[owner 2026-11-09 21:50]**.
- **[code]** The Python Temporal worker (`server/temporal/worker.py`) runs the Python steps (model extraction, LangExtract) as Activities for the engine. It is not a second orchestrator.
- **[code]** `approvedwalkflow` is still registered (`profferworker/approved_graph.go`). It is dead under the no-walks rule; removing it is Matt's call.
- **[owner 2026-11-15 14:39] "langchaingo."** The LangChain front door is langchaingo, the Go port, inside this same engine.
  - **[Claude]** It starts the engine's Temporal workflows and calls the Brain as tools. Its loaders cover formats the SBV and DuckDB decoders do not.
  - If it is the front door, the Python LangGraph planner (`agent.py`) is not needed.
  - LangExtract stays a Python Activity.
  - Which formats langchaingo's loaders handle is not checked.
- **[owner 2026-11-15 14:44]** On the engine as it stands: "This is a piss poor fucking representation of what the fuck we were building, or that I thought I was building, or that I asked for." "After we figure out the plan, this needs a fucking refactor of its own."
  - The engine refactor is its own task. It starts after this plan is settled.
  - Its job: one SBV-derived, Temporal-wrapped parse, extract and ingest path.
- **[owner 2026-11-15 15:39]** "I suppose it was a good thing that we were kind of converting it into a langchaingo / temporal agent… I feel like chonkie is a part of that same workflow… Temporal should handle the human in the loop process, should just pause in between certain parts of the thing. The temporal part and the langchain part should actually make everything a lot easier."
  - Chonkie is a step inside the same langchaingo and Temporal workflow, not a separate pipeline.
  - Every human-in-the-loop point is the workflow pausing and waiting for Matt: P1 file metadata (per file), P2 chunks with the speaker and dates on each (per file), and P3 held Brain candidates, before commit. The workflow resumes when he approves.
  - Decided **[owner 2026-11-15 15:40]**: "Yes, E1 first". The pauses are built once, inside the new workflow.
- **Tier order [owner 2026-11-15 15:45, confirmed]:** Tier 0 rules and libraries, then Tier 1 small machine-learning models, then two model tiers (Tier 2 fast LLM, Tier 3 heavy reasoning).
- **Pipeline in one engine [Claude]:** parse (SBV, DuckDB, langchaingo loaders) → Matt's P1 file-metadata decision (a Temporal signal pauses the workflow) → chunk → Brain documents → Brain extractor plus LangExtract Activity → Matt's P3 decision on the held candidates (a second signal) → commit → the cards read the Brain.

## 5d. What happens to the old engine workflows **[owner 2026-11-15 16:59]**

_Byline: Claude Code · Opus 5.5 · 2026-11-15._ This replaces "park" in `E1-ENGINE-DESIGN.md`. Matt's words are quoted next to each group.

| Group | Matt's words | What happens |
|---|---|---|
| Older versions of the same ingest job (older unit intake, the old ChatGPT importer, folder batch import, older placement) | "These don't stay. These get removed." | Removed from the code and from the worker's registration |
| Tied to retired things (Superindex/Weaviate cycle, Send to Surreal, walks, the Kimi K3 extractor) | "These as well." | Removed |
| Work the Brain now does (engine graph projection, old entity extraction) | "Archive or at least label these. As like backups or fault fillovers or something? In case brain fails us" | Kept and labelled as Brain failovers. **[Claude]** To work as a failover, the old extractor moves off the retired Kimi K3 model onto a LiteLLM route |
| One-off maintenance jobs (backfills, dedupe, chunk removal) | "It either becomes a maintenance task and gets registered as a tool. Or it goes the fuck away." | Each one is either registered as a maintenance tool or removed |

- **[Claude] When and how:**
  - The removals happen in the E1 build, on the devbox, with `go build` and `go test` green afterwards.
  - Before a workflow type is removed, a check confirms that no run of it is open in Temporal.
  - Before deletion, each removed piece is copied into `docs/archive/ARCHIVED-CODE-SNIPPETS.md` **[owner 17:00: "a document or a file that's got old archived code snippets put it there"]**. Git history keeps the full files as well.
- **[Claude] Rows that may not fit one group** are listed in E1 §4 for Matt to place. Examples: the Python `ClassificationBatchPipeline`, `CaseBibleLakePublication`, and the first-version `ContainerAcceptWorkflow`.

## 6. Open questions for Matt

1. Where extraction runs: decided 2026-11-15 14:17 (section 4).
2. **"Discovered" time: decided** (phase 2b).
   - **[owner 2026-11-15 14:21]** "that's part of that human in the loop metadata review and correction part, and it does need to actually pull the. Creation date of the file. Um, but also prompt me to validate it. Possibly change it? All of the details need to be you know that are important for labeling and graphing and metadata all need to be presented to me for approval and validation per file."
   - The proposed discovered time comes from the file's creation date and the source's own dates. Matt validates or changes it.
   - The Brain's `knownAt` stays its own record clock.
3. **Context to analysis.** The means is decided: the relevance checkbox on every review surface (2026-11-15 14:32, section 5b). Open: what each choice does, and whether it is a flag on Brain facts in tenant `context` or a second Brain tenant. My default is a flag, one tenant.
4. **Timeline:** Timesketch whole (A) or part plus likeness over Surreal (B)? This was open since 2026-10-30.
5. **The uncommitted Nov 14 files and the `AGENTS.md` "Required Reading" block:** keep, correct or move to `to_be_deleted/`?
6. **The Brain's own extractor beside LangExtract:** decided 2026-11-15 14:17, it runs, for comparison before review. Still open: whether it stays on after the comparison, given "the Brain does not re-extract raw text" (2026-11-11 22:22).
7. **The LangGraph planner and the LangChain front door (2026-11-13 12:15):** keep it as the front door that starts Temporal work, or leave it as it is?

## 7. What I added (not stated by Matt)

- Organizing the requirements by the handoff's eight queries.
- The three Brain changes and their shape (spans, `objectMeta` qualifiers, hold-for-review).
- Option D and B's prerequisite list.
- The "read first" line I added to this folder's `README.md`.
- Registering each created work as its own Brain document.
- The keep, narrow and left-as-is split for the Python layer.
- The default of a flag rather than a second tenant (section 6).
- In phase 2b: the field list, the three places a creation date is read from, keeping proposed and approved values side by side, and blocking extraction until approval.
- In section 5b: placing phase 2b in the Metadata card and phase 4 in the midpoint review, and Brain change 4.
- The phase order and the "done when" checks.
