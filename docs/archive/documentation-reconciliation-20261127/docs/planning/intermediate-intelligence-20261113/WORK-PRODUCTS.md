# The eight living work products: what each one must do

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; messaging rows conformed to Matt's 2026-11-16 answers (`ANALYSIS-DISCUSSION.md` M1–M5), Claude Code · Opus 5.5 · 2026-11-16._ The eight homes were chosen by Matt; the specifications below are **[Claude]** proposals.
>
> A work product is a **view over stored records and relationships**: Brain facts and edges (AI-chat context), the analysis tables (messages and Geo, which never go through the Brain **[owner 2026-11-16 13:46, 15:54]**) and full records (`RELATIONSHIPS.md`). It is not a bucket of record types.
>
> Shared rules:
> - Every row shows its kind label (`claim`, `recollection`, `event`, `primary_source`, `ai_context`, `needs_testimony`), its stage (context, analysis or evidence) and its review state.
> - Every row opens the exact source.
> - No view needs a model to render.
> - **"All eight names appear" is not an acceptance test.**

## WP1 Evidence and Assertion Ledger

- **Answers:** who said what, when, how they knew it, and what supports or contradicts it.
- **Rows:** claims and recollections. Columns: speaker (named), exact words, `occurred_at` (when said), knowledge basis (firsthand, reported, inferred, unknown), stance (affirmed, denied, qualified, uncertain), hedge, kind label, support and contradiction counts, relevance, review state.
- **Relationships:** said_by, describes, supports / contradicts / repeats, origin chain.
- **Actions:**
  - Approve or correct the speaker, words, stance and hedge.
  - Set the relevance flag.
  - Open the source.
  - Filter by speaker, kind and stage.
  - Apply the hindsight filter (a `discovered_at` horizon).
- **Updates:** a new source adds rows; a correction updates the row in place, keeps history and flags dependants (`depends_on`).
- **Acceptance example:**
  - Before: one turn where Matt says "I think she cancelled because of the hearing."
  - After extraction: one claim, speaker Matt, stance uncertain, hedge "I think", kind `claim`, stage context.
  - After Matt approves it: review state `approved`, unchanged by a re-extraction.

## WP2 Master Chronology and Event Dossiers

- **Answers:** what happened, in what order, according to whom, and where the accounts disagree.
- **Rows:** events. Columns: description, `occurred_at` with precision and relative anchor, participants, place, the accounts describing it, disputed attributes, identity state (proposed, same, related, split).
- **Relationships:** describes, participated_in, occurred_before, same_event_as.
- **Actions:**
  - Merge or split proposals; both are reversible.
  - Correct a date and its anchor.
  - Open each account side by side (the Conflicts queue).
- **Updates:** a corrected anchor visibly moves every event that depends on it.
- **Acceptance example:**
  - Two accounts of the June 17 exchange: one says it was cancelled, one says it happened two hours late. They stay as two claims on one event with a disputed outcome.
  - A third, similar Friday exchange stays a separate event, because no identity evidence links it.

## WP3 People, Witnesses and Knowledge

- **Answers:** who each person is, what they personally know, what they only heard, who told whom, who holds which records, and what each knew at a given time.
- **Columns:** named person, aliases and raw identifiers, `unresolved: <raw id>` placeholders, device holder of which packages, firsthand vs reported claims, reporting chains, custodian of what, and knowledge at a horizon (`discovered_at` filter).
- **Relationships:** said_by, reported_to, holder_of, custodian_of, testifies_to (phase B12).
- **Actions:**
  - Merge or split identities (reversible, logged).
  - Resolve a placeholder.
  - Flag a person as a witness.
- **Updates:** resolving a placeholder relabels every message from that identifier.
- **Acceptance example:**
  - An unknown number becomes `unresolved: +1810…`. Matt names it.
  - All of that number's messages show the person, with the raw identifier kept.
  - A claim Katrina Kinzel reported from a third person shows a reporting chain of length 2.

