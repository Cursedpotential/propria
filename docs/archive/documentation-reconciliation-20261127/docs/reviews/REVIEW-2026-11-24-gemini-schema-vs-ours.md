Byline: Claude Code · Opus 5.5 · 2026-11-24. Advisory; nothing applied.

# Gemini's schema compared with ours, table by table and edge by edge

No database writes, no commits, no branch, no worktree. This is the only file written. Parse checks went to the local `surreal 4.0.1` through stdin, so no input file was saved.

## Citation key

| Key | File |
|---|---|
| G | `docs/transcripts/2026-11-24-google-ai-mode-ontology-datasets-dual-pipeline.md` (the Gemini transcript; the master spec is at G:1059–1350) |
| P01–P06 | `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-0N-*.surql` |
| P4R | the same folder's `README.md` |
| T01–T03 | `…/surreal-graph-design-20261116/typed-analysis-20261123/2026-11-23-0N-*.surql` |
| TR | the same folder's `README.md` |
| GS, AC, IRM, BWE | handoff `Graph_Semantics.md`, `contracts/analysis_contracts.py`, `foundation/Intermediate_Record_Model.md`, `Behavior_Worked_Example.md` |
| CD | `docs/planning/build-plan-20261124/CLASSIFICATION-AND-DATASETS.md` |
| PLAN | `docs/planning/build-plan-20261124/PLAN.md` |
| ID | `docs/reviews/REVIEW-2026-11-24-entity-table-shape.md` |
| LIVE | read-only reads of the live server on 2026-11-24, described where used |

## 0. Brief check: where the brief and the files disagree

Most of the brief matches the files. The exceptions:

1. **The skill path in the brief does not exist.** The skill is at `E:/AI_Workspace/__FUCKYOUplugins/plugins/surrealdb/skills/surreal-specialist/SKILL.md`. I read it there. ID:10 found the same thing.
2. **"No hashing in working steps" conflicts with the applied tables.** `sms_backup_sms` and `sms_backup_mms` key each record by its SHA-256 (P03:12–13, 106, 140). The match key hashes the body (P03:204–205, 219–220). The comment at P03:106 quotes Matt, 2026-11-16 02:11: "fucking hash them". Gemini hashes only the original file (G:1176, 1324). So I do not count hashing against Gemini. Matt needs to say which ruling is current.
3. **The `domain` field is live but superseded.** TR:7 and TR:11 say the domain labels are superseded, yet the field is still on 54 live tables. CD:67 relies on it for the AI-chat buckets. I do not map Gemini's four AI-chat buckets onto `domain` as if that were settled.
4. **Only SMS and MMS have raw tables.** The Messenger raw tables are a candidate and are not applied (TR:28, 43, 47; PLAN:46). So "raw tables per source" and any cross-platform view exist today only for SMS and MMS.
5. **`call` is named but not defined.** `evidence_relation` (T03:5) and `timeline_entry.basis` (P04:432) name a `call` table. It is not among the 72 live tables (LIVE `INFO FOR DB`, `analysis/main`).
6. **The `mem-` gateway tool is not served** ("Unknown tool"). I used the `docs-` gateway, which reached the same server: `analysis/main` answered with `compatibility: 4` and the applied `fn::sbr_*` functions. The server version 4.0.1 comes from P4R:9 and TR:43. I did not observe it directly, because `RETURN version()` does not parse on 4.0.1.
7. **Live counts match the brief.** `analysis/main` has 72 tables. `message`, `claim`, `behavior_annotation`, `behavior_definition`, `thread`, `sms_backup_sms`, `conversation_analysis_packet` and `evidence_relation` each hold 0 rows. `reference/case` has 13 tables, with 0 rows in `person` and `behavior_definition`.
8. **The coverage review predates the typed apply.** It read 31 live tables (`ANALYSIS-TYPED-COVERAGE-20261123.md:3`) and marks most typed tables "absent". They exist now. Its finding about writers still holds. The publisher writes only `claim`, `event`, the packet, `said_by` and `describes` (coverage:64–65, 72, 102, 115, 117). Every other typed table and edge says "no write" (coverage:91–107, 116–145). So where this report says "ours has", it means the table exists. In most cases no writer fills it yet.
9. **"One stable person ID" is not what ours applies today.** The applied comment says "id is the full-name key" (P01:12). ID:50 proposes a stable registry UUID, but that advice is not applied (PLAN:64: "nothing applied"; ID:226 flags the contradiction). The identity edge shape matches the ruling. The person key does not yet.
10. **Our staged episode seed conflicts with the two-pass ruling.** File T04 (approved for review only, not applied; TR:3) copies twelve `ai_chat` definitions into `reference/case.behavior_definition`. All twelve get `kind: descriptive_category`, the first-pass kind (T04:7, 26, 83, 102 and the rest). That includes `ep_love_bombing`, `ep_deceit`, `ep_darvo_like` and `ep_reality_destabilization`. Matt's ruling makes love bombing, a lie and manufactured conflict later-pass kinds (CD:17–18), and CD:40 maps love bombing to `broader_hypothesis`.

## 1. Verdict

