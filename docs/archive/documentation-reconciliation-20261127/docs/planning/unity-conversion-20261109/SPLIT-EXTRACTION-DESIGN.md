# Split extraction design (draft for Matt to mark up)

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 22:30 EST._
>
> - This is a proposal, not a decision. Everything here is Claude's unless it is marked **[owner]** (with time) or **[history]** (with the record).
> - The rulings it rests on: `CHAT-CONTEXT.md` in this folder.
> - Status: nothing here is built.

## 0. Answer first

- **The idea.** Process the AI chats and 8½ years of messaging in stages. Every stage runs on everything that reaches it, and passes on only what is still relevant. Expensive models see only the small part that needs them. **[owner 22:18]** "we need a split system."
- **The stages:**
  - Tier 0 is rules and code, free.
  - Tier 1 is small local models, with no per-call cost.
  - Tier 2 is a fast cheap LLM.
  - Tier 3 is heavy reasoning, used only on whole episodes.
- **No LLM for the views.** Timelines and graphs are queries over what the tiers stored.
- **Provenance and retries.** Every stage writes its output with provenance (turn or message → chunk → package → container). Each package is stamped per stage, so a stage can be re-run on its own.
- **The Brain's place: option (a)** **[owner 22:22: "probably a"]**. The Brain receives Tier 1–2 output and keeps the knowledge graph, memory and consolidation. It does not re-extract raw text. Section 5 covers what it is built from and where our own processes plug in.
- **Starting labels.** The topic router starts zero-shot, and Matt corrects its output **[owner 22:22]**. Earlier attempts are reused (section 6), so this doesn't start from zero.

## 1. What has to come out

**From AI chats** (all context, never evidence):

1. **Created works [owner 22:18].** Documents the model drafted, or that Matt pasted in: legal drafts (motions, responses, declarations, affidavits), letters, emails, text-message drafts, timelines, plans. Section 3.
2. **Recollections and events.** Every personal recollection and every event **[owner 11:07, 11:09]**, plus relationship history and personal history.
3. **Legal strategy.** Turns that set out strategy, theories and options. Strategy is kept even when its draft is never used **[history: G17, 2026-10-11]**.
4. **Left behind:** coding, programming and non-historical, non-personal material **[owner 11:09]**. It is kept in the store but not processed further.

**From messaging** (first- and second-party human messages):

- **Conversations found by subject, not by time gaps [history: owner 2026-09-24 22:29: "the 30-minute rule breaks context and a wait never ends a conversation"].**
- **Multi-label behaviour per conversation:** who, at whom, intensity 1–3, and evidence indexes. **[history: block review v2, 2026-09-24]**
- **No catch-all "neutral".** "Neutral hides the good." Working together, warmth, planning and repair are flagged. **[history: owner notes 2026-09-24]**
- **Anger at a third party is not hostility toward the other person.** Silences and blocks are flagged. **[history: owner notes 2026-09-24]**
- **Every label applies to both people. Labels attach to episodes, never to a person.** **[owner 11:01, 11:07; D-22/SD-064/SD-065]**
- **Events:** appointments, court, medical, school, custody exchanges, travel, incidents, financial, residence, work. **[history: legacy LangExtract event types]**
- **Sentiment over time, for timelines and graphs.**

## 2. The tiers