## WP4 Parenting Time and Court Orders

- **Answers:** what each operative order requires, from when to when, with which exceptions, and how each scheduled time actually went.
- **Rows:** orders, obligations and parenting-time occurrences.
  - Order columns: court, date, effective period, superseded by.
  - Obligation columns: clause text, responsible party, conditions, exceptions.
  - Occurrence columns: scheduled, requested, offered, exercised, made-up or missed, each with its source.
- **Relationships:** governs (order → obligation → occurrence), describes, supports / contradicts.
- **Actions:**
  - Approve the extracted order terms.
  - Link an occurrence to its clause.
  - Correct a state.
- **Updates:** a new order supersedes the clauses it replaces without deleting history.
- **Acceptance example:**
  - One order PDF yields its clauses.
  - A message thread yields one scheduled exchange.
  - The view shows the exchange as scheduled, then cancelled, with both messages, under the right clause.
  - Needs: an order extractor and the `legal` pack extended (phase B12). The new view does not use the topic-tag filter in `views.py`; what happens to `views.py` is Matt's call (GAPS Q11).

## WP5 Issues, Allegations and Proof

- **Answers:** for each issue (for example each MCL 722.23 factor), what is alleged, what the response is, what supports or contradicts it, what is missing and what is adverse.
- **Columns:** issue, allegation (a claim with stance), response (a claim), support and contradiction with independence, gaps, adverse items, candidate contradictions.
- **Relationships:** describes, supports / contradicts, an issue link.
- **Actions:**
  - Link a claim to an issue.
  - Approve or reject a proposed contradiction.
  - Flag an item as adverse.
- **Updates:** new support re-scores the issue's open gaps.
- **Acceptance example:** a filing claim "Parent A declined the visit" sits beside the contemporaneous request for make-up time as a proposed contradiction. It is not labelled a lie.

## WP6 Investigation and Discovery Plan

- **Answers:** what is unknown, what would settle it, who holds it, and how to get it.
- **Columns:** question, the claim or event it would settle, the discriminating outcome, likely custodian, acquisition route, closure basis, state.
- **Relationships:** custodian_of; question → target.
- **Actions:** open, close or block a question. Closing records the source that settled it.
- **Updates:** a new source that answers a question proposes closure; Matt confirms.
- **Acceptance example:** "Did the June 17 exchange happen?" closes when the later message arrives, and links it.

## WP7 Case Strategy

- **Answers:** every theory and strategy over two years, with its conditions, assessments and decisions, and every draft branch.
- **Columns:** theory or strategy, assumptions, support and contrary items, conditions (satisfied, unsatisfied, unknown or disputed, all kept), assessments (conflicting ones kept), decisions (select, defer or reject, scoped to an exact revision), draft branches with ancestry. Lifecycle and viability are independent of each other.
- **Relationships:** condition_of, decides / defers, draft_of / branch_of, depends_on.
- **Actions:**
  - Approve a recovered strategy.
  - Record a decision.
  - Compare branches.
- **Updates:** a source correction flags every dependent strategy and draft, including drafts in other publications.
- **Acceptance example:** see `ACCEPTANCE.md` A2–A5.

## WP8 Litigation and Hearing Package

- **Answers:** for a stated purpose, which promoted primary sources prove each point, and what testimony and foundation each needs.
- **Columns:** point, promoted exhibit (primary source only), the testimony needed (who, and what from their own knowledge), foundation, readiness.
- **Relationships:** promoted_as, testifies_to, supports.
- **Actions:**
  - Select items for a purpose.
  - Assign testimony.
  - Release.
- **Updates:** an issued package is never rewritten. A correction makes a new revision.
- **Acceptance example:** an AI-chat recollection cannot be added as an exhibit. The system offers the matching original message instead, and Matt's own testimony to the event.

## What each source type must yield, and where Matt checks it

