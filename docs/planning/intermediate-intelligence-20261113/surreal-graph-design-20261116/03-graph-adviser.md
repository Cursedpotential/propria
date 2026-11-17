# 03 Graph adviser (stage 2 of 3): how to design the analysis graph in SurrealDB 4.0.1

> Byline: Claude Code · Opus 5.5 (surreal-graph-adviser) · 2026-11-16
>
> - **Advice only.** No DDL was applied, nothing was written to any database, and Engram was not written (the parent records the run).
> - **Live reads this pass:** read-only `INFO FOR NS|DB|TABLE` and `SELECT count() … GROUP ALL`, run inside the devbox with the host credential piped on stdin and never printed. Scripts: `adv_read.sh`, `adv_read2.sh` and `adv_read3.sh` in this folder.
> - **Scope:** tables, records, edges, indexes and retrieval queries. The analysis functions (proposers, detectors, scoring, claim-against-corpus matching, pattern logic, impact logic) are **out of scope**. Matt, 21:53: "We haven't designed the analysis functions yet."
> - **Readiness: provisional.** No real SMS attribute census, per-device volume or 4.0.1 parse check exists yet (see §9 and §11).

## Answer first

1. **One analysis home, one database, three layers.** Inside it:
   - **Sources, verbatim:** files, raw message records with every attribute, AI-chat turns, and geo as it is.
   - **Normalized and decided:** a provenance table, then `thread`, `message` and `call`, one row per message per side.
   - **Approved knowledge:** one table per contract form. Each item is a stable node; its history lives in one `item_revision` table.
2. **Reference data has its own home, with copies.** Proposed: namespace `reference`, database `case`. It holds people, identifiers, aliases, devices, behaviour definitions, parse-key files and created works. Copies keep the same IDs and carry `ref_rev`. No hash anywhere.
3. **A sender is an `identifier`, never a person.** An unknown number is just its identifier row; a person appears only through the `identifies` edge, which carries a validity period. When the device's own number is missing from the export, `self` resolves to the device's line identifier.
4. **The S8 index and the raw store share one key, `[device, record_sha256]`.**
   - The index covers every record of every backup. It lives in package processing, `propria/platform`, as S8 placed it.
   - Raw rows exist in analysis only for the threads Matt chose.
   - Normalized `message` is keyed `[device, match_key]`. The key is built only from values as the source wrote them, so a time-zone or holder correction never re-keys a message.
5. **IDs never hold anything Matt can correct or that can be unknown.**
   - Timeline entries are keyed `[subject, lane, basis]`, and their dates are indexed fields.
   - Knowledge items are keyed by their source anchor (source record, code-point span, ordinal), never by a Brain row ID.
6. **History works without a `current` flag or snapshot tables.** The node is the current state; `item_revision` rows hold every state with `recorded_at` and `superseded_at`.
   - **As-lived:** `discovered_at <= horizon`.
   - **What the system held then:** a `recorded_at` / `superseded_at` filter.
   - **Issued reports** pin exact `item_revision` IDs, and a `REFERENCE … REJECT` stops those rows being deleted.
7. **Only records of actions are locked:** `review_decision` and `review`. Provenance, revisions and reference rows stay revisable data.
8. **Three timeline lanes.** `believed` and `literal` are `timeline_entry` rows. The **GPS lane is read straight from geo's `visited` and `position` rows, never copied.** Mismatches are reviewed edges that may point at a geo row.
9. **The 31 contracts become 28 tables plus 1 relation table, and 2 map onto existing source rows.** On top of that come the 15 `relationship.schema.json` predicates, one relation table each, using the schema's exact list. `revises` was the draft's invention, and `supports` was missing from it.
10. **Database choice (lettered in §10):**
    - **Default: build in `analysis/main`.** It exists, it is empty, and the namespace already names it. Move the geo graph into it once: the 2026-11-13 plan already owes that export/import.
    - **Which geo database is the source** (geo or geo2) is decided after a fingerprint compare. They are not equal copies.
    - **Nothing moves until Matt lifts the 11:22 hold.**

---

## 0. Evidence used (labels: [observed] read this pass; [documented] stated in a repo doc; [inferred]; [untested])

### Tags on SurrealQL forms

| Tag | Meaning |
|---|---|
| **[live geo]** | The form appears in server-emitted DDL of `analysis/geo` or `analysis/geo2` on 4.0.1 (INFO read 2026-11-16) |
| **[live platform]** | The form appears in server-emitted DDL of `propria/platform` on the same 4.0.1 server (INFO read this pass) |
| **[S8 probe]** | Read-only probe run by the S8 specialist on 4.0.1 (`S8-SURREAL-MESSAGE-INDEX-ADVICE.md:44-53`) |
| **[docs via S8]** | The docs pages S8 read on 2026-11-16 (URLs at `S8-…md:55`). I did not re-fetch them this pass |
| **[untested]** | Not seen live and not probed; on the §11 verification list |

### New live reads this pass (all [observed])

**`analysis/geo` and `analysis/geo2` are not equal copies:**

| | geo | geo2 |
|---|---|---|
| Tables | 84 | 36 |
| Functions | 336 | 200 |
| `export` schema generation | 14 | 13 |
| `export.canonical` (→ `geo_source`) | yes | no |
| `visited.canonical` and `canonical_d` (→ verbatim `geo_visit` and `geo_visit_d`) | yes | no |
| `visited.recorded_out` | yes | no |

- **The shared counts are equal:** trip 6,375; track 6,545; position 67,196; location 4,317; review_flag 3; place 643. The orchestrator's read adds visited 7,236, track_point 39,974, person 1, export 1 and lived_at 6.
- **So geo looks like geo2's graph plus links into the verbatim `geo_*` rows.** No document records who made that copy.
- **The code splits.** `server/geo/__init__.py:75` defaults settings to `geo`; `:82` defaults graph reads to `geo2`. Every `vestigia/db/graph/*.surql` file says `USE NS analysis DB geo2`.

**Live `export` is geo-specific and SCHEMAFULL, with required fields:** `bytes`, `file_names`, `first_start`, `last_end`, `format`, `loaded_at`, `loader`, `point_count`, `segment_count`, `subject`, plus optional `person` and `device`. An SMS XML or a ChatGPT zip cannot be stored there without the geo owner changing that DDL (decision D5).

**Live `person` has one field (`name string`) and one row (`person:katrina_kinzel`).** The geo loader writes it.

**The `evidence` namespace does not exist.** `INFO FOR NS` on it returns "The namespace 'evidence' does not exist".

**Databases per namespace:**
- `propria`: `index`, `main`, `platform`.
- `analysis`: `geo`, `geo2`, `main`. Both `main` databases are empty and nothing in the repo names them, which suggests SurrealDB created them as defaults [inferred].

**Forms live in `propria/platform`, from `platform_store.surql` as the server prints it:**
- `READONLY`;
- `DEFINE EVENT … WHEN $event = 'UPDATE' AND $before.state … THEN { THROW '…' }`;
- `ASSERT $this.state = …` and `$value.exists()`;
- `VALUE conversation.container`;
- `COMPUTED <~(package FIELD owner)`;
- `REFERENCE ON DELETE CASCADE|REJECT`;
- `FULLTEXT ANALYZER platform_text BM25(1.2,0.75)`;
- `DEFINE ANALYZER platform_text TOKENIZERS BLANK,CLASS,PUNCT FILTERS LOWERCASE, ASCII, SNOWBALL(ENGLISH)`;
- `IN` stored as `INSIDE`;
- `option<x>` stored as `none | x`;
- and `VALUE crypto::sha256(<string> $this.payload)` on `proposal.payload_fingerprint`, a working-step hash (C1).

**A live current-plus-revision precedent exists in geo2:**
- `verified_place` (`current_revision int`, `created_at`);
- `verified_place_revision` (`place record<verified_place>`, `revision int`, `payload object FLEXIBLE`, `created_at`), with `UNIQUE (place, revision)`.

`item_revision` below copies that shape.

**`propria/index` holds `chunk`, `chunk_file` and `chunk_text`, with analyzer `chunk_en`.** I did not read the vector index definition, so no dimension is assumed here.

### Inputs read

- The brief files 00, 01 and 02, the draft, and COVERAGE.md (top, §2, §3, §6, §8, §9, §11c, §12, the open questions and the proposals).
- From the handoff: `Graph_Semantics.md`, `Behavior_Worked_Example.md`, `Implementation_Checklist.md`, `foundation/Intermediate_Record_Model.md`, `contracts/analysis_contracts.py`, `foundation/contracts/models.py` and `relationship.schema.json`.
- `RELATIONSHIPS.md`, `IDENTITY.md`, `VOCABULARY.md`, `S8-SURREAL-MESSAGE-INDEX-ADVICE.md`, `docs/OWNER-RULES.md` and tonight's notes.
- The memory notes on device holders, placeholders, hashing and immutability.
- The geo plan `2026-11-13-one-geo-database.md` and LOG.md lines 3850-3919.
- The skills: surreal-graph-adviser and `references/handoff.md`; surreal-graph-modeling; surrealql-performance (keys, indexing, computed fields); surrealdb-vector; surreal-specialist `graph-geo-rag.md`.

### Contradictions with the brief or the draft (reported, not worked around)

1. **The draft builds in `analysis/geo` "where the graph already is".** The plan (`one-geo-database.md:18`) and all graph DDL say geo2 is the survivor, but geo carries extra canonical links and functions. Neither is "the survivor" by evidence alone (§8).
2. **The draft reuses `export` and `person` for every file and every person.** Both are geo-shaped live tables with required geo fields (above).
3. **`propria/platform.created_work` is a live table with a FULLTEXT index.** R2 needs one home for created works; see D10.
4. **A recorded owner ruling of 2026-11-05 favours separate databases.** The deployments skill (`graph-geo-rag.md:27`) records: "Record links and RELATE work only inside one database; across databases in a namespace, join in the query (owner, 2026-11-05: that is fine, keep geo in its own database)."
   - That is older than 21:56 ("all sitting in the same home"), so I treat the newer ruling as governing.
   - 21:56 could still be read as "same namespace", so it stays a lettered choice (D1).

---

## 1. The graph model

### The rule used to choose a form (mine)

| Form | Use when | Here |
|---|---|---|
| Field on the row | A value of this record | Times, bodies, verbatim attributes |
| Embedded object or array | Owned by one row, no identity of its own, never the target of a traversal | MMS `addr` entries; the `time_bound` and `source_anchor` objects; `association_candidate.members` |
| Record link (`REFERENCE`) | Many-to-one, fixed at write time, no meaning of its own to review; the reverse walk comes from `COMPUTED <~` or an index | `message.thread`, `message.sender`, raw → `message`, item → anchor sources, `item_revision.item` |
| Relation table | Its meaning can be proposed, reviewed, rejected or revised; or it carries a period or basis; or it is traversed both ways as a fact | `identifies`, `holder_of`, `said_by`, `describes`, `participated_in`, `occurred_before`, `evidence_relation`, `same_message`, `lane_mismatch`, the 15 predicates |
| Record (node), not an edge | The contract is n-ary: it has a list of members, observations or compared events | `behavior_annotation`, `association_candidate`, `event_reconciliation` |

**Test applied to every contract field:** a `RevisionRef` that is part of the item's own authored content stays an array of record links on the item (pinned with its revision). A link that the schema lists as a predicate, or that the handoff says must carry its own basis and review, is a relation table.

### Diagram (one database `analysis/<home>`; `reference/case` on the left)

```
REFERENCE/case (authority)             ANALYSIS home (copies carry ref_rev; same IDs)
 person ◄─identifies─ identifier        person ◄─identifies─ identifier ◄─sender/counterpart─ message
 person ─holder_of─► device             person ─holder_of─► device ◄─device─ message, thread, source_file
 behavior_definition[code,ver]          behavior_definition ◄─definition─ behavior_annotation
 draft_work ◄─work─ draft_revision      draft_revision ─expresses─► strategy
 parse_key, issue_definition

SOURCES        source_file[sha] ◄─file── sms_backup_sms|mms|call [device,record_sha] ──message──► message[device,match_key] ──thread──► thread
               source_file ◄─same sha─► export (geo, live) ◄─recorded─ person
               chat_turn[platform,account,conv,node] (anchored turns only)
               source_provenance[subject,aspect,rev] ──projects──► source_file / thread / message fields
GEO (as is)    person ─visited─► location ; visited ─followed_by─► visited ; person ─trip─► location ; position ; track_point
MESSAGING      message ─same_message─► message (other side, reviewed)
KNOWLEDGE      claim | recollection | interpretation  ─said_by─► person|identifier ; ─mentions─► person|identifier|location|place
               claim | recollection ─describes─► event ◄─participated_in─ person|identifier ; event ─occurred_before─► event
               event ─same_event_as─► event (applied, projection of event_reconciliation)
               message|call|chat_turn|source_file|visited|position|claim|… ─evidence_relation─► claim|event|recollection|condition|interpretation
               item ─supports|contradicts_candidate|repeats|elaborates|narrows|broadens|competes_with|replaces|forks_from|
                      depends_on|reopens|expresses|assesses|records_decision_about|corrects─► item
               every item ──item──◄ item_revision[item,rev]
REVIEW         review_decision[target,field,decided_at] (locked) ; review (locked)
TIMELINE       timeline_entry[subject,lane,basis] (believed|literal) ─lane_mismatch─► timeline_entry | visited | position
               timeline_entry ─location/place link─► location | place (geo)
PLATFORM (not analysis) msg_index[device,record_sha], msg_occurrence[file,record_sha], msg_index_pass, msg_supersession (S8)
```

### Node tables in the analysis home

| Table | What one row is | Authority |
|---|---|---|
| `person`, `identifier`, `device`, `behavior_definition`, `issue_definition`, `draft_work`, `draft_revision` | Copies of reference rows | `reference/case` |
| `source_file` | One original file (SMS XML, zip, PDF, decoded MMS attachment, sidecar, Timeline JSON); id = the file's initial sha256 | Analysis |
| `sms_backup_sms`, `sms_backup_mms`, `sms_backup_call` (later one per platform element, generated from the format registry) | One distinct record, byte for byte, from one device, in a chosen thread, every attribute | Analysis |
| `chat_turn` | One native AI-chat node that anchors a kept item | Analysis (copied from the parse output) |
| `source_provenance` | One decided or proposed fact about a source (holder, device, discovered_at, timezone, sender, thread association, …) | Analysis |
| `thread`, `message`, `call` | Normalized, one per side, rebuildable from raw plus provenance plus identity | Projection |
| `claim`, `recollection`, `event`, `issue`, `interest`, `lead`, `question`, `interpretation`, `theory`, `condition`, `assessment`, `strategy`, `decision`, `task`, `report` | Approved knowledge, foundation forms | Analysis |
| `behavior_observation`, `behavior_annotation`, `association_candidate`, `pattern_hypothesis`, `conversation_analysis_packet`, `event_reconciliation`, `evidence_assessment`, `issue_analysis`, `investigation_gap`, `change_impact` | Extension forms | Analysis |
| `item_revision` | One state of one knowledge item or reviewed edge | Analysis |
| `review_decision`, `review` | Matt's decisions; check records (locked) | Analysis |
| `timeline_entry` | One believed or literal location entry for one person | Projection of approved items |
| Geo tables, unchanged (`export`, `visited`, `position`, `track_point`, `location`, `place`, …) | Geo data | Geo loaders |

