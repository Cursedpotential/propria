# How to design the graph: the analysis home on SurrealDB 4.0.1

Adviser: Claude Code · Opus 5.5 · 2026-11-16. Advisory only: no DDL applied, nothing written to any database.

- **Live reads this round:** read-only `INFO FOR TABLE` / `INFO FOR DB` on `analysis/geo`, run through the devbox. The temp script was deleted afterwards.
- **No parse check:** the devbox `surreal` binary is 1.2.0 and has no 4.0 `db validate`, so none of the DDL below was parse-checked.
- **What I treat as proven on 4.0.1:** only the features I saw **in use in live `analysis/geo`**. Each is marked **[seen live]**; everything else is marked **[proposal, untested on 4.0.1]**.
- **This folds in my answers to your six earlier questions:** reference copies, the evidence freeze, one home, Brain to analysis, which tables are authoritative, and Matt's decisions.

## Answer first

1. **Build in the database that already holds geo (`analysis/geo`).**
   - It already has a graph to join: `person` (live key `person:katrina_kinzel`), `export` (one source file, id = sha256), `recorded` (person → export), `visited` (person → location) and `lived_at`.
   - Messaging, approved knowledge and timelines join those same nodes, so edges work with nothing moved.
   - **This changes my earlier default** (a new database with geo moved in). I made that call before I saw these tables live. A later rename by export/import stays possible and cheap; see §8.
2. **Shape:**
   - **Sources** (`export`, `message_raw`, `chat_turn`): source-derived array IDs, all fields kept.
   - **`source_provenance`:** Matt-decided facts about sources: holder, sender, receivers, `discovered_at`, thread association.
   - **Normalized** `thread` and `message`: rebuildable.
   - **Approved knowledge:** one table per handoff record type (`claim`, `recollection`, `event`, …). Each row is one immutable revision keyed `[item_key, rev]`.
   - **Reified relation tables** for every meaning-bearing link.
   - **`review_decision`:** Matt's corrections, which every re-projection re-applies.
3. **Unknown numbers stay numbers.** A message's sender edge points at an **`identifier`**, never at a person. A person appears through the reference edge `identifies`. When Matt names a number, no message is rewritten.
4. **The three lanes are one table, `timeline_entry`,** keyed `[subject, start, lane, basis]`. A week for one person is a single record-range scan. Mismatches are a reviewed relation between entries.

## What Matt fixed (his words) and what I add

| Matt (2026-11-16) | Design consequence (mine) |
|---|---|
| 21:53 "build the analysis databases in the analysis database next to the … Geo"; 21:56 "that's all sitting in the same … home" | One database: `analysis/geo` |
| 21:53–21:55 the Brain is an extractor; 21:54 "I decide what's noise and then we move stuff into the … analysis tables" | Only Matt-kept Brain items are copied, as typed revisions carrying Brain provenance |
| 19:34–19:38 threads chosen → raw → provenance → normalized; "a provenance table" | `message_raw` → `source_provenance` → `thread`/`message` |
| 19:41 "or you just use the number" | Edges point to `identifier`; person only through `identifies` |
| 21:30, 21:56 reference data copied wherever needed | Copies keep the same keys, carry `ref_rev`, and are written only by the copier; evidence gets frozen snapshots |
| 21:53 analysis functions not designed | Only node, edge and index shapes below. No function logic. |

---

## 1. The graph model

### Rule for choosing the form (my rule)

| Use | When | Example here |
|---|---|---|
| **Embedded object or array** | Owned by one row; no identity of its own; never traversed to | MMS parts and addresses inside `message_raw`; `anchor`; time and address groups |
| **Record link with `REFERENCE`** | Many-to-one structure fixed at write; no metadata; must not dangle | `message_raw.export`, `message_raw.message`, `message.thread`, `chat_turn.export` |
| **COMPUTED reverse field** | Only where a screen needs the reverse list of such a link | `message.occurrences` |
| **Relation table** | Many-to-many; or carries basis, period, revision or review state; or its meaning can be reviewed or reversed; or traversed both ways | `identifies`, `sent`, `said_by`, `describes`, `evidence_relation` |
| **Node instead of an edge** | n-ary facts with roles | `association` + `association_member` |

Sources for these forms:
- `REFERENCE ON DELETE REJECT` is **[seen live]** (`visited.export`, `review_flag.rule`).
- `COMPUTED` fields are **[seen live]** (`visited.duration_s`).
- `TYPE RELATION IN … OUT … ENFORCED` is **[seen live]** (`flagged`, `followed_by`).
- The `<~` reverse-reference form is **[proposal, untested]**.

### Diagram

```
reference copies:  person <-identifies- identifier          person -holder_of-> device
                   person -recorded-> export   [seen live; holder of a file]

sources:   export <-(link) message_raw -(link)-> message -(link)-> thread
           export <-(link) chat_turn
           source_provenance [subject, field, rev]  (holder, sender, receivers, discovered_at, association)

messaging: identifier -sent-> message -sent_to-> identifier ;  message -same_message-> message (other phone)

knowledge: claim | recollection | interpretation | theory | strategy | condition | assessment | case_decision | question | lead | interest
           (each has anchor -> chat_turn / message / document span)
           claim -said_by-> person|identifier ;  claim -mentions-> person|identifier
           claim|recollection -describes-> event ;  person|identifier -participated_in-> event
           event -occurred_before-> event ;  event -same_event_as-> event (proposal)
           message|chat_turn|visited|export|claim -evidence_relation-> claim|event|recollection
           item -revises|repeats|elaborates|...|corrects-> item   (relationship.schema.json predicates)
           behavior_observation -annotated_as-> behavior_definition (copy) ; association -association_member-> any
review:    review_decision [target_item_key, field, rev]
timeline:  timeline_entry [subject, start, lane, basis] -basis link-> message | claim | visited
           timeline_entry -lane_mismatch-> timeline_entry
geo (live): person -visited-> location ; visited -followed_by-> visited ; lived_at, geo_*
```

