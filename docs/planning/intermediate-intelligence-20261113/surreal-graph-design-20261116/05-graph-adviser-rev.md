# 05 Graph adviser, revision 1: §3 DDL and §4 queries with the 4.0.1 specialist's verdicts applied

> Byline: Claude Code · Opus 5.5 (surreal-graph-adviser) · 2026-11-16. Matt's 2026-11-17 rulings folded in: Claude Code · Opus · 2026-11-17 (still advice; nothing parse-checked, nothing applied)
>
> - **Advice only.** No DDL was applied and nothing was written to any database. Engram was not written.
> - **One revision, no redesign.** This replaces §3 and §4 of `03-graph-adviser.md`. Every other section stands, except where §3 or §4 below names a change.
> - **Ground truth:** `04-specialist.md`, whose sources are server-emitted 4.0.1 DDL and the 4.0.1 docs. Its fetched copies are in `docs/` in this folder.
> - **Disagreements:** none rejected. Where the specialist offered two fixes, the one I picked is named in the change log (§3 of this file).

## Answer first

1. **Every WRONG form is fixed:**
   - array-element indexes use `.*`;
   - no ID order is relied on for time;
   - `!` replaces `NOT`;
   - plain objects on SCHEMAFULL tables are nested definitions or FLEXIBLE;
   - `array::union` calls are nested;
   - `$before` and `$after` are renamed;
   - `same_message` is read in both directions.
2. **Untested forms are avoided where a safe, live-proven form exists:**
   - top-level `occurred_start` and `occurred_end` VALUE fields replace the nested-path index;
   - an event replaces `$before` in ASSERT;
   - a side table carries the required geometry for SPATIAL;
   - `lane_mismatch` OUT avoids relation tables by pointing at `position`;
   - every node position is written `(?)`;
   - `anchors` uses the live nested-field house style, so `anchors.*.source` can be collected and indexed.
3. **The hash premise changes (A26).** `source_file` is keyed by the catalog's initial file hash, **whatever algorithm the catalog holds**; the live hints say sha1. Geo's `export` (keyed by sha256) is joined through a link, not through equal IDs. New lettered decision D13; D5 is restated.
4. **What is still untested:** 10 forms, each with the exact later check (§1 legend, and §3 "Still UNTESTED").
5. **Matt's rulings of 2026-11-17 are part of this design** (next section). They override `03` wherever `03` says otherwise (§4 lists each override).

## Matt's rulings in this design

Matt's words are verbatim, copied from `README.md`. Everything after "Here:" is how this design applies them; choices that are Claude's and not his are labelled **[Claude]**.