About half of Gemini's schema is ours under other names: its raw and normalized messages, actor and handle tables, sworn-claim table, `case_event`, `contradicts` and `strategizes_event` all map to tables we already have, and ours carry more (dated identity edges, time precision, review state, revision pins), although most of our typed tables have no writer yet (section 0, item 8). The real differences are in three places. First, where interpretation lives: Gemini writes labels straight onto edges with a confidence score (`exhibits_theme`, `provoked`, `deflected`, `escalated_to`, `supports_factor`), several of them motive words in the first pass, while ours makes each interpretation its own record with a versioned definition, rationale and alternative readings (observation, annotation, association, pattern, evidence relation). On this point Gemini breaks the handoff and several of Matt's rulings, and ours should not move toward it. Second, Gemini stores one merged message table numbered across platforms, while ours keeps one row per device side and leaves the merged list as a read-only view (PLAN:49). Third, Gemini has search plumbing (vectors, windows, example anchors, an exhibit lookup) that `analysis/main` lacks. The gaps that matter are that plumbing: no vectors or hybrid search in Analysis, no stored unit for a span of messages, no table of labelled examples with vectors, and no link from an exhibit image to the message it shows. Each closes with a small additive table (section 3), and two depend on the unsigned sorter note (CD:3). Ours also has three problems of its own that matter more than any Gemini feature: the person key is still the full name (P01:12), the staged episode seed marks love bombing and deceit as first-pass kinds (T04), and the hashing ruling conflicts with the applied raw tables (section 0).

## 2. Side by side

"Ours" means applied in `analysis/main` unless it says `reference/case`.

**Keys.** Gemini lets SurrealDB mint random ids for every table except two: concepts are keyed by name (G:1630) and factors by code (G:1690). Ours uses composite array ids that carry meaning. Examples: `identifier:[kind, value]` (P01:13), `thread:[device, platform, native_thread_id]` (P03:10), `message:[device, match_key]` (P03:11), `sms_backup_sms:[device, record_sha256]` (P03:12), `claim:[anchor_key, cp_start, cp_end, ordinal]` (P04:21) and `item_revision:[item, rev]` (P04:26).