### Edge table (IN → OUT, cardinality, properties, why it is an edge)

| Edge | IN → OUT | Cardinality | Properties | Why an edge |
|---|---|---|---|---|
| `identifies` | identifier → person | many identifiers → one person at a time; history kept | `valid_from`, `valid_to`, `basis`, `set_by`, `ref_rev` | Has a period and a basis; changes over time; traversed both ways |
| `holder_of` | person → device \| identifier | many to many over time | `valid_from`, `valid_to`, `basis`, `ref_rev` | Same reasons |
| `recorded` **[seen live]** | person → export | one holder per export | (live shape) | Already exists; reuse it for the device holder of a file |
| `sent` | identifier → message | 1 per message | `role` (sender), `projected_from` (provenance rev) | Lets you traverse from a number or person to every message; rebuildable |
| `sent_to` | message → identifier | 1..n | `role` (to, cc, group) | Group MMS has many recipients |
| `same_message` | message → message | 0..1 per side | `basis`, `method`, `review_state` | Cross-phone match, reviewed (S8) |
| `said_by` | claim \| recollection \| interpretation → person \| identifier | ≥1 | `basis`, `review_state`, `item_rev` | Matt corrects it; reviewed meaning |
| `mentions` | knowledge → person \| identifier | many | `span` | Needed by query (d) |
| `describes` | claim \| recollection → event | many to many | `basis`, `review_state` | Handoff: "candidate semantic link with basis; does not assert the event happened" |
| `participated_in` | person \| identifier → event | many | `role`, `basis`, `review_state` | Role-bearing |
| `occurred_before` | event → event | many | `basis` (stated or derived), `review_state` | Ordering claim with its own basis |
| `same_event_as` | event → event | proposals | `match_evidence`, `conflict_evidence`, `resolution` (`new`, `same_event`, `related_distinct`, `split`, `defer`), `review_state` | Event Reconciliation Record; reversible |
| `evidence_relation` | message \| chat_turn \| visited \| export \| claim → claim \| event \| recollection | many | `stance`, `evaluated_question`, `rationale`, `limitations`, `independence`, `origin_chain`, `review_state`, pinned `target_rev` | Handoff: "Reified EvidenceRelation record; direct graph edge is only a projection". A relation row *is* a reified record with its own ID |
| `revises`, `repeats`, `elaborates`, `narrows`, `broadens`, `competes_with`, `replaces`, `forks_from`, `depends_on`, `reopens`, `expresses`, `assesses`, `records_decision_about`, `corrects`, `contradicts_candidate` | item revision → item revision | many | `basis` (array of revisions), `reason`, `status` (`proposed`, `reviewed`, `rejected`), `created_at` | `relationship.schema.json` exactly. One table per predicate, so edges are named for what they are |
| `annotated_as` | behavior_observation → behavior_definition | many | `definition_rev`, `classification`, `matched`, `unmet`, `alternatives`, `review_state` | Annotation is not a person trait (Graph_Semantics) |
| `association_member` | association → any record | ≥2 | `role` | n-ary association |
| `lane_mismatch` | timeline_entry → timeline_entry | many | `basis`, `review_state` | Reviewed; never a finding on its own |

**Rules this design refuses, from Graph_Semantics:**
- No person → person edges such as "manipulated" or "lied_to".
- Pattern hypotheses are records (`pattern_hypothesis`) with episode and counterexample edges.
- `repeats` never counts as support.

---

## 2. Record IDs

| Table | ID | Source-derived or minted | Why |
|---|---|---|---|
| `person` | `person:matt_salem`, `person:katrina_kinzel` | Minted by Matt in the reference home; copied with the same key | Live precedent; readable; full names |
| `identifier` | `identifier:['phone','+18105550123']`, `identifier:['email','…']`, `identifier:['account','chatgpt','user-iVsF…']` | Source-derived (normalized value) | Natural dedupe: the same number from any file lands on the same row |
| `device` | `device:[platform, native_device_id]`, or `[platform, export_sha]` when the export names no device | Source-derived | Dedupe across backups |
| `export` **[seen live]** | `export:⟨sha256⟩` | From the file bytes | Precedent: "id = sha256 of the file" |
| `message_raw` | `message_raw:[export_sha, element, ordinal]`, for example `['…', 'sms', 41237]` | From the source position | A re-parse lands on the same row; range by file |
| `thread` | `thread:[platform, device_native_id, thread_native_id]` | Source | One per device thread |
| `message` | `message:[device_key, occurred_at, match_hash]` | Source-derived (S8 `match_key` hash) | One per side; per-device time range for backups and supersession; dedupe across backups |
| `chat_turn` | `chat_turn:[export_sha, conversation_id, node_id]` | Source | Re-extraction anchors are stable |
| `source_provenance` | `source_provenance:[subject, field, rev]`, for example `[message:[…], 'sender', 2]` | Minted rev | All decisions for one subject in one range scan; history kept. A record inside an array ID is **[seen live]** (`review_flag`) |
| knowledge (`claim`, …) | `claim:[item_key, rev]` | `item_key` = sha256(anchor export, turn or message, code-point start/end, kind, ordinal), first 32 hex. **Minted** (ULID) only for reconstructed items with no single anchor (events after reconciliation, theories) | Re-extraction of the same span lands on the **same `item_key`**; history is `[k,0]..[k,∞]` |
| `review_decision` | `[item_key, field, rev]` | Minted rev | Decisions apply by item and field, not by Brain row |
| `timeline_entry` | `[subject_key, start, lane, basis_key]` | Derived | Range by person and time (query c) |
| `evidence_relation` and link tables | `[from_key, to_item_key, evaluated_question \| predicate, rev]` | Deterministic | Idempotent re-projection |
| evidence `ref_snapshot` | `[table, key, ref_rev]` | — | Frozen |