_Byline: Claude Code · Opus 5.5 · 2026-11-15._ Asked for by Matt on 2026-11-15 at 16:46: "what are we trying to get out of the chats, the recollections, the stories, the history, whatever." And at 16:50: "I want to see it before it's committed… What I should be able to adjust. Make it work."

- **Rows:** source type × content kind.
  - The source types are the three parser contracts (first-party human messaging, second-party human messaging, Matt's conversations with AI), plus documents.
  - Media and screenshots appear only as corroboration.
- **Status:** "exists today" follows `REEVALUATION-20261115.md` §1c, which found that nothing intelligent has run yet: 225 canonical rows, 61 created works, zero model calls.
  - "Defined, never run" means a Brain pack predicate exists but has produced nothing from real data.
- **Paths:** `ENG` = `modules/Probata/probata/modules/engine`; `PY` = `modules/Probata/probata/server/temporal`; `INTAKE` = `modules/Consignatio/Intake/backend/src/casebible_index`. `ai-chat.pack.json` and `propria/pack-selection.json` sit under `modules/Probata/probata/modules/forks/inite-brain/` (`packs/` for the pack). `server/…` and `scripts/…` paths are under `modules/Probata/probata/`.
- **Citations:** line numbers marked "review B", "review D" or "review E" come from those reviews (`docs/reviews/2026-11-15-vocabulary-alignment/`). I did not re-check them. `recipes.py` is uncommitted (E1 R7).
- **Pauses** (`E1-ENGINE-DESIGN.md` §2c):
  - **P1:** file metadata, per file.
  - **P2:** chunks, with the speaker and dates on each, per file.
  - **P3:** held Brain candidates, before anything commits.
- **[Claude]** Every row, field list, tier and pause assignment below is my proposal. The source types and the three pauses are Matt's.

| # | Source type · content kind | Must be extracted (fields) | Tier | Exists today | Gap | Feeds | Pause: what Matt sees and adjusts |
|---|---|---|---|---|---|---|---|
| 1 | First-party messaging · package and message metadata | Package: `device_holder` (Matt, named), `device_id`, `platform`, `export_tool`, `export_format`, `device_timezone`, `source_party: first`, `acquired_at`, `acquisition_method`. Per message: `sender`, `recipients` (named, with raw IDs), `communication_party`, `occurred_at` (offset, precision, `tz_source`), proposed `discovered_at`, `recorded_at`. **[Claude, review gap G2]** Also: `direction`, `conversation_id` (thread), the record's byte hash, `device`, `date_sent`, and links for replies, reactions and edits; two identical messages in the same second stay two rows | 0 | SBV adapters parse sender, direction and time (`ENG/adapters/sbv/sbv.go:98-103`). First-party context Activity (`ENG/activities/first_party_context.go:170`). Holder rule: ADR-0101 §9. `canonical_message.v1` carries direction, `date_sent` and the raw record only inside `native` (`ENG/packageprocess/message_record.go:68-82`) | B4 labels are not built. The messaging lane is unfinished (G20). No messaging package has run on the E1 path (§1c break 1). `canonical_message.v2` fields (G2). The per-device message index and backup supersession (task S8; OWNER-RULES "Cumulative SMS backups") are not built | WP2, WP3, all | **P1:** holder, parties, timezone, dates, names for raw IDs. **Conversation selection:** which conversations go to analysis |
| 2 | First-party messaging · claims, requests and arrangements | Claim: `said_by` (named), exact span, `occurred_at` (when said), stance, hedge, knowledge basis. Requests, offers, cancellations, agreements. Entities (people, places) | Stage 2 design **[owner 2026-11-16 13:52]** | Messages go straight into the analysis tables and do not go through the Brain **[owner 2026-11-16 13:46, 15:54]**, so the Brain `chat_memory` and `relationship` packs are not this route. Legacy LangExtract over SMS windows, compare-only (`server/tools/extractors/entity_events/langextract_extractor.py`, review B V14). Nothing extracts claims from messages on the analysis side | The message-analysis design is stage 2 (lead-up windows, mismatch search; owner 13:52). Spans anchor to the original message text, since there are no Brain chunks (G5). Segmenting messages by subject **[owner 2026-09-24]** moves to the analysis side; the segmenter is a prototype (`scripts/jev_eval/block_review_llm.py`, review E §B). No parenting-time states (WP4; Matt reshaped WP4 into a denial-of-access record at 15:19, not yet folded into WP4). Open **[owner 13:49, 15:54]**: whether some threads later go through the Brain, a second Brain, or the Brain as a noise filter | WP1, WP3, WP4, WP5, WP6 | **Conversation selection.** At analysis, AI only proposes candidates and Matt approves each **[owner 13:47]**. P2 and P3 do not apply |
| 3 | First-party messaging · behaviour and mood signals | Deterministic metrics computed in code: counts, reply gaps, night activity, unanswered runs, blocks. Per-conversation behaviour labels. Episode hypotheses with parties, quote and counter-reading, applied to both parties alike **[owner 2026-11-16 13:48: "it's unbiased"]**. Each label carries its definition version and its pass, as lived or with hindsight **[owner 14:05; Claude, G8]** | 0 (metrics); the rest is stage 2 design **[owner 13:52]** | Metrics: nothing in the platform (E1 §0c lists them as proposed). `ep_*` is defined only in the AI-chat Brain pack (`ai-chat.pack.json:257-367`), which messages do not go through. Model tests exist only as evaluations (`docs/receipts/jev-eval/RUNLOG.md`) | Mood is not defined (GAPS Q9). No message-side behaviour labels or messaging episode record; both are analysis-side, stage 2 | WP5, WP7 (at analysis) | At analysis: AI proposes each label; Matt approves or rejects it **[owner 13:47]** |
| 4 | Second-party messaging · package and message metadata | As row 1, with `device_holder` = Katrina Kinzel and `source_party: second`. "Sent" is converted with the holder: on her phone, "sent" means she sent it. Third-party conversations are marked by `communication_party`. Her backups are single copies and are always kept **[owner 2026-11-16 15:58]** | 0 | The same SBV adapters. No `second` value exists today: `VOCABULARY.md` §3 has only `first_party`, `acquired_third_party` and `unknown` | The `second` value. Holder conversion has never run on a second-party package (B4 exit 5). As row 1 (G2, S8) | WP2, WP3, all | **P1:** as row 1. The holder is the most important value **[owner memory: the device holder decides the table]**. **Conversation selection:** as row 1 |
| 5 | Second-party messaging · claims, reports and arrangements | As row 2, plus reporting chains (`reported_to`, taken only from the message that transmits it) and third-party statements | Stage 2 design | As row 2 | As row 2. Nothing produces reporting chains | WP1, WP3, WP4, WP5, WP6 | As row 2 |
| 6 | Second-party messaging · behaviour and mood signals | As row 3, applied to every party alike | 0; the rest stage 2 | As row 3 | As row 3 | WP5, WP7 | As row 3 |
| 7 | AI chats · package and conversation metadata | Platform, export format, conversation IDs and times, turn roles. The `user` turns are named as Matt. Assistant, system and tool turns stay `ai_context`. A proposed `discovered_at` from the conversations' own message times, never the file date (owner 2026-11-16 22:15); the file creation date is kept as provenance; `content_dates` lists each conversation's create, update, first and last message times **[owner 14:21; 2026-11-16 22:15]** | 0 | 225 canonical rows with roles in 4 conversations (`LIVE-READBACK-20261114.md`). DuckDB template `chatgpt_json_array` | Roles only, no named person (§1c WP3). No proposed `discovered_at`. B4 is not built | WP1, WP3, all | **P1:** dates, timezone, `discovered_at`, the person behind `user` |
| 8 | AI chats · Matt's recollections | What is remembered. `told_at` (the claim's `occurred_at`). `refers_to_time`, with precision and relative anchor. The original words (span). Hedge, and certainty as stated. The prompt that led to it, and what he had learned by then. Never from an assistant turn | 1 (router, dates), 2 | `recollects` and `recalls_uncertainly`: defined, never run (`ai-chat.pack.json:177`, `:227`). Python `RecollectionRecord` is a contract only (review B V11) | Brain changes 1–2 (spans, `objectMeta` qualifiers) and 3 (hold). The ai_chat eval passes 3 of 6 (review E §B) | WP1, WP2, WP3, WP6 (leads to originals), WP8 (`needs_testimony`) | **P2:** speaker and dates per chunk. **P3:** span, kind, dates, hedge, certainty, linked event |
| 9 | AI chats · stories and history | **[Claude]** Not a seventh kind. Each telling becomes recollection records (row 8) plus event candidates (row 11), grouped by episode and topic. Every telling counts **[owner 2026-08-30]** | 1 (segmenter), 2 | Nothing groups tellings. `turn_in_episode` and `addresses_topic`: defined, never run (`ai-chat.pack.json:117`, `:127`) | The episode record (`IDENTITY.md`, to build). The segmenter's tier disagrees between sources: the brief says Tier 1, E1 §0c puts subject segmentation at Tier 2, and the model is open | WP2, WP3, WP7 | **P2:** segment boundaries. **P3:** as rows 8 and 11 |
| 10 | AI chats · claims and reported information | `asserts`, `reports`, `quotes`, `attributes_to`: `said_by` (Matt, or the person he quotes), span, stance, hedge, knowledge basis (firsthand, reported, inferred, unknown). An assistant's text is `ai_context`, never a person's claim | 2 | Defined, never run (`ai-chat.pack.json:7`, `:17`, `:27`, `:37`). A live negative check failed: assistant text became `attributes_to` on a person (review E §B). Python extraction gives an assistant turn `asserted_by = "assistant:…"` (review B C12) | Brain changes 1–3. A guard so assistant text is never credited to a person | WP1, WP3, WP5 | **P3:** speaker, span, kind, stance, hedge, basis |
| 11 | AI chats · events mentioned | `event_occurred` {what, date text, start, end, precision including season and relative, actors, place, stated by}. `participated_in`. `occurred_before`. Links to the claims that describe the event | 1 (dates), 2 | Defined, never run (`ai-chat.pack.json:187-217`) | No event identity rules for recurring exchanges. Four different precision lists (review B C11). The uncommitted `recipes.py` `event_ner` makes events without the claim side (review B C3) | WP2, WP4, WP6 | **P3:** event dates, precision and anchor, participants, place, which claims describe it |
| 12 | AI chats · created works | Exact revisions (letters, motions, emails, drafts) with source spans, `draft_of` and `branch_of`, and status. Each is also its own Brain document | 0 (span recovery), 1 (created-work detector) | Produced live: 61 exact revisions for `chatgpt` (`server/analysis/intermediate/extraction.py:113`, run by `package_recover_context_products_activity`, `INTAKE/investigation/context_products.py:15`) | Not yet Brain documents (B7). Whether prompt templates and handoff summaries count is Matt's call (review E §C2) | WP7, WP8 (drafts only, never exhibits; a court document we create is never evidence **[owner 2026-11-16 15:29]**) | **P2:** keep or remove each created work, and its span |
| 13 | AI chats · strategies, theories, decisions, questions and leads | A theory or strategy with its conditions, assessments and decisions, scoped to a revision. Open questions. Leads, with custodian and acquisition route | 2 (recover), 3 (assess, at analysis) | Python contracts only (`TheoryPayload`, `StrategyPayload`, `LeadPayload`; review D WP6, WP7). Legal-desktop `StrategyNote` is free text | No extraction. Lead, question and gap overlap (review B C10). Analysis-side products wait for B12 | WP6, WP7 | **P3:** approve each recovered strategy or lead; its kind and scope |
| 14 | AI chats · behaviour and mood signals | `ep_*` hypotheses about the episodes Matt describes, with parties, quote and counter-reading; cooperation and repair are looked for too. Per-conversation labels. Matt's stated mood | 1 (quick sentiment), 2, 3 (`ep_*`) | `ep_*`: defined and installed, never run on real data (`ai-chat.pack.json:257-367`; review E §B, eval 3 of 6) | Mood is not defined (GAPS Q9). The grouping view stays off **[owner 2026-11-12 15:29]** | WP5, WP7 (at analysis) | **P3:** parties, quote, counter-reading; approve or reject |
| 15 | AI chats · people and relationships | Named people and aliases. `related_to` {relation}. `interacted_with` (person to person, within one episode). `unresolved: <raw id>` | 1 (GLiNER), 2 | `related_to` and `interacted_with`: defined, never run (`ai-chat.pack.json:237`, `:247`). `place` vs `location` and the CRM-style entity enum conflict (review B C5) | The Brain entity enum (B3). Person naming (§1c WP3) | WP3 | **P3:** entity type; merge or split (reversible); link a mention to a named person |
| 16 | Documents · court orders | Order ID, court, date, effective and end dates, clauses, obligations, responsible party, exceptions, parenting-time schedule | 0 (structure), 2 | Document scan, split and chunk Activities exist (`PY/document_context_activities.py:65-115`) but have not run on this path. The Brain `legal` pack has 5 contract-law predicates (review B V7). Nothing else (review D WP4) | An order and obligation extractor and its vocabulary (B12) | WP4, WP5 | **P1:** document date, court, author. **P3:** each clause and obligation |
| 17 | Documents · filings and letters | The named author. The date filed or sent. Exact statements as claims: a filing "proves the statement was made, not that it is true". Allegations and responses. Sworn or not | 0, 2 | The same document Activities. Nothing extracts claims from documents | No documents on this path yet (§1c break 1). No allegation and response pairing (review D WP5) | WP1, WP2, WP5 | **P1:** author, dates, document type. **P3:** as row 10 |
| 18 | Media and screenshots · corroboration only | The message or event each one corroborates; its text; device and holder, decided per item; capture time | 0 (OCR), 1 | Nothing on this path. Rule: screenshots corroborate text copies and never become messages **[owner memory]**. The holder is decided per item (ADR-0101 §9) | No OCR step in E1. No link to the original message | WP1 (support), WP2, WP8 (primary sources only) | **P1:** holder, capture time. Which message it corroborates: the pause is open, since messages no longer reach P3 (TASKS S1-fix, G6) |