| Gemini table (G line) | Ours (file:line) | Difference in shape |
|---|---|---|
| `ontology_concept` (1136–1143): name UNIQUE, `pipeline`, one averaged `centroid_embedding`, HNSW. Eight concepts: four AI-chat buckets and four message concepts (1107–1121) | `behavior_definition`: `reference/case` T01:16–30, Analysis mirror T02:11–27. Staged seed of twelve `ai_chat` episode definitions (T04; not applied; TR:77): `ep_love_bombing`, `ep_deceit`, `ep_parental_blocking`, `ep_conflict`, `ep_darvo_like`, `ep_reality_destabilization`, `ep_commitment_withdrawal_cycle`, `ep_communication_restriction`, `ep_cooperation`, `ep_repair`, `ep_triangulation`, `ep_threat` (coverage:15) | Gemini: one row per concept name, re-seeded in place (UPSERT, G:1630), no version, one averaged vector. Ours: a versioned definition (`ref_rev`, `reference_revision`) with kind `descriptive_category` or `broader_hypothesis`, inclusion and exclusion criteria, `examples` as plain strings and a status. Ours has no vectors. Both lists mix plain words with later-pass kinds. Ours has positives (`ep_cooperation`, `ep_repair`). Gemini has only a calm baseline. Ours tags all twelve as first-pass (section 0, item 10). |
| `legal_factor` (1145–1150): code UNIQUE, statute_ref, title | `issue_definition` (T01:32–36, T02:29–35): question, scope, relevance_basis; `issue` (T02:176, 242–246) | Gemini: a statute node. Ours: a statutory factor is an issue catalogue entry. The handoff places the "best-interest factor matrix" under the issue view (IRM:42, 61). Ours has no dedicated citation field. `relevance_basis` can hold it. |
| `actor` (1155–1157): `role` in self / opposing_party / child / … ; ids such as `actor:self` (G:639) | `person` (P01:12, 20–25; P02:27): `name`, optional free `role` | Gemini keys and types people by role. Ours keeps the real name. The applied comment still makes the id the full-name key (P01:12). A stable UUID key is proposed in ID:50 and not applied (PLAN:64). |
| `actor_handle` (1159–1163): UNIQUE (platform, raw_identifier), one `actor_ref` link, no dates | `identifier` (P01:13, 27–32) plus the dated edge `identifies` (P01:14, 34–40) | Gemini: a link field with one owner and no time. Ours: one row per identifier and one edge per dated assertion (`valid_from`, `valid_to`, `state`, `basis`). Unknown numbers have no edge. ID:24–31 shows why the edge is needed: two numbers each carry two dated assertions. |
| `raw_artifact` (1168–1182): one generic table, `raw_payload` FLEXIBLE, file SHA-256, external_msg_id, byte_offset | `source_file` (P03:9, 17–58), `sms_backup_sms` (P03:12, 105–137, 202–215), `sms_backup_mms` (P03:13, 139–183), `source_provenance` (P03:14, 185–193) | Gemini: one table for every platform, with the payload as an untyped bag. Ours: a file row keyed by its initial hash, plus per-source native tables with every attribute named and an `extra` FLEXIBLE catch-all (P03:133). Occurrences are pinned per package and generation (`kept_in.*`). |
| `ai_turn` (1187–1197): a Chonkie chunk with one `role`, `is_coding_noise`, vector, BM25 | No table in Analysis. AI-chat text stays in the original export and context (TR:9). Kept items become `claim`, `event`, `recollection` and so on, with `context_anchors` (P04:56–74) | Gemini stores AI chat text in the case database. Ours stores only reviewed typed outputs, with exact pointers back to the source. Development content is refused (`ASSERT $value != 'Development'`, T02:1171). |
| `p2p_unified_message` (1202–1222): one merged table; `global_seq` across all platforms, `episode_id`, `platform_hopped`, `time_delta_sec`, `sender_actor` required, `duplicate_exhibit_refs`, vector, BM25 | `message` (P03:11, 73–103, 232–233): one row per device side, linked to `thread`, sender is a required `record<identifier>`, reverse links to raw rows; `same_message` (P03:15, 195–200) | Gemini: a merged store with derived ordering written onto each row. Ours: a per-side normalized table that can be rebuilt. The merged list is a view (PLAN:49). Ours has no episode, hop or sequence fields. The sender points at an identifier, not a person. |
| `p2p_context_window` (1227–1240): `message_refs` array, 8 messages with stride 4 (1337), `combined_transcript` copy, `has_platform_hop`, vector, BM25 | No table. A span is `anchors[]` on each analytical record (T02:1113–1125), `behavior_observation.context_span_refs` (T02:1181) and the packet's `context_span_refs` and `coverage` (P04:363, 367) | Gemini: a mechanical window stored with a copy of its text. Ours: a span exists only as the anchors of the record built from it, with exact code-point ranges. Nothing stores a window on its own. |
| `case_event` (1245–1250): one required `event_date_utc`, `child_involved`, `exhibit_ready` | `event` (P04:22, 124–200): `occurred` and `occurred_stated` as `time_bound` with precision, `disputed_attributes`, `account_refs`, `participants`; `event_reconciliation` (P04:23); `same_event_as` (P04:416) | Gemini forces one exact date. Ours keeps stated and resolved time, precision and accounts. An unknown date stays unknown (GS:55). |
| `legal_filing_claim` (1252–1259): a sworn paragraph, author, vector | `claim` (P04:21, 39–121) anchored to the filing's `source_file`, with `statement_kind`, `stance` and `knowledge_basis`; `said_by` (P04:383) | Gemini has a separate table for sworn text. Ours uses one statement table for every source. Ours does not record that a statement was sworn (gap 3e). |
| `opposing_exhibit` (1261–1265): filing_ref string, label, one optional `matched_msg_ref`, summary | No table. An exhibit image or PDF would be a `source_file`. `same_message` joins message to message only | No link from an image to the message it shows (gap 3d). |
| `exhibits_theme` (1270–1271): relation from turn, message or window to a concept, with `confidence` | `behavior_annotation` (T02:1190–1266): a record with `observation_refs`, a `definition` link, `classification` (candidate_match / does_not_match / insufficient_context), matched and unmet criteria, required `alternative_readings` | Gemini: an edge with a number, written automatically above 0.72 (G:1347). Ours: a record with reasons, alternatives and review state, and no score. |
| `provoked`, `deflected`, `escalated_to` (1273–1280): message to message, with `tactic` / `mechanism` / `trigger_ref` | `association_candidate` (T02:1268–1348): `members[]` with roles, `relation` 'sequence' and others, `proposed_connection`, required `alternatives` and `unresolved_tests`, `motive_status` | Gemini: three typed edges whose names are interpretations. Ours: one record type that proposes a connection and keeps motive "not assessed" by default. |
| `contradicts` (1282–1284): from message or window to message or filing claim; type 'factual_denial' / 'timeline_shift' / 'sworn_perjury'; explanation | `contradicts_candidate` (P04:419–427): between claim, recollection, event, theory and interpretation; subject and object revisions, basis, status proposed / reviewed / rejected, decision | Gemini writes a verified finding straight from a message. Ours writes a candidate between statements, pinned to revisions and reviewed. A message has to yield a claim first (GS:9). |
| `evidences_event` (1286): message or window to event, no fields | `evidence_relation` (T03:4–37), plus `describes` (P04:397) for claim to event | Gemini: a bare edge. Ours: a reified assessment for one question (`event_occurred`), with stance, rationale, limitations and independence (GS:38, 47). |
| `strategizes_event` (1287): AI turn to event | `claim` or `event` with `kind_label 'ai_context'` and `stage 'context'` (P04:88, 112), plus `context_anchors` | Gemini links AI-chat text to events directly. Ours publishes only kept typed items with source pointers. |
| `supports_factor` (1289–1290): message, window or event to factor; weight 'favorable_self' / 'adverse_opposing' | `evidence_relation` to `proposition`; `issue_analysis` (T02:1511, 1577–1586) assembles propositions, assessments, adverse material and gaps for one issue | Gemini goes straight from evidence to the statute, labelled by party role. Ours goes evidence → proposition → issue analysis, with adverse material kept separate. |
| Analyzer `forensic_en`: blank, class; lowercase, ascii, snowball (1131) | `case_text`: BLANK, CLASS, PUNCT; LOWERCASE, ASCII, SNOWBALL (P02:25, T01:5) | Almost the same. Ours also splits on punctuation. |
| Vector and BM25 indexes on every content table | FULLTEXT BM25 on `message.body` (P03:103), `claim.quote` (P04:121) and `reference/case.draft_revision.content` (T01:93); no HNSW (section 7) | Ours is lexical only. |

## 3. What Gemini has that ours lacks

Each item below follows the same order: what it is for, whether ours can already answer, and whether it is a real gap. All DDL below passed `surreal validate --stdin` on the local `surreal 4.0.1 for windows`. That is a parse check only. Nothing was applied or run against data.

### 3a. The context window, and how ours represents a span

- **What it is for:** reading or embedding several messages as one unit, so a reply is seen with what it answered.
- **What ours has:** a span lives inside the record built from it. `anchors[]` lists the messages with code-point ranges and exact text (T02:1113–1125). An observation adds `context_span_refs` (T02:1181). A packet records `context_span_refs` and `coverage` (P04:363, 367).
- **What is missing:** a span that exists before any record is made from it. The sorter in CD:69 proposes first-pass candidates "on a window of messages". If Matt approves a window as an example (CD:71), it needs an identity.
- **Real gap?** Only if the sorter is adopted (CD:3 is unsigned).
- **Smallest addition:** a window that lists its messages and copies no text. Window size stays undecided (CD:116).