---

## 3. Proposed DDL (core)

Every statement here is **[proposal, untested on 4.0.1]** unless marked; forms marked **[seen live]** are copied from forms running in `analysis/geo`. The naming follows the geo precedent: `raw` FLEXIBLE objects, `start`/`end` together, offset minutes.

```surql
-- ===== Reference copies (written only by the copier) =====
DEFINE TABLE person SCHEMAFULL COMMENT 'Copy of reference/registry person; same key; written by the reference copier only';
DEFINE FIELD full_name   ON person TYPE string;
DEFINE FIELD name        ON person TYPE string;                -- kept: live geo field
DEFINE FIELD role        ON person TYPE option<string>;
DEFINE FIELD ref_rev     ON person TYPE int ASSERT $before = NONE OR $value > $before;
DEFINE FIELD ref_hash    ON person TYPE string;
DEFINE FIELD copied_at   ON person TYPE datetime;
DEFINE FIELD copy_run    ON person TYPE string;

DEFINE TABLE identifier SCHEMAFULL COMMENT 'Copy of reference identifier; id = [kind, normalized value]; an unknown number is just this row';
DEFINE FIELD kind     ON identifier TYPE 'phone' | 'email' | 'account' | 'handle' | 'short_code';
DEFINE FIELD value    ON identifier TYPE string;
DEFINE FIELD raw_seen ON identifier TYPE array<string>;         -- every raw spelling observed
DEFINE FIELD ref_rev  ON identifier TYPE int;  DEFINE FIELD ref_hash ON identifier TYPE string;

DEFINE TABLE device SCHEMAFULL;
DEFINE FIELD platform ON device TYPE string;  DEFINE FIELD native_id ON device TYPE option<string>;
DEFINE FIELD model    ON device TYPE option<string>;
DEFINE FIELD ref_rev  ON device TYPE int;  DEFINE FIELD ref_hash ON device TYPE string;

DEFINE TABLE identifies TYPE RELATION IN identifier OUT person ENFORCED SCHEMAFULL;   -- relation form [seen live]
DEFINE FIELD valid_from ON identifies TYPE option<datetime>;
DEFINE FIELD valid_to   ON identifies TYPE option<datetime>;
DEFINE FIELD basis      ON identifies TYPE string;
DEFINE FIELD set_by     ON identifies TYPE string;
DEFINE FIELD ref_rev    ON identifies TYPE int;
DEFINE INDEX identifies_in_time ON identifies FIELDS in, valid_from;

DEFINE TABLE holder_of TYPE RELATION IN person OUT device | identifier ENFORCED SCHEMAFULL;
DEFINE FIELD valid_from ON holder_of TYPE option<datetime>;
DEFINE FIELD valid_to   ON holder_of TYPE option<datetime>;
DEFINE FIELD basis      ON holder_of TYPE string;
DEFINE FIELD ref_rev    ON holder_of TYPE int;

-- ===== Sources =====
-- export [seen live]: extend with catalog and B2 pointers and all file metadata
DEFINE FIELD catalog_key  ON export TYPE option<string>;
DEFINE FIELD b2_key       ON export TYPE option<string>;
DEFINE FIELD b2_version   ON export TYPE option<string>;
DEFINE FIELD mime         ON export TYPE option<string>;
DEFINE FIELD file_meta    ON export TYPE option<object> FLEXIBLE;   -- fs dates, EXIF/XMP/PDF info/XML root attributes, sidecars

DEFINE TABLE message_raw SCHEMAFULL COMMENT 'One XML element of a chosen thread, every attribute verbatim; id = [export_sha, element, ordinal]';
DEFINE FIELD export     ON message_raw TYPE record<export> REFERENCE ON DELETE REJECT;   -- [seen live] form
DEFINE FIELD element    ON message_raw TYPE 'sms' | 'mms' | 'call';
DEFINE FIELD ordinal    ON message_raw TYPE int;
DEFINE FIELD attrs      ON message_raw TYPE object FLEXIBLE;     -- every attribute as written, unix ms included
DEFINE FIELD parts      ON message_raw TYPE option<array<object>> FLEXIBLE;  -- MMS parts: attrs + attachment_path + sha256 (bytes stay in B2)
DEFINE FIELD addrs      ON message_raw TYPE option<array<object>> FLEXIBLE;
DEFINE FIELD raw_sha256 ON message_raw TYPE string;              -- hash of the element bytes
DEFINE FIELD message    ON message_raw TYPE option<record<message>> REFERENCE ON DELETE REJECT;
DEFINE INDEX message_raw_sha ON message_raw FIELDS export, raw_sha256;

DEFINE TABLE chat_turn SCHEMAFULL COMMENT 'One native AI-chat node; id = [export_sha, conversation_id, node_id]';
DEFINE FIELD export    ON chat_turn TYPE record<export> REFERENCE ON DELETE REJECT;
DEFINE FIELD role      ON chat_turn TYPE 'user' | 'assistant' | 'system' | 'tool';
DEFINE FIELD said_at   ON chat_turn TYPE option<datetime>;
DEFINE FIELD text      ON chat_turn TYPE option<string>;
DEFINE FIELD raw       ON chat_turn TYPE object FLEXIBLE;

DEFINE TABLE source_provenance SCHEMAFULL COMMENT 'Decided facts about a source: holder, sender, receivers, discovered_at, thread association; id = [subject, field, rev]';
DEFINE FIELD subject     ON source_provenance TYPE record;
DEFINE FIELD field       ON source_provenance TYPE string;
DEFINE FIELD value       ON source_provenance TYPE any;
DEFINE FIELD basis       ON source_provenance TYPE string;
DEFINE FIELD proposed_by ON source_provenance TYPE string;                     -- extractor id or 'matt'
DEFINE FIELD state       ON source_provenance TYPE 'proposed' | 'approved' | 'corrected' | 'rejected';
DEFINE FIELD decided_by  ON source_provenance TYPE option<string>;
DEFINE FIELD decided_at  ON source_provenance TYPE option<datetime>;
DEFINE FIELD recorded_at ON source_provenance TYPE datetime DEFAULT time::now() READONLY;

-- ===== Normalized messaging (rebuildable) =====
DEFINE TABLE thread SCHEMAFULL;
DEFINE FIELD platform  ON thread TYPE string;
DEFINE FIELD device    ON thread TYPE record<device>;
DEFINE FIELD native_id ON thread TYPE string;
DEFINE FIELD chosen    ON thread TYPE bool;            -- projected from source_provenance (Matt's thread choice)

DEFINE TABLE message SCHEMAFULL COMMENT 'One message per side; id = [device_key, occurred_at, match_hash]';
DEFINE FIELD thread         ON message TYPE record<thread> REFERENCE ON DELETE REJECT;
DEFINE FIELD platform       ON message TYPE string;
DEFINE FIELD direction      ON message TYPE 'sent' | 'received';   -- converted with the device holder
DEFINE FIELD occurred_at    ON message TYPE datetime;
DEFINE FIELD tz_offset_min  ON message TYPE option<int>;
DEFINE FIELD tz_source      ON message TYPE option<string>;
DEFINE FIELD discovered_at  ON message TYPE option<datetime>;
DEFINE FIELD body           ON message TYPE option<string>;
DEFINE FIELD party_keys     ON message TYPE array<string>;   -- person key when identified, else identifier key
DEFINE FIELD pair_key       ON message TYPE option<string>;  -- sorted two party keys, for one-to-one threads
DEFINE FIELD occurrences    ON message COMPUTED <~message_raw;  -- reverse of message_raw.message
DEFINE FIELD flags          ON message TYPE option<object>;  -- evidence_candidate, known_original
DEFINE INDEX message_pair_time  ON message FIELDS pair_key, occurred_at;
DEFINE INDEX message_disc       ON message FIELDS discovered_at;
DEFINE ANALYZER msg_text TOKENIZERS blank, class FILTERS lowercase, ascii;
DEFINE INDEX message_body_ft    ON message FIELDS body FULLTEXT ANALYZER msg_text BM25;

DEFINE TABLE sent    TYPE RELATION IN identifier OUT message ENFORCED SCHEMAFULL;
DEFINE FIELD provenance ON sent TYPE record<source_provenance>;
DEFINE TABLE sent_to TYPE RELATION IN message OUT identifier ENFORCED SCHEMAFULL;
DEFINE FIELD role ON sent_to TYPE 'to' | 'cc' | 'group';
DEFINE TABLE same_message TYPE RELATION IN message OUT message ENFORCED SCHEMAFULL;
DEFINE FIELD basis ON same_message TYPE string;
DEFINE FIELD review_state ON same_message TYPE 'proposed' | 'approved' | 'rejected';

-- ===== Approved knowledge (one table per contract type; claim shown, the others share the envelope) =====
DEFINE TABLE claim SCHEMAFULL COMMENT 'One immutable revision of an attributed assertion; id = [item_key, rev]';
DEFINE FIELD item_key           ON claim TYPE string;
DEFINE FIELD rev                ON claim TYPE int;
DEFINE FIELD kind_label         ON claim TYPE 'claim' | 'ai_context' | 'needs_testimony';
DEFINE FIELD stage              ON claim TYPE 'context' | 'analysis';
DEFINE FIELD current            ON claim TYPE bool;                       -- maintained by the projector
DEFINE FIELD occurred_start     ON claim TYPE option<datetime>;           -- the described occurrence
DEFINE FIELD occurred_end       ON claim TYPE option<datetime>;
DEFINE FIELD occurred_precision ON claim TYPE 'exact' | 'day' | 'month' | 'year' | 'season' | 'range' | 'relative' | 'unknown';
DEFINE FIELD occurred_text      ON claim TYPE option<string>;             -- original words, e.g. "the morning after the hearing"
DEFINE FIELD relative_anchor    ON claim TYPE option<record>;
DEFINE FIELD relative_offset    ON claim TYPE option<string>;
DEFINE FIELD said_at            ON claim TYPE option<datetime>;           -- statement time
DEFINE FIELD discovered_at      ON claim TYPE option<datetime>;
DEFINE FIELD recorded_at        ON claim TYPE datetime DEFAULT time::now() READONLY;
DEFINE FIELD place              ON claim TYPE option<object>;             -- address parts together
DEFINE FIELD quote              ON claim TYPE string;
DEFINE FIELD proposition        ON claim TYPE string;
DEFINE FIELD stance             ON claim TYPE 'affirmed' | 'denied' | 'qualified' | 'uncertain';
DEFINE FIELD hedge              ON claim TYPE option<string>;
DEFINE FIELD knowledge_basis    ON claim TYPE 'firsthand' | 'reported' | 'inferred' | 'unknown';
DEFINE FIELD anchor             ON claim TYPE object;   -- { source: record<chat_turn|message>, cp_start, cp_end, quote_sha }
DEFINE FIELD brain              ON claim TYPE option<object>;   -- { fact, candidate, document, chunk, indexer_run }
DEFINE FIELD origin             ON claim TYPE 'extraction' | 'matt_correction';
DEFINE FIELD review_state       ON claim TYPE 'approved' | 'corrected';
DEFINE FIELD factual_status     ON claim TYPE 'unassessed' | 'disputed' | 'supported_with_limits' | 'unresolved';
DEFINE FIELD sensitivity        ON claim TYPE 'case_sensitive' | 'restricted_analysis';
DEFINE INDEX claim_current_time ON claim FIELDS current, occurred_start;
DEFINE INDEX claim_current_disc ON claim FIELDS current, discovered_at;
DEFINE INDEX claim_quote_ft     ON claim FIELDS quote FULLTEXT ANALYZER msg_text BM25;
-- Same envelope for: recollection (+ recalled_event_time via occurred_*, memory_basis, certainty_as_expressed,
--   prompt_or_question, subsequent_information_exposure), interpretation (+ function: interpretation|concern|
--   reflection|investigative_idea|open_question), event (+ resolution_state), theory, strategy (+ lifecycle,
--   viability, selection, authorization), condition, assessment, case_decision, question, lead, interest,
--   behavior_observation, pattern_hypothesis, association, and the six intermediate artifacts
--   (packet, reconciliation, assessment_card, issue_card, gap_ticket, change_impact).

DEFINE TABLE knowledge_vector SCHEMAFULL COMMENT 'Embedding kept apart from the row; id = [table, item_key, rev]';
DEFINE FIELD item      ON knowledge_vector TYPE record;
DEFINE FIELD embedding ON knowledge_vector TYPE array<float>;
DEFINE INDEX knowledge_vec ON knowledge_vector FIELDS embedding HNSW DIMENSION 2048 DIST COSINE TYPE F32;

DEFINE TABLE said_by TYPE RELATION IN claim | recollection | interpretation OUT person | identifier ENFORCED SCHEMAFULL;
DEFINE FIELD basis ON said_by TYPE string;  DEFINE FIELD review_state ON said_by TYPE 'approved' | 'corrected';
DEFINE TABLE mentions TYPE RELATION IN claim | recollection | event | interpretation OUT person | identifier ENFORCED SCHEMAFULL;
DEFINE TABLE describes TYPE RELATION IN claim | recollection OUT event ENFORCED SCHEMAFULL;
DEFINE FIELD basis ON describes TYPE string;  DEFINE FIELD review_state ON describes TYPE 'proposed' | 'approved' | 'rejected';
DEFINE TABLE participated_in TYPE RELATION IN person | identifier OUT event ENFORCED SCHEMAFULL;
DEFINE FIELD role ON participated_in TYPE option<string>;
DEFINE TABLE occurred_before TYPE RELATION IN event OUT event ENFORCED SCHEMAFULL;
DEFINE FIELD basis ON occurred_before TYPE string;
DEFINE TABLE same_event_as TYPE RELATION IN event OUT event ENFORCED SCHEMAFULL;
DEFINE FIELD resolution ON same_event_as TYPE 'new' | 'same_event' | 'related_distinct' | 'split' | 'defer';
DEFINE FIELD match_evidence ON same_event_as TYPE array<record>;
DEFINE FIELD conflict_evidence ON same_event_as TYPE array<record>;
DEFINE FIELD review_state ON same_event_as TYPE 'proposed' | 'approved' | 'rejected';

DEFINE TABLE evidence_relation TYPE RELATION IN message | chat_turn | visited | export | claim | recollection
  OUT claim | event | recollection ENFORCED SCHEMAFULL;
DEFINE FIELD stance             ON evidence_relation TYPE 'supports' | 'challenges' | 'qualifies' | 'context_for' | 'repeats' | 'insufficient_to_assess';
DEFINE FIELD evaluated_question ON evidence_relation TYPE 'statement_was_made' | 'event_occurred' | 'identity' | 'interpretation' | 'impact' | 'condition';
DEFINE FIELD rationale          ON evidence_relation TYPE string;
DEFINE FIELD limitations        ON evidence_relation TYPE array<string>;
DEFINE FIELD independence       ON evidence_relation TYPE 'independent_basis_identified' | 'dependent' | 'unknown';
DEFINE FIELD origin_chain       ON evidence_relation TYPE array<record>;
DEFINE FIELD review_state       ON evidence_relation TYPE 'proposed' | 'approved' | 'rejected';
DEFINE EVENT no_self_evidence ON evidence_relation WHEN $event = 'CREATE' AND $after.in = $after.out
  THEN { THROW 'An item cannot serve as its own evidentiary support' };

-- relationship.schema.json predicates: one table each, identical shape (revises shown)
DEFINE TABLE revises TYPE RELATION IN claim | recollection | event | theory | strategy | interpretation
  OUT claim | recollection | event | theory | strategy | interpretation ENFORCED SCHEMAFULL;
DEFINE FIELD basis  ON revises TYPE array<record>;
DEFINE FIELD reason ON revises TYPE string;
DEFINE FIELD status ON revises TYPE 'proposed' | 'reviewed' | 'rejected';
DEFINE FIELD created_at ON revises TYPE datetime DEFAULT time::now();
-- likewise: repeats, elaborates, narrows, broadens, competes_with, replaces, forks_from, depends_on,
--   reopens, expresses, assesses, records_decision_about, corrects, contradicts_candidate

-- ===== Review =====
DEFINE TABLE review_decision SCHEMAFULL COMMENT 'Matt''s decision on one field of one item; id = [item_key, field, rev]; never updated';
DEFINE FIELD item_key   ON review_decision TYPE string;
DEFINE FIELD field      ON review_decision TYPE string;     -- 'said_by', 'occurred_start', 'quote_span', 'relevance', 'kind_label', '*'
DEFINE FIELD value      ON review_decision TYPE any;
DEFINE FIELD action     ON review_decision TYPE 'approve' | 'correct' | 'reject' | 'irrelevant';
DEFINE FIELD basis      ON review_decision TYPE option<array<record>>;
DEFINE FIELD decided_by ON review_decision TYPE string;
DEFINE FIELD decided_at ON review_decision TYPE datetime DEFAULT time::now() READONLY;
DEFINE EVENT review_decision_append_only ON review_decision WHEN $event IN ['UPDATE', 'DELETE']
  THEN { THROW 'review_decision is append-only' };

-- ===== Timeline =====
DEFINE TABLE timeline_entry SCHEMAFULL COMMENT 'One place or event entry for one person; id = [subject_key, start, lane, basis_key]';
DEFINE FIELD subject       ON timeline_entry TYPE record<person> | record<identifier>;
DEFINE FIELD lane          ON timeline_entry TYPE 'believed' | 'literal';
DEFINE FIELD start         ON timeline_entry TYPE datetime;
DEFINE FIELD end           ON timeline_entry TYPE option<datetime>;
DEFINE FIELD precision     ON timeline_entry TYPE string;
DEFINE FIELD discovered_at ON timeline_entry TYPE option<datetime>;
DEFINE FIELD place_name    ON timeline_entry TYPE option<string>;
DEFINE FIELD address       ON timeline_entry TYPE option<object>;   -- street, city, region, postal together
DEFINE FIELD point         ON timeline_entry TYPE option<geometry<point>>;   -- [seen live] type
DEFINE FIELD basis         ON timeline_entry TYPE record<message> | record<claim> | record<visited> | record<recollection>;
DEFINE INDEX timeline_point ON timeline_entry FIELDS point SPATIAL;  -- spatial index form [seen live] on geo_point
DEFINE TABLE lane_mismatch TYPE RELATION IN timeline_entry OUT timeline_entry ENFORCED SCHEMAFULL;
DEFINE FIELD basis ON lane_mismatch TYPE string;
DEFINE FIELD review_state ON lane_mismatch TYPE 'proposed' | 'approved' | 'rejected';
```