| Tier | Runs on | What | Tools (proposed) | Cost |
|---|---|---|---|---|
| **0: rules** | Everything | Parse with the existing decoders; normalize; dedupe by content hash (it catches the doubled ZIP + JSON conversations); dates and times; phones, emails, URLs; code detection (fenced blocks, stack traces, paths, shell); message metrics (counts, reply gaps, who started an exchange, night activity, unanswered runs, blocks) | Existing Go/Python decoders, DuckDB, `chrono`/`dateparser`, regex | Server CPU |
| **1: small local models** | What Tier 0 kept | Topic router (personal/relationship, legal, events/logistics, technical, other); people, places, organizations and dates; created-work detector; quick sentiment pass; for messaging, a block segmenter that finds conversations by subject | GLiNER (local NER), a zero-shot router corrected into SetFit as Matt's labels arrive, small sentiment model; embeddings we already have | Server CPU |
| **2: fast LLM** | Segments Tier 1 marked personal, legal or events, and every found created work | Source-grounded extraction (events with stated dates, claims, recollections, relationship statements); created-work details (title, recipient, case number, the request turn); legal-strategy tagging; for messaging, the per-conversation behaviour labels with evidence indexes | LangExtract over LiteLLM. Model per task, measured, not assumed: Lightning failed the block task on 2026-09-24, while Gemini 3.8 Flash did it cleanly. | Cheap per call |
| **3: heavy reasoning** | Whole episodes Tier 2 flagged | Behaviour-label hypotheses (symmetric); recollections checked against messages for support and contradiction; episode summaries | Super 3.5 VL or Ultra (both answer correctly through LiteLLM with enough output room, probe 2026-11-11); Opus for hard cases and reference labels **[history: owner 2026-09-23: "Opus needs to do the classification and any reasoning work and validating the results"]** | Expensive, rare |
| **Views** | Stored output | Timelines, graphs, sentiment over time | SurrealDB queries; Timesketch Option B for the timeline; the Graph tab | None |

**Matching and search** sit beside the tiers, not inside them. A ColBERT-style late-interaction model finds the messages that support or contradict a recollection, and ranks search results.

**Rough volume, to be measured.** Messaging is about 1M messages; the catalog shows roughly 780k–890k normalized rows. If Tier 1 passes about 15%, Tier 2 sees about 150k messages, packed into 20–40k chunks or blocks. Tier 3 sees a few thousand episodes. These pass rates are guesses until the test run in section 7.

## 3. Created-works track [owner 22:18]

1. **Find (Tier 0).**
   - Legal caption ("IN THE CIRCUIT COURT…", "MOTION FOR…", numbered paragraphs, signature block).
   - Letter shape ("Dear…", "Sincerely").
   - Email shape (Subject / To / From).
   - Headed document blocks and long structured text.
   - Code blocks are excluded.
2. **Classify (Tier 1):** motion, response, declaration or affidavit, letter, email, text draft, timeline, plan, other.
3. **Cut out** only the document. Drop the "Here's a draft:" lead-in and the comments after it. Record the exact character span in the turn.
4. **Group versions.** The same work drafted many times across turns and conversations becomes one work, with its versions in date order.
5. **Authorship.** Record whether the assistant drafted it or Matt pasted it in.
6. **Details (Tier 2):** title, recipient (person, court, agency), case number, dates, and the turn where Matt asked for it.
7. **Store** a `created_work` record: type, title, recipient, verbatim text, version group, and links to turn, conversation, package and container.
   - Distinguish created work, working material, retained strategy and adopted draft. Adoption is a separate owner action. **[history: G17 2026-10-11]**
   - The rule is "a promise to create something is not a completed work". **[history: Brain ai-chat pack guidance]**
8. **Reuse what exists.**
   - `server/analysis/ai_content.py` already extracts created works from native AI chats, with role, time, JSON pointers and codepoint spans. **[history: G17 E29/E77]**
   - Check its quality first and build on it. Write no second extractor.

## 4. Messaging track (the decision models, heavy) [owner 22:18]

- **Segmentation.** A model reads a block of about 100 messages whole and makes its own conversations by topic and flow. No time-gap rule. **[history: `scripts/jev_eval/block_review_llm.py` 332e806, prompt v2]**
- **Labels per conversation.** Multi-label, with who, at whom, intensity and evidence indexes. Includes leverage, deflecting, threat, checking, cooperation, warmth, planning and repair. Records which message each reaction answers (`responds_to_i`) and unanswered runs.
- **Decision models.** Cheap small models first to route and pre-label. The block reviewer decides at Tier 2. Tier 3 only for episodes that carry a behaviour-label hypothesis.
  - **[history: the Jev Tier-1 eval, 2026-09-23/24]** TypeSafe Jev as the cheap Tier-1 classifier, with Opus as reference.
  - Jev over-read tension; Opus under-read it.
  - The owner's review ended single-message classification: "by stripping out one message it destroyed the context".
  - So Tier 1 routes and pre-labels; it does not decide on single messages.