### What Matt can adjust at each pause

This is the definitive list. `E1-ENGINE-DESIGN.md` §2c builds the decision payloads from it.

- Every value shows its proposed value and where that value came from.
- A correction is saved as Matt's, beside the proposed value **[owner 2026-11-15 14:21]**.
- Approval narrows a proposal, never widens it **[owner 2026-11-13 02:17]**.
- Every pause has the relevance checkbox **[owner 2026-11-15 14:32]**.

**P1, file metadata (per file). Matt can adjust:**
- the file creation date (proposed from the catalog, the B2 object time and the archive member time);
- the source's own date range (conversation and message times), by fixing `device_timezone` and its `tz_source`; for AI chats it is the field `content_dates`, per conversation, and the file date is never used for it **[owner 2026-11-16 22:15]**;
- the proposed `discovered_at`;
- the source type (first-party messaging, second-party messaging, AI chat, document, media);
- `source_party` (`first`, `second`, `third`);
- `device_holder`, as a named person;
- `device_id`, `platform`, `export_tool`, `acquired_at`, `acquisition_method`;
- the person behind each raw identifier in the file, or leaving it as `unresolved: <raw id>`;
- for documents: author, document date, court and document type;
- the relevance checkbox for the file.
- **Not adjustable [Claude]:** format, parser and route. The registry picks them; the owner never picks a parser (E1 §1d).

