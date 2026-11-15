# Target vocabulary

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._
>
> **Marks.** **[owner]** = Matt's ruling, with date. **[Claude]** = proposed name or rule; Matt approves or strikes it in phase B2.
>
> **Sources.** The current names come from the six reviews in `docs/reviews/2026-11-15-vocabulary-alignment/`: A intake, B extraction, C time, graph and identity, D legal consumers, E classification history. The slice-A follow-up `A2-intake-followup.md` is pending; where it changes a row, phase B1 updates this file.
>
> **Stage key.** S0 detect · S1 package · S2 parse and normalize · S2b per-file metadata review · S3 chunk into Brain documents · S4 extraction · S5 midpoint review · S6 analysis · S7 evidence promotion · S8 legal work products.

## Why this file exists

**[owner 2026-11-15 14:27]** "The only thing that needs to happen is proper Tri temporal fucking labeling. Accurately. And fucking proper graph labels." **[owner 14:37]** "Do our current detectors, schemas, templates, ontologies, vocabularies… actually match?"

They do not. Reviews A–E found the same idea under up to six names and one name used for up to five ideas. This file is the one target vocabulary. Everything else maps to it.

Where the vocabulary lives **[Claude]**:

- Brain predicates are the knowledge vocabulary: the `ai_chat` pack v0.2.0, approved by **[owner 2026-11-12 13:37]**.
- Every other layer maps to them through one crosswalk file, `modules/Probata/probata/modules/forks/inite-brain/propria/vocabulary-crosswalk.json`. It is created in phase B2, next to `pack-mapping.json`.

## 1. Kinds of thing (never mixed) **[owner 2026-11-15 14:33–14:35]**

| Target term | Meaning | Replaces (current names) | Written at | Must be used by |
|---|---|---|---|---|
| **source** | The original as it exists | `source_account` (when it means the turn), `ctx_source_turn` | S1/S2 | all |
| **claim** | What someone said is true: speaker, exact words, knowledge basis | Python `AssertionRecord`; Brain `asserts` / `reports` / `quotes` / `said`; engine `ctx_statement`; Legal-desktop `ClaimRecord` kind "assertion" | S4 | Brain, Python views, Workbench, Legal-desktop |
| **recollection** | A claim from memory: what is remembered, when, and the stated certainty | Python `RecollectionRecord`; Brain `recollects`, `recalls_uncertainly` | S4 | same |
| **event** | The real-world occurrence being reconstructed | Python `EventCandidateRecord`; Brain `event_occurred`; engine `ctx_event_account` (which is an *account*, so it maps to a claim); Legal-desktop `DocketEvent` is a **court calendar item**, renamed `docket_entry` **[Claude]** | S4 proposes; S6 reconciles | same |
| **support / contradiction link** | One scoped link: this source supports or contradicts this exact claim or event, with independence | Python `EvidenceRelation` (renamed `support_link` **[Claude]**); Brain `supported_by` / `contradicted_by` / `conflicted_by`; Legal-desktop `EvidenceLink` | S6 | Brain, Python, Legal-desktop |
| **potential evidence** | A primary source Matt may promote. AI chats are never eligible **[owner]** | the word "evidence" on unpromoted things: `evidence_ref`, `evidence_assessment`, `evidence_assertions` view key, Legal-desktop `assertion_id` (which is an accepted source span, renamed `approved_span_id` **[Claude]**) | S7 only | Probata evidence namespace, Legal-desktop |
| **testimony** | What a person must say from their own knowledge, plus foundation for an exhibit | nothing (missing everywhere) | S6/S8 | Legal-desktop; record designed in phase B12 |
| **created work** | A document drafted in or pasted into a chat | `draft_work` / `draft_revision` (kept), `derivative_kind=created_work`, Brain `transformed_by` | S2/S3 | Python store (full text), Brain (as its own document) |

**The barrier [owner 2026-11-15 14:34].** Claims, stories and events can be marked relevant and move to analysis. They never become evidence. Every item a work product cites carries one **kind label**: `claim`, `recollection`, `event`, `primary_source`, `ai_context` or `needs_testimony` **[Claude, from reviews B and D]**.

## 2. The three clocks **[owner 2026-11-09: tri-temporal, classified by when discovered; known = discovered]**