```surql
USE NS analysis DB main;
BEGIN TRANSACTION;
DEFINE TABLE IF NOT EXISTS message_window TYPE NORMAL SCHEMAFULL COMMENT 'An ordered run of messages read as one unit; id = [first message, last message]; text is read from the messages, never copied' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS messages ON message_window TYPE array<record<message>> ASSERT array::len($value) > 0 REFERENCE ON DELETE REJECT;
DEFINE FIELD IF NOT EXISTS first_at ON message_window TYPE none | datetime;
DEFINE FIELD IF NOT EXISTS last_at ON message_window TYPE none | datetime;
DEFINE FIELD IF NOT EXISTS platforms ON message_window TYPE array<string> DEFAULT [];
DEFINE FIELD IF NOT EXISTS built_by ON message_window TYPE string COMMENT 'The window rule and its version';
DEFINE FIELD IF NOT EXISTS run_ref ON message_window TYPE none | scoped_revision_ref;
DEFINE FIELD IF NOT EXISTS recorded_at ON message_window TYPE datetime DEFAULT time::now();
DEFINE INDEX IF NOT EXISTS message_window_messages ON message_window FIELDS messages.*;
DEFINE INDEX IF NOT EXISTS message_window_first ON message_window FIELDS first_at;
COMMIT TRANSACTION;
```

### 3b. Episode stitching and the platform-hop flag

- **What it is for:** following one argument when it moves from SMS to Messenger, and spotting the switch.
- **What ours has:** Matt corrected this at 22:54. Stitching across apps by time is the merged time-ordered view he ruled at 13:24 (CD:23). The plan treats that list as read-only (PLAN:38, 49).
- **No stored field is needed.** The view and the hop flag can be computed at read time. The query below parses on 4.0.1. I probed the `array::windows` hop expression live on literal data (no reads): it returned `hop: true` exactly where the platform changed.

```surql
LET $ids = SELECT VALUE in FROM identifies WHERE out = $person AND state IN ['confirmed', 'from_contacts'];
LET $rows = SELECT id, platform, occurred_at, direction, body FROM message
  WHERE counterpart IN $ids AND occurred_at >= $from AND occurred_at < $to
    AND count(<-same_message[WHERE state = 'confirmed']) = 0
  ORDER BY occurred_at LIMIT 500;
RETURN array::windows($rows, 2).map(|$w| { message: $w[1].id, platform_hop: $w[0].platform != $w[1].platform });
```

Three notes on that query:

- `message` holds one row per device side (P03:11). The `same_message` filter drops the second side once Matt confirms a pair, because `in` is the lower id (P03:15). Unconfirmed pairs still show twice.
- `counterpart` is one-to-one only (P03:92). Group threads need `thread.counterparts`.
- Gemini's 4-hour episode gap (G:1335) and 5-minute duplicate window (G:1332) are its own inventions (CD:117). There is nothing to adopt.
- For AI chats, the `ai_chat` pack declares `belongs_to_thread`, `turn_in_episode`, `continues_topic` and `changes_topic` with no agreed destination (coverage:14). That is the AI-chat side of "episode". It is a mapping decision for the publisher, not a table to add.

### 3c. Hybrid search: BM25 plus HNSW fused with `search::rrf`

- **What it is for:** finding exact words (an address, "I never agreed to Friday") and similar meaning in one query.
- **What ours has:** BM25 only, on `message.body`, `claim.quote` and Reference draft text (section 2). There is no vector in `analysis/main` (section 7).
- **Real gap?** Yes, for semantic candidate search. Vector hits stay candidates, never the authority (GS:84).
- `search::rrf(lists, limit, k)` exists on the live server. A pure probe on literal lists merged by `id` and returned `rrf_score`. Where the vectors live is the open D12 decision (P4R:44). There are two options:

**Option A: a side table in `analysis/main`.** Record links work, and a row exists only once a target is embedded. This follows the house pattern for SPATIAL, where `timeline_entry_point` (P04:447–451) holds a geometry only when one is known. The 4.x docs say a WHERE condition is applied during the HNSW walk, rather than after it. So one table can serve messages and windows, filtered by a stored target kind and by model. Whether 4.0.1 pushes these particular conditions into the walk is untested; it needs EXPLAIN on real rows.

```surql
USE NS analysis DB main;
BEGIN TRANSACTION;
DEFINE TABLE IF NOT EXISTS embedding TYPE NORMAL SCHEMAFULL COMMENT 'One vector for one message or window from one model; id = [target, model, input_type]; a row exists only once embedded; a search aid, never an authority' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS target ON embedding TYPE record<message | message_window> REFERENCE ON DELETE CASCADE;
DEFINE FIELD IF NOT EXISTS target_kind ON embedding TYPE string VALUE record::tb(target);
DEFINE FIELD IF NOT EXISTS model ON embedding TYPE string COMMENT 'Copied from the one shared embedding setting at write time';
DEFINE FIELD IF NOT EXISTS input_type ON embedding TYPE 'passage' | 'query';
DEFINE FIELD IF NOT EXISTS input_recipe ON embedding TYPE string COMMENT 'How the embedded text was built from the target, with its version';
DEFINE FIELD IF NOT EXISTS vector ON embedding TYPE array<float, 2048>;
DEFINE FIELD IF NOT EXISTS embedded_at ON embedding TYPE datetime DEFAULT time::now();
DEFINE FIELD IF NOT EXISTS run_ref ON embedding TYPE none | scoped_revision_ref;
DEFINE INDEX IF NOT EXISTS embedding_vector ON embedding FIELDS vector HNSW DIMENSION 2048 DIST COSINE TYPE F32;
DEFINE INDEX IF NOT EXISTS embedding_target ON embedding FIELDS target;
DEFINE INDEX IF NOT EXISTS embedding_kind_model ON embedding FIELDS target_kind, model;
COMMIT TRANSACTION;
```

**Option B: the existing vector home `propria/index.chunk`.** It is 2048-dim, HNSW cosine, with `model` on each row and locators (LIVE). Record links cannot cross databases, so messages would be joined by plain locator values. This option adds no new table. It mixes case messages into a store built for file chunks.