**Geo linkage:**
- Literal-lane entries for a GPS subject point `basis` at the live `visited` row. `visited.in` is already `record<person>` **[seen live]**.
- Matt's own GPS, once found and loaded, becomes another `export` plus `visited` with `in = person:matt_salem`.
- Nothing in geo changes.

**Name collision:** live `place.source` and `lived_at.source` use a type named `provenance`. That is why the new table is called `source_provenance`.

---

## 4. Queries Matt's deliverables need

Every query here is **[proposal, untested on 4.0.1]**; run `EXPLAIN` first (performance skill: "Verify, don't assume").

**(a) All statements about one event, incompatible accounts included.** Graph pointers only; no index needed.

```surql
LET $e = event:[$event_key, $rev];
SELECT
  <-describes[WHERE review_state != 'rejected']<-claim[WHERE current] .{ id, quote, stance, hedge, knowledge_basis, said_at,
      speaker: ->said_by->?, conflicts: ->contradicts_candidate->claim, support: <-evidence_relation.{ in, stance, evaluated_question } } AS claims,
  <-describes<-recollection[WHERE current] AS recollections,
  ->same_event_as[WHERE review_state = 'proposed']->event AS possible_same
FROM $e;
```

**(b) Every message between Matt Salem and Katrina Kinzel across platforms, in time order.** Uses `message_pair_time`.

