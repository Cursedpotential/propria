# Target vocabulary

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; corrected the same day._
>
> **Labels.** **[owner]** = Matt's ruling, with date. **[Claude]** = a proposed name or rule; Matt approves or strikes it in phase B2.
>
> **Sources.** The current names come from the reviews in `docs/reviews/2026-11-15-vocabulary-alignment/`: A and A2 intake, B extraction, C time, graph and identity, D legal consumers, E classification history.
>
> **Stage key.** S0 detect · S1 package · S2 parse and normalize · S2b per-file metadata review · S3 chunk into Brain documents · S4 extraction · S5 midpoint review · S6 analysis · S7 evidence promotion · S8 legal work products.

## Why this file exists

**[owner 2026-11-15 14:27]** "The only thing that needs to happen is proper Tri temporal fucking labeling. Accurately. And fucking proper graph labels." **[owner 14:37]** "Do our current detectors, schemas, templates, ontologies, vocabularies… actually match?"

They do not. Reviews A–E found the same idea under up to six names and one name used for up to five ideas.

**[Claude]** How the vocabulary is held:

- Brain predicates keep their stored names, from the `ai_chat` pack v0.2.0 approved by **[owner 2026-11-12 13:37]**.
- The target term is the one people and new code use.
- Every other layer maps to both through one crosswalk file, `modules/Probata/probata/modules/forks/inite-brain/propria/vocabulary-crosswalk.json`, created in phase B2 next to `pack-mapping.json`.

## 0. Names Matt set (OpenCode sessions, review G)

- **extraction layer**, not "intermediate layer" **[2026-11-14 15:54, e252]**. Analysis-side records are **analysis payloads**, in the **analysis graph** **[16:21]**.
- **package** = the processing unit. It gets its own folder. Matt types or edits its name, and nothing is derived without his approval **[2026-11-14 16:02; 2026-11-15 06:52, 10:38, e24f]**.
- **container** = a SurrealDB document with a SurrealFS file view over its B2 storage **[2026-11-14 13:49–13:53, e24f]**.
- **package graph** (fingerprint and template links between packages) is separate from the content graph **[2026-11-15 09:37, e24f]**.
- **Retired words** **[OWNER-RULES 2026-11-09]**: unit, accept, seal, kit, mark. This plan says "flag" for Known original, Evidence candidate, Hindsight and relevance.
- **One format and schema registry** **[owner 2026-11-15 15:44]**, kept as data. Container Studio detectors, DuckDB templates, SBV, engine routes and extractors all read format IDs and schemas from it; a new format or schema is added or edited as data. The format names that differ today (review A §4) map to it. Built in E1.
- **Reference and legal documents** (case law and similar) are added to the vault's reference or case-law section, embedded and searchable, with no intake and no container pipeline. AI-chat extractions are derived works: a related derivative goes in its container and package, and derived extractions go as JSON to the Case Vault on B2 and into SurrealDB. There is no unconditional shared home **[owner 2026-11-14 14:52–15:14, 16:24; correction 2026-11-15 15:37]**.

## 1. Kinds of thing (never mixed) **[owner 2026-11-15 14:33–14:35]**