**Conversation selection (messaging files only, after P1).** Matt, 2026-11-16 16:33: "while it's an sbv being previewed I need to be able to select the individual conversations to export to analysis but like for the most part it'll be whole conversations and just excluding certain conversations that won't be relevant". Matt can:
- select or exclude each conversation in the SBV preview; a selected conversation goes into the analysis tables whole;
- leave personal, work and junk conversations behind (they stay in the package, untouched);
- rely on partners he marked relevant before being selected automatically in later backups **[owner 16:34]**.
- **[Claude]** Excluded partners stay excluded in later backups and a new partner waits for his choice (Micah's reading of Q25, not Matt's words). Messaging files then skip P2 and P3: messages do not go through the Brain **[owner 13:46, 15:54]**.

**P2, chunks, with the speaker and dates on each (per file; AI chats and documents). Matt can adjust:**
- segment (episode) boundaries: split, merge or move;
- chunk boundaries: split, merge or move;
- the speaker of each turn, as a named person, with a scope. The scope is either this turn only, or every turn from that raw identifier or role; the second also updates the P1 naming;
- `occurred_at` on a turn that is wrong or missing, with precision and offset, and a scope (this chunk, or the whole file). A timezone fix goes back to P1;
- the router's label per conversation: keep it, or leave it behind as coding or non-personal history. This is decided per conversation only **[owner 2026-11-11 11:09]**;
- each created work: keep or remove it, and its start and end;
- the relevance checkbox per chunk or conversation.