### Edges (IN → OUT, cardinality, properties, why an edge)

| Edge | IN → OUT | Cardinality | Properties | Why an edge, not a link or field |
|---|---|---|---|---|
| `identifies` | identifier → person | An identifier maps to at most one person at a time; history is kept | `valid_from`, `valid_to`, `basis`, `state` (`confirmed`, `from_contacts`), `ref_rev` | Has a period and a basis; changes; traversed both ways |
| `holder_of` | person → device | Many over time | `valid_from`, `valid_to`, `basis`, `decision`, `ref_rev` | Device holder decides first versus third party (2026-10-03); set once per device and correctable |
| `same_message` | message → message (other side or other form) | 0..1 per pair | `method`, `method_version`, `basis{}`, `state` (`proposed`, `confirmed`, `rejected`), `decision` | S8 Q3: two rows, never merged; Matt decides |
| `said_by` | claim \| recollection \| interpretation \| behavior_observation → person \| identifier | At least 1 | `speaker_role`, `basis`, `status`, `decision` | "unresolved speaker identity remains reviewable" (Graph_Semantics:36) |
| `mentions` | knowledge item → person \| identifier \| location \| place | Many | `anchor` (span), `status` | Query (d) and change impact walk it in reverse |
| `describes` | claim \| recollection → event | Many to many | `basis`, `status`, `decision` | "Candidate semantic link with basis; does not assert the event happened" (Graph_Semantics:37); the contract's `event.account_refs` |
| `participated_in` | person \| identifier → event | Many | `role`, `basis`, `status` | Contract `participants` are strings; they are resolved to reviewed edges |
| `occurred_before` | event → event | Many | `basis` (`stated`, `from_times`), `status` | An ordering claim with its own basis |
| `same_event_as` | event → event | Many | `reconciliation` (record link), `applied_at` | **A projection of an applied `event_reconciliation`**, kept for traversal; the record is the authority |
| `evidence_relation` | message \| call \| chat_turn \| source_file \| visited \| position \| claim \| recollection \| event → claim \| event \| recollection \| condition \| interpretation \| assessment | Many; one per (in, out, evaluated_question) | `evaluated_question`, `stance`, `rationale`, `limitations`, `independence`, `origin_chain`, `target_rev`, `locator`, `review_state`, `knowledge_as_of`, `discovered_horizon`, `rev` | The contract says reified; a relation row is a record with its own ID, so it is the reified record and the traversable edge in one row. Its revisions go to `item_revision` |
| 15 predicates (§3e) | Per predicate | Many; one per (in, out) | `subject_rev`, `object_rev`, `basis[]`, `reason`, `status` (`proposed`, `reviewed`, `rejected`), `created_at`, `decision` | `relationship.schema.json`, one table per predicate; names are the graph labels ("proper graph labels", owner 2026-11-15) |
| `lane_mismatch` | timeline_entry → timeline_entry \| visited \| position | Many | `basis`, `review_state`, `decision` | Reviewed; never a finding on its own |

**Not edges, with the reason:**

| Relationship | Form | Reason |
|---|---|---|
| sender, recipients, counterpart | Record links on `message` | Many-to-one; reviewed through provenance, not the link; at message volume an edge row per message adds nothing (the S8 reasoning) |
| raw → `message`; occurrence → index | Record links | S8 Q2 |
| `behavior_annotation` → observations | Array links on the annotation | n-ary (`observation_refs` has at least one entry) |
| Association members | Embedded `{record, role}` plus a derived `member_refs` link array | n-ary with roles |

---

## 2. Record IDs

**Rule:** an ID holds only values the source wrote, or values minted once. It never holds something Matt can correct or that can be unknown (a UTC conversion, a resolved date, a holder).

**One named exception:** `identifier` is keyed on a normalized value (E.164 phone, lowercase email), so that the same number from any file is one row. A change to the normalization rule therefore re-keys identifiers, by crosswalk, as for a device reassignment.

**Limit of anchor IDs:** they match an **exact** span only.
- An overlapping or shifted span becomes a new item plus a `replaces` proposal for Matt.
- `ordinal`, sorted by proposition text, depends on model output.
- Check I07 (no duplicate identities after reprocessing) rests on this. How many `replaces` proposals a model change produces is unknown until one real conversation is re-extracted twice.

| Table | ID | Source-derived or minted | Range scan it gives | Re-extraction or reload lands on the same ID because |
|---|---|---|---|---|
| `person` | `person:matt_salem`, `person:katrina_kinzel` | Minted once in reference | — | Reference key, copied |
| `identifier` | `identifier:['phone','+18103535467']`, `['email','…']`, `['account','chatgpt','user-iVsF…']`, `['device_line', device:[…]]` | Source value, normalized (E.164 or lowercase) | All of one kind | Same normalized value from any file |
| `device` | `device:['phone','8103535467']` (the casevault device-folder number, approved at P1); `device:['account_export','facebook','<account id>']` | Source plus P1 | All of one kind | S8 §D: approved before indexing |
| `source_file` | `source_file:⟨sha256⟩` | The original file's initial hash (allowed) | — | Same bytes give the same row; the occurrences are in Unity. **Unverified premise:** S8 reads `file_sha1` from Unity and B2 reports sha1. Which initial hash the catalog actually holds for every file is on the §11 list, and the `export` join (geo keys on sha256) depends on the answer |
| `sms_backup_sms`, `_mms`, `_call` | `[device, record_sha256]`, e.g. `sms_backup_sms:[device:['phone','8103535467'], 'ab12…']` | Source bytes, under Matt's 02:11 exception | One device's records | Same key as S8 `msg_index`; byte-identical copies in later backups add nothing |
| `chat_turn` | `[platform, account, conversation_id, node_id]` | Native IDs | One conversation | A later export repeating the conversation hits the same turn (not keyed by export sha) |
| `thread` | `[device, platform, native_thread_id]` | Source | One device's threads | Native thread id |
| `message`, `call` | `[device, match_key]`; `match_key` = platform \| sorted parties as written \| sender as written \| **native time as written, full precision** \| body sha256 \| rank among identical prefixes in source order | Source values only | One device's messages in key order (time ranges use the index `(device, occurred_at)`) | Same rule as S8 Q2, except the key uses native time, not UTC truncated to the second (so a timezone fix never re-keys, and same-second messages keep their milliseconds). The rank keeps identical "ok" messages in the same minute apart (G2) |
| `source_provenance` | `[subject, aspect, rev]` | Minted rev | Every fact about one subject: `source_provenance:[$s, NONE]..=[$s, ..]` [S8 probe form] | Re-proposals add a rev |
| Knowledge from a single anchor (`claim`, `recollection`, `interpretation`, `behavior_observation`, …) | `[anchor_source, cp_start, cp_end, ordinal]`, e.g. `claim:[chat_turn:['chatgpt', 'user-iVsF…', '<conv>', '<node>'], 120, 188, 1]` | Source anchor as first extracted | Every item from one turn or message: change impact is a range scan | The same span from a new model or run gives the same ID. `ordinal` separates two items from one identical span, sorted by proposition text |
| Knowledge with no single anchor (`event`, `theory`, `strategy`, `assessment`, `decision`, `task`, the six artifacts, `pattern_hypothesis`, `association_candidate`, `behavior_annotation`) | `rand::ulid()` style, minted once | Minted | Creation order | Identity comes from reconciliation; re-extraction links to the existing event and never mints a duplicate (I07) |
| `item_revision` | `[item, rev]` | Minted rev | One item's history | Rev +1 only when the content changed |
| `review_decision` | `[target, field, decided_at]` | Minted | Every decision on one target and field, in time order | A target that is a would-be anchor ID can be decided before the item exists (noise decisions) |
| `timeline_entry` | `[subject, lane, basis]` | Derived from the basis record | One person, one lane | Dates are fields, so resolving a relative date never re-keys, and reviewed `lane_mismatch` edges survive |
| `evidence_relation` | `[in, out, evaluated_question]` | Deterministic | — | Idempotent re-projection |
| The 15 predicates, `describes`, `said_by`, … | `[in, out]` (plus `role` where it applies) | Deterministic | — | Same |
| `behavior_definition` | `[code, version]` | Minted in reference | All versions of a code | — |

**Costs of these IDs:**
- **A file reassigned to another device** re-keys that file's raw rows and messages. The job runs with an old-to-new crosswalk and repoints the edges. Precedent: geo step C re-keyed 6,545 tracks with a crosswalk and 0 dangling references (`one-geo-database.md:119`).
- **An extraction span that Matt corrects** keeps the item's ID. The corrected span is a value, and the projector recognises the corrected span as an alias (§6).

---

## 3. Proposed DDL (core)

Every statement below is a proposal. A tag on a line means that form was seen live; an untagged line is [untested]. Nothing here was parse-checked: the devbox `surreal` binary is 1.2.0 (draft, line 6), and no throwaway 4.0.1 instance may be started. Field order follows Matt's rule: identifiers, then start and end together, then address parts together.

### 3a. Shared types (used in every database that needs them)

```surql
-- DEFINE TYPE with an object literal [live geo: DEFINE TYPE provenance AS { file: string, sha256: none | string }]
DEFINE TYPE time_bound AS {
  start: none | datetime, end: none | datetime,
  precision: 'exact' | 'day' | 'month' | 'year' | 'season' | 'range' | 'relative' | 'unknown',
  text: none | string,                 -- the words as said: "the morning after the hearing"
  relative_anchor: none | record,      -- [untested: record inside a DEFINE TYPE]
  relative_offset: none | string,
  tz_name: none | string, tz_offset_min: none | int, tz_source: none | string,
  basis: none | string
} COMMENT 'One stated or resolved time. Unknown stays NONE; never ingest time';
DEFINE TYPE source_anchor AS {
  source: record,                      -- chat_turn | message | call | source_file (a document) [untested inside TYPE]
  generation: none | string,           -- the parse generation whose canonical text the span was measured in
  cp_start: none | int, cp_end: none | int,   -- Unicode code-point range (models.py:37)
  exact_text: none | string,
  locator: none | string               -- page / JSON pointer / XML element position where code points do not apply
};
DEFINE TYPE postal_address AS { street: none | string, city: none | string, region: none | string, postal_code: none | string, country: none | string };
DEFINE TYPE item_provenance AS {
  origin: 'human_account' | 'document_extraction' | 'ai_proposal' | 'human_analysis' | 'deterministic_check',
  author: string,                      -- 'matt' | extractor id
  run: none | string, recipe_version: none | string, model: none | string,
  brain: none | object                 -- Brain fact/candidate/document/chunk/indexer_run ids, pack_version, confidence, validFrom, recordedAt
};
```

### 3b. Reference home (`reference/case`, proposal)

