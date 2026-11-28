# COVERAGE: the original handoff against what exists, and the steps that close the gaps

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._ Written to `CLAUDE-COVERAGE-PROMPT.md` (Matt's instruction, drafted by Micah 20:14, sent 21:44). Planning only: nothing was built, deployed, moved or deleted.
>
> **`handoff-original/` is the reference. The original wins.** Every row below was checked against `handoff-original/Codex_Graph_Handoff/` (42 files, byte-identical to `F:\Users\matts\Downloads\Codex_Graph_Handoff.zip`; hashes in `handoff-original/SOURCE.md`). `WORK-PRODUCTS.md` and the other derived files were not used as a source; they are checked against the original in the DRIFT section.
>
> Paths below are relative to `handoff-original/Codex_Graph_Handoff/` unless they start with `docs/` or `modules/`.

## Matt's corrections that govern this file (21:53, 21:54 and 21:55 EST, via Micah, verbatim)

> **21:53:** "OK well. That means you fucked up because you were supposed to build the analysis databases in the analysis database next to the fucking Geo. stuff. That was that was the contract. That was the fucking contract. Umm, with that? The brain is not the analysis function. Brain is basically a. Fancy extractor? For what I learned, how I lived it, what I experienced, what I'm telling the therapists and stuff that that that's what that's doing. We're going to take that information. Move it to the analysis tables. We haven't designed the analysis functions yet. That's a multipass multi model, multi system thing. But we can't even get the things properly fucking extracted, can we 'cause you keep fucking it up? So we can't really design that yet."
>
> **21:54:** "And you're not correct, because you're not recalling things before regurgitating fucking lies. The brain takes in everything. I go through. I see what it learned. I decide what's noise and then we move stuff into the fucking analysis tables."
>
> **21:55:** "By everything I mean all of the knowledge. That I have given the AIS, OK, my experiences, what I think, my thoughts, the timelines, it gets all of that."

What follows from them, applied throughout:
- **Where things land (Matt's contract, not a proposal):** every extracted object and the analysis tables live in the `analysis` namespace, beside `analysis/geo`. In the "Ends up in" column, **Analysis means those tables.** Records or relationships kept in `propria/platform` or in the Brain are drift (see DRIFT).
- **AI chats:** everything goes into the Brain, unfiltered: all the knowledge Matt gave the AIs, his experiences, what he thinks, his thoughts and his timelines (21:55). That covers every AI-chat object in this file (recollections, interpretations and thoughts, claims, events and timelines, strategy, experience), with nothing filtered out before it. Matt reviews what it learned (the held candidates at P3) and decides what is noise. **Only what Matt keeps moves into the `analysis` tables.** Nothing moves automatically. The Brain is an extractor for the AI chats only; it is never the analysis home and never the authority.
- **Messages still bypass the Brain** (`docs/OWNER-RULES.md`, Matt 13:43–16:34). Matt chooses the message threads in the SBV preview; "the Brain takes in everything" applies to the AI chats, not to messages.
- **Forensic analysis functions are not designed yet (Matt 21:53).** That covers claim against corpus, behaviour patterns, contradictions, evidence assessments, issue analysis, change impact and everything built on them. Wherever a row below says FA as the step, or Step S9, S10 or S11, read it as **"not designed yet (Matt 21:53); design with Matt after extraction is right"**. Nothing in this file is a design for those functions. The rows only record what the handoff requires and what is missing.
- **Priority:** get every source extracted correctly into the analysis tables first, plus the reference data.

## Counts

| What | In the original | Rows here | Covered |
|---|---|---|---|
| Capability IDs in `foundation/Capability_Crosswalk.json` / `.md` (001–110) | 110 | 110 (§5, one row each, no grouping) | 110 / 110 |
| Typed record forms: `foundation/contracts/models.py` payload types (lines 230–312) | 20 | 20 (§2a, T01–T20) | 20 / 20 |
| Typed record forms: `contracts/analysis_contracts.py` extension types (lines 65–256) | 11 | 11 (EvidenceRelation in §2a T21; the six intermediate artifacts in §3 A1–A6; four behaviour types in §6 B01–B04) | 11 / 11 |
| Object types in `inputs/Intermediate_Layer_Proposal.txt` §2 (lines 57–66) | 10 | 10 (§2b, O01–O10) | 10 / 10 |
| Record families R01–R12 (`foundation/Intermediate_Record_Model.md` lines 17–28) | 12 | 12 (§2c) | 12 / 12 |
| Common envelope sections (`Intermediate_Layer_Proposal.txt` lines 144–152) plus temporal bindings (`Graph_Semantics.md:53`) | 6 | 6 (§2d) | 6 / 6 |
| Six intermediate artifacts (`Intermediate_Layer_Proposal.txt` lines 232–237; `Graph_Semantics.md` lines 61–66) | 6 | 6 (§3) | 6 / 6 |
| Eight living work products (`foundation/Eight_Work_Product_Specification.md` lines 13–20) and their 8 templates | 8 + 8 | 8 (§4a, template named in each row) | 8 / 8 |
| Reusable views V01–V07 and packet presets P01–P06 (`Intermediate_Record_Model.md` lines 38–59) | 13 | 13 (§4b) | 13 / 13 |
| Behaviour items (4 extension types, 7 detector targets, 4 broader hypotheses, method rules) | 20 | 20 (§6, B01–B20) | 20 / 20 |
| AI processing recipes R01–R10 (`foundation/AI_Processing_Recipes.md`) | 10 | 10 (§11a) | 10 / 10 |
| Required integration checks (`Implementation_Checklist.md` lines 50–65) | 16 | 16 (§11c) | 16 / 16 |

Rows here are coverage rows. "Covered" means the item has a row with its gap and the step that closes it. It does **not** mean anything is built. Almost nothing below exists beyond contracts and 4 AI-chat packets.

### Legend

- **Source lanes:** AIL = AI chat, lawyer side; AIT = AI chat, therapist side; MSG = messages (SMS/MMS/calls) between Matt Salem and Katrina Kinzel from Matt's devices; HER = Katrina Kinzel's phone; GPS; CALL = call logs; VOICE = voice recordings (voicemails, recorded calls); SURV = surveillance recordings; DOC = documents (orders, filings, letters); SHOT = screenshots and photos; DER = derived (made from other records); MATT = Matt's own entry.
- **Pipeline steps:** INT = intake (detect, adopt, parse, all data); P1 = file metadata pause; SEL = thread selection in the SBV preview (messages); RAW = raw all-data store; PROV = provenance table; ASSOC = association check and named-entity extraction (messages); P2 = chunk pause (AI chats, documents); EXT = the Brain takes in everything from the AI chats (with the external indexers) and holds what it learned; P3 = Matt reviews what it learned and decides what is noise, and only what he keeps moves into the `analysis` tables; FA = forensic analysis, **not designed yet (Matt 21:53)**; COMP = compose a view or work revision; PROMO = promotion to evidence; REL = release check.
- **Matt checks it at:** the pause or review where Matt approves, corrects or rejects.
- **Ends up in:** Analysis (the `analysis` namespace beside `analysis/geo`, Matt 21:53) / Investigative / Legal / Evidence, plus Reference only where Matt said so (aliases and identities, 21:30; created works, 19:58).
- **Exists now:** "contract only" = a Pydantic contract exists in `modules/Probata/probata/server/contracts/intermediate_graph.py` / `intermediate_payloads.py` (adviser read 2026-11-16) with **0 live rows**; this is "code exists, unproven". A number is a live row count (adviser read 2026-11-16, SurrealDB 4.0.1, read-only). "nothing" = no code or data found. "not checked" = nobody opened it; a cell saying "not checked; adviser read" means the adviser read it and no one opened the code.
- **Step that closes it:** S0–S14 in "Steps that close the gaps" (a Claude proposal).

---

## §1 Row zero: intake captures all data

| # | Handoff item / Matt's rule | Comes from | Extracted at | Matt checks it at | Used by | Ends up in | Exists now | Gap | Step | Depends on |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | Matt 2026-11-16 19:03, verbatim (`docs/OWNER-RULES.md:18`): "ALL DATA IS CAPTURED AND RECORDED AND KEPT ALLWAYS! INCLUDIG FILE META AND MIME DATA IF ITS PDF OR XML I WANT THE EMBEDDED DATA AND !!% TIMES THROUGH THIS PROCESS IVE SPECIFICALLY SAID THAT ALL THE FUCKING SMS BACKUP AND RESTORE DATA EVERY GODDAMN FIELD IS EXTRACTED AND PUT IN THE DATA BASE!!! WE HHAVE A NORMQALIZED TABLE THAT IS THE BASICS TO MORE EASILY REASSEMBLE PLATFORM HOPPED CONVOS BUT ALL DATA ALWAYS !!!" (Earlier statement of the same rule: D-136, 2026-09-02, `modules/Probata/probata/docs/DECISION_LOG.md:327`.) Matt 19:36: "Every last fucking piece of fucking data gets fucking extracted. Service centers fucking. Call Reed logs fucking inbox status fucking every last bit right down to the unix timestamp." Handoff `Implementation_Checklist.md:65`: "Exact source spans, content hashes, model outputs and input revisions permit reproduction and review of a finding." | MSG, HER, CALL, DOC, SHOT, VOICE, SURV, AIL/AIT exports | INT → RAW | P1; ASSOC | all eight | Analysis (raw); Evidence after promotion | **Violation:** `modules/Probata/probata/modules/forks/sbv/internal/parser.go:35-100` reads a fixed struct whitelist; `sms_xml_importer.go:875` `structMetadata()` saves only whitelisted fields (prompt; adviser read). Original record bytes are kept for SMS, calls and MMS (`parseonly.Record.Raw`, `modules/Probata/probata/modules/forks/sbv/pkg/parseonly/parseonly.go:198`), so everything is recoverable. The engine keeps the rest in one blob: `modules/Probata/probata/modules/engine/packageprocess/message_record.go:42` (`Native`), mapped at `:68-82`. File metadata, MIME, embedded PDF/XML, EXIF and sidecars: not checked. ChatGPT export: `user.json`, node metadata and `chat.html` reach no platform field (Claude read of the real zip, tonight's notes §2) | Unlisted attributes (`date_sent`, `locked`, `seen`, `error_code`, MMS part and address extras, call extras) never become fields; file metadata and embedded data are not captured as fields | S2 | — |

**Closing step (S2):** capture every attribute of every element generically, in source order, plus file metadata, MIME, embedded PDF/XML data, EXIF/XMP/container tags and sidecars. **Test:** on a real SMS XML, the distinct attributes per element in the XML equal those stored in the database, **zero missing**.

---

## §2 Typed objects and the envelope

### §2a The 31 contract forms

Foundation forms: `foundation/contracts/models.py` (record types at the lines cited). Extension forms: `contracts/analysis_contracts.py`.

| # | Handoff item (file:line, quoted) | Comes from | Extracted at | Matt checks it at | Used by | Ends up in | Exists now | Gap | Step | Depends on |
|---|---|---|---|---|---|---|---|---|---|---|
| T01 | `models.py:230` "type: Literal['source_account']"; payload `:46-48` "source_kind: Literal['conversation', 'message', 'document', 'draft', 'transcript']" | all lanes | INT → EXT/ASSOC | P1 | WP1 | Analysis | **153 live** `source_account` (chatgpt turns only) in `propria/platform intermediate_revision` | none for messages, documents, transcripts | S4, S6, S7 | 0 |
| T02 | `models.py:234` "type: Literal['assertion']"; `:57-60` stance, knowledge_basis, factual_status | AIL, AIT, MSG, HER, DOC | EXT (chats); ASSOC (messages); document extractor | P3; ASSOC | WP1, WP5 | Investigative + Legal (from chats); a message as the record of a statement → Evidence after promotion | contract only; Brain `asserts`/`reports`/`quotes` defined, never run (not checked; adviser read) | never run; messages have no extraction | S6, S7 | S5 |
| T03 | `models.py:238` "type: Literal['recollection']" | AIL, AIT | EXT | P2 (dates), P3 | WP1, WP2, WP8 | Legal (testimony prep) | contract only; Brain `recollects`, `recalls_uncertainly` never run | never run | S6 | S5 |
| T04 | `models.py:242` "type: Literal['event_candidate']"; `:77` "resolution_state: Literal['candidate', 'reviewed_identity', 'unresolved']" | all lanes | EXT; ASSOC; FA | P3; FA review | WP2, WP4 | Analysis; its source records → Evidence | contract only; Brain `event_occurred` never run | no identity rules for recurring exchanges; relative dates not resolved | S8 | S6, S7 |
| T05 | `models.py:246` "type: Literal['issue']" | MATT, DER | FA | FA review | WP5 | Legal | contract only | no issue catalogue (MCL 722.23 factors) | S11 | S9 |
| T06 | `models.py:250` "type: Literal['interest']" | AIL, AIT | EXT | P3 | WP6 | Investigative | contract only | not in derived vocabulary | S6 | S5 |
| T07 | `models.py:254` "type: Literal['lead']"; `:97` "state: Literal['proposed', 'open', 'closed', 'blocked']" | AIL, DER | EXT; FA | P3; open/close | WP6 | Investigative | contract only | never run | S6, S11 | S5 |
| T08 | `models.py:258` "type: Literal['question']"; `:103` answer_state | AIL, AIT, DER | EXT; FA | P3; open/close | WP6 | Investigative | contract only | never run | S6, S11 | S5 |
| T09 | `models.py:262` "type: Literal['interpretation']" | AIL, AIT | EXT | P3 | WP1, WP7 | Legal (restricted) | contract only | never run | S6 | S5 |
| T10 | `models.py:266` "type: Literal['theory']"; `:112` "theory_kind: Literal['factual_explanation', 'legal_theory', 'case_narrative']" | AIL | EXT; FA | P3 | WP7 | Legal | contract only | never run | S6 | S5 |
| T11 | `models.py:270` "type: Literal['condition']"; `:122` "state: Literal['satisfied', 'unsatisfied', 'unknown', 'disputed']" | AIL, DER | EXT; FA | P3 | WP7 | Legal | contract only | never run | S6, S11 | S5 |
| T12 | `models.py:274` "type: Literal['assessment']"; `:129` assessment_kind | AIL, DER | EXT; FA | P3 | WP5, WP7 | Legal | contract only | never run | S6, S9 | S5 |
| T13 | `models.py:278` "type: Literal['strategy']"; `:144-147` lifecycle, viability, selection, authorization | AIL | EXT | P3 | WP7 | Legal | contract only; Legal-desktop `StrategyNote` is free text (not checked; adviser read) | never run | S6 | S5 |
| T14 | `models.py:288` "type: Literal['decision']"; `:152` decision_kind | AIL, MATT | EXT | P3 | WP7 | Legal | contract only | never run | S6 | S5 |
| T15 | `models.py:292` "type: Literal['task']" | DER, MATT | FA | open/close | WP6 | Investigative | contract only | never run | S11 | S5 |
| T16 | `models.py:296` "type: Literal['draft_work']" | AIL | recovery after the commit (S2f) | P2 (start and end only) | WP7, WP8 | **Reference, for the legal side** (Matt 19:58) | **61 live** | not yet in a reference home; derived P2 still says "keep or remove" | S6 | — |
| T17 | `models.py:300` "type: Literal['draft_revision']"; `:182` "status: Literal['rough', 'working', 'reviewed', 'approved_for_scope', 'abandoned', 'issued']" | AIL | recovery after the commit | P2 (start and end only) | WP7, WP8 | Reference, for the legal side | **61 live** | as T16 | S6 | — |
| T18 | `models.py:304` "type: Literal['review']"; `:192` review_kind | MATT | every pause | each pause | all | Analysis (decided data) | contract only; `intermediate_review` **0 rows** | corrections do not survive re-extraction | S5 | — |
| T19 | `models.py:308` "type: Literal['report']" | DER | COMP | REL | WP8 | Legal | contract only; views route `intermediate_routes.py:253` renders live (not checked; adviser read) | no frozen issued reports | S13 | S11 |
| T20 | `models.py:312` "type: Literal['correction']" | MATT | every pause | each pause | all | Analysis (decided data) | contract only | as T18 | S5 | — |
| T21 | `analysis_contracts.py:106-115` "type: Literal["evidence_relation"]"; stance "supports", "challenges", "qualifies", "context_for", "repeats", "insufficient_to_assess"; evaluated_question "statement_was_made", "event_occurred", "identity", "interpretation", "impact", "condition"; independence | DER | FA | FA review (each link) | WP1, WP5, WP8 | Analysis → the case | contract only (`intermediate_graph.py:115`, adviser read) | no store where a message and a claim are both reachable | S9 | S5, S6, S7 |

(Extension forms not in this table: the six intermediate artifacts → §3; `behavior_observation`, `behavior_annotation`, `association_candidate`, `pattern_hypothesis` → §6.)

### §2b The ten object types in the intermediate-layer proposal

| # | Handoff item (file:line, quoted) | Maps to | Comes from | Extracted at | Matt checks it at | Ends up in | Exists now | Gap | Step |
|---|---|---|---|---|---|---|---|---|---|
| O01 | `inputs/Intermediate_Layer_Proposal.txt:57` "Assertion … Records what was claimed, not whether it happened" | T02 | AIL, AIT, MSG, HER, DOC | EXT; ASSOC | P3; ASSOC | Investigative / Legal; message statements → Evidence after promotion | contract only | never run; the proposal's own worked example (`:158-214`) is **messages** and nothing extracts from messages | S6, S7 |
| O02 | `:58` "Event … Represents the occurrence being reconstructed" | T04 | all | EXT; ASSOC; FA | P3; FA | Analysis | contract only | — | S8 |
| O03 | `:59` "Observation … Retains the observer and limits of observation" | T02 (qualified form, `Intermediate_Record_Model.md:18`) | MSG, HER, SHOT | ASSOC | ASSOC | Analysis | contract only | no producer for messages | S7 |
| O04 | `:60` "Recollection … Separates the date of remembering from the date remembered"; fields `:416` "`recorded_at`, `recalled_event_time`, `original_words`, `memory_basis`, `certainty_as_expressed`, `prompt_or_question`, and `subsequent_information_exposure`" | T03 | AIL, AIT | EXT | P2, P3 | Legal | contract only | `prompt_or_question` and `subsequent_information_exposure` not in the derived field lists (not checked; adviser read) | S6 |
| O05 | `:61` "Thought … Not treated as an evidentiary fact"; functions `:361-370` recollection, interpretation, hypothesis, concern, investigative idea, strategy, open question, reflection | T09, T10, T13, T08, T07 | AIL, AIT | EXT | P3 | Legal (restricted) / Investigative | contract only | no extractor sorts by function; "concern" and "reflection" have no home | S6 |
| O06 | `:62` "Hypothesis … Tracks evidence for and against it" | T10 | AIL | EXT; FA | P3 | Legal | contract only | — | S6, S9 |
| O07 | `:63` "Question … Becomes a target for further investigation" | T08 | AIL, DER | EXT; FA | P3 | Investigative | contract only | — | S6, S11 |
| O08 | `:64` "Evidence lead … Records what to obtain and why" | T07 | AIL, DER | EXT; FA | P3 | Investigative | contract only | lead, question and gap overlap in the derived kit | S6, S11 |
| O09 | `:65` "Relationship … Links statements, events, people, sources, and issues" | `foundation/contracts/relationship.schema.json`; T21 | DER | FA | per link | Analysis | engine `ctx_*` edges; Brain edges (not checked; adviser read) | no single graph holding AI-chat objects and messages, GPS and documents | S5 |
| O10 | `:66` "Review decision … Records acceptance, rejection, correction, or uncertainty" | T18, T20 | MATT | each pause | each pause | Analysis (decided) | 0 rows | — | S5 |

### §2c The twelve record families

`foundation/Intermediate_Record_Model.md:30`: "These are 12 conceptual families, not necessarily 12 database tables."

| # | Family (file:line, quoted) | Forms | Covered by rows |
|---|---|---|---|
| R01 | `:17` "Source account … Reuse existing source and span records." | T01 | T01, row 0 |
| R02 | `:18` "Statement … Observation, allegation, admission and denial are qualified forms, not separate subsystems." | T02, T03 | T02, T03, O01, O03, O04 |
| R03 | `:19` "Event … Event identity merges and splits remain reviewable." | T04 | T04, A2 |
| R04 | `:20` "Open item … Unknown significance is valid." | T06, T07, T08 | T06–T08 |
| R05 | `:21` "Issue …" | T05 | T05, A4 |
| R06 | `:22` "Theory … Factual and legal theories are labeled distinctly." | T10 | T10 |
| R07 | `:23` "Assessment … allow disagreement." | T12 | T12, A3 |
| R08 | `:24` "Strategy option … independent lifecycle, viability, selection and authorization states." | T13 | T13 |
| R09 | `:25` "Condition … satisfied/unsatisfied/unknown/disputed state" | T11 | T11 |
| R10 | `:26` "Decision … exact target version, source words, scope, time and limits." | T14 | T14 |
| R11 | `:27` "Work and revisions … Rough drafts remain retrievable." | T16, T17 | T16, T17 (Reference, legal side) |
| R12 | `:28` "Review and change record … processing receipt or change-impact finding" | T18, T20, A6 | T18, T20, A6 |

`:32` "Do not create a second competing person registry merely to generate a report." → identity rows K05–K06.

### §2d The common envelope

| # | Handoff item (file:line, quoted) | Exists now | Gap | Step |
|---|---|---|---|---|
| E01 | `Intermediate_Layer_Proposal.txt:144` "Content — what the object represents." | typed payloads in the contracts | — | — |
| E02 | `:146` "Provenance — exactly where it came from." | `Provenance` model; **214 live** `source_span` (chatgpt) | spans anchor to Brain chunks in the derived plan; the native id + generation + code-point range form (`models.py:37` "kind: Literal['unicode_codepoint_range']") is not built (G5) | S5 |
| E03 | `:148` "Epistemic status — how the information is known, whether the extraction was checked, and whether the underlying proposition is established, disputed, or unresolved." | `review_state` and `factual_status` fields | **What Matt's tick means is open (Q26b).** Both states stay separate | S0 |
| E04 | `:150` "Links — how it connects to the rest of the case." | refs inside the contracts | not stored as graph edges anywhere | S5 |
| E05 | `:152` "Workflow — what still needs to happen."; `analysis_contracts.py:60` "sensitivity: Literal["case_sensitive", "restricted_analysis"]" | partial | `restricted_analysis` not enforced in traversal (`Implementation_Checklist.md:63`, check 14) | S5 |
| E06 | `Graph_Semantics.md:53` "Occurrence time describes the event; statement time describes when the account was expressed; applicability time describes when a relationship, baseline or condition applies. System time describes when a representation was recorded or superseded."; `analysis_contracts.py:23` `TemporalBindings` | Matt's three clocks (occurred, became known, recorded; `docs/canon/time.md:1,16`, with the rule in force today in `docs/OWNER-RULES.md`) | `discovered_at` is per file, not per item (G1); applicability time and knowledge snapshot not stored | S3, S5, S8 |

---

## §3 The Conversation Analysis Packet and the six intermediate artifacts

| # | Handoff item (file:line, quoted) | Comes from | Extracted at | Matt checks it at | Used by | Ends up in | Exists now | Gap | Step | Depends on |
|---|---|---|---|---|---|---|---|---|---|---|
| A1 | `Intermediate_Layer_Proposal.txt:232` "1. Conversation Analysis Packet … Captures everything extracted from a conversation segment … Versioned extraction output"; `Graph_Semantics.md:61` "ConversationAnalysisPacket freezes a bounded extraction attempt"; `analysis_contracts.py:159-171` | AIL, AIT, MSG, HER | EXT; ASSOC | P3; ASSOC | all eight | Analysis | **4 live** packets (chatgpt), which reference only source accounts and works | no packets for messages; no claims, events, questions or leads inside them | S6, S7 | S5 |
| A2 | `:233` "2. Event Reconciliation Record … Resolves whether new information belongs to an existing event or creates a new one"; `:323` "Do not allow semantic similarity alone to merge events."; `analysis_contracts.py:190` "proposed_resolution: Literal["new", "same_event", "related_distinct", "split", "defer"]" | DER | FA | FA review (each merge/split) | WP2, WP4 | Analysis | contract only | no proposer; no apply-by-review step | S8 | S6, S7 |
| A3 | `:234` "3. Evidence Assessment Card … Evaluates support, contradiction, reliability, and uncertainty for a proposition"; `:347` "It should never equate a high model-confidence score with a high probability that the underlying proposition is true." | DER | FA | FA review | WP1, WP5, WP7 | Analysis → Legal | contract only | nothing gathers evidence relations | S9 | T21 |
| A4 | `:235` "4. Issue Analysis Card … Connects relevant evidence and events to a specific custody or litigation issue" | DER, MATT | FA | FA review | WP5 | Legal | contract only | no issues | S11 | S9 |
| A5 | `:236` "5. Investigation Lead / Gap Ticket … Open until resolved, abandoned, or superseded"; `Graph_Semantics.md:65` "The ticket is not an authorization to contact anyone or serve discovery." | DER | FA | open/close | WP6 | Investigative | contract only | — | S11 | S9 |
| A6 | `:237` "6. Change Impact Record … Identifies what previously generated analyses must be reconsidered after new evidence"; `:482-518` (CI-027 example); `analysis_contracts.py:252` "proposed_action: Literal["recheck", "reopen", "new_revision", "mark_stale", "no_substantive_change"]" | DER | FA (on any new source or correction) | FA review | all eight | Analysis | contract only; impact route `intermediate_routes.py:259` and a test (not checked; adviser read) | no dependency edges to traverse on live data | S11 | S5 |
| A7 | `:520-534` Store / Analyze / Publish: "Store — Atomic objects, sources, links, uncertainty, and review history"; "Publish — The eight living artifacts and purpose-specific reports" | — | — | — | all | — | partial (`intermediate_revision`, `intermediate_publication` 4) | no analytical objects stored | S5 | — |
| A8 | `:457` "processing must be idempotent, so rerunning the same source does not duplicate objects; and human review decisions must survive re-extraction" | — | — | — | all | — | Temporal stage keys exist (E1); review survival not built | corrections do not survive re-extraction | S5 | — |

---

## §4 The eight work products, their templates, views and packet presets

### §4a The eight living work products

`Intermediate_Layer_Proposal.txt:461`: "The eight consolidated artifacts should be materialized views of the case knowledge, not independent stores of duplicated facts." All eight render through one route today, `intermediate_routes.py:253` (not checked; adviser read), and it has nothing analytical to show.

| # | Handoff item (file:line, quoted) | Principal contents (`Eight_Work_Product_Specification.md:13-20`) | Template | Comes from | Consumes (`Intermediate_Layer_Proposal.txt:465-472`) | Ends up in | Exists now | Gap | Step |
|---|---|---|---|---|---|---|---|---|---|
| W1 | Source accounts; exact spans; assertions and recollections; firsthand or reported knowledge; context; provenance; evidence links; extraction uncertainty | `Eight_Work_Product_Specification.md:13` "Evidence and Assertion Ledger" | `foundation/templates/01_Evidence_and_Assertion_Ledger.md` | all lanes | "Assertions, observations, recollections, source references, evidence assessments" | Analysis; primary sources → Evidence | only 153 source accounts | everything else | S6, S7, S9, S11 |
| W2 | Event candidates; identity resolution; competing accounts; time intervals; communication episodes; chronology filters; date conflicts | `:14` "Master Chronology and Event Dossiers" | `02_Master_Chronology_and_Event_Dossiers.md` | all lanes | "Reconciled events, time ranges, event assertions, sequence relationships" | Analysis → Legal | nothing | all; timeline lanes (§8) | S8, S11 |
| W3 | Existing entity identities; aliases; relationships; witnesses; personal knowledge; reporting chains; custodians; knowledge at the time | `:15` "People Witness and Knowledge Map" | `03_People_Witness_and_Knowledge_Map.md` | identity table, all lanes | "Actors, relationships, knowledge sources, statements, custodian leads" | Analysis; identities → Reference | identity registry in PostgreSQL `registry.*` (not checked; adviser read) | wrong store; no reporting chains | S1, S11 |
| W4 | Versioned orders and obligations; effective periods; exceptions; scheduled/requested/offered/exercised time; make-up time; caregiving; child needs | `:16` "Parenting Time and Court Order Ledger" | `04_Parenting_Time_and_Court_Order_Ledger.md` | DOC, MSG, HER | "Events, orders, obligations, parenting-time outcomes, communication episodes" | Legal + Evidence | nothing | no order extractor | S12 |
| W5 | Issues; allegations and responses; supporting and contrary proof; candidate contradictions; reconciliations; narrative changes; factors; foundation gaps | `:17` "Issue Allegation and Proof Matrix" | `05_Issue_Allegation_and_Proof_Matrix.md` | DER | "Assertions, issue links, corroboration, contradictions, legal elements, adverse evidence" | Legal | nothing | all | S9, S11 |
| W6 | Open questions; interests; leads; discriminating evidence; custodians; scoped requests; responses; deficiencies; examination topics; tasks | `:18` "Investigation and Discovery Plan" | `06_Investigation_and_Discovery_Plan.md` | AIL, DER | "Questions, evidence gaps, leads, custodians, discovery objectives" | Investigative | nothing | all | S11, S14 |
| W7 | Individually addressable theories; strategy options; competing explanations; strengths; vulnerabilities; concerns; conditions; decisions; dormant options; linked draft branches | `:19` "Case Strategy and Adversarial Assessment" | `07_Case_Strategy_and_Adversarial_Assessment.md` | AIL | "Restricted hypotheses, competing theories, adverse facts, legal analysis" | Legal | only the 61 drafts | theories, strategies, conditions, assessments, decisions | S6, S11 |
| W8 | Purpose-specific proof map; selected chronology; factual narrative; exhibits; foundation; witness outlines; authority checks; exact draft revisions and release state | `:20` "Litigation and Hearing Package" | `08_Litigation_and_Hearing_Package.md` | promoted primary sources, MATT | "Reviewed material facts, admissibility assessments, witnesses, exhibit candidates" | Legal; exhibits → Evidence | nothing; evidence namespace not defined | all; exhibit bundles (§9) | S13 |

### §4b Reusable views and packet presets

| # | Handoff item (file:line, quoted) | Exists now | Gap | Step |
|---|---|---|---|---|
| V01 | `Intermediate_Record_Model.md:38` "Tabular review" | nothing | — | S11 |
| V02 | `:39` "Fact chronology … Events with dates, precision, accounts, sources and disputes" | nothing | §8 | S8 |
| V03 | `:40` "Issue and proof matrix" | nothing | — | S11 |
| V04 | `:41` "Theory and strategy register" | nothing | — | S11 |
| V05 | `:42` "Playbook deviation board … Order obligations, compliance, agreement commitments" | nothing | — | S12 |
| V06 | `:43` "Matter board" | nothing | — | S11 |
| V07 | `:44` "Cite check and review queue" | nothing | — | S13 |
| P01 | `:54` "Event or conversation reconstruction" | nothing | — | S11 |
| P02 | `:55` "Person or witness dossier" | nothing | — | S11 |
| P03 | `:56` "Issue investigation" | nothing | — | S11 |
| P04 | `:57` "Discovery preparation" | nothing | — | S14 |
| P05 | `:58` "Strategy decision" | nothing | — | S11 |
| P06 | `:59` "Hearing or drafting" | nothing | — | S13 |

---

## §5 All 110 capabilities, one row each

Quoted text is the artifact cell from `inputs/Capability_Proposal.txt` at the line given. "Home" is the crosswalk's primary home (`foundation/Capability_Crosswalk.md`, row = ID + 6). Classes from `:15`: I intermediate, R investigative report, W work product, D discovery, H hearing, Q quality. Unless the row says otherwise, **Exists now = nothing** (no producer and 0 live rows; the underlying record contracts exist, see §2a).

| # | Handoff item (Capability_Proposal.txt:line, quoted) | Home | Comes from | Extracted at | Matt checks it at | Ends up in | Exists now | Gap | Step | Depends on |
|---|---|---|---|---|---|---|---|---|---|---|
| 001 | `:25` "Source Evidence Abstract `P0 · I`" | WP1 | all lanes | INT, EXT/ASSOC | P1 | Analysis | partial: 153 source accounts (chatgpt only) | none for messages, documents, media | S4, S6 | row 0 |
| 002 | `:26` "Source Provenance Report `P0 · Q`" | WP1 | all lanes | INT, PROV | P1 | Analysis; travels with Evidence | chatgpt file has catalog=null, b2=null, unpinned (tonight's notes §2) | provenance table not built; pins missing | S3, S4 | row 0 |
| 003 | `:27` "Document Structure Map `P0 · I`" | WP1 | DOC | INT | P1 | Analysis | document scan/split Activities (not checked) | not run on this path | S12 | row 0 |
| 004 | `:28` "Communication Thread Reconstruction `P0 · I`" | WP1 | MSG, HER, AIL | SEL, ASSOC | SEL, ASSOC | Analysis → Evidence (as the conversation) | SBV parses threads; no `message_thread` (not checked; adviser read) | thread table and selection not built | S4 | row 0 |
| 005 | `:29` "Document Version Comparison `P1 · R`" | WP1 | DOC | FA | FA review | Analysis | nothing | — | S12 | 003 |
| 006 | `:30` "Source Relevance Assessment `P0 · I`" | WP1 | all lanes | SEL; relevance checkbox | SEL; every pause | Analysis | relevance checkbox in E1 design (code exists, unproven) | — | S3, S4 | — |
| 007 | `:31` "Source Reliability Assessment `P1 · R`" | WP1 | all lanes | FA | FA review | Analysis | nothing | — | S9 | 001 |
| 008 | `:32` "Attachment Relationship Report `P1 · I`" | WP1 | MSG, HER, DOC | INT | P1 | Analysis | MMS parts written beside the source (E1 S1 code, unproven) | no report; missing-file list not built | S2, S4 | row 0 |
| 009 | `:33` "Source Completeness and Gap Report `P1 · Q`" | WP1 | all lanes | INT, FA | P1 | Analysis | S8 message index designed, not built | — | S4 | row 0 |
| 010 | `:34` "Source-Level Open Questions `P0 · I`" | WP1 | all lanes | EXT, ASSOC | P3 | Investigative | contract only | — | S6, S7 | T08 |
| 011 | `:44` "Atomic Assertion Record `P0 · I`" | WP1 | AIL, AIT, MSG, HER, DOC | EXT, ASSOC | P3, ASSOC | Investigative / Legal; message statements → Evidence | contract only; Brain `asserts` never run | never run; messages have no extraction | S6, S7 | S5 |
| 012 | `:45` "Assertion Context Brief `P0 · I`" | WP1 | as 011 | COMP | — | Analysis | nothing | — | S11 | 011 |
| 013 | `:46` "Recollection Record `P0 · I`" | WP1 | AIL, AIT | EXT | P2, P3 | Legal | contract only; Brain `recollects` never run | never run | S6 | S5 |
| 014 | `:47` "Direct Observation Record `P0 · I`" | WP1 | MSG, HER, SHOT, AIL | EXT, ASSOC | P3, ASSOC | Analysis | contract only | no producer for messages | S7 | S5 |
| 015 | `:48` "Reported Information Record `P0 · I`" | WP1 | MSG, HER, AIL | EXT, ASSOC | P3, ASSOC | Analysis | contract only | no reporting chains (`reported_to`) | S7, S9 | 011 |
| 016 | `:49` "Inference and Interpretation Record `P0 · I`" | WP1 | AIL, AIT | EXT | P3 | Legal (restricted) | contract only | — | S6 | S5 |
| 017 | `:50` "Admission and Concession Register `P1 · R`" | WP1 | MSG, HER, DOC | FA | FA review | Analysis → Evidence | nothing | — | S9 | 011 |
| 018 | `:51` "Denial and Dispute Register `P1 · R`" | WP1 | MSG, HER, DOC, AIL | FA | FA review | Analysis | nothing | — | S9 | 011 |
| 019 | `:52` "Assertion Corroboration Map `P0 · R`" | WP1 | DER | FA | FA review | Analysis → Legal | contract only (T21) | no store where both ends meet | S9 | 011, T21 |
| 020 | `:53` "Assertion Verification Queue `P0 · Q`" | WP1 | DER | FA | FA review | Investigative | nothing | — | S9 | 011 |
| 021 | `:63` "Event Candidate Record `P0 · I`" | WP2 | all lanes | EXT, ASSOC | P3, ASSOC | Analysis | contract only; Brain `event_occurred` never run | — | S8 | 011 |
| 022 | `:64` "Event Identity Resolution Report `P0 · I`" | WP2 | DER | FA | FA review | Analysis | contract only (A2) | — | S8 | 021 |
| 023 | `:65` "Event Reconstruction Dossier `P0 · R`" | WP2 | DER | COMP | FA review | Analysis → Legal | nothing | — | S8, S11 | 021, 022, 019 |
| 024 | `:66` "Master Chronology Entry `P0 · I`" | WP2 | DER | FA | proposed vs committed (Matt 2026-11-11) | Analysis → Legal | nothing | — | S8 | 023 |
| 025 | `:67` "Issue-Specific Chronology `P0 · R`" | WP2 | DER | COMP | — | Legal | nothing | — | S11 | 024, T05 |
| 026 | `:68` "Order-Aware Event Analysis `P0 · R`" | WP2 | DOC, DER | FA | FA review | Legal | nothing | — | S12 | 024, 051 |
| 027 | `:69` "Temporal Ambiguity Report `P1 · Q`" | WP2 | all lanes | FA | FA review | Analysis | nothing | relative-date resolution (L05) | S8 | 021 |
| 028 | `:70` "Event Sequence and Causality Review `P1 · R`" | WP2 | DER | FA | FA review | Analysis | nothing | — | S8 | 024 |
| 029 | `:71` "Event Evolution Report `P1 · R`" | WP2 | DER | FA | — | Analysis | nothing | — | S9 | 023 |
| 030 | `:72` "Critical Period Reconstruction `P1 · R`" | WP2 | DER | COMP | — | Legal | nothing | — | S11 | 024 |
| 031 | `:82` "Person Profile `P0 · I`" | WP3 | identity table, all lanes | FA | — | Analysis; identities → Reference | registry in PostgreSQL (2 people, 31 phone aliases; adviser read) | wrong store | S1 | — |
| 032 | `:83` "Identity Resolution Report `P0 · Q`" | WP3 | MSG, HER, AIL | ASSOC | identity table; ASSOC | Reference | placeholder people in code (`case_identity_placeholders.go`, adviser read) | conflicts with Matt 19:41 | S1, S4 | — |
| 033 | `:84` "Relationship History `P1 · R`" | WP3 | MSG, HER | FA | FA review | Analysis | nothing | — | S10 | S7 |
| 034 | `:85` "Witness Knowledge Matrix `P0 · R`" | WP3 | DER | FA | FA review | Legal | nothing | — | S11 | 011, 015 |
| 035 | `:86` "Witness Interview Plan `P1 · W`" | WP3 | DER | COMP | — | Legal | nothing | — | S14 | 034 |
| 036 | `:87` "Witness Statement Comparison `P1 · R`" | WP3 | DER | FA | FA review | Legal | nothing | — | S9 | 011 |
| 037 | `:88` "Information-Origin Map `P1 · R`" | WP3 | MSG, HER, AIL | FA | FA review | Analysis | nothing | no `reported_to` chains | S9 | 015 |
| 038 | `:89` "Custodian and Records Map `P0 · D`" | WP6 | DER | FA | — | Investigative | nothing | — | S11 | A5 |
| 039 | `:90` "Knowledge-at-the-Time Report `P1 · R`" | WP3 | DER (known dates) | FA | — | Analysis → Legal | nothing | per-item `discovered_at` (G1) | S8 | E06 |
| 040 | `:91` "Witness Preparation Dossier `P1 · W`" | WP3 | DER | COMP | — | Legal | nothing | — | S14 | 034 |
| 041 | `:101` "Communication Episode Dossier `P0 · R`" | WP2 | MSG, HER | COMP | — | Analysis → Legal | nothing | — | S11 | 004 |
| 042 | `:102` "Request–Response–Outcome Ledger `P0 · R`" | WP2 | MSG, HER | ASSOC, FA | FA review | Analysis → Evidence | nothing | — | S7, S12 | 011 |
| 043 | `:103` "Parenting-Time Communication Analysis `P0 · R`" | WP4 | MSG, HER | FA | FA review | Legal | nothing | — | S12 | 042 |
| 044 | `:104` "Narrative Evolution Report `P1 · R`" | WP5 | MSG, HER, DOC, AIL | FA | FA review | Legal | nothing | needs `revises` / `repeats` between claim revisions (C03) | S9 | 011 |
| 045 | `:105` "Communication Consistency Report `P1 · R`" | WP5 | MSG, HER | FA | FA review | Analysis | nothing | — | S9 | 011 |
| 046 | `:106` "Longitudinal Theme Report `P1 · R`" | WP1 | MSG, HER | FA | — | Analysis | nothing | — | S10 | S7 |
| 047 | `:107` "Communication Conduct Matrix `P1 · R`" | WP4 | MSG, HER (both parties) | FA | FA review | Analysis → Evidence (as records) | nothing | no behaviour on messages (§6) | S10 | S7 |
| 048 | `:108` "Agreement and Commitment Tracker `P1 · R`" | WP4 | MSG, HER | ASSOC, FA | FA review | Analysis | nothing | — | S12 | 042 |
| 049 | `:109` "Conversation Gap and Missing Context Report `P1 · Q`" | WP1 | MSG, HER | FA | — | Investigative | nothing | — | S4, S11 | 004 |
| 050 | `:110` "Communication-to-Filing Comparison `P0 · R`" | WP5 | MSG, HER, DOC | FA | FA review | Legal | nothing | no message or document extraction | S9 | 011, 012 |
| 051 | `:120` "Court Order Abstract `P0 · I`" | WP4 | DOC | INT, EXT | P1, P3 | Legal + Evidence | nothing | no order extractor | S12 | row 0 |
| 052 | `:121` "Court Order Evolution Report `P0 · R`" | WP4 | DOC | FA | — | Legal | nothing | — | S12 | 051 |
| 053 | `:122` "Order Obligation Matrix `P0 · R`" | WP4 | DOC | EXT | P3 | Legal | nothing | — | S12 | 051 |
| 054 | `:123` "Order Compliance and Deviation Report `P0 · R`" | WP4 | DOC, MSG, HER | FA | FA review | Legal → Evidence | nothing | — | S12 | 053, 024 |
| 055 | `:124` "Parenting-Time Opportunity Ledger `P0 · R`" | WP4 | DOC, MSG, HER | FA | FA review | Evidence (as records) | nothing | — | S12 | 053, 042 |
| 056 | `:125` "Parenting-Time Interference Assessment `P0 · R`" | WP4 | DER | FA | FA review | Legal | nothing | — | S12 | 055 |
| 057 | `:126` "Custody Best-Interest Factor Matrix `P0 · W`" | WP5 | DER | FA | FA review | Legal | nothing | no MCL 722.23 issue catalogue | S11 | A4 |
| 058 | `:127` "Child-Centered Impact Assessment `P1 · R`" | WP4 | DOC, MSG, AIT | FA | FA review | Legal | nothing | — | S11 | 024 |
| 059 | `:128` "Parenting History Reconstruction `P0 · R`" | WP4 | all lanes | FA | FA review | Legal | nothing | — | S12 | 024 |
| 060 | `:129` "Custody and Parenting-Time Relief Analysis `P1 · W`" | WP7 | DER | COMP | — | Legal | nothing | — | S14 | 057 |
| 061 | `:139` "Contradiction Candidate Record `P0 · I`" | WP5 | DER | FA | FA review (Conflicts queue) | Analysis | Brain `conflicted_by` defined, never run | nothing produces it | S9 | 011 |
| 062 | `:140` "Verified Contradiction Report `P0 · R`" | WP5 | DER | FA | FA review | Legal | nothing | — | S9 | 061 |
| 063 | `:141` "Allegation Evolution Report `P0 · R`" | WP5 | DOC, MSG, AIL | FA | FA review | Legal | nothing | as 044 | S9 | 011 |
| 064 | `:142` "Allegation–Response–Evidence Matrix `P0 · R`" | WP5 | DER | FA | FA review | Legal | nothing | — | S9 | 011, 019 |
| 065 | `:143` "Investigative Hypothesis Register `P1 · W`" | WP7 | AIL, DER | EXT, FA | P3 | Investigative / Legal | contract only (T10) | — | S6, S11 | T10 |
| 066 | `:144` "Alternative Explanation Analysis `P0 · W`" | WP7 | DER | FA | FA review | Legal | nothing | — | S9 | A3 |
| 067 | `:145` "Adverse Evidence Report `P0 · W`" | WP5 | DER | FA | FA review | Legal | nothing | — | S9 | A3 |
| 068 | `:146` "Evidence Independence and Reliability Report `P1 · R`" | WP1 | DER | FA | FA review | Analysis | contract field `independence` only | — | S9 | T21 |
| 069 | `:147` "Investigation Gap and Priority Report `P0 · R`" | WP6 | DER | FA | open/close | Investigative | contract only (A5) | — | S11 | A5 |
| 070 | `:148` "Adversarial Case Reconstruction `P1 · W`" | WP7 | DER | COMP | — | Legal | nothing | — | S11 | 064, 067 |
| 071 | `:158` "Discovery Objectives Memorandum `P0 · D`" | WP6 | DER | COMP | — | Investigative / Legal | nothing | — | S14 | 069 |
| 072 | `:159` "Facts-to-Prove and Discovery Matrix `P0 · D`" | WP6 | AIL claims, DER | FA | FA review | Investigative | nothing | — | S11 | 011, 069 |
| 073 | `:160` "Discovery Source and Custodian Plan `P0 · D`" | WP6 | DER | FA | — | Investigative | nothing | — | S14 | 038 |
| 074 | `:161` "Request for Production Drafting Worksheet `P0 · D`" | WP6 | DER | COMP | — | Legal | nothing | — | S14 | 072 |
| 075 | `:162` "Interrogatory Drafting Worksheet `P1 · D`" | WP6 | DER | COMP | — | Legal | nothing | — | S14 | 072 |
| 076 | `:163` "Request for Admission Worksheet `P1 · D`" | WP6 | DER | COMP | — | Legal | nothing | — | S14 | 072 |
| 077 | `:164` "Subpoena and Third-Party Records Plan `P1 · D`" | WP6 | DER | COMP | — | Legal | nothing | — | S14 | 073 |
| 078 | `:165` "Discovery Response Deficiency Report `P0 · D`" | WP6 | DOC | FA | — | Investigative | nothing | — | S14 | 074 |
| 079 | `:166` "Discovery Meet-and-Confer Dossier `P1 · D`" | WP6 | DER | COMP | — | Legal | nothing | — | S14 | 078 |
| 080 | `:167` "Deposition Examination and Exhibit Plan `P1 · D`" | WP6 | DER | COMP | — | Legal | nothing | — | S14 | 034 |
| 081 | `:179` "Legal Issue Identification Report `P0 · W`" | WP5 | DER | COMP | — | Legal | nothing | — | S11 | 024 |
| 082 | `:180` "Claims, Defenses, and Elements Matrix `P0 · W`" | WP5 | DER | FA | FA review | Legal | nothing | — | S11 | 081 |
| 083 | `:181` "Case Theory Memorandum `P0 · W`" | WP7 | AIL, DER | COMP | — | Legal | nothing | — | S14 | T10 |
| 084 | `:182` "Competing Case Theory Memorandum `P0 · W`" | WP7 | DER | COMP | — | Legal | nothing | — | S14 | 070 |
| 085 | `:183` "Strengths, Weaknesses, Opportunities, and Risks Report `P1 · W`" | WP7 | AIL, DER | FA | — | Legal | contract only (T12) | — | S11 | T12 |
| 086 | `:184` "Proof Sufficiency Assessment `P0 · W`" | WP5 | DER | FA | FA review | Legal | nothing | — | S11 | 082 |
| 087 | `:185` "Evidence Admissibility and Foundation Audit `P0 · W`" | WP8 | DER | FA | PROMO | Legal → Evidence | nothing | — | S13 | 094 |
| 088 | `:186` "Strategic Options and Decision Tree `P1 · W`" | WP7 | AIL | EXT, FA | P3 | Legal | contract only (T13, T11) | — | S6, S11 | T13 |
| 089 | `:187` "Opposing Argument and Rebuttal Matrix `P1 · W`" | WP7 | DER | COMP | — | Legal | nothing | — | S14 | 070 |
| 090 | `:188` "Case Readiness and Vulnerability Assessment `P0 · W`" | WP6 | DER | FA | — | Legal | nothing | — | S11 | 086 |
| 091 | `:196` "Material Fact Register `P0 · H`" | WP8 | DER | FA | FA review | Legal → Evidence | nothing | — | S13 | 019, 024 |
| 092 | `:197` "Verified Statement of Facts `P0 · H`" | WP8 | DER | COMP | REL | Legal | nothing | — | S13 | 091 |
| 093 | `:198` "Hearing Proof Matrix `P0 · H`" | WP8 | DER | COMP | REL | Legal | nothing | — | S13 | 091 |
| 094 | `:199` "Exhibit Candidate Register `P0 · H`" | WP8 | primary sources | FA | PROMO | Evidence | nothing | exhibit bundles (§9) | S13 | 091 |
| 095 | `:200` "Exhibit Foundation Checklist `P0 · H`" | WP8 | DER | FA | PROMO | Evidence | nothing | — | S13 | 094 |
| 096 | `:201` "Witness Examination Outline `P1 · H`" | WP8 | DER | COMP | — | Legal | nothing | — | S14 | 034 |
| 097 | `:202` "Cross-Examination Issue Outline `P1 · H`" | WP8 | DER | COMP | — | Legal | nothing | — | S14 | 061 |
| 098 | `:203` "Hearing Chronology and Demonstrative Package `P1 · H`" | WP8 | DER | COMP | REL | Legal (built from evidence records) | nothing | — | S13 | 024, L01–L04 |
| 099 | `:204` "Hearing Preparation Notebook `P1 · H`" | WP8 | DER | COMP | — | Legal | nothing | — | S13 | 093 |
| 100 | `:205` "Post-Hearing Findings and Action Report `P1 · R`" | WP6 | DOC | EXT | P3 | Legal | nothing | — | S12 | 051 |
| 101 | `:213` "Extraction Quality Report `P0 · Q`" | shared | DER | every extraction run | — | Analysis | `processing_run` **4 live** | no quality sampling | S5, S6 | — |
| 102 | `:214` "Source Citation Validation Report `P0 · Q`" | shared | DER | COMP | REL | Analysis | validation route (adviser read, not run) | — | S13 | E02 |
| 103 | `:215` "Unsupported Conclusion Queue `P0 · Q`" | shared | DER | FA | FA review | Analysis | nothing | — | S9 | — |
| 104 | `:216` "Cross-Model Disagreement Report `P2 · Q`" | shared | DER | EXT | P3 | Analysis | nothing | — | S6 | — |
| 105 | `:217` "Artifact Lineage Report `P0 · Q`" | shared | DER | all | — | Analysis | `processing_run`, `knowledge_snapshot` 4 live | — | S5 | — |
| 106 | `:218` "Temporal Consistency Audit `P0 · Q`" | shared | DER | FA | — | Analysis | nothing | — | S8 | 024 |
| 107 | `:219` "Retrieval Coverage Audit `P1 · Q`" | shared | DER | FA | — | Analysis | nothing | — | S11 | — |
| 108 | `:220` "Human Review Decision Log `P0 · Q`" | shared | MATT | every pause | each pause | Analysis (decided) | `intermediate_review` **0 rows** | — | S5 | — |
| 109 | `:221` "Incremental Change Impact Report `P1 · Q`" | shared | DER | FA | FA review | Analysis | route + test only (A6) | — | S11 | A6 |
| 110 | `:222` "Artifact Release Validation Report `P0 · Q`" | shared | DER | REL | REL | Legal | nothing | — | S13 | 102 |

Handoff workflows that chain these (`Capability_Proposal.txt`): Workflow A `:228` (001 → 011 → 021 → 022 → 023 → 019 → 024); Workflow B `:260` (018 → 064 → 066 → 069 → 072 → 073 → 074–077); Workflow C `:292` (025 + 059 → 054 + 057 → 082 → 086 + 087 → 091 → 093 → 094–099). The first 20 to build (`:544`): 001, 011, 019, 021, 023, 024, 025, 050, 052, 053, 054, 055, 057, 059, 062, 064, 067, 069, 072, 091. Production rules `:638-646` (intermediate artifacts are not disposable; reports regenerable; every important report includes adverse evidence; defined evidentiary status; internal analysis and court-facing products stay distinct).

---

## §6 Behaviour extension: good and bad, love bombing, lies

Matt 19:59: "Behaviors to look for. Uh, lies to look for um. Both good and bad. You know, good behaviors. Bad behaviors because love bombing is the thing." Behaviour analysis runs on the messages, the same way for both parties; the AI chats only supply hypotheses to test (`CLAUDE-COVERAGE-PROMPT.md` FRAME).

| # | Handoff item (file:line, quoted) | Comes from | Extracted at | Matt checks it at | Used by | Ends up in | Exists now | Gap | Step | Depends on |
|---|---|---|---|---|---|---|---|---|---|---|
| B01 | `analysis_contracts.py:65-72` "type: Literal["behavior_observation"]" with knowledge_basis "recorded_communication", "reported_firsthand_observation", "recollection", "reported_by_another", "unknown" | MSG, HER (both parties); AIL/AIT as reported | ASSOC, FA | FA review | WP1, WP5 | Analysis; supporting messages → Evidence | contract only | no producer for messages | S10 | S7 |
| B02 | `:79-83` "type: Literal["behavior_annotation"]"; classification "candidate_match", "does_not_match", "insufficient_context" | DER | FA | FA review (each one) | WP5, WP7 | Analysis | contract only | — | S10 | B01, B05 |
| B03 | `:95-103` "type: Literal["association_candidate"]"; relation "temporal_overlap", "sequence", "shared_participant", "possible_information_flow", "other_stated_relation"; `motive_status: Literal["not_assessed", "hypothesis_only"]` | DER | FA | FA review | WP2, WP5 | Analysis | contract only | dropped from the derived kit | S10 | B01, L04 |
| B04 | `:125-137` "type: Literal["pattern_hypothesis"]"; evaluation "untested", "insufficient_data", "supported_with_limits", "challenged", "reconciled_or_rejected" | DER | FA | FA review | WP5, WP7 | Analysis → Legal | contract only | — | S10 | B02, B03 |
| B05 | `Graph_Semantics.md:74` "Definitions should be versioned data with inclusion criteria, exclusions, examples, scope and evaluation notes." | MATT, DER | — | Matt approves each definition | all | Reference (proposal; Matt has not placed definitions) | 12 `ep_*` cards inside the Brain pack `ai-chat.pack.json:257-367` (not checked; adviser read) | definitions tied to the Brain, which messages bypass | S1, S10 | — |
| B06 | `:74` target "affectionate/reassuring communication" | MSG, HER | ASSOC, FA | FA review | WP5 | Analysis | `ep_love_bombing` is an interpretation; no neutral descriptive category (not checked; adviser read) | descriptive category missing | S10 | B05 |
| B07 | `:74` target "demands and conditional access" | MSG, HER | FA | FA review | WP4, WP5 | Analysis | `ep_parental_blocking` partial | no demand/condition category | S10 | B05 |
| B08 | `:74` target "account denial/revision" (lies, changed stories) | MSG, HER, DOC | FA | FA review | WP5 | Analysis → Legal | `ep_darvo_like`, `ep_reality_destabilization`, `ep_deceit` partial | links to C01–C05 not built | S9, S10 | B05 |
| B09 | `:74` target "third-party message transmission" | MSG, HER | FA | FA review | WP3, WP5 | Analysis | `ep_triangulation` label only | needs an information-flow record (037) | S10 | 015 |
| B10 | `:74` target "social or practical constraint" | MSG, HER | FA | FA review | WP5 | Analysis | `ep_communication_restriction` partial | financial/practical constraint missing | S10 | B05 |
| B11 | `:74` target "reconciliation attempts" (good behaviour) | MSG, HER | FA | FA review | WP5, WP7 | Analysis | `ep_repair`, `ep_cooperation` | never run on messages | S10 | B05 |
| B12 | `:74` target "reported adverse conduct" | MSG, HER, AIL, AIT | FA | FA review | WP5 | Analysis | `ep_conflict`, `ep_threat` partial | — | S10 | B05 |
| B13 | `:74` "Broader hypotheses such as coercive control … are interpretations to test across episodes, not automatic diagnoses" — **coercive control** | DER | FA | FA review | WP5, WP7 | Analysis → Legal | nothing | — | S10 | B04 |
| B14 | same line — **gaslighting** | DER | FA | FA review | WP5, WP7 | Analysis → Legal | `ep_reality_destabilization` (episode label only) | not a cross-episode hypothesis | S10 | B04 |
| B15 | same line — **triangulation** | DER | FA | FA review | WP3, WP5 | Analysis → Legal | `ep_triangulation` (episode label only) | as B14 | S10 | B04, B09 |
| B16 | same line — **concealment** | DER | FA | FA review | WP5, WP7 | Analysis → Legal | nothing | — | S10 | B04 |
| B17 | `:76` "For affection/adverse-conduct comparisons, record the affectionate communication and adverse-event account separately, then create an AssociationCandidate. Use existing temporal outputs to assess overlap. Include a reference population, non-overlapping episodes and counterexamples before proposing recurrence. Do not infer concealment, knowledge or motive merely from temporal overlap." — the **love-bombing method on parallel timelines**; worked example `Behavior_Worked_Example.md:5-26` | MSG, HER + GPS/timelines | FA | FA review | WP2, WP5 | Analysis → Legal | nothing | dropped from the derived kit | S10 | B03, L04 |
| B18 | `Implementation_Checklist.md:32` "Preserve both positive and adverse interactions. A label such as affection or reassurance describes content. A claim that affection was strategically used to conceal conduct is a different hypothesis with additional evidentiary needs." | — | — | — | — | — | not built | — | S10 | — |
| B19 | `Graph_Semantics.md:11` "Do not create an unqualified person-to-person edge such as `manipulated`, `lied_to` or `weaponized_child` from an AI classification." | — | — | — | — | — | VOCABULARY rules out person labels (`VOCABULARY.md:133`) | — | S10 | — |
| B20 | `Graph_Semantics.md:78` "Third-party analysis should distinguish actual messages, attributed reports of messages, repeated allegations, recipient reactions and changes in behavior." | HER, MSG | FA | FA review | WP3 | Analysis | nothing | — | S9, S10 | 015 |

---

## §7 Contradictions, lies and narrative evolution

| # | Handoff item (file:line, quoted) | Comes from | Extracted at | Matt checks it at | Used by | Ends up in | Exists now | Gap | Step |
|---|---|---|---|---|---|---|---|---|---|
| C01 | `Capability_Proposal.txt:417` "The final report should explicitly distinguish a contradiction in wording, a contradiction in material fact, and a difference that can reasonably be reconciled." | DER | FA | Conflicts queue | WP5 | Legal | nothing | — | S9 |
| C02 | `foundation/AI_Processing_Recipes.md:49` "Gate: no deception finding from textual difference. No intent inference without a separately stated basis." | — | FA | — | WP5 | — | nothing | — | S9 |
| C03 | `Intermediate_Record_Model.md:92` "Allegation evolution and narrative evolution become version comparisons. Contradiction candidates and reviewed contradiction findings are states of the same analytical item." | DOC, MSG, AIL | FA | FA review | WP5 | Legal | nothing | needs `revises` / `repeats` between claim revisions | S9 |
| C04 | `Input_Decisions.md:26` "A candidate contradiction is not a finding of deception. A repeated allegation needs an origin chain before treating sources as independent." | DER | FA | FA review | WP1, WP5 | Analysis | nothing | no origin chain | S9 |
| C05 | `Capability_Proposal.txt:510-540` one message through the pipeline (001 → 011 → 021 → 023 → 024 → 050 → 061 → 064 → 069 → 072 → 074 → 094); `:538` "Notice that the pipeline does not produce a finding of dishonesty." | MSG, DOC | ASSOC → FA | each step | WP1–WP8 | Legal; the conversation → Evidence | nothing | messages have no extraction | S7, S9 |

---

## §8 Timelines

| # | Handoff item / Matt's words | Comes from | Extracted at | Matt checks it at | Used by | Ends up in | Exists now | Gap | Step |
|---|---|---|---|---|---|---|---|---|---|
| L01 | Matt 19:57: "Both believed. Because that's what I was told, as well as literal. Because it's my own uh, as well as the GPS ones that ended up being hers so that all of those three can be fucking combined." Matt 20:13: "In terms of physical location, yes." — **believed** lane (where she told him she was) | MSG (her messages to Matt at the time) | ASSOC, FA | FA review | WP2 | Analysis → Legal | nothing | — | S8 |
| L02 | **actual** lane (from her phone and the records) | HER, CALL, DOC | FA | FA review | WP2 | Analysis → Evidence (the records) | nothing | — | S8 |
| L03 | **GPS** lane, his own plus the GPS that turned out to be hers | GPS | INT (geo) | P1 | WP2 | Analysis → Evidence | `analysis/geo`: 39,974 points, one source "K- Timeline.json" 2017-09-20 → 2024-08-05, person Katrina Kinzel (not checked; adviser read). **No GPS of Matt's own found in SurrealDB** | Matt's own GPS not located | S8 |
| L04 | Combined on one axis; `Graph_Semantics.md:76` "Use existing temporal outputs to assess overlap"; `Behavior_Worked_Example.md:24` "The existing timeline engine supplies any temporal-overlap result." | DER | FA | FA review | WP2, WP5 | Analysis → Legal | nothing | — | S8 |
| L05 | Matt 20:15: "The AI chats will provide a lot of. Relative dates for a lot of events and timelines that have to go on the timeline. They're not going to be exact. We'll have to review. Conversation logs and SMS and things. To try and find those events in discussions to assign exact dates." Matt 20:13: "a lot of it being relative and has to be sorted out or compared against screen conversations to extract actual dates." `Capability_Proposal.txt:69` "Temporal Ambiguity Report" | AIL, AIT → MSG, HER, SHOT | EXT → FA (search task) | Matt approves each resolution | WP2 | Analysis | nothing | approximate entry + search task + exact date with source, original wording, anchor and precision | S8 |
| L06 | As-lived vs hindsight: `Graph_Semantics.md:57` "Queries should support “what does the current record support about the earlier event?” and “what did the system support as of the earlier knowledge snapshot?”"; `Implementation_Checklist.md:51` check 2 | DER (known dates) | query | — | WP2, WP3 | Analysis → Legal | nothing | per-item `discovered_at` (G1) | S8 |
| L07 | Master chronology, proposed vs committed: Matt 2026-11-11T18:45:25Z "Proposal versus committed timeline." and 2026-11-11T18:45:41Z "So really basic. Approval process so that certain things are you know I will. Some control over what's put into the timeline."; `Capability_Proposal.txt:66` "Master Chronology Entry" | DER | FA | proposed vs committed | WP2 | Analysis → Legal | nothing | — | S8 |

---

## §9 Exhibit bundles

| # | Matt's words | Comes from | Extracted at | Matt checks it at | Used by | Ends up in | Exists now | Gap | Step |
|---|---|---|---|---|---|---|---|---|---|
| X01 | Matt 20:12: "when different forms of the same conversations exist. I'm packaging it all into the same fucking evidence package so that. They're all original fucking. They all validate each other and cross validate because each one will have bits of metadata or provenance that the other one doesn't." Name, 20:14: "How about we call it an exhibit bundle?" — **matching the same conversation across forms** | MSG, HER, SHOT, exports | FA | FA review | WP8 | Evidence | nothing | — | S13 |
| X02 | **The cross-validation record**: which fields agree or disagree across the forms | DER | FA | FA review | WP8 | Evidence (with the bundle) | nothing | — | S13 |
| X03 | **The exhibit bundle itself**: "It'll be as a package that it becomes. Solid." (20:12) | promoted forms | PROMO | PROMO | WP8 | Evidence | nothing; evidence namespace not defined | — | S13 |
| X04 | Matt 20:10: "There is screenshots where that is the only evidence. And in that case, it becomes the primary evidence." | SHOT | PROMO | PROMO | WP8 | Evidence | nothing | `WORK-PRODUCTS.md:159` still says "corroboration only" | S13 |

---

## §10 Media, screenshots, voice, surveillance, transcriptions

Matt 20:11: "And there extract every bit of metadata device ID location fucking. Day of the week, day of the month, is there a sidecar? Because some of it has sidecars. There's also void. These fucking voicemails recorded calls through surveillance tapes with fucking transcriptions. There's all that shit." 20:13: "yes voice". 19:44: "Base 64 gets re ENC. Images and add to do an attachments folder next to the original file. He gets an inline reference to that."

| # | Item | Comes from | Extracted at | Matt checks it at | Used by | Ends up in | Exists now | Gap | Step |
|---|---|---|---|---|---|---|---|---|---|
| M01 | Screenshots and photos: all embedded metadata (EXIF/XMP/container tags), device ID, location, date and time with day of week and day of month, filesystem dates, MIME, hashes | SHOT | INT → RAW | P1 | WP1, WP8 | Evidence (bundle or primary) | not checked | — | S2 |
| M02 | Sidecar files: found, kept as dependent files of the same package, fully extracted | SHOT, VOICE, SURV | INT | P1 | WP1 | as their parent | not checked | — | S2 |
| M03 | MMS images decoded to `attachments/` beside the original, with a relative link | MSG, HER | INT | — | WP1 | Evidence (with the message) | MMS sink in E1 S1 (code exists, unproven) | — | S2 |
| M04 | Voicemails | VOICE | INT → RAW | P1 | WP1, WP2 | Evidence (the recording) | not checked | — | S2 |
| M05 | Recorded calls | VOICE, CALL | INT → RAW | P1 | WP1, WP2 | Evidence | not checked | — | S2 |
| M06 | Surveillance recordings | SURV | INT → RAW | P1 | WP1, WP2 | Evidence | not checked | — | S2 |
| M07 | Transcriptions: the recording is the original; the transcript is derived, linked with time offsets (`models.py:48` source_kind 'transcript') | DER from VOICE, SURV | INT (transcription step) | P2 / P3 | WP1, WP2 | Analysis; the recording → Evidence | not checked | — | S2, S13 |
| M08 | Screenshot OCR and link to the original message or the MMS that carried it (G6) | SHOT | INT, FA | FA review | WP1, WP8 | Evidence (bundle) | nothing | — | S2, S13 |

---

## §11 Recipes, the discussion contract, and the integration checks

### §11a AI processing recipes (`foundation/AI_Processing_Recipes.md`)

| # | Recipe (line, quoted) | Runs at | Exists now | Gap | Step |
|---|---|---|---|---|---|
| R01 | `:11` "R01 Story decomposition" | EXT | nothing | — | S6 |
| R02 | `:21` "R02 Two year idea reconciliation" | EXT → FA | nothing | — | S6 |
| R03 | `:31` "R03 Event reconstruction" | FA | nothing | — | S8 |
| R04 | `:41` "R04 Contradiction and countercase review" | FA | nothing | — | S9 |
| R05 | `:51` "R05 Conditional strategy analysis" | FA | nothing | — | S11 |
| R06 | `:61` "R06 Investigation and discovery planning" | FA | nothing | — | S11, S14 |
| R07 | `:71` "R07 Draft and cite check" | COMP | nothing | — | S13 |
| R08 | `:81` "R08 Change impact review" | FA | nothing | — | S11 |
| R09 | `:91` "R09 Tabular review" | COMP | nothing | — | S11 |
| R10 | `:101` "R10 Report assembly" | COMP | nothing | — | S13 |

### §11b Discussion to work product (`foundation/Discussion_to_Work_Product.md`)

| # | Item (line, quoted) | Gap | Step |
|---|---|---|---|
| D01 | `:13-20` "The distinctions that preserve meaning" (source ≠ true; assertion ≠ event occurred; theory ≠ proven) | review states not separated in live data | S5 |
| D02 | `:28-41` "What to create when you tell a story" (episode map; assertion, recollection, event, interpretation, interest, question, condition cards) | nothing extracts these | S6 |
| D03 | `:45` "How to record two years of evolving ideas" | nothing | S6 |
| D04 | `:53` "Four independent strategy dimensions" | contract only (T13) | S6 |
| D05 | `:66` "Conditional applicability" | contract only (T11) | S6, S11 |
| D06 | `:74` "Strengths vulnerabilities concerns and alternatives" | contract only (T12) | S11 |
| D07 | `:82` "Draft families and revision branches" | 61 works live; branches not stored; reference home not wired | S6 |
| D08 | `:101` "Common record envelope" | §2d | S5 |
| D09 | `:166-186` "The five core review surfaces" (tabular review, cite check, playbook deviation board, matter board, fact chronology) | nothing | S11, S13 |
| D10 | `:196` "Backfilling the discussion history" | nothing | S6 |
| D11 | `:219` "Privacy and legal use boundaries relevant to these artifacts" | restricted sensitivity not enforced | S5 |

### §11c Required integration checks (`Implementation_Checklist.md:50-65`)

| # | Check (quoted) | Step that makes it pass |
|---|---|---|
| I01 | `:50` "A recalled occurrence from an earlier year retains occurrence uncertainty and a separate statement time; ingestion time does not fill either." | S6, S8 |
| I02 | `:51` "An as-of query excludes later knowledge, while a current query can use the new evidence to analyze the old occurrence." | S8 |
| I03 | `:52` "Source-checked extraction does not become a verified event. Negation and “I think / I remember / perhaps” survive." | S6 |
| I04 | `:53` "A source that proves a statement was made does not automatically become support for the statement's truth." | S9 |
| I05 | `:54` "A repeated allegation preserves its reporting chain and does not count as independent corroboration." | S9 |
| I06 | `:55` "Similar recurring exchanges remain separate unless identity evidence and the applicable review process support a merge." | S8 |
| I07 | `:56` "Reprocessing a conversation creates the correct new snapshot without duplicate event identities or lost human review decisions." | S5 |
| I08 | `:57` "Failed or missing source inputs produce partial coverage, not a complete-corpus claim." | S4, S6 |
| I09 | `:58` "A proposed behavior classification retains alternatives and the exact definition version." | S10 |
| I10 | `:59` "Temporal overlap alone does not establish causation, concealment or motive. Affectionate exceptions and adverse counterexamples remain queryable." | S10 |
| I11 | `:60` "A condition can be unknown or disputed. Selected strategies still require appropriate scope-specific action authorization." | S6, S11 |
| I12 | `:61` "Two alternative draft branches remain independently retrievable. Approved-for-review is not approved-to-send." | S6 |
| I13 | `:62` "New evidence identifies affected assertions, assessments, strategies and draft revisions without rewriting issued history." | S11 |
| I14 | `:63` "Cross-container and restricted-analysis permissions apply to source retrieval, graph traversal and rendered output, not only the primary record API." | S5 |
| I15 | `:64` "A transaction or recoverable staged write prevents published packets from referencing objects that were never persisted." | S5 |
| I16 | `:65` "Exact source spans, content hashes, model outputs and input revisions permit reproduction and review of a finding." | S2, S5 |

---

## §12 Matt's rulings tonight (19:34–21:32), as coverage rows

| # | Matt's words (quoted; `ANALYSIS-DISCUSSION.md:148-162` unless noted) | Comes from | Extracted at | Matt checks it at | Ends up in | Exists now | Gap | Step |
|---|---|---|---|---|---|---|---|---|
| K01 | 19:36 "Only the conversation threads I chose." | MSG, HER | SEL → RAW | SEL | Analysis | not built (E1 design row only) | thread selection not built | S4 |
| K02 | 19:35 "we'll just enter the shit raw as is. That will be the processing of it into you know, as being ready is making sure that all of the associations in the Providence are correct. And that can be A different table entirely. They can go on the normalized table or something." | MSG, HER | RAW → ASSOC → normalized | ASSOC | Analysis | nothing | raw, then normalized after the check | S4 |
| K03 | 19:34 "at that fucking point is when I can make sure that it's assigned to the right person as the sender. That the, uh, each conversation is uh, the right receiver. That the fucking the received data, the as known date is fucking correct. That the fucking all of the messages are properly associated." | MSG, HER | ASSOC (with named-entity extraction) | ASSOC | Analysis | nothing; P1 proposal fields are null "not proposed yet" (`modules/Probata/probata/modules/engine/packageprocess/activities_reviews.go:99-142`, opened) | — | S3, S4, S7 |
| K04 | 19:38 "We should likely have like a provenance table. Where we just. This file is. This person with this alias at this time, with this sender with all of that shit. And then we can project everything into the normalized fucking tables and into the graphs." | all lanes | PROV | P1, ASSOC | Analysis (decided data) | nothing | — | S4 |
| K05 | 19:42 "We'll have a table with all of my numbers, and. Her numbers and her aliases and my aliases and that's just that." | MATT | — | identity table | **Reference** (21:30, tonight's notes §1: "I would consider fucking aliases fucking reference data.") | PostgreSQL `registry.entity` / `entity_alias` / `identity_change` (adviser read; counts not re-verified) | wrong store (PostgreSQL is journaling only) | S1 |
| K06 | 19:41 "Placeholder people for unknown numbers. === I mean or you just use the number." | MSG, HER | ASSOC | identity table | Reference | placeholder code `modules/Probata/probata/modules/engine/postgres/case_identity_placeholders.go` (not checked; adviser read); `VOCABULARY.md:74` "Placeholder people stay" | conflict; newest ruling wins | S1 |
| K07 | 21:30 (tonight's notes §1): "All reference data. You know, things that aren't going to change. Things that aren't necessarily conversations or or fogging evidence or even context, but actual reference fucking data. That is what it is and will remain what it is." Parse-key files (owner 11:20–11:22) | MATT, DOC (viewer files) | INT | — | Reference | no reference home | home not decided | S1 |
| K08 | 19:58 "Why the fuck would they be fucking removed? … They get fucking extracted. They get fucking moved into fucking reference. They all have their own place, their own home, but for the legal side." | AIL | recovery after commit | P2 (start/end only) | **Reference, for the legal side** | 61 works live | `WORK-PRODUCTS.md:195` "keep or remove" | S6 |
| K09 | Lawyer/therapist frame (`ANALYSIS-DISCUSSION.md:128-129`): "I was talking to my lawyer and my therapist and those are the transcripts … What are those compared to? … SMS messages with the fucking defendant." "That's why they're not fucking evidence. They create the intermediary fucking work products. They create the claims. They create the fucking list of things that we need to find evidence for." | AIL, AIT | EXT | P3 | Investigative + Legal; never Evidence | nothing extracted | **Frame rule:** an AI chat never supplies *when Matt knew* something. That date comes from the source itself, the date it reached him ("after I found out, I was telling the chats what the fuck happened", `ANALYSIS-DISCUSSION.md:127`). The therapist side is his experience and its impact over time (`:10`). | S6 |
| K10 | Forensic analysis (`:130`): "the forensic specialists? To go through and. Look at the evidence. The. Potential evidence. The evidence candidates the the corpus and compare it to. The claims and the from both the therapist and the lawyer into. Try and confirm it or look for patterns and put it all together into a case." | DER | FA | FA review | Analysis → Evidence | nothing | **Every claim carries a status: confirmed, contradicted, or unproven** (`CLAUDE-COVERAGE-PROMPT.md:12`), with the evidence cited for each. | S9, S10, S13 |
| K11 | Flow reconciliation (`:131`): "some of them are analysis, some of them get carried all the way over into evidence. Some of them are for legal, some of them are for investigative. … Each one of those things have to be extracted and completed and where that information comes from." | — | — | — | per row | this file | — | — |
| K12 | 19:43 "that same general fucking shape applies to all human to human messaging. The specific data contained within it will be different obviously from platform to platform. Overall same shape." | MSG, HER, other platforms | as K01–K04 | as K01–K04 | Analysis | nothing | — | S4 |
| K13 | Package workarea (tonight's notes §1, 19:15–19:16): "i want to click on a package and see all its properties thats suppsed to be a workbencjh area." "thats supposed to be like a processing workarea where i can check the detected proeries and provinnce and send it through processing" | all lanes | INT, P1 | the workarea | — | P1 pause exists; fields empty | screen and proposals | S3 |

---

## Steps that close the gaps (Claude proposal, not owner-approved)

Priority (Matt 21:53): get every source extracted correctly into the `analysis` tables beside `analysis/geo`, plus the reference data. The step list **stops there** (S0–S8 and S12). The analysis functions follow later as one placeholder: **"design with Matt after extraction is right."** S9, S10, S11, S13 and S14 are kept only as labels so the rows above can point at them; they are **not designed yet (Matt 21:53)** and are not a plan.

Order is dependencies first. Based on the Surreal adviser's section C (adviser read 2026-11-16). Each step ends with a check on real data; nothing is "done" until it runs end to end on a real package with a receipt.

| Step | Builds | Exit check on real data |
|---|---|---|
| S0 | Matt's open decisions (below) | written answers |
| S1 | Reference home: identities, aliases, devices, parse-key files, behaviour and issue definitions; port the PostgreSQL registry; no placeholder people | registry counts equal per person and identifier; one alias edit shows everywhere |
| S2 | Row zero: generic all-attribute SBV capture; file, MIME, embedded PDF/XML, EXIF/XMP, sidecars; media, voice and surveillance metadata; transcripts with offsets; images decoded to `attachments/` | on a real SMS XML: distinct attributes per element = stored, 0 missing; one PDF, one photo, one recording carry full metadata |
| S3 | P1 proposals filled (holder from the identity table, platform, account from `user.json`, export date, timezone); the package workarea | chatgpt shows `matt.salemnet@gmail.com` and 2025-12-20; an SMS package shows its holder |
| S4 | Messages: thread selection → raw (all fields) → provenance table → association check → normalized + message index; same shape per platform | only chosen threads; every message has sender and receivers as persons or raw identifiers; rerun makes no duplicates |
| S5 | The `analysis` tables beside `analysis/geo` (Matt's contract, 21:53) for the typed objects, edges, review decisions and packets; corrections survive re-extraction; restricted sensitivity enforced | insert, re-extract, re-read: the correction survives; test rows purged |
| S6 | AI chats: the Brain takes in everything; Matt reviews what it learned at P3 and decides what is noise; only what he keeps moves into the `analysis` tables (Matt 21:54). Covers every object (claims, recollections, thoughts by function, questions, leads, interests, theories, strategies, conditions, assessments, decisions). Created works go to reference (legal side), never removed | the 4 chatgpt conversations: the Brain's held items carry exact spans; nothing reaches `analysis` without Matt's decision; zero assistant text credited to Matt |
| S7 | Messages (not through the Brain): typed extraction at the association check (assertions, observations, requests, arrangements, reported information, named entities), landing in the `analysis` tables | the handoff's June-17-style test on real threads |
| S8 | Extraction side of events only: event candidates, dates as stated with precision and anchor, relative dates kept as approximate with their wording, GPS lanes loaded (locate Matt's own GPS), all landing in the `analysis` tables | every extracted event carries its source span and date wording; Katrina Kinzel's and Matt's GPS are both in `analysis` |
| S12 | Extraction side of documents: document structure, order clauses and obligations as extracted items, landing in the `analysis` tables | one real order's clauses extracted with spans |
| SA | **Analysis functions: design with Matt after extraction is right** (Matt 21:53: "We haven't designed the analysis functions yet. That's a multipass multi model, multi system thing.") Placeholder for what rows label S9 (evidence relations, assessments, contradictions, narrative evolution), S10 (behaviour definitions, observations, associations, patterns), S11 (issues, gaps, change impact, views), S13 (exhibit bundles, promotion, WP8) and S14 (drafting outputs), plus event reconciliation, timeline overlay, relative-date resolution and the parenting-time ledger | not designed yet |
| **SA-x** | **Four closes are deferred inside SA and must not be read as done.** (1) **Timeline overlay** (L04): the three lanes combine only after SA. (2) **Exhibit bundles** (X01–X04, S13): assembled, deduped and promoted only after SA; the dedupe rule is M8. (3) **AI-chat relative dates** (L05): kept approximate with their wording at extraction; the search task and the exact-date assignment are SA work. (4) **Parenting-time ledger**: no step at all. Each of these is extraction-ready today but has no closing step outside SA. | not designed yet |

---

## DRIFT: what the derived files dropped or changed against the original

Not edited yet (prompt rule).

| Derived file:line | What it says | Original file:line | What the original says |
|---|---|---|---|
| `WORK-PRODUCTS.md:195` | P2: "each created work: keep or remove it, and its start and end" | `foundation/Intermediate_Record_Model.md:27` | "Rough drafts remain retrievable." Matt 19:58: never removed; to reference, legal side |
| `WORK-PRODUCTS.md:143` (row 2) | message claims "Stage 2 design"; "Nothing extracts claims from messages on the analysis side" | `inputs/Intermediate_Layer_Proposal.txt:158-214` | the worked extraction example is three messages, producing assertions, an observation, an event, a question and a lead |
| `WORK-PRODUCTS.md:144` (row 3) | message behaviour "stage 2 design"; `ep_*` only in the AI-chat pack | `Graph_Semantics.md:72-76` | behaviour observations, definitions, annotations, associations and hypotheses under the same outputs, with seven named detector targets |
| `WORK-PRODUCTS.md:159` (row 18) | screenshots "corroboration only" | Matt 20:10 (`ANALYSIS-DISCUSSION.md:135`) | primary evidence when it is the only form; exhibit bundle (20:12) |
| `WORK-PRODUCTS.md:222` | "Mood is undefined" as the behaviour gap | `Graph_Semantics.md:74`; `Implementation_Checklist.md:32` | the gap is the detector targets, the love-bombing association method and pattern hypotheses, none carried over |
| `VOCABULARY.md:74` | "Placeholder people stay" | Matt 19:41 | "or you just use the number" |
| `VOCABULARY.md:133` | "The `ep_*` cards are the definition set" | `Graph_Semantics.md:74` | definitions are versioned data with inclusion/exclusion criteria; coercive control, gaslighting, triangulation and concealment are hypotheses tested across episodes |
| `VOCABULARY.md:118` | review states `proposed → held → approved, corrected or rejected` **[Claude]** | `analysis_contracts.py:59`; `models.py:226` | `candidate / source_checked / reviewed / rejected`; source fidelity kept separate from factual support (`Intermediate_Record_Model.md:82`) |
| `PIPELINE.md:30` | S4 extraction is Brain / GLiNER / LangExtract over AI chats only | `Intermediate_Layer_Proposal.txt:420-447` | the processing sequence applies to any parsed conversation, messages included |
| `PIPELINE.md:32` | S6 analysis lists "Support links, event identity, patterns, mood, testimony" | `Intermediate_Layer_Proposal.txt:232-237`; `Capability_Proposal.txt:228-320` | six intermediate artifacts and workflows A–C (gap tickets, assessment cards, change impact, discovery path) |
| `E1-ENGINE-DESIGN.md:21` | messaging files take a shorter route (skip segmentation, chunking and the Brain) | `Intermediate_Layer_Proposal.txt:158-214` | messages still need typed extraction (the route may differ; the objects do not) |
| `E1-ENGINE-DESIGN.md:122` | behaviour labels `ep_*`, whole episodes, as the behaviour step | `Graph_Semantics.md:74-76` | as for `VOCABULARY.md:133` |
| `E1-ENGINE-DESIGN.md:308` | S4 multipass over AI chats; no message extraction | `Capability_Proposal.txt:510-540` | one message runs through 001 → 094 |
| `IDENTITY.md:19` | "**record revision** … Namespace `propria`, database `platform`, immutable revisions: created works and every relationship" | Matt 21:53 | "OK well. That means you fucked up because you were supposed to build the analysis databases in the analysis database next to the fucking Geo. stuff. That was that was the contract." |
| `RELATIONSHIPS.md:5`, `:16-20`, `:23`, `:29` | "The Brain holds a relationship when its edge or fact can carry it"; `said_by`, `describes`, `participated_in`, `occurred_before`, `reported_to` as Brain edges | Matt 21:53–21:54 | "The brain is not the analysis function. Brain is basically a. Fancy extractor"; "I decide what's noise and then we move stuff into the fucking analysis tables." Relationships belong in the `analysis` tables |
| `PIPELINE.md:32`, `E1-ENGINE-DESIGN.md:123` | the analysis stage presented with named functions (support links, event identity, patterns, mood, testimony) | Matt 21:53 | "We haven't designed the analysis functions yet." |

---

## Open question (Micah has it with Matt as Q26b)

What does Matt's approval tick on an extracted item mean: (a) the extraction is stated right, or (b) the fact is true? **Not decided here.** The handoff keeps both apart (`Intermediate_Record_Model.md:82`: "Source-checked means the extraction matches the source. It does not mean the event is true."); the rows above keep `review_state` and `factual_status` separate until Matt answers.

Decided by Matt since the adviser wrote (21:53–21:54): the analysis home is the `analysis` namespace beside `analysis/geo`; the Brain is an extractor for the AI chats whose learned items reach analysis only after Matt's noise decision. The database name inside `analysis` is still open.

Other open decisions (from the adviser; open, not decided):
1. The database name(s) inside the `analysis` namespace.
2. ~~Unknown numbers: identifier stays as itself until named (Matt 19:41) versus keeping placeholders.~~ **Decided:** the number itself is the identifier until a person is named ("=== I mean or you just use the number.", Matt 19:41, `ANALYSIS-DISCUSSION.md` K06). Placeholder people stay in the code as the fallback (`VOCABULARY.md:74`), but the identifier is the number.
3. The reference layout (one reference home for identities, parse keys, definitions, created works).
4. Timeline lanes as one label × subject versus separate tables.
5. Where Matt's own GPS lives (none found in SurrealDB).
6. Whether behaviour definitions start from `ep_*`, renamed so descriptive categories and hypotheses are separate.
7. Container and package homes: `propria/platform` has 0 containers and packages while `container_studio` holds 93 / 1,618 (GAPS Q26).

---

## §14 `behavior_fixture.json` (never cited before now)

`examples/behavior_fixture.json` (`contract_version` "0.2-proposed") is the handoff's own worked instance of the behaviour and analysis contracts. It holds 12 records and 24 external references, and no COVERAGE row cited it.

| Record | Type | Contract section |
|---|---|---|
| OBS-1, OBS-2 | `behavior_observation` | §6 behaviour (B01–B20) |
| ANN-1 | `behavior_annotation` | §6 |
| ASSOC-1 | `association_candidate` | §6 |
| ER-1 | `evidence_relation` | §5 (S9) |
| PATTERN-1 | `pattern_hypothesis` | §6 |
| RECON-1 | `event_reconciliation` | §8 (S8) |
| ASSESS-1 | `evidence_assessment` | §5 (S9) |
| GAP-1 | `investigation_gap` | §11 (S11) |
| ISSUECARD-1 | `issue_analysis` | §11 (S11) |
| IMPACT-1 | `change_impact` | §11 (S11) |
| PACKET-1 | `conversation_analysis_packet` | §3 (A1) |

Each record carries `temporal` (occurrence refs, a `knowledge_snapshot_ref`, and an `unresolved` list), `provenance` (`origin`, `author_ref`, `source_span_refs`), `review_state`, `sensitivity` and `uncertainties`. The first record states one limit outright: "Actual repository temporal bindings have not been mapped."

**Why it matters:** this is the only place in the handoff where the contracts are shown populated, so it is the natural acceptance fixture for §3, §5, §6 and §11 at once. Nothing in the repository loads it.
## §13 Handoff content with no row (added 2026-11-17, Micah)

The Counts table above checks only the lists the adviser chose to count. Inside
those lists coverage is complete. The handoff also contains the items below,
which had no row. They are listed here so "110/110" is not read as the whole
handoff. Numbering matches COVERAGE-REVIEW.md §2 (M1–M23).

| # | Handoff item | Why it matters | Step |
|---|---|---|---|
| M1 | `START_HERE.md:18` "Do not install both envelopes as competing temporal authorities." `Graph_Semantics.md:51` "Do not add a competing timestamp authority in these payloads." | Prevents two sources of time from disagreeing | S5, S8 |
| M2 | `START_HERE.md:24` typed Pydantic models, generated JSON Schema, fixture generator, executable validation script (`validate_handoff.py`, `build_fixture.py`, `Validation_Receipt.json`) | Never cited; it is the handoff's own conformance check | S5 |
| M3 | `START_HERE.md:43` "Preserve the user's own descriptions verbatim as attributed accounts without converting them into established findings or diagnoses." | The line between Matt's account and a finding | S6, S7 |
| M4 | `Implementation_Checklist.md:5-20` "Map before adding" and its 10-row field-to-repository table | Prevents building before mapping | S5 |
| M5 | `Implementation_Checklist.md:24` thin vertical path: one existing parsed conversation, not a new parser, to a ConversationAnalysisPacket | The smallest end-to-end proof | S7 |
| M6 | `Implementation_Checklist.md:38` "Keep latest, approved, sent and filed distinct." `Eight_Work_Product_Specification.md:42` distinguishes latest created, latest reviewed, approved for a purpose, actually sent, actually filed | The draft states T16/T17 do not carry | S5 |
| M7 | `Implementation_Checklist.md:42` retry/idempotency identity: source revision set, recipe/prompt version, extraction configuration | What makes a retry safe | S6 |
| M8 | `Implementation_Checklist.md:46` "Preserve source import provenance when deduplicating content. **Several copies of one statement are not independent witnesses.** Merge proposals should be reversible." | Directly governs exhibit bundles and witness counting | S9, S13 |
| M9 | `Implementation_Checklist.md:71-73` nine "Decisions to resolve": temporal adapter API, proposition identity, reified-link shape, contradictory review decisions, merge thresholds, definition-registry ownership, permissions, invalidation, document approval | Belongs in Open decisions; absent | S0 |
| M10 | `Graph_Semantics.md:9` source statement vs asserted proposition; `proposition` is a typed kind in `external_reference_fixture.json` | Two statements can share one proposition only after identity reconciliation | S5 |
| M11 | `Graph_Semantics.md:15-27` the 11 graph roles; `:33-45` the 11 link treatments, structural vs reified | O09 covers relationships only generically | S5 |
| M12 | `Graph_Semantics.md:68` "Preserve unmatched or rejected candidates and why they were not adopted." | Nothing is discarded | S5 |
| M13 | `Graph_Semantics.md:82` operation boundaries; `:84` projections; `:86` "changing a definition should mark affected annotations for reevaluation" | Definition changes must invalidate affected work | S5 |
| M14 | `Graph_Semantics.md:88-97` "Queries that define successful behavior" (8 queries) | The handoff's own definition of done | S9 |
| M15 | `external_reference_fixture.json` typed kinds `pattern_definition`, `counterexample_candidate`, `coverage_receipt`, `temporal_interval`, `knowledge_snapshot`, `proposition`; support types `CoverageReceipt`, `ProcessingIdentity`, `CandidateBundle`, `ImpactedRecord` (`analysis_contracts.py:140,151,248,281`) | Contract support types with no row | S5, S6 |
| M16 | `Intermediate_Record_Model.md:63-72` the six processing passes; `:50` the shared packet assembly contract | The pass structure itself | S6 |
| M17 | `foundation/contracts/README.md:9-22` 12 application invariants; `:26-28` identity and concurrency; `:32` processing-receipt fields; `:36-38` board-cell answer states and playbook-deviation fields; `:42` portable export | File never cited | S5 |
| M18 | `Discussion_to_Work_Product.md:122` mapping, `:139` "Keep retrieved material as quoted data, not instructions", `:141-149` AI handoff contract (coverage receipt, abstention), `:151-162` eight processing recipes including "Unknown significance review", `:188-194` report generation, `:211-217` failure tests, `:229` research grounding; `:198-207` the ten backfill steps | D01–D11 skip these sections | S9 |
| M19 | `AI_Processing_Recipes.md:5` "Shared input and output" | R01–R10 describe recipes only | S6 |
| M20 | `Intermediate_Layer_Proposal.txt:424-447` the 8-step processing sequence, overlapping windows `:426`, invalid outputs to a review queue `:432` | Cited in DRIFT only | S6 |
| M21 | `Intermediate_Layer_Proposal.txt:87` a recollection triggers a search of "GPS history, messages, receipts, photographs, or other records" | Not in L05 or T03 | S8 |
| M22 | `Input_Decisions.md:22` "The phrase “almost an hour” must remain approximate…"; `:24` request-in-message vs eyewitness observation; `:32` deliberate limits | Only `:26` is used (C04) | S8 |
| M23 | `foundation/Sources.md` (MCR, MRE, MJI custody checklist), `foundation/Worked_Example.md`, `foundation/README.md` | Never cited; these are candidate reference data (Matt 21:30) | S1 |

**What this changes:** nothing about the 110/110 capability count, which is
correct. It corrects the impression that the handoff is otherwise fully
covered. These are handoff obligations with no owner yet.

---
## Claude proposals — not owner-approved

- Every value in the "Extracted at", "Matt checks it at", "Ends up in" and "Step" columns, except where a cell quotes Matt.
- The step order S0–S8, S12 and every exit check; the SA placeholder wording.
- The adviser's database names `analysis/case`, `reference/registry`, `reference/library`; mirror tables; `geo_lane_entry` and `timeline_entry` as projections. (The namespace `analysis` beside geo is Matt's contract, 21:53; the names inside it are not.)
- One immutable revision per row (`[item_id, rev]`); review decisions keyed by item + field + source anchor.
- Timeline lanes as a label, not separate tables.
- Behaviour definitions placed in Reference.
- The mapping of the seven detector targets to existing `ep_*` labels.
- The legend codes (lanes, step codes).
- Reading Matt's 20:09/20:13 three lanes as believed / actual / GPS (his and hers), from Micah's reading confirmed by Matt 20:13.