| Target clock | Meaning | Replaces | Written at |
|---|---|---|---|
| `occurred_at` | When this thing happened. For a claim record it is when the claim was **said**; the event it describes has its own `occurred_at` **[Claude]** | `occurredAt`, `validFrom` (Brain fact), `start_utc` (geo), `source_created_at`, `ts_ms`, `raw_timestamp`, `told_at` | S2 (sources), S4 (events) |
| `discovered_at` | When it became known to Matt (= discovered). Proposed from source dates and the file creation date; Matt approves it per file **[owner 2026-11-15 14:21]** | `knowledge_time` (mislabelled: it holds ingest time, `server/contracts/records.py:89`), `source_available_from` (derived), `disclosure_tier` (a category), PG `time_assertion.discovered_at` (keep), Brain `knownAt` (that is the record clock) | S2 proposes; S2b approves |
| `recorded_at` | When the system wrote it | Brain `recordedAt`, `knownAt` (journal replay), `created_at`, `loaded_at` | each writer, automatically |

Rules:

- **Unknown stays unknown.** A clock may be empty. Never fill it with ingest or processing time (review C conflicts 3 and 6).
- **Hindsight** is a query filter: `discovered_at <= horizon`. The mode is **horizon delta** **[owner 2026-11-15 14:26–14:28]**. There are no walks.
- **Precision**: one list, `exact`, `day`, `month`, `year`, `season`, `range`, `relative` or `unknown`, plus `relative_anchor` and `relative_offset` for phrases like "the morning after the hearing" **[Claude; replaces 4 lists, review B C11, review C 5a.7]**.
- **Timezone**: keep the original offset and its source (`tz_source`) beside UTC. Hard-coded `America/Detroit` is removed (review A).
- **The hindsight flag** is a mark, not a clock (section 5).

## 3. People, parties and devices **[owner ADR-0101 §7–9, 2026-10-30]**

| Target field | On | Replaces | Written at |
|---|---|---|---|
| `device_holder` (named person) | package | `perspective_person_ref` (Go), `device_custodian`, Container Studio `identity.owner_numbers`, `geo_source.subject` | S1 proposes, S2b approves |
| `device_id`, `platform`, `export_tool`, `export_format`, `device_timezone` | package | `OriginatingDeviceID`, `source_device`, `MetadataTimezone`, `DeclaredFormat` | S0/S1 |
| `acquired_at`, `acquisition_method` | package | `sourcecontext.HumanAssertions` fields | S1, S2b |
| `source_party`: `first`, `second` or `third` | package | `first_party` / `acquired_third_party` / `unknown` (no second party today) | S1, S2b |
| `sender`, `recipients` (named persons, each with its raw identifier) | message | `sender_label`, `source_role`, `self`, `me`, `owner`, `counterpart`, `other_party` | S2 |
| `communication_party` | conversation and message | `OwnerTookPart` (bool), `party` string | S2 |
| `unresolved: <raw id>` | any unknown person | `sender_unresolved`, `UNDETERMINED`, `unknown_owner`; placeholder people stay **[owner memory: unknown numbers get placeholder people]** | S2 |

Two more rules:

- Sent and received flags are converted using the device holder. `self` and SMS Type 2 must never assume the holder is Matt (review A mismatch 3).
- Entity types are `person`, `organization`, `location`, `event`, `document`, `account` and `device` **[Claude: `place` maps to `location`; `device` is added; `customer`, `staff` and `asset` are not used for the case; `source_passage` is retired]**.

## 4. Graph labels (one registry) **[owner 2026-11-15 14:27 "proper graph labels"]**

| Target edge | Replaces | Notes |
|---|---|---|
| `derived_from` | `ctx_approved_provenance`, `derived_from uuid[]`, `Provenance.input_revision_refs` | provenance only |
| `supports` / `contradicts` / `qualifies` / `context_for` / `repeats` | `supported_by`, `contradicted_by`, `conflicted_by`, `challenges`, `inconsistent_with`, `corroborated_by`, `partial`, `context` | `repeats` is never support. Retellings by one narrator are one origin |
| `describes` (claim → event) | `account_of`, `asserts`/`describes` edge pairs | links a claim to the event it is about |
| `said_by` (claim → person) | `spoken_by_asserted`, `authored_by_asserted` | keep the engine name if Matt prefers |
| `participated_in` | same | person → event |
| `occurred_before` (event → event) / `turn_before` (turn → turn) | `before` (two meanings), `event_before` | split by meaning |
| `related_to` {relation} | same | person → person, typed relation |
| `interacted_with` | two meanings today | ai_chat sense only (person ↔ person in one episode) |
| `contains`, `has_version`, `member_of` | Container Studio `member`, `package.owner` | structure |