```surql
SELECT occurred_at, platform, direction, (<-sent<-identifier)[0] AS from_id, body, thread
FROM message
WHERE pair_key = 'katrina_kinzel|matt_salem'
  AND occurred_at >= $from AND occurred_at < $to
ORDER BY occurred_at;
```

Group MMS uses `party_keys CONTAINSALL [...]`. That form is not served by this index, so add a narrow time window.

**(c) The three lanes for one week, with mismatches.** A record range on the ID (keys skill: "Prefer record ranges over WHERE on the ID").

```surql
SELECT id, lane, start, end, place_name, address, basis,
       ->lane_mismatch[WHERE review_state != 'rejected']->timeline_entry AS mismatches
FROM timeline_entry:['katrina_kinzel', d'2023-06-12T00:00:00Z']..['katrina_kinzel', d'2023-06-19T00:00:00Z']
ORDER BY start;
```

Repeat the query with `'matt_salem'` and put both on one axis on screen.

**(d) For one AI-chat claim, the candidate messages around its date with those people.** Uses `message_pair_time` with the full-text index as a second filter; check with `EXPLAIN` which index the planner picks.

```surql
LET $c = claim:[$k, $rev];
LET $who = array::sort(array::union(['matt_salem'], $c->mentions->person.id.id()));
LET $pair = array::join($who, '|');
LET $from = ($c.occurred_start ?? $c.said_at) - 7d;
LET $to = ($c.occurred_end ?? $c.occurred_start ?? $c.said_at) + 7d;
SELECT id, occurred_at, direction, body, search::score(1) AS score
FROM message
WHERE pair_key = $pair AND occurred_at >= $from AND occurred_at <= $to AND body @1@ $terms
ORDER BY occurred_at;
```