| Target term | Brain stored name (kept) | Other current names that map to it | Written at | Used by |
|---|---|---|---|---|
| **source** | `source_document` | `source_account` (when it means the turn), `ctx_source_turn` | S1/S2 | all |
| **claim** | `asserts`, `reports`, `quotes` | Python `AssertionRecord`; engine `ctx_statement`; core `said`; Legal-desktop `ClaimRecord` kind "assertion" | S4 | Brain, Python views, Workbench, Legal-desktop |
| **recollection** | `recollects`, `recalls_uncertainly` | Python `RecollectionRecord` | S4 | same |
| **event** | `event_occurred` (entity type `event`) | Python `EventCandidateRecord`; engine `ctx_event_account` (that is an *account*, so it maps to a claim); Legal-desktop `DocketEvent`, which is a **court calendar item** and becomes `docket_entry` **[Claude]** | S4 proposes, S6 reconciles | same |
| **support / contradiction link** | `supported_by`, `conflicted_by` (pack); `memory_support` edges | Python `EvidenceRelation` (becomes `support_link` **[Claude]**); Brain admin `contradicted_by`; Legal-desktop `EvidenceLink` | S6 | Brain, Python, Legal-desktop |
| **potential evidence** | none (the Brain holds context only) | the word "evidence" on unpromoted things: `evidence_ref`, `evidence_assessment`, the `evidence_assertions` view key; Legal-desktop `assertion_id`, which is an accepted source span and becomes `approved_span_id` **[Claude]**. AI chats are never eligible **[owner]** | S7 only | evidence namespace, Legal-desktop |
| **testimony** | none | missing everywhere | S6/S8 | Legal-desktop; record designed in B12 |
| **created work** | its own Brain document (B7) | `draft_work` and `draft_revision` (kept), `derivative_kind=created_work`, `transformed_by` | S2/S3 | full records, Brain |

**The barrier [owner 2026-11-15 14:34].** Claims, stories and events can be flagged relevant and move to analysis. They never become evidence. Every item a work product cites carries one **kind label**: `claim`, `recollection`, `event`, `primary_source`, `ai_context` or `needs_testimony` **[Claude, from reviews B and D]**.

## 2. The three clocks **[owner 2026-11-09: tri-temporal, classified by when discovered; known = discovered]**