```surql
DEFINE TABLE person TYPE NORMAL SCHEMAFULL COMMENT 'A real person in the case; id is the full-name key (person:katrina_kinzel kept from geo). Reference data: revised, never deleted' PERMISSIONS NONE;  -- [live geo form]
DEFINE FIELD name        ON person TYPE string COMMENT 'Full name, e.g. Katrina Kinzel';      -- [live geo: same field]
DEFINE FIELD role        ON person TYPE none | string COMMENT 'e.g. plaintiff, defendant, child, witness';
DEFINE FIELD ref_rev     ON person TYPE int DEFAULT 1;
DEFINE FIELD changed_at  ON person TYPE datetime VALUE time::now();
DEFINE FIELD changed_by  ON person TYPE none | string COMMENT 'Optional so geo''s existing row and its loader stay valid';
DEFINE FIELD retired     ON person TYPE bool DEFAULT false;

DEFINE TABLE identifier TYPE NORMAL SCHEMAFULL COMMENT 'One way to reach or name someone. An unknown number is just this row (Matt 19:41 "or you just use the number"); no placeholder person' PERMISSIONS NONE;
DEFINE FIELD kind       ON identifier TYPE 'phone' | 'email' | 'account' | 'handle' | 'short_code' | 'device_line' | 'ai_assistant';
DEFINE FIELD value      ON identifier TYPE string;
DEFINE FIELD platform   ON identifier TYPE none | string;
DEFINE FIELD created_by ON identifier TYPE 'registry_import' | 'contacts_file' | 'message_projection' | 'matt';
DEFINE FIELD first_seen ON identifier TYPE none | string COMMENT 'source_file sha where first seen';
DEFINE FIELD ref_rev    ON identifier TYPE int DEFAULT 1;

DEFINE TABLE identifies TYPE RELATION IN identifier OUT person ENFORCED SCHEMAFULL PERMISSIONS NONE;   -- [live geo: RELATION … ENFORCED]
DEFINE FIELD valid_from ON identifies TYPE none | datetime;
DEFINE FIELD valid_to   ON identifies TYPE none | datetime;
DEFINE FIELD state      ON identifies TYPE 'confirmed' | 'from_contacts' | 'proposed';
DEFINE FIELD basis      ON identifies TYPE string;
DEFINE FIELD source     ON identifies TYPE none | record COMMENT 'parse_key row or review_decision';
DEFINE FIELD ref_rev    ON identifies TYPE int DEFAULT 1;
DEFINE INDEX identifies_person ON identifies FIELDS out, valid_from;   -- [live geo: index on relation in/out]

DEFINE TABLE device TYPE NORMAL SCHEMAFULL COMMENT 'A phone, computer or account export that records messages; id from the casevault device folder, approved at P1' PERMISSIONS NONE;
DEFINE FIELD kind    ON device TYPE 'phone' | 'computer' | 'account_export';
DEFINE FIELD native_key ON device TYPE string;
DEFINE FIELD line    ON device TYPE none | record<identifier> COMMENT 'The device''s own number; sender of its sent messages';
DEFINE FIELD model   ON device TYPE none | string;
DEFINE FIELD ref_rev ON device TYPE int DEFAULT 1;

DEFINE TABLE holder_of TYPE RELATION IN person OUT device ENFORCED SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD valid_from ON holder_of TYPE none | datetime;
DEFINE FIELD valid_to   ON holder_of TYPE none | datetime;
DEFINE FIELD basis      ON holder_of TYPE string;
DEFINE FIELD decision   ON holder_of TYPE none | record;     -- the P1 review_decision
DEFINE FIELD ref_rev    ON holder_of TYPE int DEFAULT 1;

DEFINE TABLE behavior_definition TYPE NORMAL SCHEMAFULL COMMENT 'Versioned data (Graph_Semantics:74); id = [code, version]; a new version is a new row' PERMISSIONS NONE;
DEFINE FIELD kind               ON behavior_definition TYPE 'descriptive_category' | 'broader_hypothesis';
DEFINE FIELD name               ON behavior_definition TYPE string;
DEFINE FIELD description        ON behavior_definition TYPE string;
DEFINE FIELD inclusion_criteria ON behavior_definition TYPE array<string>;
DEFINE FIELD exclusion_criteria ON behavior_definition TYPE array<string>;
DEFINE FIELD examples           ON behavior_definition TYPE array<string>;
DEFINE FIELD scope              ON behavior_definition TYPE string;
DEFINE FIELD evaluation_notes   ON behavior_definition TYPE array<string>;
DEFINE FIELD status             ON behavior_definition TYPE 'draft' | 'approved' | 'retired';
DEFINE FIELD approved_at        ON behavior_definition TYPE none | datetime;
DEFINE FIELD ref_rev            ON behavior_definition TYPE int DEFAULT 1;

DEFINE TABLE parse_key TYPE NORMAL SCHEMAFULL COMMENT 'A resource file used to parse or extract (contacts, device map); own home, never a package member (owner 2026-11-16 11:22); id = file initial sha256' PERMISSIONS NONE;
DEFINE FIELD kind ON parse_key TYPE string;  DEFINE FIELD b2_key ON parse_key TYPE string;  DEFINE FIELD b2_version_id ON parse_key TYPE string;
DEFINE FIELD entries ON parse_key TYPE array<object> FLEXIBLE COMMENT 'Every entry, every field, as read';

-- Created works (R2). Names kept from the contract and VOCABULARY ("draft_work and draft_revision (kept)")
DEFINE TABLE draft_work TYPE NORMAL SCHEMAFULL COMMENT 'A created work for the legal side; never removed (Matt 19:58); id = the live item_id' PERMISSIONS NONE;
DEFINE FIELD title ON draft_work TYPE string;  DEFINE FIELD purpose ON draft_work TYPE string;  DEFINE FIELD audience ON draft_work TYPE string;
DEFINE FIELD work_kind ON draft_work TYPE string;  DEFINE FIELD branch_names ON draft_work TYPE array<string>;
DEFINE FIELD recovered_from ON draft_work TYPE array<source_anchor>;
DEFINE TABLE draft_revision TYPE NORMAL SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD work   ON draft_revision TYPE record<draft_work> REFERENCE ON DELETE REJECT;      -- [live platform: REFERENCE ON DELETE REJECT]
DEFINE FIELD branch ON draft_revision TYPE string;
DEFINE FIELD parent_draft_revisions ON draft_revision TYPE array<record<draft_revision>>;
DEFINE FIELD content ON draft_revision TYPE string;
DEFINE FIELD status  ON draft_revision TYPE 'rough' | 'working' | 'reviewed' | 'approved_for_scope' | 'abandoned' | 'issued';
DEFINE FIELD strategy_basis ON draft_revision TYPE array<record>;  DEFINE FIELD approval_refs ON draft_revision TYPE array<record>;
DEFINE FIELD recovered_from ON draft_revision TYPE array<source_anchor>;
DEFINE ANALYZER case_text TOKENIZERS BLANK,CLASS,PUNCT FILTERS LOWERCASE, ASCII, SNOWBALL(ENGLISH);   -- [live platform: same analyzer body]
DEFINE INDEX draft_revision_content ON draft_revision FIELDS content FULLTEXT ANALYZER case_text BM25(1.2,0.75);   -- [live platform form]
-- content_sha256 from models.py:178 is NOT defined: decision D4 (C1)

DEFINE TABLE reference_revision TYPE NORMAL SCHEMAFULL COMMENT 'Every earlier state of a reference row; id = [record, ref_rev]; same shape as live verified_place_revision' PERMISSIONS NONE;  -- [live geo2 pattern]
DEFINE FIELD row ON reference_revision TYPE record;  DEFINE FIELD ref_rev ON reference_revision TYPE int;
DEFINE FIELD payload ON reference_revision TYPE object FLEXIBLE;  DEFINE FIELD recorded_at ON reference_revision TYPE datetime DEFAULT time::now();
```

### 3c. Copies in the analysis home

- **Same DDL as 3b for:** `person`, `identifier`, `identifies`, `device`, `holder_of`, `behavior_definition`, `draft_work`, `draft_revision` (and `issue_definition` when it exists).
- **Each copy adds:**
  ```surql
  DEFINE FIELD ref_rev   ON <t> TYPE int ASSERT $before = NONE OR $value >= $before;   -- [untested: $before inside a field ASSERT]
  DEFINE FIELD copied_at ON <t> TYPE datetime VALUE time::now();
  ```