**(e) What was known as of a date** (`discovered_at` horizon, as a pre-filter). Uses `claim_current_disc` / `message_disc`.

```surql
SELECT * FROM claim WHERE current AND discovered_at != NONE AND discovered_at <= $horizon;
SELECT * FROM message WHERE pair_key = $pair AND discovered_at <= $horizon ORDER BY occurred_at;
-- "what the system held then" adds: AND recorded_at <= $snapshot
```

An unknown `discovered_at` is never treated as known; see decision E3.

**(f) From an exhibit candidate back to the original bytes, provenance and holder.** Uses record links and a `source_provenance` range.

```surql
SELECT id, occurred_at, body,
  occurrences.{ id, raw_sha256, attrs,
     file: export.{ id, b2_key, b2_version, catalog_key, mime, holder: <-recorded<-person.full_name } },
  (SELECT field, value, state, decided_by, decided_at
     FROM source_provenance:[$parent.id, NONE, NONE]..[$parent.id, '\u{10FFFF}', NONE]) AS provenance
FROM $message;
```

**(g) What to re-check when a source or identity changes.** Depth-bounded traversal.

```surql
-- source changed
LET $msgs = SELECT VALUE message FROM message_raw WHERE export = $export;
SELECT id, ->evidence_relation->? AS targets,
       ->evidence_relation->?<-depends_on<-? AS dependents
FROM $msgs;
-- identity changed (a number now named)
SELECT ->sent->message AS messages, <-said_by<-? AS statements, ->participated_in->event AS events
FROM $identifier;
```