The fused query for Option A parses on 4.0.1:

```surql
LET $ft = SELECT id, search::score(1) AS ft_score FROM message WHERE body @1@ $words ORDER BY ft_score DESC LIMIT 50;
LET $vs = SELECT VALUE { id: target, distance: vector::distance::knn() } FROM embedding
  WHERE target_kind = 'message' AND model = $model AND vector <|50,100|> $query_vector;
RETURN search::rrf([$vs, $ft], 20, 60);
```

`$model` comes from the one shared setting. Without the kind and model filters, window ids and other models' vectors would enter the fused list.

### 3d. The opposing exhibit and "show the surrounding 15 messages"

- **What it is for:** when a filing attaches a cropped screenshot, finding the real message and printing what came before and after.
- **What ours has:** the filing and its pages would be `source_file` rows (P03:9). `same_message` joins message to message only (P03:15). Memory "screenshots corroborate messages" says a screenshot never becomes a message.
- **Real gap?** Yes. There is no link from an image to the message it shows.
- **Smallest addition:** a relation shaped like `same_message`. A similarity match stays proposed until Matt decides.

```surql
USE NS analysis DB main;
BEGIN TRANSACTION;
DEFINE TABLE IF NOT EXISTS depicts TYPE RELATION IN source_file OUT message ENFORCED SCHEMAFULL COMMENT 'A screenshot, exhibit page or other image shows this message; a match by similarity stays proposed; Matt decides' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS locator ON depicts TYPE none | string COMMENT 'Page, crop or position in the image';
DEFINE FIELD IF NOT EXISTS method ON depicts TYPE string;
DEFINE FIELD IF NOT EXISTS method_version ON depicts TYPE string;
DEFINE FIELD IF NOT EXISTS basis ON depicts TYPE object FLEXIBLE;
DEFINE FIELD IF NOT EXISTS state ON depicts TYPE 'proposed' | 'confirmed' | 'rejected' DEFAULT 'proposed';
DEFINE FIELD IF NOT EXISTS decision ON depicts TYPE none | record<review_decision>;
DEFINE INDEX IF NOT EXISTS depicts_pair ON depicts FIELDS in, out UNIQUE;
COMMIT TRANSACTION;
```

The 15-before, 15-after lookup needs no schema. It uses the applied index `message_thread_time` (P03:99). It parses on 4.0.1. Messages with the same timestamp can fall either side of the cut, which is the same-second problem PLAN:53 already names. For the cross-platform version, use the merged-view query in 3b around the message's time.

```surql
LET $m = SELECT thread, occurred_at FROM ONLY $msg;
LET $before = SELECT id, occurred_at, direction, body FROM message WHERE thread = $m.thread AND occurred_at < $m.occurred_at ORDER BY occurred_at DESC LIMIT 15;
LET $after  = SELECT id, occurred_at, direction, body FROM message WHERE thread = $m.thread AND occurred_at > $m.occurred_at ORDER BY occurred_at LIMIT 15;
RETURN array::concat(array::reverse($before), [$msg], $after);
```

One optional item. `source_file.parent_relation` allows only `mms_part`, `sidecar` and `archive_member` (P03:46). An exhibit page inside a filing has no value of its own there. Changing that list is an OVERWRITE of an applied field, so it is Matt's call. I have not drafted it.

### 3e. The statutory factor node, `supports_factor`, the sworn claim and `contradicts`

**Statutory factor.**
- The handoff answers this already. A best-interest factor is an issue packet and a row in the issue view (IRM:42, 61).
- Ours holds it as an `issue_definition` row (T01:32–36), an `issue` (T02:242–246) and an `issue_analysis` (T02:1577–1586).
- That is seed data, not DDL. The citation can sit in `relevance_basis` today.
- Gemini's case is Michigan, which matches. The case is in Genesee County, Michigan (memory `case-identity-salem-v-kinzel`). Treat Gemini's descriptions of MCL 722.23 (G:1310–1314) as written by Gemini and unverified. The handoff requires current law to be checked (IRM:94).

**`supports_factor`.** This is not a gap. Ours routes evidence through `evidence_relation` to a `proposition`, then to `issue_analysis`. The edge Gemini draws straight from evidence to a statute is the shortcut the handoff refuses: "Legal relevance does not automatically establish evidentiary sufficiency" (GS:64).

**Sworn claim.**
- Ours already holds a statement from a filing: a `claim` anchored to the filing's `source_file`, linked by `said_by` to Katrina Kinzel.
- What is missing is any record that the statement was sworn or verified.
- Smallest addition: one optional field holding the source's own words, not a finding.

```surql
USE NS analysis DB main;
DEFINE FIELD IF NOT EXISTS statement_setting ON claim TYPE none | string COMMENT 'Where the statement was made, in the source own words: a text message, a filed pleading, a verified pleading, an affidavit, testimony. Not a finding';
```

**`contradicts`.** This is not a gap. `contradicts_candidate` (P04:419–427) covers it with review state and revision pins. A message first yields a claim, which is the handoff's source and statement split (GS:9).

### 3f. The concept node with example vectors, and `exhibits_theme` with confidence

**`exhibits_theme`.** This is not a gap. `behavior_annotation` covers it, with reasons and alternatives in place of a number (T02:1256–1262; AC:79–87). The 0.72 cut-off is Gemini's invention (CD:117).

**Example vectors.** This is a real gap if the sorter is adopted.
- `behavior_definition.examples` is plain strings (T02:17). There is no dataset, row, label or licence for each example, and no vector.
- CD:71 and CD:103 want labelled examples kept whole, with their vectors, not averaged into one point.
- Smallest addition: an example table tied to one definition revision. It sits in `analysis/main` next to `embedding`, so one kNN query can compare a window with the examples.