**P3, held Brain candidates, before commit. Matt can adjust:**
- tick to approve each candidate, reject it, or leave it held. Unticked items stay held;
- the kind label (`claim`, `recollection`, `event`, `primary_source`, `ai_context`, `needs_testimony`). A kind change never makes anything evidence, and an AI-chat item can never be `primary_source`;
- the speaker (`said_by`), as a named person. An assistant turn can never be credited to a person;
- the span, by re-selecting the exact quoted words in the source. Brain facts must match the source word for word, so words are never typed in;
- the qualifiers: stance, hedge, knowledge basis, certainty as stated;
- the dates: an event's `occurred_at` with precision, relative anchor and offset; for a recollection, `told_at` against `refers_to_time`;
- entities: type, merge or split (reversible and logged), and linking a mention to a named person;
- event links: which claims describe which event, its participants and place;
- behaviour labels (`ep_*`): the parties, who did what, the quote and the counter-reading. Approve or reject the hypothesis;
- mood labels, only once Matt defines mood (GAPS Q9);
- a recovered strategy, theory, decision, question or lead: approve it, and set its kind and the revision it is scoped to;
- an order's clauses and obligations: the clause text span, responsible party, conditions, exceptions, and effective and end dates;
- for a screenshot or media item: which message or event it corroborates;
- the flags `known_original`, `evidence_candidate` (never AI chats) and `hindsight`, each with an optional note;
- the relevance checkbox (`relevant`, `irrelevant`, `unmarked`);
- the Conflicts queue: keep alternatives unresolved, split them, or set a reversible working resolution.
- Corrections survive re-extraction (Brain change 4).

### Gaps where nothing exists today

- **Rows 1 and 4:** no proposed labels (B4). Row 4 also has no `second` source-party value, and holder conversion has never run on a second-party package. No conversation selection step, no message index and no `canonical_message.v2` fields.
- **Rows 2 and 5:** the analysis of messages (claims, reporting chains) is stage 2 design **[owner 2026-11-16 13:52]**; nothing is built.
- **Row 17:** no claim extraction from documents.
- **Rows 3 and 6:** no deterministic messaging metrics on the analysis tables; message-side behaviour labels and episodes are stage 2. Mood is undefined.
- **Row 9:** no episode record. Nothing groups the tellings.
- **Row 13:** no extraction of strategies, theories, decisions or leads.
- **Row 16:** no court-order extractor and no vocabulary for it.
- **Row 18:** no OCR step, and no link from a screenshot to its original message.
- **Rows 8, 10, 11, 14 and 15:** the predicates are defined and installed but have never run. They need Brain changes 1–3.