The results feed a `change_impact` record. The impact logic itself is a function and is not designed here.

**(h) An affectionate message set against adverse events on the parallel timelines.** Query only.

```surql
LET $aff = SELECT VALUE in FROM annotated_as
  WHERE out.code = 'affectionate_reassuring' AND classification = 'candidate_match' AND review_state != 'rejected';
SELECT id, occurred_at,
  (SELECT id, start, lane, place_name FROM timeline_entry
     WHERE subject = person:katrina_kinzel AND start >= $parent.occurred_at - 3d AND start <= $parent.occurred_at + 3d) AS nearby_entries,
  (SELECT id, occurred_start FROM event
     WHERE current AND occurred_start >= $parent.occurred_at - 3d AND occurred_start <= $parent.occurred_at + 3d) AS nearby_events
FROM (SELECT VALUE anchor.source FROM $aff);
```

---

## 5. Temporal design

**Four clocks on every row, in reading order:**
1. `occurred_start` / `occurred_end` with `occurred_precision` and `occurred_text`;
2. `said_at` (statement time);
3. `discovered_at`;
4. `recorded_at` (`READONLY`).

Applicability (`valid_from` / `valid_to`) appears only on edges that hold for a period: `identifies`, `holder_of`.

**Rules:**
- **Unknown stays unknown.** A clock can be `NONE`; nothing fills it with ingest time (handoff check 1).
- **Approximate and relative dates:**
  - keep the original words in `occurred_text` and precision `relative`;
  - `relative_anchor` links to the anchoring message or event, and `relative_offset` holds the stated offset;
  - a resolution is a `review_decision` on `occurred_start` whose `basis` is the message that fixes the date (Matt 20:15);
  - the projector then writes a new revision with exact precision; the old revision and its words remain.
- **Time zones:**
  - UTC `datetime` plus `tz_offset_min` and `tz_source`, following the geo precedent `start_offset_min` **[seen live]**;
  - the device time zone is a `source_provenance` row per export, field `device_timezone`; P1 proposes it and Matt approves it;
  - a timezone correction re-projects that export's messages, which are rebuildable.
- **Indexes:** `(current, occurred_start)` and `(current, discovered_at)` on knowledge; `(pair_key, occurred_at)` and `discovered_at` on `message`; the ID range on `timeline_entry`.

## 6. Revisions and corrections

**What is never overwritten:**
- `message_raw`, `chat_turn`, `export`;
- every knowledge revision row;
- `source_provenance` and `review_decision`, which are append-only.

`current` and the normalized tables are projections.

**Projector rules:**
1. Input: a Matt-kept Brain item, or a message extraction Matt approved. Compute `item_key` from the anchor.
2. Copy every field of the incoming payload. Then apply the latest `review_decision` for each `(item_key, field)` **on top**. Matt's value wins over the extractor's.
3. Write `[item_key, rev + 1]` only if the result differs from the current revision. Move `current` to it. Re-create the rebuildable edges (`said_by`, `mentions`, `describes`) from the result.
4. Reviewed edges (`evidence_relation`, `same_event_as`) keep their pinned revision. A new revision creates a `change_impact` proposal for them and never rewrites them.

**Worked example: Matt corrects the speaker, then the Brain re-extracts.**

| Step | Rows |
|---|---|
| Brain proposes "she said she was at her mother's"; `said_by` = Matt; Matt keeps it | `claim:[k1, 1]`, `said_by` → `person:matt_salem` |
| Matt corrects the speaker: he was quoting Katrina | `review_decision:[k1, 'said_by', 1]` value `person:katrina_kinzel`, action `correct`; projector writes `claim:[k1, 2]` (origin `matt_correction`) and `said_by` → `person:katrina_kinzel`; also sent back to the Brain (its change 4) |
| A month later a better model re-extracts the same turn and again says the speaker is Matt; Matt keeps the item in the Brain review | Same anchor gives the same `k1`. Projector: payload says Matt, decision row says Katrina, so the result is Katrina. The result equals rev 2, so **nothing is written**. If the new model also fixed the hedge, rev 3 keeps Katrina plus the new hedge |
| Different span (the model quoted more words) | New `item_key` `k9`, plus a `revises` proposal `k9 → k1` for Matt |

## 7. Copies

**Reference into analysis (and other databases):**
- A Go Temporal Activity copier runs after each reference commit and upserts the same keys.
- Each copy carries `ref_rev`, `ref_hash`, `copied_at` and `copy_run`. The `ref_rev` ASSERT refuses stale writes.
- A nightly compare of (key, `ref_rev`, `ref_hash`) reports drift and re-copies.
- **Why not events or live queries:** `DEFINE EVENT` runs inside one database, and I found no documented way for it to write into another (not tested). `LIVE SELECT` needs a listener that stays up.
- **Root-level users bypass `PERMISSIONS`,** so "written by the copier only" is enforced by the `ref_rev` ASSERT plus a dedicated database user. It is not absolute.
- **When an alias is renamed or a number is named:**
  - a new reference revision is written, then the analysis copy is updated;
  - messages are unaffected, because they point at `identifier`;
  - `party_keys` / `pair_key` are re-projected for that identifier's messages;
  - a `change_impact` proposal lists the statements and events touched;
  - evidence is untouched.

**Evidence freeze:** at promotion, `evidence.ref_snapshot:[table, key, ref_rev]` stores `{promotion, promoted_at, ref_hash, content}`. It is never updated. The exhibit links to the snapshot row.