```surql
USE NS analysis DB main;
BEGIN TRANSACTION;
DEFINE TABLE IF NOT EXISTS definition_example TYPE NORMAL SCHEMAFULL COMMENT 'One labelled example kept whole for one behaviour definition revision: a public dataset row or a case unit Matt approved; never averaged' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS definition ON definition_example TYPE record<behavior_definition> REFERENCE ON DELETE REJECT;
DEFINE FIELD IF NOT EXISTS definition_rev ON definition_example TYPE int;
DEFINE FIELD IF NOT EXISTS role ON definition_example TYPE 'example' | 'exclusion';
DEFINE FIELD IF NOT EXISTS text ON definition_example TYPE string;
DEFINE FIELD IF NOT EXISTS origin ON definition_example TYPE 'public_dataset' | 'approved_case_unit';
DEFINE FIELD IF NOT EXISTS dataset ON definition_example TYPE none | object;
DEFINE FIELD IF NOT EXISTS dataset.id ON definition_example TYPE none | string;
DEFINE FIELD IF NOT EXISTS dataset.revision ON definition_example TYPE none | string;
DEFINE FIELD IF NOT EXISTS dataset.row_key ON definition_example TYPE none | string;
DEFINE FIELD IF NOT EXISTS dataset.native_label ON definition_example TYPE none | string;
DEFINE FIELD IF NOT EXISTS dataset.licence ON definition_example TYPE none | string;
DEFINE FIELD IF NOT EXISTS case_unit ON definition_example TYPE none | record<message | message_window>;
DEFINE FIELD IF NOT EXISTS approved ON definition_example TYPE none | record<review_decision>;
DEFINE FIELD IF NOT EXISTS model ON definition_example TYPE string;
DEFINE FIELD IF NOT EXISTS input_type ON definition_example TYPE 'passage' | 'query';
DEFINE FIELD IF NOT EXISTS vector ON definition_example TYPE array<float, 2048>;
DEFINE FIELD IF NOT EXISTS recorded_at ON definition_example TYPE datetime DEFAULT time::now();
DEFINE INDEX IF NOT EXISTS definition_example_vector ON definition_example FIELDS vector HNSW DIMENSION 2048 DIST COSINE TYPE F32;
DEFINE INDEX IF NOT EXISTS definition_example_definition ON definition_example FIELDS definition, definition_rev;
COMMIT TRANSACTION;
```

The example text is stored as given. Gemini's seeder strips every non-ASCII character (G:1437), which deletes emoji. CD:101 already rejects that.

The same section has one ruling problem on our side. All twelve staged `ep_*` definitions are `descriptive_category` (T04). Under the two-pass ruling, at least `ep_love_bombing`, `ep_deceit`, `ep_darvo_like` and `ep_reality_destabilization` belong to the later pass as `broader_hypothesis`. Which of the twelve go where is Matt's call (CD:109–110). The fix is in the seed data and needs no DDL.

### 3g. The turn-to-turn edges `provoked`, `deflected` and `escalated_to`

- **What they are for:** recording that one message drew a reaction in the next.
- **What ours has:** the order comes from `occurred_at` and the thread index. A plain first-pass word such as refusal, demand or denial is a `behavior_annotation` on an observation. A proposed link between two messages is an `association_candidate` with `relation 'sequence'`, member roles, alternatives and tests (T02:1334–1344).
- **Real gap?** No DDL is needed. The `ai_chat` pack's `responds_to_turn` predicate also has no destination yet (`ANALYSIS-TYPED-COVERAGE-20261123.md:14`). That is a mapping question for the publisher, not a missing table.

### 3h. Smaller Gemini fields, for completeness

| Gemini field | Ours | Gap? |
|---|---|---|
| `raw_artifact.byte_offset` (G:1179) | The SMS raw rows keep the element position and record digest, not the byte range (PLAN:54). The Messenger candidate adds half-open byte ranges (TR:28). | Known, and planned for Messenger. For SMS it is noted in PLAN:54. |
| `time_delta_sec` (G:1212) | Not stored. Compute it at read time as in 3b. | No. |
| `modality`, `image_uri` (G:1214, 1216) | `message.kind` (P03:76) and `message.attachments` (P03:96). A screenshot is a `source_file`, not a message. | No. Ours is deliberately different. |
| `case_event.child_involved`, `exhibit_ready` (G:1249–1250) | `event.participants` (P04:199) covers who was involved. Readiness for a filing is a review or report state, not an event field. | No. |
| `ai_turn.is_coding_noise` (G:1193) | Development is refused at publication (T02:1171). | No. |
| `ontology_concept.sample_count` (G:1140) | Count the `definition_example` rows (3f). | No. |
| `legal_filing_claim.paragraph_ref` (G:1256) | `claim.anchors[].locator` (P04:48) | No. |

## 4. What ours has that Gemini lacks, and what adopting Gemini would lose

"Ours has" means the table exists. Writers exist only for claim, event, the packet, `said_by` and `describes` (section 0, item 8). The loss under Gemini would be the shape, not stored data, because every table holds 0 rows.