- **No `ref_hash`:** C1.
- **Geo's live `person` is the same table:** same ID and the same `name` field. Every added field is optional or has a default, so the existing `person:katrina_kinzel` row stays valid. The geo loader stops writing it (D9).
- **Name collisions checked** against the 84 `analysis/geo` tables (geo_info_out.txt and tonight's INFO):
  - The only new names that exist in geo are `person`, which is shared on purpose, and none other.
  - `source_file`, `item_revision`, `timeline_entry`, `lane_mismatch`, `claim`, `event`, `message`, `thread`, `call`, `review_decision`, `review` and the rest are not in geo.
  - Geo's `review_flag`, `rule`, `report_def`, `report_run` and `report_section` are different tables, and this design does not reuse their names.
  - The geo type `provenance` is why the table is `source_provenance`.
  - `report` is new and distinct from geo's `report_run`.

### 3d. Sources and messaging (analysis home)

```surql
DEFINE TABLE source_file TYPE NORMAL SCHEMAFULL COMMENT 'One original file adopted into a container; id = its initial sha256 (the only hash before evidence). Geo export rows share this id' PERMISSIONS NONE;
-- Optional on purpose: the live chatgpt package shows catalog=null, b2=null (tonight's notes §2), and her Timeline file
-- has no container or package yet (OWNER-RULES: geo is a "holding spot"). Missing values are shown, never invented.
DEFINE FIELD container_id   ON source_file TYPE none | string;   -- Container Studio ids (other database: plain strings)
DEFINE FIELD package_id     ON source_file TYPE none | string;
DEFINE FIELD catalog_key    ON source_file TYPE none | string;   -- Unity casevault.index.files
DEFINE FIELD b2_bucket      ON source_file TYPE none | string;
DEFINE FIELD b2_key         ON source_file TYPE none | string;
DEFINE FIELD b2_version_id  ON source_file TYPE none | string;
DEFINE FIELD file_name      ON source_file TYPE string;
DEFINE FIELD format         ON source_file TYPE string COMMENT 'format id from the one format and schema registry';
DEFINE FIELD mime           ON source_file TYPE none | string;
DEFINE FIELD size_bytes     ON source_file TYPE int;
DEFINE FIELD fs_created_at  ON source_file TYPE none | datetime;
DEFINE FIELD fs_modified_at ON source_file TYPE none | datetime;
DEFINE FIELD fs_accessed_at ON source_file TYPE none | datetime;
DEFINE FIELD embedded       ON source_file TYPE object FLEXIBLE COMMENT 'Typed keys per format from the registry: XML root attributes (count, backup_set, backup_date), PDF info and XMP, EXIF, archive member list';  -- [live geo: object FLEXIBLE]
DEFINE FIELD embedded_extra ON source_file TYPE object FLEXIBLE COMMENT 'Anything the registry does not name yet; reported for registry update';
DEFINE FIELD parent_file    ON source_file TYPE none | record<source_file> REFERENCE ON DELETE REJECT;
DEFINE FIELD parent_relation ON source_file TYPE none | 'mms_part' | 'sidecar' | 'archive_member';
-- P1 decided values (projected from source_provenance; history stays there)
DEFINE FIELD device         ON source_file TYPE none | record<device>;
DEFINE FIELD source_party   ON source_file TYPE none | 'first_party' | 'third_party' COMMENT 'From the device holder only, never from a run (owner 2026-10-03)';
DEFINE FIELD platform       ON source_file TYPE none | string;
DEFINE FIELD account        ON source_file TYPE none | record<identifier>;
DEFINE FIELD device_timezone ON source_file TYPE none | string COMMENT 'IANA name';
DEFINE FIELD tz_source      ON source_file TYPE none | string;
DEFINE FIELD acquired_at    ON source_file TYPE none | datetime;
DEFINE FIELD discovered_at  ON source_file TYPE none | datetime COMMENT 'Matt-approved at P1; NONE = unknown, never ingest time';
DEFINE FIELD superseded_by  ON source_file TYPE none | record<source_file> COMMENT 'S8 supersession: the row stays (Matt 16:29)';

-- One table per (format, element), generated from the registry: same ID scheme and link fields on every platform ("same shape", Matt 19:43)
DEFINE TABLE sms_backup_sms TYPE NORMAL SCHEMAFULL COMMENT 'One distinct <sms> record of one device in a thread Matt chose; every attribute verbatim; id = [device, record_sha256] (same key as platform msg_index)' PERMISSIONS NONE;
DEFINE FIELD device         ON sms_backup_sms TYPE record<device>;
DEFINE FIELD record_sha256  ON sms_backup_sms TYPE string COMMENT 'Matt 02:11 exception: record byte hash for backup supersession';
DEFINE FIELD package_id     ON sms_backup_sms TYPE string;
DEFINE FIELD generation     ON sms_backup_sms TYPE string;
DEFINE FIELD kept_in        ON sms_backup_sms TYPE array<object> COMMENT '[{file: record<source_file>, positions: [string]}] for files still kept; full history = platform msg_occurrence';
DEFINE FIELD multiplicity   ON sms_backup_sms TYPE int DEFAULT 1 COMMENT 'Byte-identical repeats inside one file (G2: nothing collapses silently)';
-- every SMS Backup & Restore attribute as written (strings; no conversion: D-136 "Don't modify the messages and the timestamps")
DEFINE FIELD address ON sms_backup_sms TYPE none | string;   DEFINE FIELD date ON sms_backup_sms TYPE none | string;
DEFINE FIELD date_sent ON sms_backup_sms TYPE none | string; DEFINE FIELD type ON sms_backup_sms TYPE none | string;
DEFINE FIELD body ON sms_backup_sms TYPE none | string;      DEFINE FIELD read ON sms_backup_sms TYPE none | string;
DEFINE FIELD seen ON sms_backup_sms TYPE none | string;      DEFINE FIELD status ON sms_backup_sms TYPE none | string;
DEFINE FIELD thread_id ON sms_backup_sms TYPE none | string; DEFINE FIELD subject ON sms_backup_sms TYPE none | string;
DEFINE FIELD protocol ON sms_backup_sms TYPE none | string;  DEFINE FIELD toa ON sms_backup_sms TYPE none | string;
DEFINE FIELD sc_toa ON sms_backup_sms TYPE none | string;    DEFINE FIELD service_center ON sms_backup_sms TYPE none | string;
DEFINE FIELD locked ON sms_backup_sms TYPE none | string;    DEFINE FIELD error_code ON sms_backup_sms TYPE none | string;
DEFINE FIELD sub_id ON sms_backup_sms TYPE none | string;    DEFINE FIELD readable_date ON sms_backup_sms TYPE none | string;
DEFINE FIELD contact_name ON sms_backup_sms TYPE none | string;
-- (date_sent, seen, locked, error_code are [inferred] from the format, not from a census; the S2 census sets the real list)
DEFINE FIELD extra   ON sms_backup_sms TYPE object FLEXIBLE COMMENT 'Every attribute the registry does not name yet, verbatim';
DEFINE FIELD message ON sms_backup_sms TYPE none | record<message> REFERENCE ON DELETE REJECT;
DEFINE INDEX sms_backup_sms_message ON sms_backup_sms FIELDS message;
-- sms_backup_mms: same link fields; attributes (date, date_sent, msg_box, read, seen, locked, thread_id, sub, sub_cs, ct_t, ct_l, m_id, m_size,
--   m_type, tr_id, rr, read_status, d_rpt, pri, exp, v, resp_st, resp_txt, retr_st, retr_txt, st, text_only, sim_slot, readable_date, contact_name, address)
--   as typed strings + extra; parts and addresses embedded:
DEFINE FIELD parts ON sms_backup_mms TYPE array<object> COMMENT '{seq, ct, name, chset, cd, fn, cid, cl, ctt_s, ctt_t, text, file: record<source_file> (decoded bytes in attachments/), extra}';
DEFINE FIELD addrs ON sms_backup_mms TYPE array<object> COMMENT '{address, type, charset, extra}';
-- sms_backup_call: number, duration, date, type, presentation, subscription_id, post_dial_digits, features, is_read, geocoded_location,
--   phone_account_*, readable_date, contact_name + extra; link field `call` instead of `message`.

DEFINE TABLE chat_turn TYPE NORMAL SCHEMAFULL COMMENT 'One native AI-chat node that anchors a kept item; id = [platform, account, conversation_id, node_id]' PERMISSIONS NONE;
DEFINE FIELD files ON chat_turn TYPE array<record<source_file>> COMMENT 'Every export holding this turn';
DEFINE FIELD conversation_title ON chat_turn TYPE none | string;
DEFINE FIELD role ON chat_turn TYPE 'user' | 'assistant' | 'system' | 'tool';
DEFINE FIELD said_at ON chat_turn TYPE none | datetime;
DEFINE FIELD text ON chat_turn TYPE none | string;
DEFINE FIELD node ON chat_turn TYPE object FLEXIBLE COMMENT 'The mapping node verbatim: author, metadata, content parts, parent, children';

DEFINE TABLE source_provenance TYPE NORMAL SCHEMAFULL COMMENT 'Matt 19:38 "a provenance table": decided or proposed facts about a source, projected into source_file, thread and message; id = [subject, aspect, rev]; ordinary data, not locked' PERMISSIONS NONE;
DEFINE FIELD subject ON source_provenance TYPE record;              -- [live geo: TYPE record on review_flag.about]
DEFINE FIELD aspect  ON source_provenance TYPE 'device' | 'device_holder' | 'source_party' | 'discovered_at' | 'device_timezone' | 'platform'
                                                | 'account' | 'acquired_at' | 'acquisition_method' | 'thread_counterparts' | 'message_sender'
                                                | 'message_recipients' | 'message_thread';
DEFINE FIELD value   ON source_provenance TYPE any;
DEFINE FIELD basis   ON source_provenance TYPE string;
DEFINE FIELD proposed_by ON source_provenance TYPE string;          -- extractor id, 'p1_proposal', 'matt'
DEFINE FIELD state   ON source_provenance TYPE 'proposed' | 'decided';
DEFINE FIELD decision ON source_provenance TYPE none | record<review_decision>;
DEFINE FIELD recorded_at ON source_provenance TYPE datetime DEFAULT time::now();   -- [live geo: DEFAULT time::now()]

DEFINE TABLE thread TYPE NORMAL SCHEMAFULL COMMENT 'One conversation thread on one device, chosen by Matt in the SBV preview; id = [device, platform, native_thread_id]' PERMISSIONS NONE;
DEFINE FIELD device       ON thread TYPE record<device>;
DEFINE FIELD platform     ON thread TYPE string;
DEFINE FIELD counterparts ON thread TYPE array<record<identifier>>;
DEFINE FIELD is_group     ON thread TYPE bool;
DEFINE FIELD selection    ON thread TYPE record<review_decision> COMMENT 'Matt''s thread choice';

DEFINE TABLE message TYPE NORMAL SCHEMAFULL COMMENT 'One message per side (device); id = [device, match_key]; rebuildable from raw + provenance + identity' PERMISSIONS NONE;
DEFINE FIELD device        ON message TYPE record<device>;
DEFINE FIELD thread        ON message TYPE record<thread> REFERENCE ON DELETE REJECT;
DEFINE FIELD platform      ON message TYPE string;
DEFINE FIELD kind          ON message TYPE 'sms' | 'mms' | 'chat' | 'email' | 'other';
DEFINE FIELD occurred_at   ON message TYPE none | datetime COMMENT 'UTC';
DEFINE FIELD occurred_native ON message TYPE none | string COMMENT 'The time exactly as the source wrote it';
DEFINE FIELD tz_offset_min ON message TYPE none | int;          -- [live geo: start_offset_min precedent]
DEFINE FIELD tz_source     ON message TYPE none | string;
DEFINE FIELD discovered_at ON message TYPE none | datetime;
DEFINE FIELD direction     ON message TYPE 'sent' | 'received' COMMENT 'From the source type field, relative to the device';
DEFINE FIELD source_party  ON message TYPE 'first_party' | 'third_party' COMMENT 'From device -> holder only (C3)';
DEFINE FIELD sender        ON message TYPE record<identifier>;
DEFINE FIELD recipients    ON message TYPE array<record<identifier>>;
DEFINE FIELD counterpart   ON message TYPE none | record<identifier> COMMENT 'The other party in a one-to-one thread';
DEFINE FIELD body          ON message TYPE none | string;
DEFINE FIELD attachments   ON message TYPE array<record<source_file>>;
DEFINE FIELD copies        ON message TYPE int DEFAULT 1;
DEFINE FIELD raw_records   ON message COMPUTED <~(sms_backup_sms FIELD message);   -- [live platform: COMPUTED <~(t FIELD f)]; one per raw table
DEFINE INDEX message_device_time      ON message FIELDS device, occurred_at;
DEFINE INDEX message_thread_time      ON message FIELDS thread, occurred_at;
DEFINE INDEX message_counterpart_time ON message FIELDS counterpart, occurred_at;
DEFINE INDEX message_sender_time      ON message FIELDS sender, occurred_at;
DEFINE INDEX message_discovered       ON message FIELDS discovered_at;
DEFINE INDEX message_body ON message FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75);   -- [live platform form]
-- call: same identity and link shape; fields occurred_at, duration_s, call_type (verbatim), direction, counterpart, source_party.

DEFINE TABLE same_message TYPE RELATION IN message OUT message ENFORCED SCHEMAFULL COMMENT 'Same communication from the other side (or another form); proposal until Matt decides; in = lower id' PERMISSIONS NONE;
DEFINE FIELD method ON same_message TYPE string;  DEFINE FIELD method_version ON same_message TYPE string;
DEFINE FIELD basis  ON same_message TYPE object FLEXIBLE;
DEFINE FIELD state  ON same_message TYPE 'proposed' | 'confirmed' | 'rejected' DEFAULT 'proposed';
DEFINE FIELD decision ON same_message TYPE none | record<review_decision>;
DEFINE INDEX same_message_pair ON same_message FIELDS in, out UNIQUE;    -- [live geo: recorded_unique (in, out) UNIQUE]
```

**Platform side (S8's tables, changed where they cross databases):**
- `msg_index [device, record_sha256]`, `msg_occurrence [source_file sha, record_sha256]`, `msg_index_pass` and `msg_supersession` stay in `propria/platform`, owned by package processing. Default of D12.
- **What changes from S8:** `msg_index.device` and `msg_index.message` were `REFERENCE` links to `msg_device` and `conv_message`. Those now live in other databases (reference and analysis), where a link cannot point (§8).
  - In platform, both become **plain key values**: the device ID value and the analysis `message` ID value, with no `REFERENCE` and no `<~` reverse field.
  - The `msg_occurrence.index_row` link stays, because both tables are in platform.
- **The raw tables above use the same key.** So "every backup that held this message" is a point lookup in platform with the key the analysis row already has.
- **S8's `conv_message` and `msg_device` become this `message` and the reference `device`** (S8 D1-A, re-key not yet live).
- **When a raw row is created.** The test is "the record is in a thread Matt has chosen, and no raw row exists for its key", not "the record is new to the index". So a thread chosen later is filled from records already indexed (Matt 16:34: partners marked relevant are picked automatically next round), by re-reading only those records from the kept file.

### 3e. Approved knowledge

**Shared fields on every knowledge node table**, in reading order (shown once; DDL generated from the contracts):

```surql
-- identifiers
DEFINE FIELD container_id ON claim TYPE none | string;      DEFINE FIELD package_id ON claim TYPE none | string;
DEFINE FIELD anchors      ON claim TYPE array<source_anchor>;
DEFINE FIELD anchor_sources ON claim TYPE array<record> REFERENCE ON DELETE REJECT
  COMMENT 'anchors[*].source as links: change impact and "what cites this message" walk these in reverse';   -- [untested: REFERENCE on array<record>]
-- times
DEFINE FIELD occurred_stated ON claim TYPE time_bound COMMENT 'As said; never rewritten by a resolution';
DEFINE FIELD occurred        ON claim TYPE time_bound COMMENT 'Current best (resolution writes a new revision)';
DEFINE FIELD said_at         ON claim TYPE none | datetime COMMENT 'Statement time';
DEFINE FIELD discovered_at   ON claim TYPE none | datetime;
DEFINE FIELD recorded_at     ON claim TYPE datetime DEFAULT time::now();
DEFINE FIELD rev             ON claim TYPE int;
-- states (kept apart: C6)
DEFINE FIELD review_state   ON claim TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected' COMMENT 'analysis_contracts.py:59 enum; Q26b open';
DEFINE FIELD relevance      ON claim TYPE 'relevant' | 'irrelevant' | 'unmarked' DEFAULT 'unmarked';
DEFINE FIELD kept           ON claim TYPE none | record<review_decision> COMMENT 'Matt''s P3 keep ("I decide what''s noise"); its own decision, not a state';
DEFINE FIELD stage          ON claim TYPE 'context' | 'analysis';
DEFINE FIELD sensitivity    ON claim TYPE 'case_sensitive' | 'restricted_analysis';
DEFINE FIELD uncertainties  ON claim TYPE array<string>;
DEFINE FIELD provenance     ON claim TYPE item_provenance;
DEFINE FIELD knowledge_as_of ON claim TYPE none | datetime COMMENT 'TemporalBindings.knowledge_snapshot_ref as a system time';
DEFINE FIELD unresolved_time ON claim TYPE array<string> COMMENT 'TemporalBindings.unresolved';
```

**`claim` payload** (contract `assertion`, `models.py:57-60`):

```surql
DEFINE TABLE claim TYPE NORMAL SCHEMAFULL COMMENT 'One attributed statement as it was made (not whether it is true); observation, allegation, admission and denial are statement_kind values; id = [anchor_source, cp_start, cp_end, ordinal]' PERMISSIONS NONE;
DEFINE FIELD statement_kind    ON claim TYPE 'assertion' | 'observation' | 'allegation' | 'admission' | 'denial';
DEFINE FIELD kind_label        ON claim TYPE 'claim' | 'ai_context' | 'needs_testimony';
DEFINE FIELD quote             ON claim TYPE string;
DEFINE FIELD proposition       ON claim TYPE string;
DEFINE FIELD stance            ON claim TYPE 'affirmed' | 'denied' | 'qualified' | 'uncertain';
DEFINE FIELD hedge             ON claim TYPE none | string COMMENT '"I think / I remember / perhaps" survive (check 3)';
DEFINE FIELD knowledge_basis   ON claim TYPE 'firsthand' | 'reported' | 'inferred' | 'unknown';
DEFINE FIELD factual_status    ON claim TYPE 'unassessed' | 'disputed' | 'supported_with_limits' | 'unresolved' DEFAULT 'unassessed';
DEFINE FIELD attribution_note  ON claim TYPE string;
DEFINE FIELD place             ON claim TYPE none | object COMMENT '{name, address: postal_address, location: record<location>, place: record<place>}';
DEFINE INDEX claim_occurred   ON claim FIELDS occurred.start;      -- [untested: index on a nested field]
DEFINE INDEX claim_discovered ON claim FIELDS discovered_at;
DEFINE INDEX claim_anchor_src ON claim FIELDS anchor_sources;      -- [untested: index over array elements]
DEFINE INDEX claim_quote ON claim FIELDS quote FULLTEXT ANALYZER case_text BM25(1.2,0.75);
```

**History table for every knowledge item and reviewed edge:**

```surql
DEFINE TABLE item_revision TYPE NORMAL SCHEMAFULL COMMENT 'One state of one item; id = [item, rev]; same shape as live verified_place_revision; ordinary data (not locked). A report pin stops deletes only; in-place edits are prevented by projector convention (only superseded_at is ever set on an old rev)' PERMISSIONS NONE;
DEFINE FIELD item          ON item_revision TYPE record;
DEFINE FIELD item_table    ON item_revision TYPE string;
DEFINE FIELD rev           ON item_revision TYPE int;
DEFINE FIELD payload       ON item_revision TYPE object FLEXIBLE COMMENT 'The full node content at this rev';   -- [live geo2 pattern]
DEFINE FIELD recorded_at   ON item_revision TYPE datetime DEFAULT time::now();
DEFINE FIELD superseded_at ON item_revision TYPE none | datetime COMMENT 'Set when rev+1 is written';
DEFINE FIELD cause         ON item_revision TYPE 'extraction' | 'correction' | 'reprojection' | 'reconciliation' | 'review';
DEFINE FIELD decision      ON item_revision TYPE none | record<review_decision>;
DEFINE INDEX item_revision_unique ON item_revision FIELDS item, rev UNIQUE;        -- [live geo2: verified_place_revision_unique]
DEFINE INDEX item_revision_asof   ON item_revision FIELDS item_table, recorded_at;
```

**Other knowledge payloads, written the same way.** Field names are the contracts' own; a `RevisionRef` list becomes `array<record>` with `REFERENCE ON DELETE REJECT` [untested on arrays].

| Table | Payload fields (contract) |
|---|---|
| `recollection` | `account`, `knowledge_basis`, `recorded_memory_uncertainty`, `prompt_context`, `later_influence[]`, plus Intermediate_Layer_Proposal:416 `original_words`, `memory_basis`, `certainty_as_expressed`, `prompt_or_question`, `subsequent_information_exposure`, and `subject_kind` ('event' or 'own_experience'; D8) |
| `event` | `description`, `disputed_attributes[]`, `resolution_state` ('candidate', 'reviewed_identity', 'unresolved'), `chronology` ('proposed' or 'committed'; Matt 2026-11-11) |
| `issue` | `question`, `scope`, `relevance_basis`, `unresolved_points[]`, `definition` (link to `issue_definition`) |
| `interest` | `detail`, `why_noticed`, `possible_significance[]`, `revisit_triggers[]` |
| `lead` | `question`, `target_information`, `likely_source`, `acquisition_route`, `closing_criterion`, `state` |
| `question` | `question`, `reason`, `target[]`, `answer_state` |
| `interpretation` | `reading`, `inferential_step`, `assumptions[]`, `alternative_readings[]`, `function` ('interpretation', 'concern', 'reflection', 'investigative_idea', 'open_question'; O05) |
| `theory` | `theory_kind`, `proposition`, `assumptions[]`, `support[]`, `contrary[]`, `disconfirmation_tests[]`, `lifecycle` |
| `condition` | `predicate`, `state`, `basis[]`, `evaluation_reason`, `evaluated_at` (datetime), `recheck_trigger`, `valid_from`, `valid_to` (applicability) |
| `assessment` | `assessment_kind`, `target`, `conclusion`, `basis[]`, `reasoning`, `counterconsiderations[]`, `consequence`, `mitigation`, `as_of` |
| `strategy` | `objective`, `proposed_actions[]`, `condition_expression` (embedded tree), `condition_refs[]` (leaves as links, for reverse walks), `assessment_refs[]`, `lifecycle`, `viability`, `selection`, `authorization`, `authorization_refs[]`, `alternatives[]` |
| `decision` | `decision_kind`, `actor`, `target`, `scope`, `reason`, `effective_at`, `permission_limits[]`, `explicitness` |
| `task` | `action`, `prerequisites[]`, `authorization_ref`, `state`, `completion_evidence[]` |
| `report` | `title`, `audience`, `question`, `as_of`, `included_revisions[]` (links to `item_revision`, REFERENCE REJECT), `findings[]`, `limits[]`, `review_refs[]`, `discovered_horizon`, `issued_as` (link to `draft_revision` status 'issued') |
| `behavior_observation` | `account_statement_refs[]` (at least 1), `actor_refs[]`, `recipient_refs[]`, `described_conduct`, `knowledge_basis`, `context_span_refs[]`, `event_candidate_refs[]`, `observed_outcome_refs[]`, `missing_context[]` |
| `behavior_annotation` | `observation_refs[]` (at least 1), `definition` (link to the `behavior_definition:[code, version]` copy; pins the version), `classification`, `matched_criteria[]`, `unmet_or_unknown_criteria[]`, `rationale`, `alternative_readings[]` (at least 1) |
| `association_candidate` | `members[{record, role}]` (at least 2), `member_refs[]`, `relation`, `proposed_connection`, `temporal_evaluation`, `alternatives[]`, `unresolved_tests[]`, `motive_status` |
| `pattern_hypothesis` | `definition`, `proposition`, `episode_refs[]`, `evidence_relation_refs[]`, `counterexample_refs[]`, `coverage_receipt{}`, `comparison_population`, `selection_method`, `alternative_explanations[]`, `disconfirmation_tests[]`, `evaluation` |
| `conversation_analysis_packet` | `processing{}` (ProcessingIdentity), `conversation`, `context_span_refs[]`, `extracted_record_refs[]` (pinned `item_revision`s), `proposed_link_refs[]`, `retained_prior_review_refs[]`, `coverage{}`, `errors[]`, `unresolved_questions[]`, `outcome` |
| `event_reconciliation` | `candidate`, `compared_event_refs[]`, `match_evidence_refs[]`, `conflict_evidence_refs[]`, `proposed_resolution`, `selected_event_refs[]`, `rationale`, `application_decision` |
| `evidence_assessment` | `proposition`, `evidence_relation_refs[]`, `assessment`, `reasoning`, `alternative_explanations[]`, `missing_information[]`, `next_question_refs[]` |
| `issue_analysis` | `issue`, `proposition_refs[]`, `assessment_refs[]`, `adverse_material_refs[]`, `gap_refs[]`, `legal_research_refs[]`, `scope`, `conclusion`, `limits[]` |
| `investigation_gap` | `question`, `target_refs[]`, `why_it_matters`, `needed_information`, `custodian_refs[]`, `proposed_acquisition_route`, `discriminating_outcomes[]`, `task`, `closure_evidence_refs[]`, `status` |
| `change_impact` | `triggering_revision_refs[]`, `affected[{target, dependency_path[], reason, proposed_action}]`, `state`, `disposition_refs[]` |

**All 31 contract forms mapped:**

| # | Contract | Form here |
|---|---|---|
| T01 | source_account | **Existing source rows:** `chat_turn`, `message`, `call` or `source_file` plus a locator. No new table. The 153 live rows become `chat_turn` copies |
| T02 | assertion | Own table `claim` (VOCABULARY's term; qualified forms are `statement_kind`) |
| T03 | recollection | Own table |
| T04 | event_candidate | Own table `event` |
| T05 | issue | Own table (plus reference `issue_definition` for the catalogue) |
| T06, T07, T08 | interest, lead, question | **Three own tables.** Their required fields differ, which is the handoff's own reason for separate forms |
| T09–T15 | interpretation, theory, condition, assessment, strategy, decision, task | Own tables |
| T16, T17 | draft_work, draft_revision | **Reference tables**, copied into analysis |
| T18 | review | Own table `review` (locked, a record of an action) |
| T19 | report | Own table `report` (pins `item_revision`) |
| T20 | correction | **Rows of `review_decision`** (`action = 'correct'`; one row per changed field, grouped by `correction_group`) |
| T21 | evidence_relation | **Relation table**, the reified record itself |
| Ext. | behavior_observation, behavior_annotation, association_candidate, pattern_hypothesis | Own tables |
| A1–A6 | conversation_analysis_packet, event_reconciliation, evidence_assessment, issue_analysis, investigation_gap, change_impact | Own tables |

**Tally:** 20 foundation forms + 11 extension forms = 31. That is 28 own tables (2 of them in reference), 1 relation table and 2 mapped onto existing rows (T01 and T20).

### 3f. Edges

```surql
DEFINE TABLE said_by TYPE RELATION IN claim | recollection | interpretation | behavior_observation OUT person | identifier ENFORCED SCHEMAFULL PERMISSIONS NONE;  -- [live geo: union IN list]
DEFINE FIELD speaker_role ON said_by TYPE string;  DEFINE FIELD basis ON said_by TYPE string;
DEFINE FIELD status ON said_by TYPE 'proposed' | 'reviewed' | 'rejected';  DEFINE FIELD decision ON said_by TYPE none | record<review_decision>;
DEFINE INDEX said_by_pair ON said_by FIELDS in, out UNIQUE;
-- mentions, describes, participated_in, occurred_before: same pattern, endpoints as in §1.
DEFINE TABLE same_event_as TYPE RELATION IN event OUT event ENFORCED SCHEMAFULL COMMENT 'Projection of an applied event_reconciliation' PERMISSIONS NONE;
DEFINE FIELD reconciliation ON same_event_as TYPE record<event_reconciliation> REFERENCE ON DELETE REJECT;

DEFINE TABLE evidence_relation TYPE RELATION
  IN message | call | chat_turn | source_file | visited | position | claim | recollection | event
  OUT claim | event | recollection | condition | interpretation | assessment ENFORCED SCHEMAFULL
  COMMENT 'Reified evidentiary link (analysis_contracts.py:106); one row per (in, out, evaluated_question); revisions in item_revision' PERMISSIONS NONE;  -- [live geo: a relation's IN may be a relation table (flagged IN visited|trip|track)]
DEFINE FIELD evaluated_question ON evidence_relation TYPE 'statement_was_made' | 'event_occurred' | 'identity' | 'interpretation' | 'impact' | 'condition';
DEFINE FIELD stance       ON evidence_relation TYPE 'supports' | 'challenges' | 'qualifies' | 'context_for' | 'repeats' | 'insufficient_to_assess';
DEFINE FIELD rationale    ON evidence_relation TYPE string;
DEFINE FIELD limitations  ON evidence_relation TYPE array<string>;
DEFINE FIELD independence ON evidence_relation TYPE 'independent_basis_identified' | 'dependent' | 'unknown' DEFAULT 'unknown';
DEFINE FIELD origin_chain ON evidence_relation TYPE array<record>;
DEFINE FIELD locator      ON evidence_relation TYPE none | source_anchor;
DEFINE FIELD target_rev   ON evidence_relation TYPE int COMMENT 'Pinned revision of out';
DEFINE FIELD rev          ON evidence_relation TYPE int;
DEFINE FIELD review_state ON evidence_relation TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected';
DEFINE FIELD knowledge_as_of    ON evidence_relation TYPE none | datetime;
DEFINE FIELD discovered_horizon ON evidence_relation TYPE none | datetime;
DEFINE INDEX evidence_relation_key ON evidence_relation FIELDS in, out, evaluated_question UNIQUE;
DEFINE EVENT no_self_evidence ON evidence_relation WHEN $event = 'CREATE' AND $after.in = $after.out
  THEN { THROW 'An item cannot serve as its own evidentiary support' };    -- [live platform: EVENT … THROW form]
```

**The 15 `relationship.schema.json` predicates, one relation table each.** All have the same fields: `subject_rev int`, `object_rev int`, `basis array<record>`, `reason string`, `status 'proposed'|'reviewed'|'rejected'`, `created_at datetime DEFAULT time::now()`, `decision`, and `UNIQUE (in, out)`.

| Predicate | IN → OUT (proposal) | Note |
|---|---|---|
| `supports` | assessment \| theory \| interpretation \| condition → theory \| strategy \| assessment \| condition | **Deliberation items only.** Source-to-proposition support is always `evidence_relation` (Graph_Semantics:38) |
| `contradicts_candidate` | claim \| recollection \| event \| theory \| interpretation → same set | A candidate, never a finding (Input_Decisions:26) |
| `repeats` | claim \| recollection → claim \| recollection | Never support |
| `elaborates`, `narrows`, `broadens` | knowledge item → same table | Narrative evolution as version comparison (C03) |
| `competes_with` | theory \| strategy → theory \| strategy | |
| `replaces` | any item → any item | Also the re-extraction alias proposal (§6) |
| `forks_from` | draft_revision \| strategy \| theory → same | |
| `depends_on` | any analysis item → any item | The change-impact walk |
| `reopens` | decision \| lead \| question → any item | |
| `expresses` | draft_revision → strategy \| theory | |
| `assesses` | assessment → any item | |
| `records_decision_about` | decision → strategy \| draft_revision \| theory \| task | |
| `corrects` | claim \| recollection → claim \| recollection | A later statement correcting an earlier one; Matt's own corrections are `review_decision` |

### 3g. Review (locked: records of decisions and actions)

```surql
DEFINE TABLE review_decision TYPE NORMAL SCHEMAFULL COMMENT 'Matt''s decision on one field of one target; id = [target, field, decided_at]; locked (audit trail)' PERMISSIONS NONE;
DEFINE FIELD target      ON review_decision TYPE record;          -- may name an item that does not exist yet (a noise decision)
DEFINE FIELD field       ON review_decision TYPE string;          -- '*', 'relevance', 'said_by', 'occurred', 'span', 'sender', 'thread_selected', …
DEFINE FIELD action      ON review_decision TYPE 'keep' | 'noise' | 'tick' | 'correct' | 'reject' | 'approve' | 'select' | 'apply';
DEFINE FIELD value       ON review_decision TYPE any;
DEFINE FIELD previous_value ON review_decision TYPE any;
DEFINE FIELD anchor      ON review_decision TYPE none | source_anchor COMMENT 'Package, generation, conversation, native turn, code-point span: what re-extraction matches on';
DEFINE FIELD basis       ON review_decision TYPE array<record>;
DEFINE FIELD reason      ON review_decision TYPE none | string;
DEFINE FIELD scope       ON review_decision TYPE none | string;
DEFINE FIELD correction_group ON review_decision TYPE none | string;
DEFINE FIELD surface     ON review_decision TYPE 'P1' | 'P2' | 'P3' | 'sbv_preview' | 'association_check' | 'workbench';
DEFINE FIELD request_key ON review_decision TYPE string COMMENT 'Idempotency: one UI action, one row';
DEFINE FIELD decided_by  ON review_decision TYPE string ASSERT $value = 'matt';       -- [live platform: ASSERT $value = 'matt']
DEFINE FIELD decided_at  ON review_decision TYPE datetime DEFAULT time::now() READONLY;   -- [live platform: READONLY]
DEFINE INDEX review_decision_request ON review_decision FIELDS request_key UNIQUE;
DEFINE EVENT review_decision_locked ON review_decision WHEN $event = 'UPDATE' OR $event = 'DELETE'
  THEN { THROW 'review_decision is an audit trail' };                                    -- [live platform form]
-- review (T18): target, review_kind, checks[{check, result, reason}], remaining_issues[]; same lock.
```

**Purging live test rows against the lock.** The global rule says test data is purged after a live run, and a THROW on DELETE blocks that. Two ways out:
- **(a, default)** Every test write carries `request_key` with a `test:` prefix, and the lock's WHEN clause exempts those rows: `… AND NOT string::starts_with($before.request_key, 'test:')` [untested]. Real decisions can never take that prefix, because the UI mints their keys.
- **(b)** The purge removes the event, deletes the test rows and re-defines the event in one transaction. That removal is visible in `INFO FOR TABLE`.

### 3h. Timeline and the geo linkage

```surql
DEFINE TABLE timeline_entry TYPE NORMAL SCHEMAFULL COMMENT 'One place on a location lane for one person: believed (what Katrina Kinzel told Matt) or literal (her phone, calls, records; his own records). The GPS lane is visited/position, never copied. id = [subject, lane, basis]; rebuilt by UPSERT' PERMISSIONS NONE;
DEFINE FIELD subject       ON timeline_entry TYPE record<person>;
DEFINE FIELD lane          ON timeline_entry TYPE 'believed' | 'literal';
DEFINE FIELD basis         ON timeline_entry TYPE record<claim | message | call | behavior_observation | recollection | source_file>;
DEFINE FIELD start         ON timeline_entry TYPE none | datetime;
DEFINE FIELD end           ON timeline_entry TYPE none | datetime;
DEFINE FIELD when          ON timeline_entry TYPE time_bound COMMENT 'Precision, original words, relative anchor';
DEFINE FIELD discovered_at ON timeline_entry TYPE none | datetime;
DEFINE FIELD place_name    ON timeline_entry TYPE none | string;
DEFINE FIELD address       ON timeline_entry TYPE none | postal_address;
DEFINE FIELD point         ON timeline_entry TYPE none | geometry<point> COMMENT '[lng, lat]';     -- [live geo: geometry<point>]
DEFINE FIELD location      ON timeline_entry TYPE none | record<location>;   -- geo node: same spot comparison
DEFINE FIELD place         ON timeline_entry TYPE none | record<place>;
DEFINE FIELD review_state  ON timeline_entry TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected';
DEFINE FIELD chronology    ON timeline_entry TYPE 'proposed' | 'committed' DEFAULT 'proposed';
DEFINE INDEX timeline_subject_start ON timeline_entry FIELDS subject, start;
DEFINE INDEX timeline_point ON timeline_entry FIELDS point SPATIAL;                  -- [live geo: SPATIAL index]

DEFINE TABLE lane_mismatch TYPE RELATION IN timeline_entry OUT timeline_entry | visited | position ENFORCED SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD basis ON lane_mismatch TYPE string;
DEFINE FIELD review_state ON lane_mismatch TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected';
DEFINE FIELD decision ON lane_mismatch TYPE none | record<review_decision>;
DEFINE INDEX lane_mismatch_pair ON lane_mismatch FIELDS in, out UNIQUE;
```

**Geo linkage, with nothing in geo changed except D9 and D5:**
- `visited.in` is `record<person>` [live geo], so the reference copy of `person` is the node GPS hangs from.
- `export:⟨sha⟩` and `source_file:⟨sha⟩` share the ID value, so `type::record('source_file', record::id($export))` joins them.
- Matt's own GPS, once found, loads as one more `export` with `person = person:matt_salem`. Geo step E already allows several exports and people.
- `evidence_relation` and `lane_mismatch` may point at `visited` and `position` rows.
- `timeline_entry.location` and `place` point at geo's `location` and `place` nodes, so "same spot" is an ID comparison.

### 3i. Vectors

- **No HNSW index is proposed yet.** The platform embedder is being redone and its model is not chosen (OWNER-RULES "Stores"), and I did not read a live vector DDL.
- **When the model is chosen,** add a side table `item_vector:[item, model]` with `embedding array<float>` and `HNSW DIMENSION <model's>` (form per the surrealdb-vector skill).
- **Messages already have vectors** in `propria/index` for discovery. Analysis search over messages is full-text plus the existing index, scoped by membership.

---

## 4. Traversal queries

Every query below is [untested] on 4.0.1. Run `EXPLAIN` before relying on any of them; the performance skill says "Verify, don't assume". Window sizes are parameters, because choosing them belongs to the analysis functions.

**(a) All accounts of one event, incompatible ones included.** Uses graph pointers on the event and the `said_by` edges; no index is needed.

```surql
LET $e = event:⟨01J…⟩;
SELECT id, description, occurred, occurred_stated, resolution_state,
  $e<-describes[WHERE status != 'rejected'].{
      account: in.{ id, statement_kind, quote, proposition, stance, hedge, knowledge_basis, said_at, discovered_at, anchors },
      speaker: in->said_by[WHERE status != 'rejected']->?,
      conflicts: in->contradicts_candidate->?,
      basis, status } AS accounts,
  $e<-participated_in.{ who: in, role, status } AS participants,
  $e->same_event_as->event AS applied_same_event,
  (SELECT id, proposed_resolution, rationale FROM event_reconciliation
     WHERE candidate = $e OR compared_event_refs CONTAINS $e) AS reconciliations
FROM $e;
```

**(b) Matt Salem and Katrina Kinzel, every platform, in time order.** Uses `identifies_person`, then `message_counterpart_time`.

```surql
LET $k_ids = (SELECT VALUE in FROM identifies WHERE out = person:katrina_kinzel AND state != 'proposed');
LET $m_ids = (SELECT VALUE in FROM identifies WHERE out = person:matt_salem AND state != 'proposed');
LET $m_dev = (SELECT VALUE out FROM holder_of WHERE in = person:matt_salem);
LET $k_dev = (SELECT VALUE out FROM holder_of WHERE in = person:katrina_kinzel);
SELECT id, occurred_at, tz_offset_min, platform, device, source_party, direction, sender, body, thread
FROM message
WHERE ((counterpart INSIDE $k_ids AND device INSIDE $m_dev) OR (counterpart INSIDE $m_ids AND device INSIDE $k_dev))
  AND occurred_at >= $from AND occurred_at < $to
ORDER BY occurred_at;
```

- **Both sides appear.** Her phone's rows are `third_party`, and `same_message` pairs show where the two sides match.
- **A number that changed hands** needs the `identifies` validity window. Add `AND occurred_at` between that identifier's `valid_from` and `valid_to`, per identifier.
- **If `EXPLAIN` shows no union of index scans** for `INSIDE`, run one query per identifier and merge them in time order.
- **Group threads** are found through `thread.counterparts CONTAINSANY $k_ids`, within a time window.

**(c) The three lanes for one week, with the mismatches.** Uses `timeline_subject_start` and geo's live `visited_start (in, start)`.

```surql
LET $believed_literal = (SELECT id, lane, start, end, when, place_name, address, location, basis FROM timeline_entry
   WHERE subject = person:katrina_kinzel AND start >= $from AND start < $to ORDER BY start);
LET $gps = (SELECT id, start, end, out AS location, place_name, google_address, point FROM visited
   WHERE in = person:katrina_kinzel AND start >= $from AND start < $to ORDER BY start);
LET $mismatch = (SELECT in, out, basis, review_state FROM lane_mismatch
   WHERE in INSIDE $believed_literal.id AND review_state != 'rejected');
-- undated entries that may belong to this week (relative or unknown dates): listed separately, never placed silently
LET $undated = (SELECT id, lane, when FROM timeline_entry WHERE subject = person:katrina_kinzel AND start = NONE);
RETURN { believed_literal: $believed_literal, gps: $gps, mismatches: $mismatch, undated: $undated };
```

Run the same query for `person:matt_salem` and put both on one axis on screen. For a person with no `visited` rows (no GPS loaded yet), the GPS lane is empty and says so.

**(d) Candidate messages for one AI-chat claim.** Uses `message_counterpart_time`, plus full text as a second filter.

```surql
LET $c = claim:[chat_turn:['chatgpt', 'user-iVsF…', $conv, $node], 120, 188, 1];
LET $who = $c->mentions[WHERE status != 'rejected']->person;
LET $ids = (SELECT VALUE in FROM identifies WHERE out INSIDE $who);
LET $t0 = $c.occurred.start ?? $c.occurred.relative_anchor.occurred_at ?? $c.said_at;
LET $t1 = $c.occurred.end ?? $t0;
SELECT id, occurred_at, direction, sender, body, search::score(1) AS score
FROM message
WHERE counterpart INSIDE $ids AND occurred_at >= $t0 - $before AND occurred_at <= $t1 + $after
  AND body @1@ $terms
ORDER BY occurred_at;
```

- **Before:** "said before the chat" is `occurred_at <= $c.said_at`.
- **Not a finding:** a hit is a candidate for `evidence_relation`, nothing more.

**(e) What was known as of a date.**
- **As-lived:** a `discovered_at` filter. Uses `message_discovered` and `claim_discovered`.
- **What the system held then:** an `item_revision` interval. Uses `item_revision_asof`.

```surql
-- as-lived: what Matt could have known at $horizon (horizon delta = run again with no horizon and compare)
SELECT id, occurred_at, body FROM message WHERE discovered_at != NONE AND discovered_at <= $horizon AND thread = $t ORDER BY occurred_at;
SELECT id, quote, occurred FROM claim WHERE discovered_at != NONE AND discovered_at <= $horizon;
-- "what did the system support as of the earlier knowledge snapshot" (Graph_Semantics:57)
SELECT item, rev, payload FROM item_revision
WHERE item_table = 'claim' AND recorded_at <= $system_time AND (superseded_at = NONE OR superseded_at > $system_time);
```

- **An unknown `discovered_at`** is never treated as known; D7 decides whether such rows are shown flagged or left out.
- **No walk and no snapshot table** is involved.

**(f) An exhibit candidate back to the original bytes and the device holder.** Uses record links and the `holder_of` time filter.

```surql
LET $m = message:[device:['phone','8102689630'], $match_key];
SELECT id, occurred_at, occurred_native, body, source_party,
  raw_records.{ id, record_sha256, multiplicity,
                files: kept_in.{ file: file.{ id, b2_bucket, b2_key, b2_version_id, file_name, size_bytes, discovered_at }, positions } },
  (SELECT in.name AS holder, valid_from, valid_to, basis, decision FROM holder_of
     WHERE out = $parent.device AND (valid_from = NONE OR valid_from <= $parent.occurred_at)
       AND (valid_to = NONE OR valid_to > $parent.occurred_at)) AS holder,
  (SELECT aspect, value, state, decision, recorded_at FROM source_provenance:[$parent.id, NONE]..=[$parent.id, ..]) AS provenance,
  ->same_message[WHERE state = 'confirmed']->message AS other_side
FROM $m;
```

The `source_file` id is the original file's initial sha256, so re-validating the original against B2 needs nothing more.

**(g) What to re-check after a source or identity change.** Uses ID ranges, the `anchor_sources` indexes and bounded `depends_on`.

```surql
-- A source file changed (re-parse, supersession, a P1 correction)
LET $f = source_file:⟨sha⟩;
LET $raw = (SELECT VALUE id FROM sms_backup_sms WHERE kept_in.file CONTAINS $f);   -- add one index per raw table if EXPLAIN scans
LET $msgs = array::distinct((SELECT VALUE message FROM $raw));
LET $cited = array::union(
   (SELECT VALUE id FROM claim WHERE anchor_sources CONTAINSANY $msgs),
   (SELECT VALUE id FROM evidence_relation WHERE in INSIDE $msgs),
   (SELECT VALUE id FROM timeline_entry WHERE basis INSIDE $msgs));      -- likewise behavior_observation, recollection
LET $dep1 = (SELECT VALUE in FROM depends_on WHERE out INSIDE $cited);
LET $dep2 = (SELECT VALUE in FROM depends_on WHERE out INSIDE $dep1);    -- depth bounded at 3 hops
LET $dep3 = (SELECT VALUE in FROM depends_on WHERE out INSIDE $dep2);
RETURN { messages: $msgs, cited: $cited, dependents: array::union($dep1, $dep2, $dep3) };
-- An identifier changed (a number is now named, or a number was wrongly assigned)
LET $i = identifier:['phone', '+18105550123'];
SELECT
  (SELECT VALUE id FROM message WHERE counterpart = $i OR sender = $i) AS messages,    -- the two indexes
  $i<-said_by<-? AS statements, $i<-mentions<-? AS mentioned_in, $i->participated_in->event AS events
FROM ONLY $i;
```

The results feed a `change_impact` row. Deciding what is affected is the impact logic, which is not designed here.

**(h) Affectionate messages against adverse events on the parallel timelines.** A query only; no inference.

```surql
LET $aff = (SELECT VALUE observation_refs FROM behavior_annotation
   WHERE definition = behavior_definition:['affectionate_reassuring', $ver] AND classification = 'candidate_match' AND review_state != 'rejected');
LET $obs = array::distinct(array::flatten($aff));
LET $msgs = array::distinct(array::flatten((SELECT VALUE account_statement_refs FROM $obs)))
              .filter(|$r| record::tb($r) = 'message');
LET $adverse = array::distinct(array::flatten((SELECT VALUE observation_refs FROM behavior_annotation
   WHERE definition INSIDE $adverse_definitions AND classification = 'candidate_match'))).map(|$o| $o.event_candidate_refs).flatten();
SELECT id, occurred_at, body,
  (SELECT id, occurred, description FROM event WHERE id INSIDE $adverse
     AND occurred.start >= $parent.occurred_at - $w AND occurred.start <= $parent.occurred_at + $w) AS adverse_near,
  (SELECT id, lane, start, end, place_name FROM timeline_entry WHERE subject = person:katrina_kinzel
     AND start >= $parent.occurred_at - $w AND start <= $parent.occurred_at + $w) AS lanes_near,
  (SELECT id, start, end, place_name FROM visited WHERE in = person:katrina_kinzel
     AND start >= $parent.occurred_at - $w AND start <= $parent.occurred_at + $w) AS gps_near
FROM $msgs;
```

- **What may be stored:** a result Matt keeps becomes an `association_candidate` with `relation = 'temporal_overlap'` and `motive_status = 'not_assessed'` (Graph_Semantics:76).
- **What stays separate:** counterexamples and non-overlapping episodes are separate rows (I10).

---

## 5. Temporal design

**Clocks, in reading order on every row that has them:**

| Clock | Field | Meaning | Unknown |
|---|---|---|---|
| Occurred (stated) | `occurred_stated: time_bound` | When it happened, as the source said it, with its original words | `start = NONE`, precision `unknown` |
| Occurred (resolved) | `occurred: time_bound` | Current best, after Matt resolves it | Same |
| Statement | `said_at` | When the account was given (an AI-chat turn time, a message time) | NONE |
| Applicability | `valid_from`, `valid_to` | Only on things that hold for a period: `identifies`, `holder_of`, `condition` | NONE = open |
| Discovered | `discovered_at` | When Matt came to know it. Per file at P1; carried to every row from that file; correctable per item | NONE, never ingest time |
| Recorded | `recorded_at` on the node and on `item_revision` | When the system wrote it | Always set |
| Superseded | `item_revision.superseded_at` | When the next revision replaced it | NONE = current |

- **One precision list:** `exact`, `day`, `month`, `year`, `season`, `range`, `relative` and `unknown` (VOCABULARY §2). Note that the contract's `RecordEffectiveInterval` has no `season` or `relative`.
- **Approximate and relative dates (Matt 20:15):**
  1. An AI-chat telling lands with `occurred_stated` = {precision `relative`, `text` = the words, `relative_anchor` = the event or message it is relative to, `relative_offset`}. The same value goes into `occurred`.
  2. A search over messages and call logs proposes an exact date. That search is an analysis function, not designed here.
  3. Matt's approval is a `review_decision` on field `occurred`, whose `basis` is the message that fixes the date.
  4. The projector writes a new revision: `occurred` becomes exact, `occurred_stated` is unchanged, and the old revision stays in `item_revision`. Check I01 holds.
  5. A `timeline_entry` built from that item keeps its ID, because dates are fields.
- **Time zones per device:**
  - `source_file.device_timezone` holds an IANA name, proposed at P1 and decided by Matt, with `tz_source`.
  - Every message stores `occurred_at` in UTC, `occurred_native` as written, and `tz_offset_min` (the offset in effect at that instant, so daylight saving is handled) with `tz_source`. This follows geo's `start_offset_min` [live geo].
  - SMS Backup & Restore `date` is epoch milliseconds, so its UTC value does not depend on the zone.
  - Zoneless formats (HTML, CSV) need the P1 zone before normalization (S8 §D). A zone fixed later changes `occurred_at` and the offset, never the ID.
- **Hindsight is a query filter** on `discovered_at`, run in horizon-delta mode (owner 2026-11-15). There is no walk, no snapshot table and no as-lived copy.

---

## 6. Revisions and corrections

**Mechanism:**
- The node holds the current state. Every change writes `item_revision:[item, rev+1]`, and sets `superseded_at` on the previous revision.
- Matt's decisions live in `review_decision`, keyed by target, which is the anchor-derived ID, and field. That table is locked.
- **The projector:**
  1. Compute the item ID from the anchor.
  2. Copy every field of the incoming payload.
  3. Apply the latest `review_decision` for each field on top, so Matt's value wins over the extractor's.
  4. Write a revision only if the result differs from the current one.
  5. Rebuild the edges that come from the payload (`said_by`, `mentions`, `describes`) by UPSERT on their deterministic IDs, so reviewed status on an edge survives.
  6. Leave the reviewed edges (`evidence_relation`, the 15 predicates) alone: they keep their pinned `target_rev` or `object_rev`. A newer revision of an endpoint makes them stale, which is query (g) and the `change_impact` input.
- **Spans across parse generations:** the anchor records the generation. If a new generation's canonical text differs, the projector finds `exact_text` again. If it cannot, it raises a review item for Matt and never re-keys silently.

**Worked example (AI chat, a Matt correction, then re-extraction).**

| Step | What is written |
|---|---|
| 1. The Brain extracts "she said she was at her mother's" from the turn at code points 120-188; speaker = Matt. Matt keeps it at P3 | `review_decision:[claim:[T,120,188,1], '*', t1]` action `keep`; then `claim:[T,120,188,1]` rev 1, `kept` = that decision, `review_state = 'candidate'` (the tick is not mapped, C6); `item_revision:[…, 1]`; `said_by` → `person:matt_salem` |
| 2. Matt corrects the speaker: he was quoting Katrina | `review_decision:[claim:[T,120,188,1], 'said_by', t2]` action `correct`, value `person:katrina_kinzel`, `anchor` = {package, generation, conversation, node, 120, 188}. The projector writes rev 2 (cause `correction`); `said_by` → `person:katrina_kinzel`; the Matt edge goes to status `rejected` and is kept. The correction is also sent back to the Brain (Brain change 4) |
| 3. A month later a better model re-extracts the same turn, again says "speaker Matt", and Matt keeps it again | Same span, so the same ID. The payload says Matt, the decision says Katrina, so the result is Katrina. That equals rev 2, so nothing is written. If the new model also fixed the hedge, rev 3 has Katrina plus the new hedge |
| 4. Another model quotes more words (100-188) | A different ID `claim:[T,100,188,1]` and a `replaces` proposal to the old one for Matt. If Matt had earlier corrected the span of the old item to 100-188 (`review_decision` field `span`), the projector maps the new extraction onto the old item instead (the alias rule) |
| 5. The chat is exported again in a later zip | `chat_turn` is keyed by native IDs, not by the zip, so T is the same turn and nothing duplicates. The new file is added to `chat_turn.files` |

**Messages, the same idea:**
- A raw record keeps its key `[device, record_sha256]`.
- Matt's association-check decisions (sender, recipients, thread) are `review_decision` rows, and their values land in `source_provenance` as `decided`. Re-projection reapplies them.
- The normalized key is built only from source values, so a correction changes fields, never IDs.

---

## 7. Copies, the evidence freeze, and the Brain → analysis copy

**Reference into analysis (and later into evidence):**
- **The copier** is a Go Temporal Activity on the one engine. It runs after each reference commit and upserts the same IDs with `ref_rev`.
- **Stale writes are refused:** a field ASSERT stops a lower `ref_rev` overwriting a higher one [untested].
- **Drift check:** compare the `(id, ref_rev)` pairs between reference and each copy, and re-copy any difference. No hash is used.
- **Nothing is deleted:** reference rows are retired, never deleted, so copies never need a delete path.
- **Why not events or live queries:** an event cannot write into another database (owner 2026-11-05, deployments skill), and `LIVE SELECT` needs a listener that stays up.
- **Root users bypass `PERMISSIONS`,** and table permissions do not apply to system users. So "only the copier writes copies" holds by convention plus the ASSERT, not as an absolute guard.
- **Unknown identifiers** are created by the message projector in reference first (insert-or-ignore on the deterministic ID), then copied. That makes reference the one authority even for numbers first seen in a message (C4).

**Evidence freeze (the `evidence` namespace does not exist yet):**
- Promotion copies the promoted primary rows (`source_file`, raw records, `message`, `call`, geo rows), and the reference rows they need at their current `ref_rev`, into evidence. The IDs stay the same, so the same queries run there.
- Evidence is where immutability starts (owner: "nothing immutable until evidence"), so evidence tables are locked the same way as `review_decision`.
- If a later promotion needs a newer reference revision of a row already in evidence, the old state is kept in evidence's `reference_revision`, and each exhibit pins `(record, ref_rev)`.
- Exhibit bundles (X01) group the forms of one conversation through the confirmed `same_message` edges. Their design is S13 and out of scope.

**Brain → analysis, per item Matt keeps (field mapping):**

| Brain (E8) | Analysis |
|---|---|
| candidate `payload` (predicate, object, clause, indexerId, extractionEntropy, extractionAgreement) | Typed payload fields of the target table; the verbatim payload goes in `provenance.brain` |
| `docId`, `runId`, `chunkSeq`, packVersion, model, `confidence` | `provenance.brain`, `provenance.run`, `provenance.model` |
| Span ("exact spans" held for review) | `anchors[]`: native turn, generation, code points, exact text. **The ID comes from here, never from the Brain row** |
| `validFrom` | `said_at` for statements. Event time comes from the qualifiers in `occurred_stated`; with none, NONE. `validFrom` is the turn time, not the event time |
| `recordedAt`, `knownAt` | `provenance.brain.recorded_at`, `.known_at`: the Brain's own system times, not `discovered_at` |
| — | `discovered_at`: the source file's P1-approved value, correctable per item (the Brain has no such field, E8) |
| Matt's keep or noise decision | `review_decision` (action `keep` or `noise`). Noise items are not copied, but the decision is stored by anchor, so a re-extraction is not asked again |

---

## 8. One database or several; the cost of moving geo

**Why one database:**
- Record links, `RELATE` and `REFERENCE` work only inside one database (deployments skill; [inferred], since a record ID carries no namespace or database).
- Inside one database, `evidence_relation` from `visited` or `position` to a claim works, `lane_mismatch` can point at a GPS row, and `timeline_entry.location` can point at geo's `location` node.
- With separate databases, all of that becomes strings joined in application code or by `USE` between statements [untested], with no referential integrity.

**Coupling points a move must repoint (observed):**
- The defaults in `server/geo/__init__.py:75` (settings → `geo`) and `:82` (graph → `geo2`). They can be overridden by `PROPRIA_GEO_SURREAL_DATABASE` and `PROPRIA_GEO_GRAPH_DATABASE`, but a Coolify env change needs a redeploy.
- The `USE NS analysis DB geo2` line in each of the 24 `vestigia/db/graph/*.surql` files.
- `ops/build_graph.py` and the loaders.
- The database user `vestigia_geo` (OWNER on geo and geo2, so it must be re-created on the target).
- The 87-read baseline check: the plan's `baseline.sh` and `cmp87.py`, already used for steps A-F.

**Cost:**
- **One export/import**, which the plan already budgets (`one-geo-database.md:69`: "geo2 becomes geo by one export and import").
- **Measured size:** geo2's export before step C was 106,555,253 bytes, 32 tables with data (`:118`). It has grown since: `position` alone is 67,196 rows.
- Repoint the items above, then re-run the 87 reads.
- Doing it now, while the analysis tables are empty, is the cheapest point. Every later move also carries the messages and knowledge.

**The source of the move is not settled:**
- **geo2:** the code reads its graph and the plan names it as the survivor.
- **geo:** it holds the same graph tables with links into the verbatim `geo_*` rows, and 136 more functions.
- **The verbatim rows matter.** Her points' verbatim rows live only in geo's `geo_point` (step E: 0 of 39,974 `track_point` rows have `raw`). Moving geo2 alone would leave verbatim data behind, which breaks R4.
- A read-only fingerprint compare of the 36 shared tables is the next step. It is the plan's own method: the step-B fingerprint over 108,871 rows.

**What needs geo in the same database (so it waits for the geo move under D1-A):**
- the `evidence_relation` IN endpoints `visited` and `position`;
- the `lane_mismatch` OUT endpoints `visited` and `position`;
- `timeline_entry.location` and `.place`;
- `claim.place.location` and `.place`;
- the GPS parts of queries (c) and (h).

Until geo moves, those endpoints stay undefined and the GPS lane is read from the geo database by a second statement. Everything else can be built and loaded first.

**Choices for Matt: D1 in §10.**

---

## 9. Performance at real scale (numbers with sources only)

| Thing | Volume | Source |
|---|---|---|
| Katrina Kinzel's geo | visited 7,236; track_point 39,974; position 67,196; trip 6,375; track 6,545; location 4,317 | Live count, 2026-11-16 |
| Matt's own GPS export | 55 MB against her 13 MB, so likely about 4× her rows [inferred]; the plan warns it is "fragile at four times the size" | `one-geo-database.md:46,73` |
| Messages per device | **Unknown.** At least 23,709 messages on Katrina Kinzel's device (the 2026-10-03 misfiling audit) | memory note `device-holder-decides-the-table` |
| All normalized communications in the retired Superindex | 551,877 `si_comm_events_20260918` rows, about 887k across 9 tables, before thread selection | `2026-11-10-b2-folder-inventory.md:9` (via analyst E10) |
| Backup occurrences (Matt's daily full backups) | Records × backups kept; S8 calls it "millions" [hypothesis]. This sits in platform `msg_occurrence`, not analysis | S8 Q2 |
| AI chats | chatgpt: 4 conversations, 217 messages, 225 records; others unknown | `LIVE-READBACK-20261114.md:16` |
| Server | 4.0.1, surrealkv, mem_limit 14g, 4 GiB block cache | `surreal-analysis.yaml` (analyst E1) |

**Notes:**
- **One physical order per table.** `message` is ordered by `[device, match_key]`; time order per device, per thread and per counterpart comes from composite indexes.
- **Verify the `INSIDE` lists in (b) and (d) with `EXPLAIN`.** If the planner does not union index scans, loop per identifier.
- **Full-text index write cost:** bulk-load first, then `REBUILD INDEX` (indexing reference).
- **Do not filter on `COMPUTED` fields.** They are evaluated on read; `raw_records` and geo's `start_et` are for display.
- **`kept_in` arrays stay small,** because superseded files leave them. The full occurrence history stays in platform.
- **Keep traversals bounded:** depth 3 for `depends_on`. No unbounded recursion.
- **Read-heavy lists of current items use node indexes, never `item_revision`.** As-of reads go through `item_revision_asof`.
- **Nothing here is measured.** Every timing awaits `EXPLAIN` and one real device's worth of messages (§11).

---

## 10. Corrections, verdicts and decisions

### Named checks

**C1 — Hash fields outside the evidence process.** Rule: the only hash before evidence is the original file's initial hash (owner 2026-10-02, "That's for everything"), with Matt's 02:11 exception for message record byte hashes for supersession.

| Hash | Verdict |
|---|---|
| Draft `ref_hash` | **Remove.** A working-step hash; drift is checked with `ref_rev` |
| Draft `quote_sha` in the anchor | **Remove.** The anchor carries `exact_text`; the source file's initial sha256 plus the B2 version satisfies check I16 |
| Draft `raw_sha256` on `message_raw` | **Keep, under the 02:11 exception**, as `record_sha256` in the ID. It is now the same key as S8 `msg_index`, so no separate field duplicates it |
| Draft `item_key` = sha256(anchor…) | **Remove.** The anchor tuple itself is the array ID, so no hash is needed and "re-check this source" is a range scan |
| Draft `match_hash`; S8 `match_key` body sha256 | **Keep, under the exception's purpose:** "multiple copies of the same message physically. We're only normalizing one version" (02:12). Lettered D4b, because it is a body hash, not a byte hash |
| S8 `hash_set_sha256` on `msg_index_pass` | **Drop.** Containment is proven per hash; counts reconcile the pass |
| MMS part `sha256` (MessageRecord attachments) | **Keep as the decoded attachment file's initial hash.** The attachment is its own `source_file`. This is my reading; D11 |
| `models.py:178` `draft_revision.content_sha256` (required by the contract) | **Do not compute (default).** Lettered D4a; the owner rule outranks a handoff field |
| Live `proposal.payload_fingerprint VALUE crypto::sha256(…)` in `propria/platform` | **Outside this design.** Reported as a working-step hash for its owner |

**C2 — Enforced immutability.**

| Table | Verdict |
|---|---|
| Knowledge revisions "never overwritten" | **Changed:** ordinary data. New revisions are appended by convention, and `superseded_at` is updated in place. `REFERENCE ON DELETE REJECT` on `report.included_revisions` stops a pinned revision being **deleted**. It does not stop an in-place update: that is prevented only by the projector's convention (it writes `superseded_at` and nothing else on an old revision), which a recurring read can check. That is the owner's line: nothing is immutable until evidence |
| `source_provenance` append-only by event | **Removed:** it holds data (proposals and decided values). The decision itself is in `review_decision` |
| `review_decision` append-only | **Kept:** it records Matt's decisions, which is an audit trail |
| `review` (T18) | **Locked** for the same reason |
| Evidence copies | **Locked:** immutability starts at evidence |
| Issued reports | **Not locked.** Pinned revisions keep them reproducible; the issued text is a `draft_revision` with status `issued` |

**C3 — Device holder and one row per side.** Owner, 2026-10-03: the device holder "decides the table", and is "the single most important thing to get right".
- **Verdict:** one `message` table satisfies the rule if two things hold:
  - `source_party` is **required, indexed and computed only from device → holder**, never from a run or a perspective;
  - the **device is the first element of every message ID**, so each device's rows are their own key range.
- **What a holder correction costs in each design:**
  - one table: it updates `holder_of` and re-projects `source_party`, with no re-key;
  - separate first-party and third-party tables: every message of that device moves table, and every `same_message`, `evidence_relation` and timeline edge on it is re-keyed.
- Matt's 02:10 "Technically, it's a different message" is met either way: one row per side.
- **D3, default A** (one table plus the required side field).

**C4 — Identifiers and placeholder people.**
- **Verdict:** keep the identifier design. Matt, 19:41: "or you just use the number". That is newest, so it supersedes the 2026-10-02 placeholder memory and `VOCABULARY.md:74`.
- **Who creates identifier rows:** the message projector creates unknown ones in reference, then they are copied. The draft's "written only by the copier" was wrong for these.
- **`self`** (SMS Backup & Restore writes the other party's number in `address`; the holder's own number is often absent):
  - the sender of a sent message is `device.line`, the device's own number from the casevault device folder approved at P1;
  - if the line is unknown, the sender is `identifier:['device_line', device:[…]]`, which `identifies` → holder once known;
  - `self` never becomes Matt by default (VOCABULARY §3).
- **Raw keeps the attributes exactly as written.**
- **AI-chat assistant turns** are said by `identifier:['ai_assistant', 'chatgpt']`, never by Matt.

**C5 — As-of as a query filter.**
- **Verdict:** the draft's `recorded_at <= $snapshot` on the live row was not enough, because the live row is overwritten.
- The fix: `item_revision.recorded_at` / `superseded_at` as a system-time interval, plus `discovered_at` for as-lived.
- Both are plain filters over accurate clocks; there are no walks and no snapshot tables.
- "A later correction must not rewrite an issued historical report": the report pins `item_revision` IDs, which cannot be deleted while pinned. They are kept from in-place edits by the projector's convention, not by a lock (C2).

**C6 — `review_state` against `factual_status`; Q26b stays open.**
- **Verdict:** the draft's `review_state 'approved'|'corrected'` is replaced by the contract enum (`candidate`, `source_checked`, `reviewed`, `rejected`).
- `factual_status` stays only on `claim`, the contract's `assertion`. `relevance` is the separate flag, and P3 "keep" is its own `review_decision`, linked from the item's `kept`.
- The meaning of Matt's tick is **not mapped** to `review_state` or `factual_status`. Whichever way Q26b goes, the mapping is one projector rule over existing `review_decision` rows, with no schema change and no data migration. No default is given, per the brief.

### Rulings the draft broke

| | Verdict | Fix |
|---|---|---|
| R1 three lanes | **Broken.** The draft had two lanes, and its `literal` lane was built from GPS `visited` rows (draft §10 step 7: "`timeline_entry` from `visited` (literal)"). The literal records (her phone, calls, documents) and the GPS therefore had no separate lanes | The enum still reads `believed` and `literal`, but the change is what fills them: `literal` now holds only records (her phone backup, calls, documents; his own records), and **GPS is the third lane**, read from `visited` and `position` directly (his and hers), never copied. `lane_mismatch` may point at a GPS row. Query (c) returns all three |
| R2 created works | **Broken.** The draft had no home for them | Reference `draft_work` and `draft_revision`, with a full-text index, copied into analysis; never removed. Live `propria/platform.created_work` overlaps (D10) |
| R3 reference home | **Undefined in the draft** | `reference/case` holds `person`, `identifier`, `identifies`, `device`, `holder_of`, `behavior_definition:[code, version]` (versioned data with inclusion and exclusion criteria, Graph_Semantics:74), `issue_definition`, `parse_key` (resource files: own home, never package members), created works and `reference_revision`. It is copied into analysis and, at promotion, into evidence (D6) |
| R4 all data always | **Partly broken.** A FLEXIBLE `attrs` object with one key per attribute is queryable, so not "opaque", and it keeps unknown attributes. But it leaves every known attribute untyped and unindexed, and it cannot show what a format is supposed to carry | Every attribute the format and schema registry names is a typed verbatim field, generated from the registry (owner 2026-11-15: "Schema should be easily swappable or added"). An `extra` FLEXIBLE catch-all keeps anything else, reported back to the registry. The same goes for file metadata, MIME, embedded PDF and XML data, EXIF and sidecars (`source_file.embedded`, `embedded_extra`); MMS parts and addresses (typed objects plus `extra`); and calls. Exit test (S2): distinct attributes per element in the XML = typed + `extra` keys, 0 missing. Also: her verbatim points exist only in geo's `geo_point`, so a geo move must carry them (§8) |
| R5 geo home | **Wrong premise.** geo is neither clearly the survivor nor equal to geo2 | §8 and D1 |
| R6 S8 reconciliation | **Reconciled** | Index (platform) and raw (analysis, chosen threads only) share `[device, record_sha256]`. Normalized `message:[device, match_key]` (S8 wins on point-lookup idempotency); time ranges via the `(device, occurred_at)` index (the draft's need). `match_key` uses native time at full precision plus a rank, so same-second messages never collapse (G2), and `multiplicity` and `copies` carry byte-identical repeats. The draft's `message_raw:[export_sha, element, ordinal]` is dropped: it duplicated rows across cumulative backups and pointed at files that supersession removes |

### Stress points from main

- **One relation table per predicate against one typed link table:**
  - per predicate, using the schema's 15, with `supports` added and `revises` removed;
  - the reasons: the owner's "proper graph labels", direct traversal syntax, and per-predicate IN/OUT constraints that one table cannot express;
  - the cost: 15 identical definitions, and "all links of an item" needs `->?` or a list of tables.
- **The `current` flag:** dropped. The node is current, and `item_revision.superseded_at` serves as-of. "Latest by ID range" remains a fine single-item read (`item_revision:[$i, NONE]..=[$i, ..]` ordered descending), but lists need an index, not a range.
- **Append-only by event when root bypasses permissions:**
  - only audit tables use it;
  - an event fires on every write including root's [untested; see §11], so it stops accidents and code bugs;
  - it cannot stop a user with schema rights who removes the event first. That removal is visible in `INFO FOR TABLE` and can be checked by a recurring read.
- **`message` ID `[device_key, occurred_at, match_hash]` against the S8 match key:** S8's `[device, match_key]` wins, with the match key built from native values; see R6.
- **Senders as `identifier`:** yes, as record links (`sender`, `recipients`, `counterpart`) with indexes, not edge tables; see §1.
- **`timeline_entry` key order:** changed to `[subject, lane, basis]` with an index on `(subject, start)`, because dates can be unknown or resolved later.
- **Experience and the therapist side** (Matt 21:55, "my experiences, what I think, my thoughts, the timelines"):
  - it fits `recollection` (`subject_kind = 'own_experience'`, with when it was felt and when it was told) plus `interpretation` (`function` = reflection or concern), with the timeline through events and `timeline_entry`;
  - no new table is needed unless Matt wants one (D8).
- **Corrections surviving re-extraction:** keyed by the source anchor (package, generation, conversation, native turn, code-point span) through the item ID and `review_decision.anchor`; see §6.

### Every place I changed the draft

1. Home: from `analysis/geo` to a lettered choice with default `analysis/main` (D1).
2. `export` and `person` reuse: replaced by a new `source_file` with the same sha key (D5); `person` stays the live geo shape (`name`) and gives up `full_name`.
3. `message_raw` became per-format raw tables keyed `[device, record_sha256]`, with typed attributes plus `extra`.
4. `message` ID changed to `[device, match_key]` with native time; the `pair_key` and `party_keys` projections were dropped in favour of `counterpart` and `sender` links with indexes.
5. The `sent` and `sent_to` edges became record links.
6. Knowledge rows `[item_key, rev]` with a `current` flag became stable nodes plus `item_revision`; the hash `item_key` became an anchor array ID.
7. `review_state 'approved'|'corrected'` became the contract enum plus `relevance` plus `kept`.
8. `annotated_as` (edge) became the `behavior_annotation` record; `association_member` (edge) became embedded members.
9. `same_event_as` (proposal edge) became the `event_reconciliation` record, plus an applied projection edge.
10. The predicate list now uses the schema's 15 (plus `supports`, minus `revises`), with `supports` restricted to deliberation items.
11. Locks are now only on `review_decision`, `review` and evidence.
12. Hashes: `ref_hash`, `quote_sha`, the sha `item_key` and `hash_set_sha256` were removed.
13. Timeline: three lanes, GPS not copied, `[subject, lane, basis]` IDs, and `occurred_stated` alongside `occurred`.
14. Created works and the reference home were defined.
15. The evidence `ref_snapshot` content blob became same-shape locked copies plus `reference_revision`.
16. The query (f) range bound `'\u{10FFFF}'` became the probed `..` form.
17. The unsourced "hundreds of thousands of messages" line was removed.
18. The fixed `HNSW DIMENSION 2048` was removed until the embedder is chosen.

### Everything I chose that Matt did not say

- Every table, field, type and edge name: `source_file`, `sms_backup_*`, `chat_turn`, `source_provenance`, `item_revision`, `reference_revision`, `timeline_entry`, `lane_mismatch`, `time_bound`, `source_anchor`, `item_provenance`, `postal_address`, `parse_key`, `issue_definition`, `kept`, `occurred_stated`, `counterpart`, `copies`, `multiplicity`, and the `reference/case` and `analysis/main` names.
- Every ID formula, including native time plus rank in `match_key`, and the anchor array IDs with `ordinal`.
- The form-choice rule; links instead of edges for senders and recipients; and the endpoint unions of every relation.
- The `supports` restriction; the `replaces` alias rule for re-extraction; the `occurred_stated` / `occurred` split; `subject_kind` on recollection.
- `source_party` as a required projected field; `device.line`; the `device_line` and `ai_assistant` identifier kinds; identifiers created by the projector in reference.
- `index` and `raw` sharing one key; raw rows for chosen threads only; S8's index remaining in platform.
- Typed verbatim attributes plus `extra`, generated from the registry.
- The copier, `ref_rev` ASSERT and drift check; the evidence copy shape.
- Depth 3 for `depends_on`; the parameters `$before`, `$after` and `$w` instead of fixed windows.
- The `test:` request-key exemption for purging test decisions; plain key values instead of links in platform `msg_index`; the "chosen and no raw row" creation test; optional container, package and B2 fields on `source_file`.
- Every default in the decision list below.

### Open decisions for Matt (lettered, default first)

- **D1, the analysis home:**
  - **(A, default)** one database, `analysis/main` (exists, empty), with the geo graph moved in once (the export/import the 2026-11-13 plan already owes);
  - (B) the same under a name Matt picks;
  - (C) build in geo or geo2 now and rename later (costlier later; the name misdescribes the content);
  - (D) separate databases, geo stays its own (owner 2026-11-05), with no edges into geo.
- **D2, the source of the geo move:**
  - **(A, default)** run a read-only fingerprint compare of the 36 shared tables first, then move whichever holds every verbatim row (geo's `geo_*` rows must come along);
  - (B) move geo2 plus geo's verbatim tables;
  - (C) move geo whole.
- **D3, the device side:**
  - **(A, default)** one `message` table with required `source_party` from the holder;
  - (B) separate first-party and third-party tables.
- **D4a, `draft_revision.content_sha256`:** **(A, default)** not computed; (B) kept as a second exception.
- **D4b, body sha256 inside `match_key`:**
  - **(A, default)** kept under the 02:11 purpose;
  - (B) no hash: native time + sender + rank only.
- **D5, files:**
  - **(A, default)** a new `source_file` with the same sha key as `export`;
  - (B) the geo owner relaxes `export`'s required fields and every file uses `export`.
- **D6, the reference home:** **(A, default)** namespace `reference`, database `case`; (B) `propria/reference`.
- **D7, an unknown `discovered_at` in as-lived views:** **(A, default)** shown, flagged "known date unknown"; (B) left out.
- **D8, experience:**
  - **(A, default)** `recollection.subject_kind` plus `interpretation.function`;
  - (B) its own `experience` table.
- **D9:** **(A, default)** the geo loaders stop writing `person`; the reference copy owns it.
- **D10, created works:**
  - **(A, default)** reference `draft_work` and `draft_revision` are the home, and the live `propria/platform.created_work` is repointed or retired, so the capability exists once;
  - (B) `created_work` stays the home and reference holds copies.
- **D11, MMS attachment sha256:** **(A, default)** kept, as the decoded attachment file's initial hash; (B) dropped.
- **D12, where the S8 message index lives:**
  - **(A, default)** `propria/platform`, with package processing (S8). Non-chosen threads' metadata then stays out of analysis, as Matt's 16:33 selection implies. Links to analysis become plain key values;
  - (B) the analysis home, which keeps real links but puts the metadata of every thread, chosen or not, into analysis.
- **Q26b, what Matt's tick means:** open. No default (brief).

---

## 11. SurrealQL forms the specialist must verify on 4.0.1

| # | Form | Used in |
|---|---|---|
| 1 | `DEFINE TYPE … AS { … }` containing `record` and literal unions (geo has one with `string` and `none \| string` only) | 3a `time_bound`, `source_anchor` |
| 2 | A user type as a field type, e.g. `TYPE time_bound`, `TYPE none \| postal_address` (geo uses `TYPE semantic` and `TYPE provenance`) | 3b–3h |
| 3 | `array<source_anchor>`, an array of a user-defined object type | knowledge `anchors` |
| 4 | `TYPE array<record> REFERENCE ON DELETE REJECT`: REFERENCE on array fields and on untyped `record` | `anchor_sources`, `report.included_revisions`, payload ref lists |
| 5 | A non-unique index on an array field indexes each element; and `CONTAINS` / `CONTAINSANY` use it | `claim_anchor_src`, query (g) |
| 6 | An index on a nested object field (`occurred.start`) | `claim_occurred`, query (h) |
| 7 | `$before` inside a field `ASSERT` (the event form is live; the field form is not) | `ref_rev` on copies |
| 8 | `COMPUTED <~(sms_backup_sms FIELD message)` when the field is `none \| record<message>` | `message.raw_records` |
| 9 | `TYPE RELATION IN … OUT timeline_entry \| visited \| position`: a relation whose OUT includes relation tables, with `ENFORCED` | `lane_mismatch`, `evidence_relation` |
| 10 | `record<claim \| message \| …>` unions in one field | `timeline_entry.basis` |
| 11 | Whether `DEFINE EVENT … THROW` aborts the write and rolls back, for root and system users; whether an `UPDATE` that changes nothing fires it | `review_decision_locked`, `no_self_evidence` |
| 12 | `ASSERT $value = 'matt'` together with `READONLY` and `DEFAULT time::now()` on one table (each is live separately) | `review_decision` |
| 13 | Array IDs with a record first and a datetime last, `[record, string, datetime]`, and the range `table:[$r, NONE]..=[$r, ..]` with the third element open | `review_decision` IDs, `source_provenance` ranges |
| 14 | Array IDs whose first element is an array-ID record from another table (`claim:[chat_turn:[…], 120, 188, 1]`) | Knowledge IDs |
| 15 | `$node<-edge[WHERE …].{ in.{…}, … }`: edge-filtered traversal with a nested projection | Query (a) |
| 16 | `->?` and `<-?` (any table) traversal | Queries (a), (g) |
| 17 | `body @1@ $terms` with `search::score(1)` beside other `WHERE` filters, and whether the FULLTEXT and composite indexes combine | Query (d) |
| 18 | `INSIDE $array_of_records` on the leading field of a composite index (union of index scans) | Queries (b), (d), (g) |
| 19 | `record::tb()` and `.filter(\|$r\| …)` / `.map()` / `.flatten()` method chains on arrays | Query (h) |
| 20 | `FROM ONLY $record` with subqueries using `$parent` | Query (g), (f) |
| 21 | `INSERT IGNORE` / `UPSERT` on array IDs containing records (S8 probed `type::record` with string arrays only) | Projector, copier |
| 22 | `DEFINE FIELD … VALUE time::now()` updating on every write (live geo uses DEFAULT only) | `changed_at`, `copied_at` |
| 23 | Cross-database: confirm that a record link to another database's table is impossible, and how `USE` between statements behaves in one request | D1 option D |
| 24 | SPATIAL index on `none \| geometry<point>` | `timeline_point` |
| 25 | Statements with `EXPLAIN` for (b), (c), (d), (e), (g) on real data once loaded; plus the S8 §A byte-identity measurement and the S2 attribute census on one real SMS XML | Performance and R4 |
| 26 | Which initial hash Unity `casevault.index.files` holds per file (sha256 or only B2's sha1), since `source_file` and the geo `export` join key on sha256 | `source_file` ID |
| 27 | An event WHEN clause that reads `$before.request_key` to exempt test rows | `review_decision_locked` purge option (a) |

## Handoff summary (design-contract fields, `references/handoff.md`)

- **task:** stage 2, the graph design for the analysis home.
- **requester:** surreal-orchestrator, for main and Matt Salem.
- **target:** surreal-analysis, SurrealDB 4.0.1.
- **authorization:** advice only.
- **task class:** mixed. Document and evidence provenance; entity resolution (identifiers and people); temporal (tri-temporal plus revisions); geospatial linkage (lanes); claim and assertion graph.
- **evidence:**
  - live INFO and counts as listed in §0;
  - no row samples were read: allowed statements only, so cardinality and skew are **unmeasured**;
  - contract and owner-rule citations inline.
- **research:**
  - No documentation was fetched this pass, so this file's own source ledger is empty.
  - "[docs via S8]" points at the pages S8 read on 2026-11-16 (`S8-…md:55`). Everything else rests on live server-emitted DDL or is marked [untested].
  - Neo4j-style modelling patterns from the skill were used as patterns only, not as SurrealDB capability claims.
- **readiness: provisional.** Open gaps:
  - the per-device message census and the SMS attribute census;
  - the S8 byte-identity measurement;
  - the 4.0.1 parse of every [untested] form (§11);
  - D1 and D2.
- **Narrow next step:** the specialist verifies the §11 forms on 4.0.1 in the devbox, without a new instance. The geo owner runs the D2 fingerprint compare read-only. Nothing moves until Matt lifts the 11:22 hold.
- **Not written:** Engram, any database, the repo.