- **Deterministic stays deterministic.** Sender, direction, timestamps, platform, thread, dates, amounts and counts are computed in code, never by a model. **[history: Jev handoff rule 6]**

## 5. The Brain: what it is built from, and where our processes plug in

**What it is** (from `modules/Probata/probata/modules/forks/inite-brain/package.json` and `BRAIN-DEEP-DIVE.md`):

- **Framework:** a TypeScript NestJS service with 36 runtime dependencies.
- **Extraction is LLM prompts, not an NLP library.** It makes OpenAI-compatible calls (`openai`, `@anthropic-ai/sdk`) through LiteLLM:
  - a strict JSON schema (`zod`);
  - three self-consistency passes per chunk;
  - a verbatim rule: every fact's `valueSpan` must be an exact substring of the input, otherwise it is dropped.
- **What it knows comes from domain packs:** predicate cards, guidance and few-shot examples. Seven are installed (`ai_chat`, `relationship`, `legal`, `chat_memory`, and more).
- **Helpers:**
  - `chrono-node`: dates;
  - `compromise`: light English NLP;
  - `@xenova/transformers`: local transformer models, used for embeddings and similar;
  - `js-tiktoken`: token counts;
  - `tesseract.js`: OCR;
  - `pdf2json`: PDFs;
  - `@modelcontextprotocol/sdk`: its MCP server;
  - `surrealdb`: its store.
- **Its own processing:** it chunks (12k characters, 400 overlap), extracts candidates, validates them and commits facts, entities and edges, with provenance back to the source episode.
- **Its extraction quality today:** 10 of 22 pack eval fixtures pass on Lightning (2026-11-11), with broken JSON from the model.

**Where our processes plug in** (option a):

1. **Pre-structured input.**
   - Post one Brain document per Tier-2 chunk or conversation.
   - The text carries the turn headers (role, date).
   - `meta` (16 keys or fewer) carries container, package, chunk, `generation_id`, turn range and tier labels.
   - The Brain then extracts only what survived our tiers. That is the cheapest way to keep its graph and memory.
2. **Our extractions as candidates.**
   - LangExtract's events and claims, and the created works, go in through the Brain's candidate path, so its validation and commit and provenance apply.
   - Open: whether its API takes pre-extracted facts without its own LLM pass. To check in the fork (`src/documents/`, the candidates route).
3. **Our vocabulary as packs.** The topic classes, event types, behaviour labels and created-work types become pack predicates and guidance (`AI-CHAT-PACK-v0.2-DRAFT.md`), so the Brain and our tiers use one vocabulary.
4. **Model per route.** `brain-extract` stays a separate LiteLLM route, pointed at whichever model passes its evals.

## 6. History to reuse (so it doesn't start at zero) [owner 22:22]