| Ours | Lost under Gemini's shape |
|---|---|
| Dated identity edges `identifies` and `holder_of` (P01:14–16, 34–55). The person key itself is still the full name (P01:12) | A number used by two people at different times, or a retired number, cannot be represented. `actor_handle` is UNIQUE with one owner and no dates (G:1159–1163). |
| Unknown numbers stay identifiers; `message.sender` is an identifier (P03:90) | Gemini requires `sender_actor` (G:1208), which forces a guessed person for every unknown number. |
| Per-source native rows with every attribute named, occurrences pinned per package and generation (P03:105–230) | One bag `raw_payload` for all platforms (G:1180). Field coverage cannot be checked against the source's field list. |
| `time_bound`: stated words, precision, time zone, unresolved times; statement, occurrence, discovery and recorded times kept apart (P02:9–17; P04:76–105) | One required datetime per event (G:1247). Unknown dates get invented. The hindsight question "when was it recognised" has no home. |
| Revisions and pins: `item_revision`, `scoped_revision_ref`, `knowledge_snapshot`, `processing_run` (P04:8–36; P06) | No revisions. Re-seeding a concept rewrites its meaning under every old edge. |
| Review: `review_decision` (locked audit trail), `kept`, `review_state` (P02:71–98) | Edges are written automatically with no decision, so Matt has nothing to approve or reject. |
| Observation, annotation, association and pattern with counterexamples and a comparison set (T02:1110–1430; AC:65–137) | No way to state "insufficient context", alternative readings or counterexamples. BWE:16 needs exactly that. |
| `evidence_relation` per evaluated question (T03:4–37) | A message either "evidences" an event or does not. "Supports that a request was sent, not that it was read" (GS:47) cannot be said. |
| The six intermediate artifacts and the deliberation records: `conversation_analysis_packet`, `event_reconciliation`, `evidence_assessment`, `issue_analysis`, `investigation_gap`, `change_impact`, `theory`, `strategy`, `decision` (P04; T02) | Gemini has none of the six artifacts or the eight living outputs' building blocks. |
| Created works with immutable revisions (`reference/case.draft_work`, `draft_revision`, T01:38–106) | None. |
| Geography: `timeline_entry` believed and literal lanes, with a SPATIAL side table (P04:429–460) | None. |

One thing ours does not prevent. `evidence_relation` accepts any `claim` as evidence (T03:5), including a claim with `kind_label 'ai_context'` (P04:112). The ruling says AI chats are context only, never evidence. I am not proposing a guard; the owner ruled out extra gates. Should the publisher simply never write such a row? That is a question for Matt.

## 5. Where Gemini's shape breaks a ruling or the handoff

| Ruling or handoff point | Gemini, with line |
|---|---|
| First pass uses the plain word only (CD:17–18, 27) | The first-pass concepts include `p2p_manufactured_conflict`, `p2p_darvo_gaslighting` and `p2p_child_leverage` (G:1118–1120), applied by similarity at the routing stage (G:1347). Edge values `tactic 'baiting', 'false_accusation'` and `mechanism 'darvo'` (G:1274, 1277) are later-pass kinds with no date of their own. `contradiction_type 'sworn_perjury'` (G:1283) is a legal conclusion. |
| Positives are classified too (CD:19) | The only positive concept is `p2p_calm_boundary`, used as a baseline (G:1121). There is no affection, reassurance or reconciliation concept. |
| No person-to-person edge from an AI classification; keep a description and a separate hypothesis (GS:11) | The sequence edges run message to message, not person to person, so the letter of GS:11 holds. They still put an interpretation of one party's intent straight on an edge, with no description, alternatives or review, which is what GS:11 and GS:76 warn against. `supports_factor.evidentiary_weight 'adverse_opposing'` (G:1290) labels by party. |
| Similarity is never the authority (GS:62, 84) | Edges are created whenever cosine ≥ 0.72 (G:1347). Concepts are one averaged point (G:1368, 1615). `contradicts` is written on a model "verification" with no review (G:1349). Duplicates are merged by fuzzy text within ±5 minutes (G:1332). |
| AI chats are worked per topic chunk, never single turns, and are context only (CD:58; TR:9) | Gemini first says to classify "at the turn or paragraph level" (G:35). Its final `ai_turn` is a Chonkie chunk with one `role` (G:1188–1190), so a chunk cannot span a user turn and its reply without lying about the role. AI-chat text and vectors sit in the case store (G:1187–1197) and link to events (G:1287). |
| Real names, not role labels (memory `use-real-names`) | `actor.role` is required as self / opposing_party / child / attorney / witness / third_party (G:1156), and ids are `actor:self`, `actor:opposing_party` (G:639). |
| One stable person ID; numbers, accounts and screen names point at it with dates | `actor_handle` has one undated owner and is UNIQUE on (platform, raw_identifier) (G:1159–1163). |
| Raw tables per source keep every field (PLAN:46) | Gemini's earlier answer had per-source tables (G:505–510). The final master spec folds them into one generic `raw_artifact` (G:1168–1182). It keeps the payload but not per-source shape. |
| The merged time-ordered view is a projection (PLAN:49) | `p2p_unified_message` is a written store with `global_seq`, `episode_id` and `platform_hopped` stored on each row (G:1202–1222, 1333–1336). A late-arriving older message forces renumbering. |
| Nothing is immutable until the evidence stage (memory `nothing-immutable-until-evidence`) | Raw tables are headed "IMMUTABLE" (G:1166) and the pointers are called "immutable" (G:1083). No schema enforces it, so this is a stated intent, not a shape. |
| An empty occurrence time means unknown, never a default (GS:55) | `case_event.event_date_utc` is a required datetime (G:1247). |
| Changed definitions create new annotation revisions, without rewriting past runs (GS:86) | `UPSERT type::thing('ontology_concept', $name)` (G:1630) overwrites the concept in place. |
| One source for shared values; no literal fallback (`propria-hard-rules.md`) | The script defaults the model name, the NVIDIA URL, namespace `forensic` and `root`/`root` (G:1367–1376). It calls NVIDIA directly instead of the LiteLLM gateway (`propria-environment.md`). |

## 6. Where Gemini's SurrealQL is wrong or would not run on 4.0.1

**Checked with the 4.0.1 parser and the docs:**