**1. Parties: actual names, one flag for devices that were not his.**
- Matt, 2026-11-17 00:00 EST: "ok My preference would be to be as unambiguous as possible. So using fucking actual God damn names would be ideal. Maybe we add a flag for first party devices. Just so it's easier to query later."
- 00:01: "Or rather 3rd party. Access Katrina's devices. As if they're not mine. There's fewer of those. There's fewer instances of. Potential evidence that. Did not belong to me that I now have. Does that make sense?"
- 00:02: "It would just be easier to flag the few instances of hers rather than flagging 85% of the corpus. That's mine'" and "Because it triggers all kinds of different things anyways down the road. Explanations on how I got it, extra legal steps, there's all kinds of shit. So it it. It's best to flag those anyways."
- Here:
  - No first-party, second-party or third-party label is stored anywhere. Every device names its holder through `holder_of` (`person:matt_salem`, `person:katrina_kinzel`); every `source_file` and `message` carries `holder` as a person link; senders and receivers are `identifier` rows, named through `identifies` (§1.1, §1.3).
  - One flag on `device` (a phone, a computer or an account export): `third_party_device`, true when the device or account did not belong to Matt Salem and he now has it (Katrina Kinzel's devices). Unflagged means his own. **[Claude]** the name `third_party_device`; one flag, on `device` only, read through `message.device` and `source_file.device`.
  - A flagged source needs how and when Matt got it: `source_file.acquired_at` and `source_file.acquisition_method` (§1.3). The extra legal steps it triggers are not designed here.
  - An unknown number stays the raw number: an `identifier` row with no `identifies` edge, never a placeholder person (Matt 19:41: "or you just use the number").
  - The one reference table of his and her numbers and aliases (Matt 19:42) is `identifier` in `reference/case`. **[Claude]** the person behind each number is the edge `identifies` (with `valid_from`/`valid_to`, because a number can change hands), not a column on `identifier`.

**2. AI chats: only the kept derivative works go to analysis.**
- Matt, 2026-11-17 05:24 EST: "The only thing that really goes into analysis. AI chats is the derivative works, the things that we're creating in the. Intermediate fucking creations plan. It's the works. That make it. To the next step. I don't need the fucking chats. The knowledge within them, that's fucking it."
- Here:
  - From AI chats the analysis home holds only the kept typed objects and Conversation Analysis Packets the handoff defines (`../handoff-original/Codex_Graph_Handoff/`, mapped in `../COVERAGE.md`): the knowledge tables of §1.4. No chat turns and no conversation text. The `chat_turn` table is gone from this design.
  - Each kept item carries a pointer back to its words in the context store: `context_anchors.*` = platform, account, export, conversation, turn, span (§1.4). Plain values, because a link cannot cross databases.
  - The full export, every field, stays in the context store the Brain reads (`propria/platform`). No table there holds every field today: the populated AI-chat rows are typed intermediate records (`context_record` 225, `source_account` 153, `source_span` 214, in `intermediate_revision`; `01-analyst.md`, `../COVERAGE.md` T01), and the defined `conversation` and `turn` tables are empty and keep only role, content, time, attachments and `native_json_pointer`. So the all-fields table is a new one, named **`ai_chat_record`** **[Claude: name and shape]**: one row per JSON object in the export (each conversation, each mapping node, `user.json`, each shared conversation and group chat), every field verbatim, id = `[export initial hash, archive member path, JSON pointer]`, with `export`, `conversation_id` and `node_id` also stored as fields and indexed together, so a `context_anchors` pointer (export, conversation, turn) resolves to exactly one row. `turn.native_json_pointer` points into it. Its DDL belongs to the context store's schema (`modules/Consignatio/ContainerStudio/schema/platform_store.surql`), not to this design.
  - **[Claude]** a kept item keeps its own contract fields, including the span's `exact_text` (required by `analytical_record.schema.json`) and `claim.quote`. Those are the words the knowledge was taken from, not the chat. If Matt wants no chat words in analysis at all, both fields drop and the pointer alone remains.
  - Created works (letters, motions, drafts) go to reference: `draft_work` and `draft_revision` (§1.1), each pointing back with the same pointer values.

**3. Hashes.**
- Matt, 2026-11-16 02:11 (`docs/OWNER-RULES.md` "Cumulative SMS backups"): "fucking hash them. I'm talking about a file that's literally bite for byte identical, just with a couple extra days." 02:12: "We're only normalizing one version. Per side of the conversation." 02:13: "Just index that shit. If it's a … same. Hash it to be sure, and then … get rid of it."
- Here:
  - `record_sha256` on each raw SMS, MMS and call record stands: it is how a record is confirmed identical across cumulative backups.
  - A decoded MMS attachment is a file of its own; its sha256 is that file's initial hash (D11, §4).
  - The body sha256 inside `match_key` (D4b) is kept: **[Claude] default under Matt's 02:11–02:13 ruling; vetoable** (§4).

**4. Home: `analysis/main`.**
- Matt, 2026-11-17 03:2x EST: "What the fuck did the fucking surreal specialist fuck? Fucking recommend." The recommendation (this adviser, confirmed by the specialist) is `analysis/main`.
- His earlier words on the home stay in view, because they point at geo: 2026-11-16 21:53, "you were supposed to build the analysis databases in the analysis database next to the fucking Geo. stuff. That was … the contract." `analysis/main` sits in the same `analysis` namespace as geo, and geo moves into it once the hold lifts.
- Here: every table in §1.2–§1.7 is built in `analysis/main`. Moving geo into it waits on Matt's hold (2026-11-16 11:22, "nothing moves yet"). Nothing here needs the move first: geo endpoints are added later by widening (C15), and until then the GPS lane is read from the geo database by a second statement (§2 (c), (h)).

**5. SMS Backup & Restore fields come from SyncTech's field page, not from memory or a file scan.**
- Matt, 2026-11-17 03:2x EST: "Do you have the schema? You have a code, a key, you have every fucking field that there is without anything in it. You literally have it defined. That's what's pissing me the fuck off. It's not a question. There's no analysis needed. You have the fucking shit from the fucking company. So no, you don't have the fucking permission."
- Here: §1.3 "Where the SMS Backup & Restore fields come from".

**[Claude] choices made while applying these rulings (each vetoable by Matt):**
- the flag's name `third_party_device`, on `device` only;
- `holder` (a person link) on `source_file` and `message`, and `acquisition_method` on `source_file`;
- `identifies` as an edge, not a column on `identifier`;
- the context store's all-fields table `ai_chat_record`, its id and its `(export, conversation_id, node_id)` lookup;
- `context_anchors` as a second array beside `anchors`, the `*_context_conv` index, and the array-keyed ID for AI-chat items (`claim:[[platform, account, conversation, turn], …]`);
- the `recovered_from.*` pointer fields on `draft_work` and `draft_revision`;
- keeping `claim.quote` and the span's `exact_text`;
- `source_file.xml_root_element`, `xml_root`, `xml_prolog` as the home of root attributes, the leading comment and the stylesheet line;
- `part.data` kept as the decoded file (`parts.*.file`, `parts.*.relative_path`), not repeated as a base64 string, and counted as captured on that basis;
- the "Other columns" in `extra` or the FLEXIBLE part and address objects, not as declared fields;
- the name "completeness check" for the per-ingest attribute check;
- D1 option (C), building in geo or geo2, is no longer offered;
- in `06`: the geo move as the last build step, and D13 added to Matt's open decisions. Messages go in raw with all data; `source_provenance` holds who and when (file, person, alias, time, sender, receivers, known date); `message` and `call` are the basics, one row per message per side, projected from raw + provenance + identity. Only conversations Matt selects in the SBV preview get rows here (`thread.selection`). Messages never go through the Brain.

## Tag legend

| Tag | Meaning |
|---|---|
| **[SEEN LIVE: t.f]** | The same form, as the server prints it, on that table and field of this 4.0.1 server (`spec_read_out.txt`, `geo_info_out.txt`) |
| **[DOCUMENTED: page]** | A surrealdb.com/docs page, current for 4.0.1, fetched 2026-11-16 by the specialist (`docs/` here) |
| **[UNTESTED: check]** | Not seen live and not settled by the docs. The bracket names the exact check, run on an authorized fixture |

**A statement with no trailing tag is a plain form seen live:**
- `DEFINE TABLE t TYPE NORMAL SCHEMAFULL COMMENT '…' PERMISSIONS NONE` [SEEN LIVE: geo2 `person`, `export`];
- `DEFINE FIELD f ON t TYPE string | int | bool | float | datetime | array<string>`, and `none | <those>` [SEEN LIVE: `export.loaded_at`, `export.device`, `visited.level`, `review_flag.reviewed`];
- `DEFAULT time::now()` [SEEN LIVE: `geo_source.loaded_at`];
- a literal union such as `'a' | 'b'` [SEEN LIVE: geo2 `position.kind`].

**Script rules** (specialist E2, E3, C14; [DOCUMENTED: define/table, define/field, define/type, statements_transactions, http-protocol]):
- Use `OVERWRITE` for tables, fields, indexes and events, and `IF NOT EXISTS` for types and analyzers.
- Types and analyzers come first in **each** database, because both are per database.
- One `BEGIN … COMMIT` per layer, each request under 1 MiB.
- Before applying, name the applying user and confirm its role. `propria_admin`'s role is unverified (E4).
- Expect INFO to print `option<x>` as `none | x`, `IN` as `INSIDE`, and `BM25` as `BM25(1.2,0.75)`, to back-quote `value`, and to add `x.*` element definitions (C16).

---

## 1. Corrected §3 DDL

### 1.1 `reference/case` (proposal; created explicitly, never through `USE`)

```surql
DEFINE NAMESPACE IF NOT EXISTS reference;                                  -- [DOCUMENTED: statements_use hazard; define overview]
USE NS reference; DEFINE DATABASE IF NOT EXISTS case;                     -- then INFO FOR NS reference to confirm (E4)
USE NS reference DB case;

-- Types first (per database)  [DOCUMENTED: statements_define_type "since 4.0.0", "a field that names a missing type is refused"]
DEFINE TYPE IF NOT EXISTS time_bound AS {
  start: none | datetime, end: none | datetime,
  precision: 'exact' | 'day' | 'month' | 'year' | 'season' | 'range' | 'relative' | 'unknown',
  stated_words: none | string,
  relative_anchor: none | record,
  relative_offset: none | string,
  tz_name: none | string, tz_offset_min: none | int, tz_source: none | string,
  basis: none | string
};   -- object type with record member [DOCUMENTED: define/type]; shape like live `provenance` [SEEN LIVE: geo2 TYPE provenance]
DEFINE TYPE IF NOT EXISTS postal_address AS { street: none | string, city: none | string, region: none | string, postal_code: none | string, country: none | string };
DEFINE ANALYZER IF NOT EXISTS case_text TOKENIZERS BLANK,CLASS,PUNCT FILTERS LOWERCASE, ASCII, SNOWBALL(ENGLISH);   -- [SEEN LIVE: propria/platform ANALYZER platform_text]

BEGIN;
DEFINE TABLE OVERWRITE person TYPE NORMAL SCHEMAFULL COMMENT 'A real person in the case; id is the full-name key (person:katrina_kinzel kept from geo). Revised, never deleted' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE name       ON person TYPE string;                  -- [SEEN LIVE: geo2 person.name]
DEFINE FIELD OVERWRITE role       ON person TYPE none | string;
DEFINE FIELD OVERWRITE ref_rev    ON person TYPE int DEFAULT 1;           -- new, empty table: plain form is fine (C3 applies only to populated tables)
DEFINE FIELD OVERWRITE changed_at ON person TYPE datetime VALUE time::now();   -- [SEEN LIVE: platform container.updated_at]
DEFINE FIELD OVERWRITE changed_by ON person TYPE none | string;
DEFINE FIELD OVERWRITE retired    ON person TYPE bool DEFAULT false;     -- [SEEN LIVE: geo2 review_flag.reviewed DEFAULT false]

DEFINE TABLE OVERWRITE identifier TYPE NORMAL SCHEMAFULL COMMENT 'The one table of Matt Salem''s and Katrina Kinzel''s numbers and aliases (Matt 19:42); an unknown number is just this row, with no identifies edge (Matt 19:41). id = [kind, normalized_value]' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE kind             ON identifier TYPE 'phone' | 'email' | 'account' | 'handle' | 'short_code' | 'device_line' | 'ai_assistant';
DEFINE FIELD OVERWRITE normalized_value ON identifier TYPE string;     -- renamed from `value` (C7)
DEFINE FIELD OVERWRITE platform         ON identifier TYPE none | string;
DEFINE FIELD OVERWRITE created_by       ON identifier TYPE 'registry_import' | 'contacts_file' | 'message_projection' | 'matt';
DEFINE FIELD OVERWRITE first_seen       ON identifier TYPE none | string COMMENT 'source_file key where first seen';
DEFINE FIELD OVERWRITE ref_rev          ON identifier TYPE int DEFAULT 1;

DEFINE TABLE OVERWRITE identifies TYPE RELATION IN identifier OUT person ENFORCED SCHEMAFULL PERMISSIONS NONE;   -- [SEEN LIVE: geo2 recorded/visited RELATION … ENFORCED]
DEFINE FIELD OVERWRITE valid_from ON identifies TYPE none | datetime;
DEFINE FIELD OVERWRITE valid_to   ON identifies TYPE none | datetime;
DEFINE FIELD OVERWRITE state      ON identifies TYPE 'confirmed' | 'from_contacts' | 'proposed';
DEFINE FIELD OVERWRITE basis      ON identifies TYPE string;
DEFINE FIELD OVERWRITE source     ON identifies TYPE none | record;      -- untyped record [SEEN LIVE: geo2 review_flag.about TYPE record]
DEFINE FIELD OVERWRITE ref_rev    ON identifies TYPE int DEFAULT 1;
DEFINE INDEX OVERWRITE identifies_person ON identifies FIELDS out, valid_from;   -- index on relation out [SEEN LIVE: geo2 visited_place (out, start)]

DEFINE TABLE OVERWRITE device TYPE NORMAL SCHEMAFULL COMMENT 'A phone, computer or account export; id from the casevault device folder, approved at P1' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE kind       ON device TYPE 'phone' | 'computer' | 'account_export';
DEFINE FIELD OVERWRITE native_key ON device TYPE string;
DEFINE FIELD OVERWRITE line       ON device TYPE none | record<identifier>;     -- [SEEN LIVE: geo2 export.person TYPE none | record<person>]
DEFINE FIELD OVERWRITE model_name ON device TYPE none | string;
DEFINE FIELD OVERWRITE third_party_device ON device TYPE bool DEFAULT false
  COMMENT 'True when the device or account did not belong to Matt Salem and he now has it (Katrina Kinzel''s devices); unflagged = his own (Matt 2026-11-17 00:00-00:02). [Claude] name';   -- same form as person.retired [SEEN LIVE: geo2 review_flag.reviewed DEFAULT false]
DEFINE FIELD OVERWRITE ref_rev    ON device TYPE int DEFAULT 1;

DEFINE TABLE OVERWRITE holder_of TYPE RELATION IN person OUT device ENFORCED SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD OVERWRITE valid_from ON holder_of TYPE none | datetime;
DEFINE FIELD OVERWRITE valid_to   ON holder_of TYPE none | datetime;
DEFINE FIELD OVERWRITE basis      ON holder_of TYPE string;
DEFINE FIELD OVERWRITE decision   ON holder_of TYPE none | record;
DEFINE FIELD OVERWRITE ref_rev    ON holder_of TYPE int DEFAULT 1;
DEFINE INDEX OVERWRITE holder_of_device ON holder_of FIELDS out, valid_from;   -- C13: query (f) reads holder_of by out

DEFINE TABLE OVERWRITE behavior_definition TYPE NORMAL SCHEMAFULL COMMENT 'Versioned data (Graph_Semantics:74); id = [code, version]' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE kind               ON behavior_definition TYPE 'descriptive_category' | 'broader_hypothesis';
DEFINE FIELD OVERWRITE name               ON behavior_definition TYPE string;
DEFINE FIELD OVERWRITE description        ON behavior_definition TYPE string;
DEFINE FIELD OVERWRITE inclusion_criteria ON behavior_definition TYPE array<string>;
DEFINE FIELD OVERWRITE exclusion_criteria ON behavior_definition TYPE array<string>;
DEFINE FIELD OVERWRITE examples           ON behavior_definition TYPE array<string>;
DEFINE FIELD OVERWRITE scope              ON behavior_definition TYPE string;      -- [UNTESTED: `scope` as a bare field name; read INFO FOR TABLE after define]
DEFINE FIELD OVERWRITE evaluation_notes   ON behavior_definition TYPE array<string>;
DEFINE FIELD OVERWRITE status             ON behavior_definition TYPE 'draft' | 'approved' | 'retired';
DEFINE FIELD OVERWRITE approved_at        ON behavior_definition TYPE none | datetime;
DEFINE FIELD OVERWRITE ref_rev            ON behavior_definition TYPE int DEFAULT 1;

DEFINE TABLE OVERWRITE parse_key TYPE NORMAL SCHEMAFULL COMMENT 'A resource file used to parse or extract; own home, never a package member; id = the file''s catalog initial hash' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE kind          ON parse_key TYPE string;
DEFINE FIELD OVERWRITE b2_key        ON parse_key TYPE none | string;
DEFINE FIELD OVERWRITE b2_version_id ON parse_key TYPE none | string;
DEFINE FIELD OVERWRITE entries       ON parse_key TYPE array<object> FLEXIBLE COMMENT 'Every entry, every field, as read';   -- [DOCUMENTED: define/field "Flexible data types"]; FLEXIBLE object [SEEN LIVE: geo2 visited.raw]

DEFINE TABLE OVERWRITE draft_work TYPE NORMAL SCHEMAFULL COMMENT 'A created work for the legal side; never removed (Matt 19:58); id = the live item_id' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE title        ON draft_work TYPE string;
DEFINE FIELD OVERWRITE purpose      ON draft_work TYPE string;
DEFINE FIELD OVERWRITE audience     ON draft_work TYPE string;
DEFINE FIELD OVERWRITE work_kind    ON draft_work TYPE string;
DEFINE FIELD OVERWRITE branch_names ON draft_work TYPE array<string>;     -- [SEEN LIVE: geo2 export.file_names]
DEFINE FIELD OVERWRITE recovered_from ON draft_work TYPE array<object> DEFAULT [];                    -- nested house style [SEEN LIVE: platform package.members.*]
   -- pointer into the context store (ai_chat_record in propria/platform): plain values, a link cannot cross databases [DOCUMENTED: record-links]
DEFINE FIELD OVERWRITE recovered_from.*.platform     ON draft_work TYPE string;
DEFINE FIELD OVERWRITE recovered_from.*.account      ON draft_work TYPE none | string;
DEFINE FIELD OVERWRITE recovered_from.*.export       ON draft_work TYPE string COMMENT 'The export file''s catalog initial hash';
DEFINE FIELD OVERWRITE recovered_from.*.conversation ON draft_work TYPE string;
DEFINE FIELD OVERWRITE recovered_from.*.turn         ON draft_work TYPE string COMMENT 'Native node id';
DEFINE FIELD OVERWRITE recovered_from.*.cp_start     ON draft_work TYPE none | int;
DEFINE FIELD OVERWRITE recovered_from.*.cp_end       ON draft_work TYPE none | int;
DEFINE FIELD OVERWRITE recovered_from.*.generation   ON draft_work TYPE none | string;

DEFINE TABLE OVERWRITE draft_revision TYPE NORMAL SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD OVERWRITE work   ON draft_revision TYPE record<draft_work> REFERENCE ON DELETE REJECT;  -- [SEEN LIVE: platform chunk.package … REFERENCE ON DELETE REJECT]
DEFINE FIELD OVERWRITE branch ON draft_revision TYPE string;
DEFINE FIELD OVERWRITE parent_draft_revisions ON draft_revision TYPE array<record<draft_revision>> DEFAULT [];   -- [SEEN LIVE: platform brain_link.chunks array<record<chunk>>]
DEFINE FIELD OVERWRITE content ON draft_revision TYPE string;          -- [SEEN LIVE: platform turn.content]
DEFINE FIELD OVERWRITE status  ON draft_revision TYPE 'rough' | 'working' | 'reviewed' | 'approved_for_scope' | 'abandoned' | 'issued';
DEFINE FIELD OVERWRITE strategy_basis ON draft_revision TYPE array<record> DEFAULT [];   -- untyped array<record> [DOCUMENTED: record-ids option<array<record>>]
DEFINE FIELD OVERWRITE approval_refs  ON draft_revision TYPE array<record> DEFAULT [];
DEFINE FIELD OVERWRITE recovered_from ON draft_revision TYPE array<object> DEFAULT [];
-- recovered_from.*.platform / .account / .export / .conversation / .turn / .cp_start / .cp_end / .generation: as on draft_work
DEFINE INDEX OVERWRITE draft_revision_content ON draft_revision FIELDS content FULLTEXT ANALYZER case_text BM25(1.2,0.75);   -- [SEEN LIVE: platform created_work_content]
-- content_sha256 (models.py:178) not defined: D4a

DEFINE TABLE OVERWRITE reference_revision TYPE NORMAL SCHEMAFULL COMMENT 'Each earlier state of a reference row; id = [ref_row, ref_rev]' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE ref_row     ON reference_revision TYPE record;        -- renamed from `row` (C7)
DEFINE FIELD OVERWRITE ref_rev     ON reference_revision TYPE int;
DEFINE FIELD OVERWRITE payload     ON reference_revision TYPE object FLEXIBLE;   -- [SEEN LIVE: geo2 verified_place_revision.payload]
DEFINE FIELD OVERWRITE recorded_at ON reference_revision TYPE datetime DEFAULT time::now();
DEFINE INDEX OVERWRITE reference_revision_unique ON reference_revision FIELDS ref_row, ref_rev UNIQUE;   -- [SEEN LIVE: geo2 verified_place_revision_unique]

-- Stale-copy guard, used on reference tables and every copy (A7: event form instead of $before in ASSERT)
DEFINE EVENT OVERWRITE ref_rev_monotonic ON person WHEN $event = 'UPDATE' AND $after.ref_rev < $before.ref_rev
  THEN { THROW 'stale ref_rev' };   -- [SEEN LIVE: platform membership_revision_immutable ($before in WHEN, THROW)]
-- same event on identifier, identifies, device, holder_of, behavior_definition, draft_work, draft_revision
COMMIT;
```

### 1.2 Analysis home (`analysis/main`): types, analyzer and reference copies

```surql
USE NS analysis DB main;
-- the two reference types again (types are per database) + case_text analyzer, as in 1.1
DEFINE TYPE IF NOT EXISTS time_bound AS { … same as 1.1 … };
DEFINE TYPE IF NOT EXISTS postal_address AS { … same as 1.1 … };
DEFINE TYPE IF NOT EXISTS place_ref AS { name: none | string, address: none | postal_address, location: none | record, place: none | record };
   -- C2: replaces bare `object`. `record` until geo's location/place exist in this database [DOCUMENTED: define/type]
DEFINE TYPE IF NOT EXISTS item_provenance AS {
  origin: 'human_account' | 'document_extraction' | 'ai_proposal' | 'human_analysis' | 'deterministic_check',
  author: string, run: none | string, recipe_version: none | string, model_name: none | string
};   -- C2: `brain` moved out to a FLEXIBLE top-level field
DEFINE ANALYZER IF NOT EXISTS case_text TOKENIZERS BLANK,CLASS,PUNCT FILTERS LOWERCASE, ASCII, SNOWBALL(ENGLISH);   -- C14
```

**Reference copies** (`person`, `identifier`, `identifies`, `device`, `holder_of`, `behavior_definition`, `draft_work`, `draft_revision`): same DDL as 1.1, with these differences.
- **`person` here must also accept geo's live row** (C3; compatibility 4 refuses a new non-`NONE` field on a populated table). So every field added to it is an **option type**, and the copier always sets them:
  ```surql
  DEFINE FIELD OVERWRITE name       ON person TYPE string;                -- unchanged live field [SEEN LIVE: geo2 person.name]
  DEFINE FIELD OVERWRITE role       ON person TYPE none | string;
  DEFINE FIELD OVERWRITE ref_rev    ON person TYPE none | int;
  DEFINE FIELD OVERWRITE changed_at ON person TYPE none | datetime;
  DEFINE FIELD OVERWRITE changed_by ON person TYPE none | string;
  DEFINE FIELD OVERWRITE retired    ON person TYPE none | bool;
  DEFINE FIELD OVERWRITE copied_at  ON person TYPE none | datetime VALUE time::now();   -- [SEEN LIVE: platform container.updated_at VALUE time::now()]
  ```
  - Option types were chosen over `MIGRATE EXISTING ROWS` because the order of the geo import and this DDL is not fixed, and option types work in either order.
  - The `MIGRATE EXISTING ROWS AS … USING …` form [DOCUMENTED: define/field "Migrating existing records"] stays the alternative, if Matt wants these fields required.
- **Every other copy table** is new and empty here, so it gets the 1.1 fields plus `copied_at TYPE datetime VALUE time::now()`.
- **Each copy table gets the `ref_rev_monotonic` event.**

### 1.3 Sources and messaging

```surql
BEGIN;
DEFINE TABLE OVERWRITE source_file TYPE NORMAL SCHEMAFULL COMMENT 'One original file adopted into a container; id = the catalog''s initial file hash (D13); geo export linked, not id-equal' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE initial_hash_algo ON source_file TYPE 'sha1' | 'sha256' COMMENT 'Which hash the id is (A26)';
DEFINE FIELD OVERWRITE container_id   ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE package_id     ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE catalog_key    ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE b2_bucket      ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE b2_key         ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE b2_version_id  ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE file_name      ON source_file TYPE string;
DEFINE FIELD OVERWRITE format         ON source_file TYPE string;          -- [SEEN LIVE: geo2 export.format]
DEFINE FIELD OVERWRITE mime           ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE size_bytes     ON source_file TYPE int;
DEFINE FIELD OVERWRITE fs_created_at  ON source_file TYPE none | datetime;
DEFINE FIELD OVERWRITE fs_modified_at ON source_file TYPE none | datetime;
DEFINE FIELD OVERWRITE fs_accessed_at ON source_file TYPE none | datetime;
DEFINE FIELD OVERWRITE embedded       ON source_file TYPE object FLEXIBLE DEFAULT {};   -- [SEEN LIVE: geo2 visited.raw object FLEXIBLE]
DEFINE FIELD OVERWRITE embedded_extra ON source_file TYPE object FLEXIBLE DEFAULT {};
-- SMS Backup & Restore XML file level. [Claude] home and names; values verbatim
DEFINE FIELD OVERWRITE xml_root_element ON source_file TYPE none | string COMMENT 'smses or calls';
DEFINE FIELD OVERWRITE xml_root       ON source_file TYPE none | object FLEXIBLE
  COMMENT 'Every root-element attribute verbatim under its own name';   -- [SEEN LIVE: geo2 visited.derived none | object FLEXIBLE]
   -- declared sub-fields under a `none | object FLEXIBLE` parent: [UNTESTED: U10]
DEFINE FIELD OVERWRITE xml_root.count       ON source_file TYPE none | string COMMENT 'Records the file declares; reconciled on every ingest';
DEFINE FIELD OVERWRITE xml_root.backup_set  ON source_file TYPE none | string COMMENT 'Shared by every file of one backup run';
DEFINE FIELD OVERWRITE xml_root.backup_date ON source_file TYPE none | string COMMENT 'Java date, milliseconds';
DEFINE FIELD OVERWRITE xml_root.type        ON source_file TYPE none | string COMMENT 'archive, on Archive backups only';
DEFINE FIELD OVERWRITE xml_prolog ON source_file TYPE none | object FLEXIBLE COMMENT 'The leading XML comment (app version, creation time) and the xml-stylesheet line, verbatim';   -- sub-fields [UNTESTED: U10]
DEFINE FIELD OVERWRITE xml_prolog.comment    ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE xml_prolog.stylesheet ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE parent_file    ON source_file TYPE none | record<source_file> REFERENCE ON DELETE REJECT;   -- [SEEN LIVE: geo2 track_point.track none | record<track> … REFERENCE ON DELETE REJECT]
DEFINE FIELD OVERWRITE parent_relation ON source_file TYPE none | 'mms_part' | 'sidecar' | 'archive_member';
DEFINE FIELD OVERWRITE geo_export     ON source_file TYPE none | record COMMENT 'export:<sha256> after the geo move (then narrow to record<export>)';
DEFINE FIELD OVERWRITE device         ON source_file TYPE none | record<device>;   -- device.third_party_device is the one party flag
DEFINE FIELD OVERWRITE holder         ON source_file TYPE none | record<person> COMMENT 'Whose device or account the file came from, by name (decided at P1; aspect device_holder)';   -- [SEEN LIVE: geo2 export.person none | record<person>]
DEFINE FIELD OVERWRITE platform       ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE account        ON source_file TYPE none | record<identifier>;
DEFINE FIELD OVERWRITE device_timezone ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE tz_source      ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE acquired_at    ON source_file TYPE none | datetime;
DEFINE FIELD OVERWRITE acquisition_method ON source_file TYPE none | string COMMENT 'How Matt got it; needed for every flagged (third_party_device) source';
DEFINE FIELD OVERWRITE discovered_at  ON source_file TYPE none | datetime;
DEFINE FIELD OVERWRITE superseded_by  ON source_file TYPE none | record<source_file> REFERENCE ON DELETE REJECT;
DEFINE INDEX OVERWRITE source_file_geo_export ON source_file FIELDS geo_export;

DEFINE TABLE OVERWRITE sms_backup_sms TYPE NORMAL SCHEMAFULL COMMENT 'One distinct <sms> record of one device in a chosen thread; every attribute verbatim; id = [device, record_sha256]' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE device        ON sms_backup_sms TYPE record<device>;
DEFINE FIELD OVERWRITE record_sha256 ON sms_backup_sms TYPE string;      -- Matt 2026-11-16 02:11 "fucking hash them": confirms identical records across cumulative backups
DEFINE FIELD OVERWRITE package_id    ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE generation    ON sms_backup_sms TYPE string;
DEFINE FIELD OVERWRITE kept_in ON sms_backup_sms TYPE array<object> DEFAULT [];                 -- C1 [SEEN LIVE: platform package.members + members.*]
DEFINE FIELD OVERWRITE kept_in.*.file      ON sms_backup_sms TYPE record<source_file>;       -- nested link: no REFERENCE (refused on nested fields) [DOCUMENTED: record-references]
DEFINE FIELD OVERWRITE kept_in.*.positions ON sms_backup_sms TYPE array<string>;
DEFINE FIELD OVERWRITE multiplicity ON sms_backup_sms TYPE int DEFAULT 1;
-- verbatim attributes: exactly the <sms> attributes SyncTech's field page names
--   (docs/references/files/sms-backup-restore/synctech-xml-fields.md "SMS messages"), in its order, each verbatim under its own name.
--   `read` back-quoted, not renamed, because it is the attribute's own name (C7)
DEFINE FIELD OVERWRITE protocol       ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE address        ON sms_backup_sms TYPE none | string;     -- [SEEN LIVE: geo2 lived_at.address as a field name]
DEFINE FIELD OVERWRITE date           ON sms_backup_sms TYPE none | string;     -- `date` seen unquoted live (C7)
DEFINE FIELD OVERWRITE date_sent      ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE type           ON sms_backup_sms TYPE none | string;     -- `type` seen unquoted live (C7)
DEFINE FIELD OVERWRITE subject        ON sms_backup_sms TYPE none | string;     -- [SEEN LIVE: geo2 export.subject]
DEFINE FIELD OVERWRITE body           ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE toa            ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE sc_toa         ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE service_center ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE `read`         ON sms_backup_sms TYPE none | string;     -- [UNTESTED: back-quoted `read`; read INFO FOR TABLE after define]
DEFINE FIELD OVERWRITE status         ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE locked         ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE sub_id         ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE readable_date  ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE contact_name   ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE s_chat         ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE extra          ON sms_backup_sms TYPE object FLEXIBLE DEFAULT {}
  COMMENT 'Every attribute the page does not name (a newer app version, a phone-specific column), verbatim under its own name (capture guarantee)';
DEFINE FIELD OVERWRITE message ON sms_backup_sms TYPE none | record<message> REFERENCE ON DELETE REJECT;   -- [SEEN LIVE: geo2 track_point.track]
DEFINE INDEX OVERWRITE sms_backup_sms_message   ON sms_backup_sms FIELDS message;
DEFINE INDEX OVERWRITE sms_backup_sms_kept_file ON sms_backup_sms FIELDS kept_in.*.file;   -- A5/C1 [DOCUMENTED: define/indexes "Indexing an array field"]

DEFINE TABLE OVERWRITE sms_backup_mms TYPE NORMAL SCHEMAFULL COMMENT 'One distinct <mms> record; id = [device, record_sha256]' PERMISSIONS NONE;
-- device, record_sha256, package_id, generation, kept_in (+ .*.file, .*.positions), multiplicity, extra, message, both indexes: as sms_backup_sms
-- verbatim attributes, each `none | string`, exactly the <mms> attributes the page names, in its order:
--   address, date, date_sent, msg_box, m_type, `read`, status, locked, sub_id, ct_t, text_only, m_size, m_id, tr_id, restricted,
--   readable_date, contact_name
--   the page's "Other columns" (the phone's own MMS columns, for example sub, sub_cs, ct_l, exp, pri, rr, resp_st) go to `extra`,
--   verbatim under their own names
DEFINE FIELD OVERWRITE parts ON sms_backup_mms TYPE array<object> FLEXIBLE DEFAULT [];          -- C1: the part's "Other columns" (name, chset, cid …) stay in the part, under their own names [DOCUMENTED: define/field FLEXIBLE]
DEFINE FIELD OVERWRITE parts.*.seq   ON sms_backup_mms TYPE none | string;     -- the <part> attributes the page names: seq, ct, cl, text, data
DEFINE FIELD OVERWRITE parts.*.ct    ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE parts.*.cl    ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE parts.*.text  ON sms_backup_mms TYPE none | string;     -- the message text, for text/plain parts; kept as `text`, the attribute's own name [UNTESTED: U2]
   -- `data` (base64): decoded in processing to attachments/<name> beside the XML (E1-ENGINE-DESIGN §2i); the bytes are kept as that file,
   --   not repeated here as a string. [Claude] For the completeness check, `data` counts as captured when `file` and `relative_path` are set
DEFINE FIELD OVERWRITE parts.*.file          ON sms_backup_mms TYPE none | record<source_file>;   -- the decoded attachment; its id is its own initial hash (sha256, D11)
DEFINE FIELD OVERWRITE parts.*.relative_path ON sms_backup_mms TYPE none | string;               -- 'attachments/<name>', relative to the XML's folder (E1 §2i)
DEFINE FIELD OVERWRITE addrs ON sms_backup_mms TYPE array<object> FLEXIBLE DEFAULT [];
DEFINE FIELD OVERWRITE addrs.*.address ON sms_backup_mms TYPE none | string;   -- the <addr> attributes the page names: address, type, charset
DEFINE FIELD OVERWRITE addrs.*.type    ON sms_backup_mms TYPE none | string;   -- 137 from, 151 to, 130 cc, 129 bcc (page)
DEFINE FIELD OVERWRITE addrs.*.charset ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE attachment_files ON sms_backup_mms TYPE array<record<source_file>>
  VALUE parts.*.file.filter(|$f| $f != NONE) ?? [] REFERENCE ON DELETE REJECT;   -- [DOCUMENTED: define/field caption_objects VALUE … REFERENCE]; filter [UNTESTED: closure inside VALUE on 4.0.1]
-- sms_backup_call: same link fields with `call` instead of `message`; verbatim attributes exactly as the page's "Call logs" names them:
--   number, duration, date, type, presentation, subscription_id, subscription_component_name, post_dial_digits, readable_date,
--   contact_name; any other <call> attribute goes to `extra`

-- AI chats: no table here. Chat turns and chat text stay in the context store (propria/platform, all fields in ai_chat_record);
--   analysis holds only the kept derivative works (§1.4), each with context_anchors pointing back (Matt 2026-11-17 05:24)

DEFINE TABLE OVERWRITE source_provenance TYPE NORMAL SCHEMAFULL COMMENT 'Matt 19:38 provenance table; id = [subject, aspect, rev]; ordinary data' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE subject ON source_provenance TYPE record;              -- [SEEN LIVE: geo2 review_flag.about]
DEFINE FIELD OVERWRITE aspect  ON source_provenance TYPE 'device' | 'device_holder' | 'third_party_device' | 'discovered_at' | 'device_timezone' | 'platform'
  | 'account' | 'acquired_at' | 'acquisition_method' | 'thread_counterparts' | 'message_sender' | 'message_recipients' | 'message_thread';
DEFINE FIELD OVERWRITE fact ON source_provenance TYPE object FLEXIBLE COMMENT '{ v: <the value> }; renamed from `value`, wrapped because an object in `any` on SCHEMAFULL is unproven (C2, C7)';
DEFINE FIELD OVERWRITE basis       ON source_provenance TYPE string;
DEFINE FIELD OVERWRITE proposed_by ON source_provenance TYPE string;
DEFINE FIELD OVERWRITE state       ON source_provenance TYPE 'proposed' | 'decided';
DEFINE FIELD OVERWRITE decision    ON source_provenance TYPE none | record<review_decision>;   -- [UNTESTED: link type to a table defined later in the same transaction; or define review_decision first]
DEFINE FIELD OVERWRITE recorded_at ON source_provenance TYPE datetime DEFAULT time::now();

DEFINE TABLE OVERWRITE thread TYPE NORMAL SCHEMAFULL COMMENT 'One chosen conversation thread on one device; id = [device, platform, native_thread_id]' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE device       ON thread TYPE record<device>;
DEFINE FIELD OVERWRITE platform     ON thread TYPE string;
DEFINE FIELD OVERWRITE counterparts ON thread TYPE array<record<identifier>> DEFAULT [];
DEFINE FIELD OVERWRITE is_group     ON thread TYPE bool;
DEFINE FIELD OVERWRITE selection    ON thread TYPE record<review_decision>;
DEFINE INDEX OVERWRITE thread_counterparts ON thread FIELDS counterparts.*;    -- A5/C4 [DOCUMENTED: define/indexes]

DEFINE TABLE OVERWRITE message TYPE NORMAL SCHEMAFULL COMMENT 'One message per side; id = [device, match_key] (match_key from source-written values only)' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE device          ON message TYPE record<device>;   -- device.third_party_device is the one party flag
DEFINE FIELD OVERWRITE holder          ON message TYPE none | record<person> COMMENT 'Who held the device when the message occurred, by name; projected from holder_of';
DEFINE FIELD OVERWRITE thread          ON message TYPE record<thread> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE platform        ON message TYPE string;
DEFINE FIELD OVERWRITE kind            ON message TYPE 'sms' | 'mms' | 'chat' | 'email' | 'other';
DEFINE FIELD OVERWRITE occurred_at     ON message TYPE none | datetime;
DEFINE FIELD OVERWRITE occurred_native ON message TYPE none | string;
DEFINE FIELD OVERWRITE tz_offset_min   ON message TYPE none | int;           -- [SEEN LIVE: geo2 visited.start_offset_min]
DEFINE FIELD OVERWRITE tz_source       ON message TYPE none | string;
DEFINE FIELD OVERWRITE discovered_at   ON message TYPE none | datetime;
DEFINE FIELD OVERWRITE direction       ON message TYPE 'sent' | 'received';
DEFINE FIELD OVERWRITE sender          ON message TYPE record<identifier>;
DEFINE FIELD OVERWRITE recipients      ON message TYPE array<record<identifier>> DEFAULT [];
DEFINE FIELD OVERWRITE counterpart     ON message TYPE none | record<identifier>;
DEFINE FIELD OVERWRITE body            ON message TYPE none | string;
DEFINE FIELD OVERWRITE attachments     ON message TYPE array<record<source_file>> DEFAULT [];
DEFINE FIELD OVERWRITE copies          ON message TYPE int DEFAULT 1;
DEFINE FIELD OVERWRITE sms_records     ON message COMPUTED <~(sms_backup_sms FIELD message);   -- [SEEN LIVE: geo2 track.points COMPUTED <~(track_point FIELD track)]
DEFINE FIELD OVERWRITE mms_records     ON message COMPUTED <~(sms_backup_mms FIELD message);
DEFINE INDEX OVERWRITE message_device_time      ON message FIELDS device, occurred_at;   -- composite [SEEN LIVE: geo2 visited_start (in, start)]
DEFINE INDEX OVERWRITE message_thread_time      ON message FIELDS thread, occurred_at;
DEFINE INDEX OVERWRITE message_counterpart_time ON message FIELDS counterpart, occurred_at;
DEFINE INDEX OVERWRITE message_sender_time      ON message FIELDS sender, occurred_at;
DEFINE INDEX OVERWRITE message_discovered       ON message FIELDS discovered_at;
DEFINE INDEX OVERWRITE message_body ON message FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75);   -- [SEEN LIVE: platform turn_content]
-- call: same shape (device, holder, thread, occurred_at, occurred_native, tz fields, discovered_at, direction, counterpart,
--   duration_s, call_type verbatim, copies, records COMPUTED <~(sms_backup_call FIELD call)) and the same time indexes.

DEFINE TABLE OVERWRITE same_message TYPE RELATION IN message OUT message ENFORCED SCHEMAFULL COMMENT 'Same communication from the other side or another form; in = lower id; Matt decides' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE method         ON same_message TYPE string;
DEFINE FIELD OVERWRITE method_version ON same_message TYPE string;
DEFINE FIELD OVERWRITE basis          ON same_message TYPE object FLEXIBLE;
DEFINE FIELD OVERWRITE state          ON same_message TYPE 'proposed' | 'confirmed' | 'rejected' DEFAULT 'proposed';
DEFINE FIELD OVERWRITE decision       ON same_message TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE same_message_pair ON same_message FIELDS in, out UNIQUE;   -- [SEEN LIVE: geo2 recorded_unique (in, out) UNIQUE]
COMMIT;
```

**Platform side:**
- `msg_index` and `msg_occurrence` stay in `propria/platform`, as in 03 §3d.
- Their `device` and `message` become plain key values, not links. A link cannot point into another database [DOCUMENTED: record-links "Links stay within one database"].

**Where the SMS Backup & Restore fields come from** (Matt's ruling 5 above):
- **Source.** The declared fields of `source_file`'s XML fields, `sms_backup_sms`, `sms_backup_mms` (with `parts.*` and `addrs.*`) and `sms_backup_call` are exactly the attributes SyncTech's official field page names, saved word for word from Matt's paste at `docs/references/files/sms-backup-restore/synctech-xml-fields.md`, together with the export's own key files (`sms.xsl` / `calls.xsl`, the parse keys). They are generated from those files, never from memory, and never by scanning a real export (Matt refused that permission, 2026-11-17). The older mapping, `modules/Probata/probata/docs/reference/sms-backup-restore-xml-fields.md`, defers to that page; this design uses only the page's names and meanings.
- **Fields the page names:**

  | Element | Attributes |
  |---|---|
  | root `<smses>` / `<calls>` (4) | `count`, `backup_set`, `backup_date`, `type` |
  | `<sms>` (17) | `protocol`, `address`, `date`, `date_sent`, `type`, `subject`, `body`, `toa`, `sc_toa`, `service_center`, `read`, `status`, `locked`, `sub_id`, `readable_date`, `contact_name`, `s_chat` |
  | `<mms>` (17) | `address`, `date`, `date_sent`, `msg_box`, `m_type`, `read`, `status`, `locked`, `sub_id`, `ct_t`, `text_only`, `m_size`, `m_id`, `tr_id`, `restricted`, `readable_date`, `contact_name` |
  | `<part>` (5) | `seq`, `ct`, `cl`, `text`, `data` |
  | `<addr>` (3) | `address`, `type`, `charset` |
  | `<call>` (10) | `number`, `duration`, `date`, `type`, `presentation`, `subscription_id`, `subscription_component_name`, `post_dial_digits`, `readable_date`, `contact_name` |

- **"Other columns" (the page's own words).** The app also writes every other column of the phone's MMS table (the page's examples: `sub`, `sub_cs`, `ct_l`, `exp`, `pri`, `rr`, `resp_st`) and of its part table (`name`, `chset`, `cid`); they vary between phones and Android versions, and newer app versions may add attributes. None of these is a declared field. Each is kept verbatim under its original name: `extra` on the `<mms>`, `<sms>` or `<call>` row, or the part or address object itself (`parts`, `addrs` are FLEXIBLE).
- **Capture guarantee.** Every attribute of every element lands verbatim under its original name: a declared field when the page names it, otherwise as above; root attributes in `source_file.xml_root`, the leading comment and stylesheet line in `source_file.xml_prolog`. The typed values (direction from `type`/`msg_box`, a datetime from Java-millisecond `date` and `date_sent`, read state, delivery status, call type) are in addition, on the basics tables `message` and `call`, never in place of the verbatim attribute.
- **Completeness check per ingest:** attributes present in the source = declared fields set + `extra` keys (or object keys), per element type, zero missing; the root `count` (`source_file.xml_root.count`) is reconciled against the records parsed. This runs on the export Matt adopted, during its ingest; it is not a scan to find fields.
- **Raw, provenance, basics.** Messages go in raw with all data (the three raw tables). `source_provenance` records file, person, alias, time, sender, receivers and known date, proposed and decided. `message` and `call` are the basics, one row per message per side, projected from raw + provenance + identity and rebuildable. SBV is the parser and the viewer (D-040). Only conversations Matt selects in the SBV preview get a `thread` row and raw rows here (`thread.selection`). Messages never go through the Brain.

### 1.4 Approved knowledge

**Envelope on every knowledge node table** (shown on `claim`; generated identically for every table in 03 §3e):

```surql
BEGIN;
DEFINE TABLE OVERWRITE claim TYPE NORMAL SCHEMAFULL COMMENT 'One attributed statement as made; id = [anchor_key, cp_start, cp_end, ordinal]; anchor_key = the anchoring record in this database (message, call, source_file), or for an AI-chat item the array [platform, account, conversation, turn]' PERMISSIONS NONE;
-- identifiers
DEFINE FIELD OVERWRITE container_id ON claim TYPE none | string;
DEFINE FIELD OVERWRITE package_id   ON claim TYPE none | string;
-- anchors: records in this database (messages, calls, documents)
DEFINE FIELD OVERWRITE anchors ON claim TYPE array<object> DEFAULT [];          -- nested house style instead of array<source_anchor> [SEEN LIVE: platform package.members.*]
DEFINE FIELD OVERWRITE anchors.*.source     ON claim TYPE record;
DEFINE FIELD OVERWRITE anchors.*.generation ON claim TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.cp_start   ON claim TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.cp_end     ON claim TYPE none | int;
DEFINE FIELD OVERWRITE anchors.*.exact_text ON claim TYPE none | string;
DEFINE FIELD OVERWRITE anchors.*.locator    ON claim TYPE none | string;
DEFINE FIELD OVERWRITE anchor_sources ON claim TYPE array<record> VALUE anchors.*.source ?? [] REFERENCE ON DELETE REJECT;
   -- A4 [DOCUMENTED: define/field caption_objects pattern; record-references "array of records"]
-- context_anchors: pointers back into the context store for an item kept from an AI chat (Matt 2026-11-17 05:24); plain values,
--   because a link cannot cross databases [DOCUMENTED: record-links]. The chat itself is never copied here
DEFINE FIELD OVERWRITE context_anchors ON claim TYPE array<object> DEFAULT [];   -- [SEEN LIVE: platform package.members.*]
DEFINE FIELD OVERWRITE context_anchors.*.platform     ON claim TYPE string;
DEFINE FIELD OVERWRITE context_anchors.*.account      ON claim TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.export       ON claim TYPE string COMMENT 'The export file''s catalog initial hash';
DEFINE FIELD OVERWRITE context_anchors.*.conversation ON claim TYPE string;
DEFINE FIELD OVERWRITE context_anchors.*.turn         ON claim TYPE string COMMENT 'Native node id';
DEFINE FIELD OVERWRITE context_anchors.*.generation   ON claim TYPE none | string;
DEFINE FIELD OVERWRITE context_anchors.*.cp_start     ON claim TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.cp_end       ON claim TYPE none | int;
DEFINE FIELD OVERWRITE context_anchors.*.exact_text   ON claim TYPE none | string COMMENT '[Claude] kept: the source-span contract requires it; drops if Matt wants no chat words in analysis';
-- times
DEFINE FIELD OVERWRITE occurred_stated ON claim TYPE time_bound;          -- named type as field type [SEEN LIVE: geo2 place.source TYPE provenance]
DEFINE FIELD OVERWRITE occurred        ON claim TYPE time_bound;
DEFINE FIELD OVERWRITE occurred_start  ON claim TYPE none | datetime VALUE occurred.start;   -- A6/C5 fallback [SEEN LIVE: platform turn.container VALUE conversation.container]
DEFINE FIELD OVERWRITE occurred_end    ON claim TYPE none | datetime VALUE occurred.end;
DEFINE FIELD OVERWRITE said_at         ON claim TYPE none | datetime;
DEFINE FIELD OVERWRITE discovered_at   ON claim TYPE none | datetime;
DEFINE FIELD OVERWRITE recorded_at     ON claim TYPE datetime DEFAULT time::now();
DEFINE FIELD OVERWRITE rev             ON claim TYPE int;
-- states
DEFINE FIELD OVERWRITE review_state  ON claim TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected' DEFAULT 'candidate';
DEFINE FIELD OVERWRITE relevance     ON claim TYPE 'relevant' | 'irrelevant' | 'unmarked' DEFAULT 'unmarked';
DEFINE FIELD OVERWRITE kept          ON claim TYPE none | record<review_decision>;
DEFINE FIELD OVERWRITE stage         ON claim TYPE 'context' | 'analysis';
DEFINE FIELD OVERWRITE sensitivity   ON claim TYPE 'case_sensitive' | 'restricted_analysis' DEFAULT 'case_sensitive';
DEFINE FIELD OVERWRITE uncertainties ON claim TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE provenance    ON claim TYPE item_provenance;
DEFINE FIELD OVERWRITE provenance_brain ON claim TYPE none | object FLEXIBLE;   -- C2 [SEEN LIVE: geo2 visited.derived none | object FLEXIBLE]
DEFINE FIELD OVERWRITE knowledge_as_of  ON claim TYPE none | datetime;
DEFINE FIELD OVERWRITE unresolved_time  ON claim TYPE array<string> DEFAULT [];
-- payload (assertion)
DEFINE FIELD OVERWRITE statement_kind   ON claim TYPE 'assertion' | 'observation' | 'allegation' | 'admission' | 'denial';
DEFINE FIELD OVERWRITE kind_label       ON claim TYPE 'claim' | 'ai_context' | 'needs_testimony';
DEFINE FIELD OVERWRITE quote            ON claim TYPE string;
DEFINE FIELD OVERWRITE proposition      ON claim TYPE string;
DEFINE FIELD OVERWRITE stance           ON claim TYPE 'affirmed' | 'denied' | 'qualified' | 'uncertain';
DEFINE FIELD OVERWRITE hedge            ON claim TYPE none | string;
DEFINE FIELD OVERWRITE knowledge_basis  ON claim TYPE 'firsthand' | 'reported' | 'inferred' | 'unknown';
DEFINE FIELD OVERWRITE factual_status   ON claim TYPE 'unassessed' | 'disputed' | 'supported_with_limits' | 'unresolved' DEFAULT 'unassessed';
DEFINE FIELD OVERWRITE attribution_note ON claim TYPE string;
DEFINE FIELD OVERWRITE place            ON claim TYPE none | place_ref;        -- C2 [DOCUMENTED: define/type]
DEFINE INDEX OVERWRITE claim_occurred   ON claim FIELDS occurred_start;         -- A6/C5
DEFINE INDEX OVERWRITE claim_discovered ON claim FIELDS discovered_at;
DEFINE INDEX OVERWRITE claim_anchor_src ON claim FIELDS anchor_sources.*;       -- A5/C4 [DOCUMENTED: define/indexes "Indexing an array field"]
DEFINE INDEX OVERWRITE claim_context_conv ON claim FIELDS context_anchors.*.conversation;   -- same form as sms_backup_sms_kept_file (kept_in.*.file)
DEFINE INDEX OVERWRITE claim_quote ON claim FIELDS quote FULLTEXT ANALYZER case_text BM25(1.2,0.75);   -- [SEEN LIVE: platform chunk_content]
```

**The same envelope** (anchors and `anchors.*`, `anchor_sources`, `context_anchors` and `context_anchors.*`, `occurred*`, the `occurred_start`/`occurred_end` VALUE fields, states, provenance, `provenance_brain`, and the `*_occurred`, `*_discovered`, `*_anchor_src` and `*_context_conv` indexes) applies to every knowledge table: `recollection`, `event`, `issue`, `interest`, `lead`, `question`, `interpretation`, `theory`, `condition`, `assessment`, `strategy`, `decision`, `task`, `report`, `behavior_observation`, `behavior_annotation`, `association_candidate`, `pattern_hypothesis`, `conversation_analysis_packet`, `event_reconciliation`, `evidence_assessment`, `issue_analysis`, `investigation_gap`, `change_impact`.

**Payload changes forced by the verdicts** (all other payload fields are as in 03 §3e):

```surql
-- interpretation: field `function` renamed (C7: keyword-like, untested bare)
DEFINE FIELD OVERWRITE thought_function ON interpretation TYPE 'interpretation' | 'concern' | 'reflection' | 'investigative_idea' | 'open_question';
-- strategy: the recursive condition tree is FLEXIBLE; the leaf links are collected for reverse walks
DEFINE FIELD OVERWRITE condition_expression ON strategy TYPE object FLEXIBLE;
DEFINE FIELD OVERWRITE condition_refs ON strategy TYPE array<record<condition>> DEFAULT [] REFERENCE ON DELETE REJECT;   -- written by the projector from the tree
DEFINE INDEX OVERWRITE strategy_condition_refs ON strategy FIELDS condition_refs.*;
-- association_candidate.members (C1: nested, not bare array<object>)
DEFINE FIELD OVERWRITE members ON association_candidate TYPE array<object>;
DEFINE FIELD OVERWRITE members.*.member ON association_candidate TYPE record;      -- renamed from `record` (a type keyword) [UNTESTED: `record` as a key name; renamed to avoid it]
DEFINE FIELD OVERWRITE members.*.role   ON association_candidate TYPE string;       -- `role` seen unquoted live
DEFINE FIELD OVERWRITE member_refs ON association_candidate TYPE array<record> VALUE members.*.member ?? [] REFERENCE ON DELETE REJECT;   -- [DOCUMENTED: caption_objects pattern]
DEFINE INDEX OVERWRITE association_member_refs ON association_candidate FIELDS member_refs.*;
-- change_impact.affected (C1)
DEFINE FIELD OVERWRITE affected ON change_impact TYPE array<object>;
DEFINE FIELD OVERWRITE affected.*.target          ON change_impact TYPE record;
DEFINE FIELD OVERWRITE affected.*.dependency_path ON change_impact TYPE array<record>;
DEFINE FIELD OVERWRITE affected.*.reason          ON change_impact TYPE string;
DEFINE FIELD OVERWRITE affected.*.proposed_action ON change_impact TYPE 'recheck' | 'reopen' | 'new_revision' | 'mark_stale' | 'no_substantive_change';
-- pattern_hypothesis.coverage_receipt and conversation_analysis_packet.processing / .coverage: contract objects whose
-- members are fixed, so they are object-literal types defined before the fields (C2)
DEFINE TYPE IF NOT EXISTS coverage_receipt AS { included_source_refs: array<record>, omitted_source_refs: array<record>, failed_source_refs: array<record>,
  search_or_selection_method: string, limitations: array<string> };   -- [DOCUMENTED: define/type]
DEFINE TYPE IF NOT EXISTS processing_identity AS { run_id: string, recipe_version: string, prompt_version: none | string, model_identifier: none | string,
  code_version: none | string, input_snapshot: record, idempotency_key: string, raw_output: none | record };
-- event_reconciliation: element index for query (a)
DEFINE INDEX OVERWRITE event_reconciliation_compared ON event_reconciliation FIELDS compared_event_refs.*;   -- C4
DEFINE INDEX OVERWRITE event_reconciliation_candidate ON event_reconciliation FIELDS candidate;
-- report: pinned revisions (deletes refused; in-place edits prevented by projector convention)
DEFINE FIELD OVERWRITE included_revisions ON report TYPE array<record<item_revision>> DEFAULT [] REFERENCE ON DELETE REJECT;   -- [SEEN LIVE: platform brain_link.chunks]
```

**Minted IDs** for items with no single anchor: `CREATE event:ulid() SET …` [DOCUMENTED: record-ids "ID generation"; ULIDs sort by creation time].

**History:**

```surql
DEFINE TABLE OVERWRITE item_revision TYPE NORMAL SCHEMAFULL COMMENT 'One state of one item; id = [item, rev] (rev is an int, so id order is exact); not locked; a report pin refuses deletes only' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE item          ON item_revision TYPE record;
DEFINE FIELD OVERWRITE item_table    ON item_revision TYPE string;
DEFINE FIELD OVERWRITE rev           ON item_revision TYPE int;
DEFINE FIELD OVERWRITE payload       ON item_revision TYPE object FLEXIBLE;     -- [SEEN LIVE: geo2 verified_place_revision.payload]
DEFINE FIELD OVERWRITE recorded_at   ON item_revision TYPE datetime DEFAULT time::now();
DEFINE FIELD OVERWRITE superseded_at ON item_revision TYPE none | datetime;
DEFINE FIELD OVERWRITE cause         ON item_revision TYPE 'extraction' | 'correction' | 'reprojection' | 'reconciliation' | 'review';
DEFINE FIELD OVERWRITE decision      ON item_revision TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE item_revision_unique ON item_revision FIELDS item, rev UNIQUE;          -- [SEEN LIVE: geo2 verified_place_revision_unique]
DEFINE INDEX OVERWRITE item_revision_asof   ON item_revision FIELDS item_table, recorded_at;
COMMIT;
```

### 1.5 Edges

```surql
BEGIN;
DEFINE TABLE OVERWRITE said_by TYPE RELATION IN claim | recollection | interpretation | behavior_observation OUT person | identifier ENFORCED SCHEMAFULL PERMISSIONS NONE;
   -- IN union [SEEN LIVE: geo2 flagged IN visited|trip|track]; OUT union [DOCUMENTED: define/table OUT post|video]
DEFINE FIELD OVERWRITE speaker_role ON said_by TYPE string;
DEFINE FIELD OVERWRITE basis        ON said_by TYPE string;
DEFINE FIELD OVERWRITE status       ON said_by TYPE 'proposed' | 'reviewed' | 'rejected';
DEFINE FIELD OVERWRITE decision     ON said_by TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE said_by_pair ON said_by FIELDS in, out UNIQUE;
-- mentions (OUT person | identifier; location | place added by OVERWRITE after the geo move, C15),
-- describes (claim | recollection -> event), participated_in (person | identifier -> event, + role), occurred_before (event -> event):
-- same fields and pair index.

DEFINE TABLE OVERWRITE same_event_as TYPE RELATION IN event OUT event ENFORCED SCHEMAFULL COMMENT 'Projection of an applied event_reconciliation' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE reconciliation ON same_event_as TYPE record<event_reconciliation> REFERENCE ON DELETE REJECT;

-- evidence_relation: geo endpoints (visited, position) are added by DEFINE TABLE OVERWRITE after the geo move (C15).
-- Until then:
DEFINE TABLE OVERWRITE evidence_relation TYPE RELATION
  IN message | call | source_file | claim | recollection | event
  OUT claim | event | recollection | condition | interpretation | assessment ENFORCED SCHEMAFULL
  COMMENT 'Reified evidentiary link; one row per (in, out, evaluated_question)' PERMISSIONS NONE;
-- after the geo move: IN … | visited | position   (visited as IN is the live-proven side [SEEN LIVE: geo2 flagged IN visited])
DEFINE FIELD OVERWRITE evaluated_question ON evidence_relation TYPE 'statement_was_made' | 'event_occurred' | 'identity' | 'interpretation' | 'impact' | 'condition';
DEFINE FIELD OVERWRITE stance        ON evidence_relation TYPE 'supports' | 'challenges' | 'qualifies' | 'context_for' | 'repeats' | 'insufficient_to_assess';
DEFINE FIELD OVERWRITE rationale     ON evidence_relation TYPE string;
DEFINE FIELD OVERWRITE limitations   ON evidence_relation TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE independence  ON evidence_relation TYPE 'independent_basis_identified' | 'dependent' | 'unknown' DEFAULT 'unknown';
DEFINE FIELD OVERWRITE origin_chain  ON evidence_relation TYPE array<record> DEFAULT [];
DEFINE FIELD OVERWRITE locator ON evidence_relation TYPE none | object;          -- nested fields below (C1)
DEFINE FIELD OVERWRITE locator.cp_start   ON evidence_relation TYPE none | int;
DEFINE FIELD OVERWRITE locator.cp_end     ON evidence_relation TYPE none | int;
DEFINE FIELD OVERWRITE locator.exact_text ON evidence_relation TYPE none | string;
DEFINE FIELD OVERWRITE locator.generation ON evidence_relation TYPE none | string;
DEFINE FIELD OVERWRITE target_rev    ON evidence_relation TYPE int;
DEFINE FIELD OVERWRITE rev           ON evidence_relation TYPE int;
DEFINE FIELD OVERWRITE review_state  ON evidence_relation TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected' DEFAULT 'candidate';
DEFINE FIELD OVERWRITE knowledge_as_of    ON evidence_relation TYPE none | datetime;
DEFINE FIELD OVERWRITE discovered_horizon ON evidence_relation TYPE none | datetime;
DEFINE INDEX OVERWRITE evidence_relation_key ON evidence_relation FIELDS in, out, evaluated_question UNIQUE;
DEFINE EVENT OVERWRITE no_self_evidence ON evidence_relation WHEN $event = 'CREATE' AND $after.in = $after.out
  THEN { THROW 'An item cannot serve as its own evidentiary support' };     -- [SEEN LIVE: platform proposal_decided_final form]

-- The 15 relationship.schema.json predicates: one table each, same fields
DEFINE TABLE OVERWRITE supports TYPE RELATION IN assessment | theory | interpretation | condition OUT theory | strategy | assessment | condition ENFORCED SCHEMAFULL PERMISSIONS NONE;
DEFINE FIELD OVERWRITE subject_rev ON supports TYPE int;
DEFINE FIELD OVERWRITE object_rev  ON supports TYPE int;
DEFINE FIELD OVERWRITE basis       ON supports TYPE array<record> DEFAULT [];
DEFINE FIELD OVERWRITE reason      ON supports TYPE string;
DEFINE FIELD OVERWRITE status      ON supports TYPE 'proposed' | 'reviewed' | 'rejected' DEFAULT 'proposed';
DEFINE FIELD OVERWRITE created_at  ON supports TYPE datetime DEFAULT time::now();
DEFINE FIELD OVERWRITE decision    ON supports TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE supports_pair ON supports FIELDS in, out UNIQUE;
-- likewise, with the endpoints of 03 §3f (none names a relation table):
--   contradicts_candidate, repeats, elaborates, narrows, broadens, competes_with, replaces,
--   forks_from, depends_on, reopens, expresses, assesses, records_decision_about, corrects

-- lane_mismatch: OUT avoids relation tables (A9). Default form, no untested parts:
DEFINE TABLE OVERWRITE lane_mismatch TYPE RELATION IN timeline_entry OUT timeline_entry ENFORCED SCHEMAFULL PERMISSIONS NONE;
-- after the geo move: OUT timeline_entry | position   (position is a NORMAL table; each visit has 'arrived' and 'left' rows, and position.source names the visit)
-- optional widening to OUT … | visited: [UNTESTED: relation table as OUT; define, then INFO FOR TABLE lane_mismatch, then one fixture RELATE]
DEFINE FIELD OVERWRITE basis        ON lane_mismatch TYPE string;
DEFINE FIELD OVERWRITE review_state ON lane_mismatch TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected' DEFAULT 'candidate';
DEFINE FIELD OVERWRITE decision     ON lane_mismatch TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE lane_mismatch_pair ON lane_mismatch FIELDS in, out UNIQUE;
COMMIT;
```

### 1.6 Review (locked)

```surql
BEGIN;
DEFINE TABLE OVERWRITE review_decision TYPE NORMAL SCHEMAFULL COMMENT 'Matt''s decision on one field of one target; id = [target, target_field, decided_at] using one minted timestamp; locked' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE target         ON review_decision TYPE record;
DEFINE FIELD OVERWRITE target_field   ON review_decision TYPE string;          -- renamed from `field` (C7)
DEFINE FIELD OVERWRITE verdict        ON review_decision TYPE 'keep' | 'noise' | 'tick' | 'correct' | 'reject' | 'approve' | 'select' | 'apply';   -- renamed from `action` (C7)
DEFINE FIELD OVERWRITE decided_value  ON review_decision TYPE none | object FLEXIBLE COMMENT '{ v: <value> }';   -- renamed from `value`, wrapped (C2, C7)
DEFINE FIELD OVERWRITE previous_value ON review_decision TYPE none | object FLEXIBLE COMMENT '{ v: <value> }';
DEFINE FIELD OVERWRITE anchor ON review_decision TYPE none | object;              -- nested (C1)
DEFINE FIELD OVERWRITE anchor.package_id   ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE anchor.generation   ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE anchor.conversation ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE anchor.source       ON review_decision TYPE none | record;
DEFINE FIELD OVERWRITE anchor.cp_start     ON review_decision TYPE none | int;
DEFINE FIELD OVERWRITE anchor.cp_end       ON review_decision TYPE none | int;
DEFINE FIELD OVERWRITE basis            ON review_decision TYPE array<record> DEFAULT [];
DEFINE FIELD OVERWRITE reason           ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE decision_scope   ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE correction_group ON review_decision TYPE none | string;
DEFINE FIELD OVERWRITE surface          ON review_decision TYPE 'P1' | 'P2' | 'P3' | 'sbv_preview' | 'association_check' | 'workbench';
DEFINE FIELD OVERWRITE request_key      ON review_decision TYPE string;
DEFINE FIELD OVERWRITE decided_by ON review_decision TYPE string READONLY ASSERT $value = 'matt';   -- [SEEN LIVE: platform container.approved_by READONLY ASSERT $value = 'matt']
DEFINE FIELD OVERWRITE decided_at ON review_decision TYPE datetime READONLY;
   -- no DEFAULT: the writer mints one $at for both id and field (C10b) [SEEN LIVE form: platform container.approved_at datetime READONLY]
DEFINE INDEX OVERWRITE review_decision_request ON review_decision FIELDS request_key UNIQUE;
DEFINE INDEX OVERWRITE review_decision_latest  ON review_decision FIELDS target, target_field, decided_at;   -- ORDER BY decided_at, never id order (A13)
DEFINE EVENT OVERWRITE review_decision_locked ON review_decision
  WHEN $event = 'UPDATE' OR ($event = 'DELETE' AND !string::starts_with($before.request_key, 'test:'))
  THEN { THROW 'review_decision is an audit trail' };
   -- A27 default (i): test rows exempt from DELETE only [SEEN LIVE: platform membership_revision_immutable ($before in WHEN)]; `!` [DOCUMENTED: operators]
-- review (T18): target, review_kind, checks (array<object> + checks.*.check / .result / .reason), remaining_issues; same lock.
COMMIT;
```

**Writer form for one decision** [DOCUMENTED: specialist C10b; record-ids]:

```surql
LET $at = time::now();
CREATE type::record('review_decision', [$target, $field, $at]) SET target = $target, target_field = $field, decided_at = $at, decided_by = 'matt', …;
```

### 1.7 Timeline

```surql
BEGIN;
DEFINE TABLE OVERWRITE timeline_entry TYPE NORMAL SCHEMAFULL COMMENT 'One believed or literal place entry for one person; GPS lane = visited/position, never copied; id = [subject, lane, basis]' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE subject       ON timeline_entry TYPE record<person>;
DEFINE FIELD OVERWRITE lane          ON timeline_entry TYPE 'believed' | 'literal';
DEFINE FIELD OVERWRITE basis         ON timeline_entry TYPE record<claim | message | call | behavior_observation | recollection | source_file>;   -- [SEEN LIVE: geo2 position.source record<a | b | c>]
DEFINE FIELD OVERWRITE start         ON timeline_entry TYPE none | datetime;    -- `start`, `end` seen unquoted live
DEFINE FIELD OVERWRITE end           ON timeline_entry TYPE none | datetime;
DEFINE FIELD OVERWRITE when_stated   ON timeline_entry TYPE time_bound;          -- renamed from `when` (C7)
DEFINE FIELD OVERWRITE discovered_at ON timeline_entry TYPE none | datetime;
DEFINE FIELD OVERWRITE place_name    ON timeline_entry TYPE none | string;
DEFINE FIELD OVERWRITE address       ON timeline_entry TYPE none | postal_address;   -- [SEEN LIVE: user type as field type, geo2 place.source]
DEFINE FIELD OVERWRITE point         ON timeline_entry TYPE none | geometry<point>;   -- kept for reading; not indexed (A24)
DEFINE FIELD OVERWRITE location      ON timeline_entry TYPE none | record;      -- narrow to record<location> after the geo move
DEFINE FIELD OVERWRITE place         ON timeline_entry TYPE none | record;      -- narrow to record<place>
DEFINE FIELD OVERWRITE review_state  ON timeline_entry TYPE 'candidate' | 'source_checked' | 'reviewed' | 'rejected' DEFAULT 'candidate';
DEFINE FIELD OVERWRITE chronology    ON timeline_entry TYPE 'proposed' | 'committed' DEFAULT 'proposed';
DEFINE INDEX OVERWRITE timeline_subject_start ON timeline_entry FIELDS subject, start;
DEFINE INDEX OVERWRITE timeline_basis         ON timeline_entry FIELDS basis;    -- C13

-- SPATIAL only on a required geometry (A24): side row that exists only when a point is known
DEFINE TABLE OVERWRITE timeline_entry_point TYPE NORMAL SCHEMAFULL COMMENT 'id = [timeline_entry]; exists only when the entry has a point' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE entry ON timeline_entry_point TYPE record<timeline_entry> REFERENCE ON DELETE CASCADE;   -- [SEEN LIVE: platform turn.conversation REFERENCE ON DELETE CASCADE]
DEFINE FIELD OVERWRITE point ON timeline_entry_point TYPE geometry<point>;        -- required [SEEN LIVE: geo2 track_point.point]
DEFINE INDEX OVERWRITE timeline_entry_point_spatial ON timeline_entry_point FIELDS point SPATIAL;   -- [SEEN LIVE: geo2 track_point_point SPATIAL]
COMMIT;
```

### 1.8 Still UNTESTED after this revision (each with its check)

| # | Form | Exact check (authorized fixture, then `INFO FOR TABLE`) |
|---|---|---|
| U1 | `DEFINE TYPE` object with a `record` member (`time_bound.relative_anchor`, `place_ref.location`) | Define the type, then a field using it; write `{relative_anchor: event:x}`; read it back |
| U2 | Back-quoted `` `read` `` as a field name, bare `scope`, and `text` as a nested key (`parts.*.text`, the SMS Backup & Restore attribute's own name) | Define; `INFO FOR TABLE`; `SELECT `read`, parts.*.text FROM …` |
| U3 | A closure inside a field `VALUE` (`attachment_files`) | Define; write one MMS with one NONE `file`; read `attachment_files` |
| U4 | `record<review_decision>` named before `review_decision` is defined, inside one transaction | Apply 1.3 in a transaction; if refused, move 1.6 first |
| U5 | Array IDs whose first element is an array (`claim:[['chatgpt', '<account>', '<conv>', '<node>'], 120, 188, 1]`) or a record (`claim:[message:[…], 120, 188, 1]`) | `CREATE` one of each; then the range `claim:[[…], NONE]..=[[…], ..]` |
| U6 | `lane_mismatch` widened to `OUT … \| visited` | Only if wanted (§1.5) |
| U7 | An UPDATE that changes nothing firing the lock event | Harmless either way (specialist A11) |
| U8 | Plans for every query in §2 | `EXPLAIN` on real data, top level |
| U9 | `@.{1..3+collect}(<-depends_on<-(?))` | [DOCUMENTED: idioms]; run on a 3-hop fixture |
| U10 | Declared sub-fields under a `none \| object FLEXIBLE` parent (`source_file.xml_root.count`, `xml_prolog.comment`) | Define; write a row with the parent NONE and one with extra keys; read both back |

---

## 2. Corrected §4 queries

**All of these are top-level statements:** never inside `DEFINE FUNCTION`, `FOR` or a block (A18; 4.0.1 release notes). Each names the index it should use, still to be confirmed with `EXPLAIN`.

**(a) All accounts of one event.** Uses graph pointers, `said_by_pair`, `event_reconciliation_compared` and `event_reconciliation_candidate`.

```surql
LET $e = event:⟨01J…⟩;
SELECT id, description, occurred, occurred_stated, resolution_state,
  <-(describes WHERE status != 'rejected').{
      account: in.{ id, statement_kind, quote, proposition, stance, hedge, knowledge_basis, said_at, discovered_at, anchors },
      speaker: in->(said_by WHERE status != 'rejected')->(?),
      conflicts: in->contradicts_candidate->(?),
      basis, status } AS accounts,
  <-participated_in.{ who: in, role, status } AS participants,
  ->same_event_as->event AS applied_same_event,
  (SELECT id, proposed_resolution, rationale FROM event_reconciliation
     WHERE candidate = $parent.id OR compared_event_refs.* CONTAINS $parent.id) AS reconciliations
FROM ONLY $e;
```

**(b) Matt Salem and Katrina Kinzel, every platform, in time order.** Uses `identifies_person`, `holder_of_device` (via `in`) and `message_counterpart_time`.

```surql
LET $k_ids = (SELECT VALUE in FROM identifies WHERE out = person:katrina_kinzel AND state != 'proposed');
LET $m_ids = (SELECT VALUE in FROM identifies WHERE out = person:matt_salem AND state != 'proposed');
LET $m_dev = person:matt_salem->holder_of->device;
LET $k_dev = person:katrina_kinzel->holder_of->device;
SELECT id, occurred_at, tz_offset_min, platform, device, holder, device.third_party_device AS third_party_device, direction, sender, body, thread
FROM message
WHERE ((counterpart INSIDE $k_ids AND device INSIDE $m_dev) OR (counterpart INSIDE $m_ids AND device INSIDE $k_dev))
  AND occurred_at >= $from AND occurred_at < $to
ORDER BY occurred_at;
-- Fallback if EXPLAIN shows a table scan: one statement per identifier,
--   SELECT … FROM message WHERE counterpart = $i AND occurred_at >= $from AND occurred_at < $to   (message_counterpart_time)
--   then merge by occurred_at.
-- Group threads: SELECT id FROM thread WHERE counterparts.* CONTAINSANY $k_ids   (thread_counterparts), then message_thread_time.
```

**(c) The three lanes for one week.** Uses `timeline_subject_start`, geo's live `visited_start (in, start)` and `lane_mismatch` graph pointers.

```surql
LET $entries = (SELECT id, lane, start, end, when_stated, place_name, address, location, basis FROM timeline_entry
   WHERE subject = person:katrina_kinzel AND start >= $from AND start < $to ORDER BY start);
LET $gps = (SELECT id, start, end, out AS location, place_name, google_address, point FROM visited
   WHERE in = person:katrina_kinzel AND start >= $from AND start < $to ORDER BY start);     -- after the geo move; before it, a second statement after USE NS analysis DB <geo>
LET $mismatch = (SELECT id, ->(lane_mismatch WHERE review_state != 'rejected').{ out, basis, review_state } AS mismatches FROM $entries.id);
LET $undated = (SELECT id, lane, when_stated FROM timeline_entry WHERE subject = person:katrina_kinzel AND start = NONE);
RETURN { believed_literal: $entries, gps: $gps, mismatches: $mismatch, undated: $undated };
```

**(d) Candidate messages for one AI-chat claim.** Uses `identifies_person`, `message_counterpart_time` and `message_body`.

```surql
LET $c = claim:[['chatgpt', 'user-iVsF…', $conv, $node], 120, 188, 1];   -- an item kept from an AI chat; its words stay in context (U5)
LET $who = $c->(mentions WHERE status != 'rejected')->person;
LET $ids = (SELECT VALUE in FROM identifies WHERE out INSIDE $who);
LET $t0 = $c.occurred_start ?? $c.occurred.relative_anchor.occurred_start ?? $c.occurred.relative_anchor.occurred_at ?? $c.said_at;
LET $t1 = $c.occurred_end ?? $t0;
SELECT id, occurred_at, direction, sender, body, search::score(1) AS score
FROM message
WHERE counterpart INSIDE $ids AND occurred_at >= $t0 - $lead AND occurred_at <= $t1 + $lag
  AND body @1@ $terms
ORDER BY occurred_at;
```

The windows are named `$lead` and `$lag` (C8); `$before` and `$after` are protected names. Each `??` chain is a whole `LET` value, so the operator's low binding power is harmless (C17).

**(e) What was known as of a date.**
- **As-lived:** uses `message_thread_time` with a `discovered_at` filter, and `claim_discovered`.
- **What the system held then:** uses `item_revision_asof`.

```surql
SELECT id, occurred_at, body FROM message WHERE thread = $t AND discovered_at != NONE AND discovered_at <= $horizon ORDER BY occurred_at;
SELECT id, quote, occurred FROM claim WHERE discovered_at != NONE AND discovered_at <= $horizon;
SELECT item, rev, payload FROM item_revision
WHERE item_table = 'claim' AND recorded_at <= $system_time AND (superseded_at = NONE OR superseded_at > $system_time);
-- one item's latest revision: SELECT * FROM item_revision:[$i, NONE]..=[$i, ..] ORDER BY id DESC LIMIT 1;   (int rev: exact id order, D2)
```

**(f) An exhibit candidate back to the original bytes and the holder.** Uses record links, `holder_of_device` and the `source_provenance` ID range. `same_message` is read **in both directions**.

```surql
LET $m = message:[device:['phone','8102689630'], $match_key];
SELECT id, occurred_at, occurred_native, body, holder, device.third_party_device AS third_party_device,
  sms_records.{ id, record_sha256, multiplicity, kept_in: kept_in.{ file: file.{ id, initial_hash_algo, b2_bucket, b2_key, b2_version_id, file_name, size_bytes, discovered_at }, positions } },
  (SELECT in.name AS holder, valid_from, valid_to, basis, decision FROM holder_of
     WHERE out = $parent.device AND (valid_from = NONE OR valid_from <= $parent.occurred_at)
       AND (valid_to = NONE OR valid_to > $parent.occurred_at)) AS holder,
  (SELECT aspect, fact, state, decision, recorded_at FROM source_provenance:[$parent.id, NONE]..=[$parent.id, ..]) AS provenance,
  array::union(->(same_message WHERE state = 'confirmed')->message,
               <-(same_message WHERE state = 'confirmed')<-message) AS other_side
FROM ONLY $m;
```

**(g) What to re-check after a source or identity change.** Uses `sms_backup_sms_kept_file` (element index), `claim_anchor_src`, `timeline_basis`, `evidence_relation` graph pointers and bounded recursion.

```surql
LET $f = source_file:⟨catalog hash⟩;
LET $raw = (SELECT VALUE id FROM sms_backup_sms WHERE kept_in.*.file CONTAINS $f);
LET $msgs = (SELECT VALUE message FROM $raw).filter(|$x| $x != NONE);
LET $cited = array::union(array::union(
    (SELECT VALUE id FROM claim WHERE anchor_sources.* CONTAINSANY $msgs),
    array::flatten((SELECT VALUE ->evidence_relation FROM $msgs))),
    (SELECT VALUE id FROM timeline_entry WHERE basis INSIDE $msgs));
   -- likewise recollection/behavior_observation via their *_anchor_src element indexes, nested in further array::union calls
LET $dependents = array::flatten((SELECT VALUE @.{1..3+collect}(<-depends_on<-(?)) FROM $cited));   -- [DOCUMENTED: idioms recursion; U9]
RETURN { messages: $msgs, cited: $cited, dependents: array::distinct($dependents) };

-- An identifier changed: message_counterpart_time and message_sender_time, then graph pointers
LET $i = identifier:['phone', '+18105550123'];
LET $msg_hits = array::union(
    (SELECT VALUE id FROM message WHERE counterpart = $i),
    (SELECT VALUE id FROM message WHERE sender = $i));
SELECT $msg_hits AS messages, <-said_by<-(?) AS statements, <-mentions<-(?) AS mentioned_in, ->participated_in->event AS events
FROM ONLY $i;
```

**(h) Affectionate messages against adverse events on the parallel timelines.** A query only. Uses `claim_occurred`'s twin `event_occurred` (`occurred_start`), `timeline_subject_start` and `visited_start`.

```surql
LET $aff = (SELECT VALUE observation_refs FROM behavior_annotation
   WHERE definition = behavior_definition:['affectionate_reassuring', $ver] AND classification = 'candidate_match' AND review_state != 'rejected');
LET $obs = array::distinct(array::flatten($aff));
LET $msgs = array::distinct(array::flatten((SELECT VALUE account_statement_refs FROM $obs))).filter(|$r| record::tb($r) = 'message');
LET $adv_obs = array::distinct(array::flatten((SELECT VALUE observation_refs FROM behavior_annotation
   WHERE definition INSIDE $adverse_definitions AND classification = 'candidate_match' AND review_state != 'rejected')));
LET $adverse = array::distinct(array::flatten((SELECT VALUE event_candidate_refs FROM $adv_obs)));
SELECT id, occurred_at, body,
  (SELECT id, occurred, description FROM event WHERE id INSIDE $adverse
     AND occurred_start >= $parent.occurred_at - $w AND occurred_start <= $parent.occurred_at + $w) AS adverse_near,
  (SELECT id, lane, start, end, place_name FROM timeline_entry WHERE subject = person:katrina_kinzel
     AND start >= $parent.occurred_at - $w AND start <= $parent.occurred_at + $w) AS lanes_near,
  (SELECT id, start, end, place_name FROM visited WHERE in = person:katrina_kinzel
     AND start >= $parent.occurred_at - $w AND start <= $parent.occurred_at + $w) AS gps_near
FROM $msgs;
-- gps_near works only after the geo move (Matt's hold); before it, drop gps_near here and read visited
--   by a second statement after USE NS analysis DB <geo>, as in (c)
```

The two `behavior_annotation` reads would use an index on `(definition, classification)`. Add `DEFINE INDEX behavior_annotation_def ON behavior_annotation FIELDS definition, classification;` (C13-style addition).

---

## 3. Change log (specialist item → fix)

| Item | Fix in this revision |
|---|---|
| A1 / C14 | Types and the analyzer are defined first in **each** database (1.1, 1.2, plus `coverage_receipt` and `processing_identity` before the fields that use them). Optional members are `none \| x` |
| A3 | `array<source_anchor>` replaced by the nested `anchors.*` house style, so the documented VALUE-collection and element indexing apply. The named type `source_anchor` is dropped |
| A4 | Untyped `array<record>` (never `record<any>`). `anchor_sources` and `member_refs` are filled by `VALUE … ?? [] REFERENCE ON DELETE REJECT` (caption_objects pattern) |
| A5 / C4 | `.*` element indexes on `anchor_sources`, `kept_in.*.file`, `thread.counterparts`, `compared_event_refs`, `member_refs` and `condition_refs`. Queries use `x.* CONTAINS / CONTAINSANY` |
| A6 / C5 | `occurred_start` and `occurred_end` as top-level `VALUE` fields on every knowledge table; the indexes point at them; query (h) uses `event.occurred_start` |
| A7 / C6 / B4 | `$before` in ASSERT removed; the live-proven `ref_rev_monotonic` event is on every reference and copy table |
| A8 / B1 | `COMPUTED <~(t FIELD message)` kept, one per raw table; never filtered on |
| A9 / B5 | `lane_mismatch` OUT is `timeline_entry` (later `\| position`). The `visited` OUT widening is an optional UNTESTED step (U6). `evidence_relation` keeps `visited` on the IN side only (live-proven side) |
| A11 / B3 / C19 | Event forms kept. No `ASYNC`. The unchanged-UPDATE question is recorded as U7 (harmless) |
| A13 / B7 / C10 | `review_decision` keeps `[target, target_field, decided_at]` for selecting the set. "Latest" is `ORDER BY decided_at` over the index `review_decision_latest`. One minted `$at` sets both the ID and the READONLY field (no DEFAULT) |
| A14 | Nested array-ID record kept; recorded as U5 |
| A15 / C11 | Edge filters are parenthesised: `<-(describes WHERE …)`, `->(said_by WHERE …)->(?)`, `->(same_message WHERE …)` |
| A16 | Every node position is written `(?)` |
| A17 / B6 | `@1@` / `search::score(1)` kept; planning recorded as U8 |
| A18 | All queries top-level; the per-identifier fallback is written into (b) |
| A20 | `$parent` kept; (a) now uses `FROM ONLY $e` with `$parent.id` inside the subquery |
| A21 | Copier and projector `UPSERT`s must set every required field on create (noted for the implementer) |
| A23 / B9 | No cross-database links. Before the geo move, the GPS lane is a second statement after `USE` |
| A24 | SPATIAL moved to side table `timeline_entry_point` with a required `geometry<point>`; `timeline_entry.point` is kept unindexed |
| A26 | `source_file` keyed by the catalog's initial hash with `initial_hash_algo`; the geo `export` joins through `source_file.geo_export` (indexed), not equal IDs. D13 |
| A27 | `!` instead of `NOT`, default (i): `WHEN $event = 'UPDATE' OR ($event = 'DELETE' AND !string::starts_with(…))` |
| B8 | No change. The vector side table stays deferred; the live 2048-d HNSW is noted as sharing memory (03 §3i) |
| C1 | `kept_in`, `members`, `affected`, `anchors`, `recovered_from`, `checks`, `locator` and `anchor` use nested `DEFINE FIELD x.*.y` or `x.y`. `parts`, `addrs`, `parse_key.entries`, `condition_expression` and `provenance_brain` are FLEXIBLE where all-data catch-all is intended |
| C2 | `item_provenance.brain` → `provenance_brain object FLEXIBLE`; `claim.place` → `place_ref` type; `any` value fields → `object FLEXIBLE` holding `{ v: … }` |
| C3 | Analysis `person` copy: every added field is an option type (works in any order against geo's populated row); `MIGRATE EXISTING ROWS` is noted as the alternative. Reference `person` is new and empty, so plain fields are fine |
| C7 | `value` → `normalized_value`, `fact`, `decided_value`; `field` → `target_field`; `action` → `verdict`; `when` → `when_stated`; `text` → `stated_words` (`parts.*.text` keeps the attribute's own name, U2); `row` → `ref_row`; `function` → `thought_function`; `scope` → `decision_scope` on `review_decision`; `record` as a key → `member`; `model` → `model_name`. **`read` is back-quoted, not renamed,** because it is the SMS Backup & Restore attribute's own name (U2) |
| C8 | `$before` and `$after` → `$lead` and `$lag` |
| C9 | (f) reads `same_message` both ways with nested `array::union` |
| C12 | Every `array::union` takes exactly two arrays (nested) |
| C13 | Added `timeline_basis`, `holder_of_device`, `event_reconciliation_candidate` and `behavior_annotation_def`. `depends_on` is walked with graph reads (`@.{1..3+collect}`). `NONE` is filtered out of `$msgs` |
| C15 | Geo endpoints are added later by `DEFINE TABLE OVERWRITE` (widening) after the geo move; noted at each table |
| C16 | Read-back expectations listed in the tag legend |
| C17 | `??` chains are whole `LET` values; none sits inside AND/OR |
| D1–D5 | The specialist confirmed the adviser's choices on capability grounds. D1, D3, D4b and D11 are now set by Matt's rulings or under them (§4) |
| E1–E6 | Script rules in the legend: OVERWRITE / IF NOT EXISTS, a transaction per layer, under 1 MiB, the applying user's role confirmed first, the explicit `DEFINE NAMESPACE` / `DATABASE`, a pre-DDL export waiting for Matt's go, read-back per E6 |

**Rejected:** none.

**Where I picked between two offered fixes:**
- C3: option types, not `MIGRATE`, because the order of the geo import and the DDL is not fixed.
- A13: kept the datetime ID with an explicit ORDER BY, not an epoch-int or ULID ID, so a decision's ID still reads as its time.
- A27: default (i).

---

## 4. Decisions whose default changes

**D5 (files), restated.** Geo's `export` stays geo's, and `source_file` is the file for every format. The join is now `source_file.geo_export`, a link, not equal IDs. Default unchanged (A).

**D13 (new, from A26), the `source_file` key.** The owner rule allows exactly one hash before evidence: the original file's initial hash. The live hints say the catalog carries **sha1** (`package.members.*.file.sha1`; `chunk_file.match` allows `'sha1'`), while geo's `export` is keyed by **sha256**.
- **(A, default)** Key `source_file` by whatever initial hash the Unity catalog holds for that file (sha1 if that is what it holds), and record it in `initial_hash_algo`. Geo's existing sha256 stays on `export`, joined by `source_file.geo_export`. No second hash is computed.
- **(B)** Compute sha256 for every file at intake and key by it. That is a second hash per file whenever the catalog already holds sha1, so it needs Matt's explicit exception.
- **(C)** Key by a catalog-assigned file ID, with no hash in the ID; the hash becomes a field.

The check that settles it: list Unity `casevault.index.files` columns (outside SurrealDB; specialist A26). If the catalog holds sha256 for every file, (A) and (B) are the same, and the `export` join could use equal IDs again.

**D1 (home): `analysis/main`.** The adviser's default (A), confirmed by the specialist, is the design's home, per Matt's ruling 4. Moving geo into it (with D2, the source of the move) waits on Matt's 11:22 hold; nothing in §1 or §2 needs the move first. Building inside `analysis/geo` or `geo2` is not an option this design offers.

**D3 (device side): replaced by Matt's ruling 1.** One `message` table, one `call` table. No party label on any table; `holder` names the person and `device.third_party_device` is the one flag.

**D4a:** unchanged (A, `draft_revision.content_sha256` not computed).

**D4b (body sha256 inside `match_key`): kept. [Claude] default under Matt's 02:11–02:13 ruling; vetoable.** His words: 02:11 "fucking hash them", 02:12 "We're only normalizing one version. Per side of the conversation.", 02:13 "Just index that shit. If it's a … same. Hash it to be sure". The body hash is what keeps one normalized row per message per side when the same message sits in several backups. The alternative, if Matt vetoes it: native time + sender + rank only, no hash.

**D11 (MMS attachment sha256): settled.** A decoded attachment is a file of its own (`attachments/<name>` beside the XML, E1 §2i); its sha256 is that file's initial hash, which the owner rule allows. It is the attachment's `source_file` id.

**D2, D5, D6–D10, D12:** unchanged. D2 waits on the hold with the geo move.

**What this revision overrides in `03`** (`03` stays as written; where it disagrees with this file, this file wins):
- every `chat_turn` (the §2 diagram, the table list, the ID row, the `claim:[chat_turn:[…]]` ID example, T01 "The 153 live rows become `chat_turn` copies", the re-export scenario, `evidence_relation` IN): replaced by `context_anchors` pointers and the context store's `ai_chat_record`;
- `source_party` everywhere, and D3 "required `source_party` from the holder": replaced by `holder` and `device.third_party_device`;
- the typed SMS Backup & Restore attribute lists: replaced by the lists generated from SyncTech's field page in §1.3;
- D1 option (C), building in geo or geo2: not offered.

**Reminders that still hold:**
- Nothing moves until Matt lifts the 11:22 hold. That includes the pre-DDL export, which counts as a copy (specialist E, accepted).
- No DDL may be applied until the applying user's role is confirmed (E4).