| Record | What it gives this design |
|---|---|
| `modules/Probata/probata/docs/handoffs/HANDOFF-2026-09-23-jev-tier1-eval.md`, `JEV-EVAL-*.md`, `docs/receipts/jev-eval/RUNLOG.md` | Tier-1 classifier eval on 300 real messages. Opus reference labels; 280 disagreements; Matt's verdicts on 29; why single-message labels fail; per-model results (Gemini 3.8 Flash clean, Gemma slow, Lightning unusable for blocks) |
| `scripts/jev_eval/block_review_llm.py` (332e806), prompt v2, worked examples (devbox `persist/jev-eval/prompts/`) | The messaging Tier-2 reviewer to start from, with Matt's six worked examples |
| Engram `conv_wji4ArnW2KVBLXUZyt-24` (2026-08-30) | An eight-pass resumable extraction run spec, a per-conversation extraction recipe for a cheaper model, and a synthesis spec. Synthesis rule: "every mention emits its own record; the fortieth telling is as important as the first" (no deduplication) |
| Engram `conv_KNyVtgMK_yxg2AAzuDvHi` (2026-10-17) | LIWC-style pattern dictionary with design cautions. Keyword hits are a retrieval aid, not a finding; apply to both parties; categories are hypotheses |
| `docs/planning/probata-remediation-01a1293c-20261011/G17-AI-WORK-PRODUCT-ADOPTION.md` | Created work vs working material vs strategy vs adopted draft |
| `server/analysis/ai_content.py`, `ai_context.py`, `chat_normalizer.py` | Existing created-work and AI-content extraction |
| `server/temporal/entity_event_activities.py` (legacy) | LangExtract and Semantica extractors; the event type list; the "full stated dates only" rule. Its model, kimi-k3, is retired |
| Brain `ai-chat.pack.json` guidance | Never promote assistant text to a human assertion; created works need a retained artifact |

## 7. The front door: one agent endpoint (LangChain) [owner 22:24, proposal to settle]

**The ask:** put a LangChain agent at the front. That picks up its document loaders, chains the stages, and gives one endpoint to call instead of every tool and service.

**What it gives:**
- LangChain's document loaders for many formats.
- One agent endpoint that agents and the Workbench call. It can be registered in ContextForge with an OpenAPI description, which matches Step 15.

**What conflicts:**
- Root `AGENTS.md`: "The Go engine owns ingestion orchestration through Temporal; each processing operation is an Activity on the server."
- `CHAT-CONTEXT.md`: "Every process ends up Temporal-wrapped."
- An agent that orchestrates 8½ years of batch work would be a second orchestrator. That is the duplication Matt rejected on 11-09 ("one of everything").

**Proposed split (Claude's, for Matt's ruling):**

- **(a) The agent is the front door for asking and starting.** One endpoint: "process this package", "what's in this container", "find events about X".
  - It calls the same tools, and it starts batch work by starting a Temporal workflow.
  - Batch work itself runs as Temporal Activities, each tier a set of Activities that can be retried and resumed.
- **(b) LangChain loaders inside the Tier 0 Activities,** for formats our decoders don't cover. Our decoders stay first for AI chats and messaging, because they carry turn and message IDs and JSON pointers.
- **(c) Alternative:** the agent orchestrates everything itself. Simpler to call, but it loses Temporal's retries and resumption and conflicts with the rules above.

Claude's pick is (a) + (b).

## 8. First test (before anything is built at scale)

- Run all tiers on one real AI-chat package and one real message thread. The package must be adopted into a created container first.
- Measure for each tier:
  - what it kept and what it dropped;
  - what it missed, against Opus reference labels on the same text;
  - time and cost.
- Matt reviews the created works found, events, recollections, behaviour labels and the misses, and corrects the zero-shot router's labels.
- Those corrections train the SetFit router.

## 9. Open for Matt

1. **Front door:** agent as front door, with Temporal running the batch work (7a + 7b), or the agent orchestrating everything (7c)?
2. **Which conversation and which message thread** for the first test, once one package is adopted?
3. **Gemini 3.8 Flash for the messaging block reviewer.** It was the best on 09-24. Is a Google key with billing OK, or keep everything on NIM and OpenRouter through LiteLLM?
4. **Brain candidate path:** should our Tier-2 extractions enter the Brain as candidates (5.2), or stay in our own store with the Brain fed only text (5.1)?

## 10. Choices Claude made that Matt did not state

- The tier boundaries and what runs in each.
- GLiNER, SetFit, LangExtract and ColBERT as the tools.
- The ~15% pass rate and the volume estimates.
- The created-work detection cues and type list.
- The version grouping.
- The `created_work` record shape.
- The four Brain plug-in points.
- The 7a + 7b split.