| Target clock | Meaning | Current names that map to it | Written at |
|---|---|---|---|
| `occurred_at` | When this thing happened. For a claim record it is when the claim was **said**; the event it describes has its own `occurred_at` **[Claude]** | `occurredAt`, Brain fact `validFrom`, geo `start_utc`, `source_created_at`, `ts_ms`, `raw_timestamp`, `told_at` | S2 (sources), S4 (events) |
| `discovered_at` | When it became known to Matt (= discovered). Proposed from the source's dates and the file creation date; Matt approves it per file **[owner 2026-11-15 14:21]**. For AI chats it is proposed from the chats' own message times, never from the file date, which stays provenance only **[owner 2026-11-16 22:15, `docs/OWNER-RULES.md`]** | PG `time_assertion.discovered_at` (same meaning); `source_available_from` (a derived proposal); `disclosure_tier` (a category, kept only as a derived label) | S2 proposes, S2b approves; carried in Brain document `meta` and fact qualifiers |
| `recorded_at` | When the system wrote it | `knowledge_time` (its name says "known", but it holds ingest time: `server/contracts/records.py:89`, `:479-496`); Brain `recordedAt`; Brain `knownAt` (a replay of the Brain's own write journal); `created_at`; `loaded_at` | each writer, automatically |

Rules:

- **Unknown stays unknown.** A clock may be empty. Never fill it with ingest or processing time (review C conflicts 3 and 6).
- **Hindsight** is a query filter: `discovered_at <= horizon`. The mode is **horizon delta** **[owner 2026-11-15 14:26–14:28]**. There are no walks.
- **Precision**: one list, `exact`, `day`, `month`, `year`, `season`, `range`, `relative` or `unknown`, plus `relative_anchor` and `relative_offset` for phrases like "the morning after the hearing" **[Claude; replaces 4 lists]**.
- **Timezone**: keep the original offset and its source (`tz_source`) beside UTC. No hard-coded zone.
- **The hindsight flag** is a flag, not a clock (section 5).

## 3. People, parties and devices **[owner ADR-0101 §7–9, 2026-10-30]**

| Target field | On | Current names that map to it | Written at |
|---|---|---|---|
| `device_holder` (named person) | package | `perspective_person_ref` (Go), `device_custodian`, Container Studio `identity.owner_numbers`, `geo_source.subject` | S1 proposes, S2b approves |
| `device_id`, `platform`, `export_tool`, `export_format`, `device_timezone` | package | `OriginatingDeviceID`, `source_device`, `MetadataTimezone`, `DeclaredFormat` | S0/S1 |
| `acquired_at`, `acquisition_method` | package | `sourcecontext.HumanAssertions` fields | S1, S2b |
| `source_party`: `first`, `second` or `third` | package | `first_party` / `acquired_third_party` / `unknown` (no second party today) | S1, S2b |
| `sender`, `recipients` (named persons, each with its raw identifier) | message | `sender_label`, `source_role`, `self`, `me`, `owner`, `counterpart`, `other_party` | S2 |
| `communication_party` | conversation and message | `OwnerTookPart` (bool), `party` string | S2 |
| `unresolved: <raw id>` | any unknown person | `sender_unresolved`, `UNDETERMINED`, `unknown_owner`. Placeholder people stay **[owner memory: unknown numbers get placeholder people]** | S2 |

Two more rules:

- Sent and received flags are converted using the device holder. `self` must never assume the holder is Matt.
- Entity types are `person`, `organization`, `location`, `event`, `document`, `account` and `device` **[Claude: `place` maps to `location`; `device` is added; `customer`, `staff` and `asset` are not used for the case]**. The adapter's `source_passage` is mapped in B2; whether it is retired waits for Matt.

## 4. Graph labels: the one registry **[owner 2026-11-15 14:27 "proper graph labels"]**

Every edge or relationship name used anywhere in this plan (`RELATIONSHIPS.md`) is listed here. Names marked **[Claude]** are proposed.

| Target edge | Endpoints | Current names that map to it |
|---|---|---|
| `derived_from` | record → its inputs | `ctx_approved_provenance`, `derived_from uuid[]`, `Provenance.input_revision_refs` |
| `depends_on` | analysis record → input revisions | engine `depends_on` |
| `said_by` **[Claude]** | claim → person | `spoken_by_asserted`, `authored_by_asserted` (keep the engine name if Matt prefers) |
| `describes` | claim → event | `account_of`, `asserts`/`describes` edge pairs |
| `recollects` (Brain name kept) | person → event, as a recollection | same |
| `participated_in` | person → event | same; `participated_in_reportedly` maps here with a qualifier |
| `occurred_before` **[Claude]** | event → event | `event_before` / `event_after`, pack `before` |
| `turn_before` **[Claude]** | turn → turn | engine `before` (strict source order) |
| `same_event_as`, `related_event`, `split_from` **[Claude]** | event ↔ event | `possibly_same_event_as` |
| `supports`, `contradicts`, `qualifies`, `context_for`, `repeats` | source → one exact claim or event | `supported_by`, `contradicted_by`, `conflicted_by`, `challenges`, `inconsistent_with`, `corroborated_by`, `partial`, `context`. `repeats` is never support; retellings by one narrator are one origin |
| `episode_member` **[Claude]** | turn or claim → episode | `turn_in_episode`, `context_span_refs` |
| `exhibits_pattern` **[Claude]** | episode set → `ep_*` hypothesis | catalog pattern edges |
| `condition_of` **[Claude]** | condition → strategy | none |
| `decides`, `defers`, `rejects` **[Claude]** | decision → exact strategy revision | none |
| `draft_of`, `branch_of` **[Claude]** | draft revision → work; revision → parent revision | `parent_draft_revisions` |
| `reported_to` **[Claude]** | person → person, about a claim | none (never inferred from later agreement) |
| `related_to` {relation} | person → person | same |
| `interacted_with` | person ↔ person in one episode (ai_chat sense) | core `interacted_with` (person → thing) maps to a different predicate |
| `holder_of` **[Claude]** | person → device or account | none |
| `custodian_of` **[Claude]** | person or organization → record type | none |
| `governs` **[Claude]** | order clause → obligation → parenting-time event | `legal` pack `obligation`, `governed_by` |
| `promoted_as` **[Claude]** | primary source → evidence item | none |
| `testifies_to` **[Claude]** | person → claim or exhibit foundation | none |
| `contains`, `has_version`, `member_of` | structure | Container Studio `member`, `package.owner` |

Time is never an edge. Pack predicates `known_from`, `recorded_at` and `message_sent_at` become clock fields (review C 5b).

## 5. Review state, relevance, stage and flags

| Target | Values | Current names that map to it | Written at |
|---|---|---|---|
| **review state** | `proposed` → `held` → `approved`, `corrected` or `rejected` **[Claude]** | Python `candidate/source_checked/reviewed/rejected`; Brain candidate `pending/committed/merged/rejected`; PG `unreviewed/...`; timeline `unverified/...`; ep_* `hypothesis` (shown as "hypothesis" in the UI while `held`) | S4, S5 |
| **relevance flag** | `relevant`, `irrelevant`, `unmarked` on every review surface after intake **[owner 2026-11-15 14:32]**. What each choice then does is open (GAPS Q1) | none | S5 |
| **stage** | `context`, `analysis`, `evidence` (evidence for promoted primary sources only) **[owner 2026-10-31, 2026-11-11]** | `authority_state`, `disclosure` | S5, S7 |
| **flags** | `known_original`, `evidence_candidate` (never AI chats), `hindsight` **[owner 2026-10-18; hindsight purpose 2026-11-15 14:26]** | `record_foreshadowing_flag`, `horizon='hindsight'` | S5 |
| **approval** | tick to approve; may narrow, never widen **[owner 2026-11-13 02:17]** | all-or-nothing approvals | S2b, S5 |

- Brain `candidate` (the extraction table) and the `evidence_candidate` flag keep their names. The other uses of "candidate" are an open naming question (GAPS Q12).
- `status` and `state` are always qualified in new code, as `review_state`, `run_state` or `membership_state` **[Claude]**.

## 6. Behaviour and classification

| Target | Rule | Current names that map to it | Stage |
|---|---|---|---|
| the 12 `ep_*` predicates | Episode-level hypotheses, symmetric, with the quoted span and the strongest benign reading **[owner 2026-11-12 13:37]** | seed categories; jev message tags; catalog DARVO terms; Python `BehaviorObservation`/`BehaviorAnnotation`/`PatternHypothesis` | S4 pass 4 proposes; S5 review; S6 patterns |
| **episode** | A conversation segment found by subject, not by time gaps **[owner 2026-09-24]** | `turn_in_episode`, `context_span_refs`, 30-minute bouts | S3 |
| behaviour definitions | The `ep_*` cards are the definition set. Seed categories map to them; person-labelled categories (`npd_*`, `narcissistic_*`) and role-labelled ones are not used **[Claude, review B C2]** | `behavior_definition` (no producer today) | B2 |
| grouping views ("narcissistic abuse") | Open **[owner 2026-11-12 15:29]**: "This needs further discussions and brainstorming and testing." Never an extraction term | the `attentionHints` placeholder | S6 at most |
| topic routing | process metadata on the chunk, not knowledge **[Claude, review E F1]** | jev tags-v0 | S3 |
| mood and sentiment | not defined by Matt (GAPS Q9) | none | S4/S6 |
| deterministic facts | sender, direction, timestamps, counts, reply gaps and night activity are computed in code, never by a model **[owner, Jev handoff rule 6]** | — | S2 |

## 7. What each stage must supply to the next

| Stage | Must supply |
|---|---|
| S0/S1 | The package fields in section 3, and one format ID shared by Container Studio and the engine (E1) |
| S2 | Named sender and recipients with raw identifiers; `occurred_at` (nullable, offset, precision); communication party; stable message IDs; conversation structure; source type |
| S2b | Matt-approved `discovered_at`, dates, device holder and parties, carried onto every Brain document and fact |
| S3 | Episodes; chunks of 16,000 characters or fewer with turn headers `[#n · date · role · speaker]`; a map from the Brain's normalized text back to canonical code points |
| S4 | Candidates in this vocabulary, with offsets, qualifiers (speaker role, hedge, knowledge basis, stance, `discovered_at`) and explicit unknowns; held for review |
| S5 | Review state, relevance, flags and corrections, saved as Matt's and surviving re-extraction |
| S6 | Support links, event identity, patterns, each with its kind label |
| S7 | Promotion of a primary source only |