| Problem | Lines | Corrected form | Evidence |
|---|---|---|---|
| `SEARCH ANALYZER` | G:659–660, 830, 859, 877, 1197, 1222, 1240 | `… FIELDS content FULLTEXT ANALYZER forensic_en BM25 HIGHLIGHTS;` | Parser: "Unexpected token" at `SEARCH`. Docs 2.x→3.x item 7: "Will break". The corrected form parses. |
| `type::thing(…)` | G:1630, 1690 | `UPSERT type::record('ontology_concept', $name) CONTENT { … };` | Parser: "Invalid function/constant path, did you maybe mean `type::record`". Docs: `type::thing` → `type::record`. |
| HNSW on a 2048 vector typed `array<float>` | G:1141, 1143 and the others | `TYPE array<float, 2048>`, as on the live `propria/index.chunk` and `probata/docs.chunk` | Both forms parse. The typed length rejects a wrong-size vector at write time. That rejection is untested. |

**Export damage, not Gemini's fault.** After a "Use code with caution." line, the export lost the angle-bracket contents. That left bare `option`, `array` and `record` (G:1177–1179, 1194, 1208–1209, 1213–1217, 1232, 1237, 1255, 1258, 1265). Bare `option;` fails the parser ("expected <"). The first master copy has the full forms (G:810–812, 827, 841–850), and those parse.

**Hypotheses, not tested:**

- **HNSW on an optional vector** (`option<array<float>>`, G:1194, 1217, 1237, 1258). It parses. Whether 4.0.1 skips rows whose vector is NONE was not tested, because that needs writes. The side-table shape in 3c avoids the question.
- **HNSW on `ontology_concept`** (G:1143) indexes about 8 rows. The 4.x docs say `<|K,EF|>` needs an index, and from 4.0.1 it errors without one. For 8 rows, a brute-force `<|3,COSINE|>` needs no index.

**Design faults that are not syntax:**

- `escalated_to.trigger_ref` (G:1280) repeats what the chain of `in` and `out` already says.
- The relations are not ENFORCED (G:1270–1289). `FROM … TO` parses on 4.0.1. House style is `IN … OUT … ENFORCED`.
- `global_seq` across every platform (G:1207) must be renumbered whenever an older message arrives.
- The 4.0 docs say that without `ORDER BY`, results come in no particular order. Any reader that relies on `global_seq` must still sort.

## 7. Vectors: what Gemini assumes, what ours uses, where vectors live

- **Gemini assumes** `nvidia/nemotron-3.5-embed-1b`, 2048 dimensions, cosine, HNSW, `passage` for stored text and `query` for queries (G:381–390, 1084–1087).
- **The model and size match Matt's decision.** Memory `embedding-model-is-nemotron-35-embed-1b` records the model as decided, at 2048 dimensions, probed live on 2026-11-24. I did not check Gemini's claim that screenshots embed in the same space (G:390).
- **Where vectors live today (LIVE, read-only):**
  - `propria/index.chunk`: HNSW 2048, COSINE, F32, EFC 200, M 16. The field is `embedding array<float, 2048>`, with `model` on each row and `locators`. It holds rows. The table comment says "search vectors + file locators, one record per content_hash; no text".
  - `probata/docs.chunk` (Docstore): HNSW 2048, COSINE, F32, plus FULLTEXT on `text` and `search_text`. These are documentation, not case data.
  - `propria/platform.chunk` and `turn`: FULLTEXT only, no vector field, 0 rows.
  - `brain/brain_tenant_context`: no HNSW on `source_chunk` or `knowledge_fact`. I checked only those two tables.
  - `analysis/main`: no HNSW, by two pieces of evidence. No applied Analysis or Reference file contains `HNSW`, `DIMENSION` or `vector::` (a search of every `.surql` under `surreal-graph-design-20261116` found 0 matches). Live `INFO FOR TABLE` on `message`, `claim` and `behavior_definition` shows FULLTEXT and plain indexes only. A scan of every live table's indexes failed (`INFO FOR TABLE type::table(…)` is refused), so the live evidence covers those three tables plus the file evidence.
- **Not checked for vectors:** the other `brain/brain_tenant_context` tables, `brain/brain_system`, `intake/context`, `probata_memory`, `analysis/geo` and `analysis/geo2`, and `propria/main`.
- **The vector home for case Analysis is undecided** (D12, P4R:44). Section 3c gives both options.
- **The model name** belongs in one shared setting (memory, and `propria-hard-rules.md`). The DDL above stores it as data on each row. The only literal is `DIMENSION 2048`, which the index syntax requires.

## 8. What I assumed that the owner did not say

- The sorter (CD:54–71) will be adopted. `message_window` and `definition_example` are gaps only if it is.
- One `embedding` table for messages and windows, rather than one table per kind, relying on the documented in-traversal filtering. Recall with that filter is not measured.
- Option A (side table in `analysis/main`) and Option B (`propria/index`) are the only two sensible vector homes.
- `REFERENCE ON DELETE CASCADE` from `embedding` to its target, and `REJECT` from `message_window` to its messages. `message` is "rebuildable" (P03:11). If a rebuild deletes and recreates messages, `REJECT` would block that rebuild. The right reference behaviour depends on how the projection rewrites rows.
- `definition_example` lives in `analysis/main` next to the message vectors, not in `reference/case` where the definitions are owned.
- The names and value lists I chose: `role 'example' | 'exclusion'`, `origin 'public_dataset' | 'approved_case_unit'`, `statement_setting` as free text, and `depicts` as the edge name.
- The merged view drops the higher-id side of a confirmed `same_message` pair. This follows the "in = lower id" comment (P03:15).
- Treating the ±15 lookup as by thread first and cross-platform second.
- That "no hashing in working steps" may be the newer ruling over P03:106. I did not decide it.
- Which `ep_*` definitions are later-pass. I named four. The split is Matt's.
- A stored `target_kind` field on `embedding`, computed by `record::tb(target)`, plus an index on (kind, model).
- Not done: no Engram search or record, no Docstore related-updates check, and no history sweep across the other lanes. The brief was read-only and scoped to these files. No commit was made.