Time is never an edge. `known_from`, `recorded_at` and `message_sent_at` as predicates become clock fields (review C 5b).

## 5. Review, relevance and marks

| Target | Values | Replaces | Written at |
|---|---|---|---|
| **review state** (extraction) | `proposed` → `held` → `approved` / `corrected` / `rejected` **[Claude]** | Python `candidate/source_checked/reviewed/rejected`; Brain `pending/committed/merged/rejected`; PG `unreviewed/...`; timeline `unverified/...`; `hypothesis` (ep_* only) | S4 / S5 |
| **relevance** | `relevant`, `irrelevant`, `unmarked` on every review surface after intake **[owner 2026-11-15 14:32]**; what each choice then does is open | nothing | S5 |
| **stage** | `context`, `analysis`, `evidence` (evidence for promoted primary sources only) **[owner 2026-10-31, 2026-11-11]** | `authority_state`, `disclosure` | S5, S7 |
| **marks** | `known_original`, `evidence_candidate` (never AI chats), `hindsight` **[owner 2026-10-18; hindsight purpose 2026-11-15 14:26]** | `record_foreshadowing_flag`, `horizon='hindsight'` | S5 |
| **approval** | tick to approve; approve may narrow and never widen **[owner 2026-11-13 02:17]** | all-or-nothing approvals | S2b, S5 |

The word `candidate` is retired in new code **[Claude]**: it carries five meanings today (review C 5d). `status` and `state` are always qualified, as `review_state`, `run_state` or `membership_state`.

## 6. Behaviour and classification

| Target | Rule | Replaces | Stage |
|---|---|---|---|
| the 12 `ep_*` predicates | Episode-level hypotheses, symmetric, with the quoted span and the strongest benign reading **[owner 2026-11-12 13:37]** | the seed's 155 categories; jev message tags; catalog DARVO terms; Python `BehaviorObservation`/`BehaviorAnnotation`/`PatternHypothesis` | S4 pass 4 proposes; S5 review; S6 patterns |
| **episode** | A conversation segment found by subject, not by time gaps **[owner 2026-09-24]** | `turn_in_episode`, `context_span_refs`, 30-minute bouts | S3 |
| behaviour definitions | `ep_*` cards are the definition set. Seed categories map to them or are dropped. Person-labelled categories (`npd_*`, `narcissistic_*`) and role-labelled ones are not used **[Claude, review B C2]** | `behavior_definition` (no producer today) | B2 |
| grouping views ("narcissistic abuse") | Open **[owner 2026-11-12 15:29]**: "This needs further discussions and brainstorming and testing." At most a saved query at S6, never an extraction term | the `attentionHints` placeholder | S6 |
| topic routing | process metadata on the chunk, not knowledge **[Claude, review E F1]** | jev tags-v0 | S3 |
| mood and sentiment | deterministic series computed in code, plus conversation-stretch labels; storage home open **[owner has not defined it]** | none | S4 / S6 |
| deterministic facts | sender, direction, timestamps, counts, reply gaps and night activity are computed in code, never by a model **[owner, Jev handoff rule 6]** | — | S2 |

## 7. What each stage must supply to the next

| Stage | Must supply |
|---|---|
| S0/S1 | The package fields in section 3, and one format ID shared by Container Studio and the Go engine (today `chatgpt_native_json` ≠ `chatgpt_official_json`) |
| S2 | Named sender and recipients with raw identifiers; `occurred_at` (nullable, with offset and precision); communication party; stable message IDs; conversation structure; source type (first party, second party, AI chat) |
| S2b | Matt-approved `discovered_at`, dates, device holder and parties, carried onto every Brain document and fact |
| S3 | Episodes (segments by subject); chunks of 16,000 characters or fewer, each with turn headers `[#n · date · role · speaker]`; a coordinate map from the Brain's normalized text back to canonical code points |
| S4 | Candidates in this vocabulary, with offsets, qualifiers (speaker role, hedge, knowledge basis, stance) and explicit unknowns; held for review |
| S5 | `review_state`, `relevance`, marks and corrections, saved as Matt's and surviving re-extraction |
| S6 | Support/contradiction links, event identity, patterns, each with its kind label |
| S7 | Promotion of a primary source only, recording `recorded_at` for the promotion and nothing else |