**Brain → analysis, per kept item:**
- the typed payload;
- `anchor` (source turn record, code points, quote sha);
- `brain` (fact, candidate, document, chunk, indexer run);
- the four clocks;
- `review_state`, plus links to the `review_decision` rows.

The key is `item_key` from the anchor, never the Brain row ID. Rejected or unreviewed Brain items are not copied.

## 8. One database or several

**Default: build inside `analysis/geo`.** It already has `person`, `export`, `recorded` and `visited`, and edges cannot cross databases. That last point is our deployments skill's rule, not tested live.

**Cost of the alternative (a well-named `analysis/case` with geo moved in):**
- export and import of about 40k points, 7k visits, 22k events and about 80 tables with their functions: tens of MB, minutes (not measured);
- repointing `server/geo`, the vestigia loaders and the Workbench Geo card;
- rechecking the Geo card live.

**Copying geo instead is not recommended:** it creates two authorities for the same points.

## 9. Performance at Matt's scale

- **The ID range against index trade-off:**
  - each table has **one** physical order (its ID);
  - `message` is ordered per device and time, which serves supersession and backups;
  - Matt's cross-platform view uses the `(pair_key, occurred_at)` index;
  - `timeline_entry` is ordered per subject and time;
  - knowledge is ordered per item and revision, with lists going through the `(current, …)` indexes.
- **Scale:** hundreds of thousands of messages and tens of thousands of knowledge rows are small for a 14 GB, 4 GiB-cache server. Full-text indexes add write cost, so bulk-load first, then `REBUILD INDEX` (indexing reference).
- **Vectors:** 2048-d F32 is about 8 KB each. Keep them in `knowledge_vector`, out of the hot rows. Do not vector-index messages until a query needs it; (d) uses time + party + full text.
- **Things to avoid on 4.0.1:**
  - filtering on `COMPUTED` fields, which are computed on read; the geo `visited` table uses them for display only;
  - a KNN operand that is a field access on a parameter (deployments skill: bind it with `LET` first);
  - `$before` as a parameter name;
  - unbounded recursive graph walks; bound the depth;
  - wrapping indexed fields in functions inside `WHERE`;
  - import files over 4 GiB.

## 10. Build order for the graph, each step with a read-back on real data

1. **Reference copies** (`person`, `identifier`, `identifies`, `device`, `holder_of`) from the PostgreSQL registry. Check: counts equal, and `person:katrina_kinzel` is the same key geo uses.
2. **`export` rows and `recorded`** for one real SMS XML and the chatgpt zip. Check: sha256 matches B2, and the holder shown.
3. **`message_raw`** for Matt's chosen threads. Check: distinct attributes per element in the XML equal the keys in `attrs`, zero missing.
4. **`source_provenance`** proposals and Matt's decisions. Check: every message has a sender identifier and a thread association.
5. **`thread` / `message` / `sent` / `sent_to`** projection. Check: query (b) returns in order, and a re-run creates zero new rows.
6. **`chat_turn` and the first Matt-kept knowledge.** Check: query (a) on one event, and the §6 replay leaves the correction intact.
7. **`timeline_entry`** from `visited` (literal) and approved claims (believed). Check: query (c) on one real week.
8. **Indexes.** Check: `EXPLAIN` for (b), (d) and (e) shows the named index.
9. **The `evidence_relation` and link tables, defined but empty.** Check: one test row, then (g) traverses it; purge the test row.

## 11. Matt's decisions (default first)

1. **The analysis home:** build in `analysis/geo` (default), or move geo into a renamed database first.
2. **Thread choice gate:** is raw kept only for chosen threads (default, his 19:36 words), with the full XML staying in B2?
3. **An unknown `discovered_at` in as-lived views:** shown flagged as "known date unknown" (default), or excluded.
4. **Should "experience" (the therapist side) be its own table, or `recollection` + `interpretation` (function `reflection` / `impact`)?** Default: the latter, per the handoff types.
5. **Should the geo loaders stop writing `person`** so the reference copy owns it? Default: yes.

## Everything I chose that Matt did not say

- Building in `analysis/geo` (reversing my earlier default).
- Every table and edge name: `source_provenance`, `message_raw`, `chat_turn`, `thread`, `sent`, `sent_to`, `mentions`, `lane_mismatch`, `knowledge_vector`, `case_decision`, `annotated_as`.
- One relation table per handoff predicate.
- Senders as `identifier`, not person.
- All the record-ID formulas, including `item_key` from the anchor + kind + ordinal.
- The `current` flag maintained by the projector.
- Projector rule "decisions on top, write only if changed".
- `review_decision` and `source_provenance` as append-only, enforced by an event.
- `pair_key` / `party_keys` as projected fields.
- Lanes as a field, not tables.
- `timeline_entry` key order.
- Window sizes in the queries (±7 days, ±3 days).
- Vectors only on knowledge, in a side table.
- The analyzer settings.
- The copier, copy fields and evidence `ref_snapshot` shape.
- Every default in §11.

## Not checked

- No parse check of the DDL (no 4.0 CLI is installed in the devbox).
- `<~` COMPUTED reverse references, `READONLY`, `THROW` in events, the `$before` field ASSERT, mixed `record<a> | record<b>` field unions and the full-text `@1@` syntax are all unverified on 4.0.1.
- What the live `provenance` type is.
- PostgreSQL registry contents.
- Geo readers outside `server/geo`.

## Files

- Live geo schema read: `C:/Users/matts/AppData/Local/Temp/claude/a7fe8bcb8e6180d0/ef369fee-14dc-489e-9dd3-5b8ee8bf63a0/scratchpad/geo_info_out.txt`
- Handoff: `E:/AI_Workspace/Projects/Propria/docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/`
- `E:/AI_Workspace/Projects/Propria/docs/planning/intermediate-intelligence-20261113/COVERAGE.md`