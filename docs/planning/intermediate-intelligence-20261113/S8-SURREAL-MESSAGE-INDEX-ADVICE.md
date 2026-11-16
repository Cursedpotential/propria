> _Byline: Claude Code · Opus 5.5 (surreal-specialist subagent, advisory only) · 2026-11-16. Copied into the repo by the parent session. Nothing here is applied; it is the design input for task S8._

# Message index, per-side normalization and SMS backup supersession on SurrealDB 4.0.1

> _Byline: Claude Code · Opus 5.5 (surreal-specialist skill, OpenAI dot / GPT-6.1 bundle of 2026-11-11) · 2026-11-16._
> Advisory only. Nothing was written to any live SurrealDB and no DDL was applied anywhere. Task S8 in
> `docs/planning/intermediate-intelligence-20261113/TASKS.md`; rules in `docs/OWNER-RULES.md` ("Cumulative SMS backups", 02:08–02:14).

## Answer first

- **The index is one table: `msg_index`, one row per distinct record per device.** Its record ID is `[device_key, record_sha256]`. Asking "is this record already in the table?" is then a record-ID point lookup, and a retry is idempotent by construction. No per-device tables.
- **Which backups contain each record lives in `msg_occurrence`, one row per (source file version, record hash).** Its ID is `[source_key, record_sha256]`, so "is every hash of the older file in the newer one?" is the same point lookup against the newer file's prefix.
- **One normalized row per side: `conv_message`, keyed `[device_key, match_key]`.** `match_key` is the existing 2026-10-02 same-device key (`working.message_match_key`, PostgreSQL): device | platform | sorted parties | sender | UTC second | body sha256, ported unchanged. Each `msg_index` row links to its `conv_message` with a plain record link (`REFERENCE`). Several byte variants of one message, from any number of backups, therefore reach one normalized row.
- **Cross-side links are a graph edge, `same_message`** (`TYPE RELATION IN conv_message OUT conv_message ENFORCED`). The edge carries the match basis, method version, confidence and Matt's decision. The two rows are never merged.
- **Supersession:**
  - The check is "every distinct `record_sha256` of the older file exists under the newer file's `msg_occurrence` prefix (same approved device)". It is paged by record-ID range in hash order.
  - Its receipt is a `msg_supersession` row in SurrealDB. The verified-move receipt goes to PostgreSQL, per the data-boundary rule.
  - An older file holding an incomplete rejected record cannot be superseded.
- **Four things block a correct build:**
  - byte identity across backups is unmeasured (§A);
  - MMS attachments extracted beside a superseded XML would leave with it (§C);
  - the device key must come from an approved P1 label (§D);
  - `canonical_message.v1` has no hash or device field (§Q6).

## Owner answers since this advice (2026-11-16 15:58–16:34)

_Byline: Claude Code · Opus 5.5 · 2026-11-16 (stage-1 decisions M1–M4 in `ANALYSIS-DISCUSSION.md`; Matt's words in `docs/OWNER-RULES.md` "Messages go straight into analysis" and "Cumulative SMS backups")._

- **The index matches Matt's restatement.** Matt, 16:31: "a read and a index of the individual messages based on receiver ID and hash and timestamp … processes only the changed messages". `msg_index` is keyed on the record hash and looked up by device, time, sender and parties (Q1), so no change is needed.
- **Only Matt's own device is superseded; her backups are single copies and always kept** (Matt, 15:58). Q4 runs per device, so nothing changes; her device simply never has a supersession.
- **The removed file keeps its record.** Matt, 16:29: "we will have a record of the other files and it's metadata that could be referenced". **[Claude]** So the Unity catalog row for the removed file stays, and D2's default (A, keep the occurrence rows) fits; Matt did not speak to occurrence rows themselves. Supersession still ends in a proposal to Matt (Q6 item 5), and nothing moves yet (owner 11:22).
- **Normalization now covers selected conversations only.** Messages go straight into the analysis tables, and Matt picks which conversations go there in the SBV preview (16:33); partners he marked relevant are picked automatically later (16:34). **[Claude]** So the index still covers every record of every backup, because it proves coverage, but Q1 step 3 and Q2 normalize only records that are new **and** in a selected conversation. Q6 item 3 (publishing every row of every backup) is answered the same way in `E1-ENGINE-DESIGN.md` §2i.
- **Not settled: same-second identical messages.** The stage-1 review (G2) asks that two identical messages in the same second never collapse. `match_key` truncates to the second (open risks below), so they would. This is a table-design choice (Matt 02:10: "I'm not the designer here of the tables"), recorded as an open item in `TASKS.md` S1-fix.

## Evidence levels used below

| Tag | Meaning |
|---|---|
| **[probe 4.0.1]** | Ran read-only on `surreal-analysis` (`/version` = `surrealdb-4.0.1`, `http://100.91.190.107:8479`, root login from `~/.secrets/surreal-case-admin.env`, ns/db `propria/platform`), 2026-11-16. Pure expressions or `SELECT`s that return nothing; no row read except counts and field names. |
| **[import 4.0.1]** | The form is in `modules/Consignatio/ContainerStudio/schema/platform_store.surql`, and that file's DDL was imported into 4.0.1 at the cutover (`docs/receipts/2026-11-13-surreal-v4-cutover/README.md`: `propria/platform`, 15 tables). |
| **[doc]** | Official docs read 2026-11-16 (URLs cited). |
| **[hypothesis]** | Not tested. Every performance number at 100k+ records is in this class. |

Probes and their results:
- `record::exists(package:['zz_probe','x'])` → `false`.
- A range with a parameter inside an array ID, `LET $o='zz_probe'; RETURN package:[$o, NONE]..=[$o, ..]`, → `package:['zz_probe', NONE]..=['zz_probe', ..]`.
- `SELECT VALUE id FROM` that range → `[]`.
- `type::record('package', ['a','b'])` → `package:['a', 'b']`.
- `SELECT VALUE id FROM [package:['zz_probe','a'], …]` (missing IDs) → `[]`.
- `['a','b'].filter(|$h| !record::exists(type::record('package', ['zz_probe', $h])))` → `['a','b']`.
- `array::union(['p1'], ['p1','p2'])` → `['p1','p2']`.
- `crypto::sha256('abc')` matches the standard digest.
- `record::exists` on an undefined table → `false` (no error).

Docs: [DEFINE INDEX](https://surrealdb.com/docs/reference/query-language/statements/define/indexes), [DEFINE FIELD](https://surrealdb.com/docs/reference/query-language/statements/define/field), [DEFINE TABLE](https://surrealdb.com/docs/reference/query-language/statements/define/table), [record references](https://surrealdb.com/docs/reference/query-language/language-primitives/record-references), [record IDs](https://surrealdb.com/docs/surrealql/datamodel/ids), [INSERT](https://surrealdb.com/docs/reference/query-language/statements/insert), [UPSERT](https://surrealdb.com/docs/reference/query-language/statements/upsert), [RELATE](https://surrealdb.com/docs/reference/query-language/statements/relate), [record functions](https://surrealdb.com/docs/reference/query-language/functions/database-functions/record), [type functions](https://surrealdb.com/docs/reference/query-language/functions/database-functions/type), [3.x → 4.x migration](https://surrealdb.com/docs/build/migrating/from-old-surrealdb-versions/3x-to-4x).

4.0 facts that shape the design [doc, 3x-to-4x]:
- `LIMIT` without `ORDER BY` returns *some* rows, not the first by ID, so every cursor orders explicitly.
- An `UPSERT` that creates a row reports missing required fields.
- `INSERT IGNORE` skips only an existing ID or a `UNIQUE` conflict; other errors still fail the statement.
- A statement outside a transaction that loses a write conflict is re-run by the server up to 10 times.
- A system user needs `DEFINE TABLE` rights for a write that would create a table, so the DDL exists before any Activity writes.
- A nested field needs its parent defined first.
- `COMPUTED`/`VALUE`/`ASSERT` clauses may not write.
- A `UNIQUE` index on an array field makes each element unique, so arrays are kept out of unique keys [doc, define/indexes].

## Q1. The message index table

DDL sketch. It is not applied, and the names and shapes are my proposal (see "What I made up"):

```surql
-- One row per distinct original record per device. id = [device_key, record_sha256].
DEFINE TABLE IF NOT EXISTS msg_index SCHEMAFULL
  COMMENT 'S8 message index: one row per distinct record bytes per device; filled in processing after adoption, never by a detector';
DEFINE FIELD OVERWRITE device        ON msg_index TYPE record<msg_device> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE record_sha256 ON msg_index TYPE string ASSERT string::len($value) = 64;
DEFINE FIELD OVERWRITE record_canon  ON msg_index TYPE string;          -- 'h2-rawelement-v1' (SBV custodyhash.CanonH2), see §B
DEFINE FIELD OVERWRITE byte_count    ON msg_index TYPE int;
DEFINE FIELD OVERWRITE bytes_complete ON msg_index TYPE bool;           -- false for a truncated rejected record
DEFINE FIELD OVERWRITE status        ON msg_index TYPE string ASSERT $value IN ['parsed','rejected'];
DEFINE FIELD OVERWRITE kind          ON msg_index TYPE string;          -- sms | mms | call (element name)
DEFINE FIELD OVERWRITE occurred_at   ON msg_index TYPE option<datetime>;
DEFINE FIELD OVERWRITE raw_date_ms   ON msg_index TYPE option<int>;     -- the export's own `date`, verbatim
DEFINE FIELD OVERWRITE raw_date_sent_ms ON msg_index TYPE option<int>;  -- SMS B&R `date_sent` when present (cross-side basis)
DEFINE FIELD OVERWRITE sender        ON msg_index TYPE option<string>;  -- raw, as the export wrote it ('self' allowed)
DEFINE FIELD OVERWRITE receivers     ON msg_index TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE parties_key   ON msg_index TYPE string;          -- sorted distinct parties joined by U+001F; never an array in an index
DEFINE FIELD OVERWRITE export_msg_id ON msg_index TYPE option<string>;  -- MMS m_id; SMS and calls have none
DEFINE FIELD OVERWRITE match_key     ON msg_index TYPE option<string>;  -- §Q2; NONE for rejected records
DEFINE FIELD OVERWRITE message       ON msg_index TYPE option<record<conv_message>> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE occurrences   ON msg_index COMPUTED <~(msg_occurrence FIELD index_row);
DEFINE INDEX IF NOT EXISTS msg_index_lookup  ON msg_index FIELDS device, occurred_at, sender, parties_key;
DEFINE INDEX IF NOT EXISTS msg_index_export  ON msg_index FIELDS device, export_msg_id;
DEFINE INDEX IF NOT EXISTS msg_index_match   ON msg_index FIELDS device, match_key;
DEFINE INDEX IF NOT EXISTS msg_index_message ON msg_index FIELDS message;

-- One row per (source file version, record hash). id = [source_key, record_sha256].
DEFINE TABLE IF NOT EXISTS msg_occurrence SCHEMAFULL
  COMMENT 'Which original file versions hold each indexed record; positions keeps byte-identical repeats inside one file';
DEFINE FIELD OVERWRITE index_row   ON msg_occurrence TYPE record<msg_index> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE source_key  ON msg_occurrence TYPE string;    -- stable id of bucket/key/version_id (E1 S2b key)
DEFINE FIELD OVERWRITE source      ON msg_occurrence TYPE object;
DEFINE FIELD OVERWRITE source.bucket     ON msg_occurrence TYPE string;
DEFINE FIELD OVERWRITE source.key        ON msg_occurrence TYPE string;
DEFINE FIELD OVERWRITE source.version_id ON msg_occurrence TYPE string;
DEFINE FIELD OVERWRITE package     ON msg_occurrence TYPE record<package> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE container   ON msg_occurrence TYPE record<container> VALUE package.owner;
DEFINE FIELD OVERWRITE member_ordinal ON msg_occurrence TYPE int;
DEFINE FIELD OVERWRITE generation  ON msg_occurrence TYPE string;
DEFINE FIELD OVERWRITE positions   ON msg_occurrence TYPE array<string> DEFAULT [];   -- SBV SourcePos, e.g. 'element:12'
DEFINE FIELD OVERWRITE multiplicity ON msg_occurrence TYPE int VALUE array::len(positions);
DEFINE INDEX IF NOT EXISTS msg_occurrence_index ON msg_occurrence FIELDS index_row;   -- field not named `index` (INDEX is a keyword; unverified whether it parses)

-- Completeness of one file's index pass (owner code-quality rule: count every derived value).
DEFINE TABLE IF NOT EXISTS msg_index_pass SCHEMAFULL COMMENT 'id = [source_key]; complete only when counts reconcile';
DEFINE FIELD OVERWRITE device ON msg_index_pass TYPE record<msg_device>;
DEFINE FIELD OVERWRITE source_key ON msg_index_pass TYPE string;
DEFINE FIELD OVERWRITE declared_count ON msg_index_pass TYPE option<int>;   -- root <smses count=…>
DEFINE FIELD OVERWRITE records_seen   ON msg_index_pass TYPE int;           -- parsed + rejected
DEFINE FIELD OVERWRITE rejected_incomplete ON msg_index_pass TYPE int;
DEFINE FIELD OVERWRITE distinct_hashes ON msg_index_pass TYPE int;
DEFINE FIELD OVERWRITE hash_set_sha256 ON msg_index_pass TYPE string;       -- sha256 over sorted distinct hashes, '\n'-joined
DEFINE FIELD OVERWRITE new_records   ON msg_index_pass TYPE int;
DEFINE FIELD OVERWRITE backup_date   ON msg_index_pass TYPE option<datetime>; -- root backup_date / file-name stamp
DEFINE FIELD OVERWRITE state ON msg_index_pass TYPE string ASSERT $value IN ['running','complete','failed'];
```

**Device table.** The ID is a stable physical device. The holder is a field, so correcting the holder never re-keys anything (§D):

```surql
DEFINE TABLE IF NOT EXISTS msg_device SCHEMAFULL COMMENT 'id e.g. msg_device:["sms-backup-restore","8103535467"]';
DEFINE FIELD OVERWRITE tool    ON msg_device TYPE string;
DEFINE FIELD OVERWRITE number  ON msg_device TYPE string;          -- casevault device folder
DEFINE FIELD OVERWRITE holder  ON msg_device TYPE option<string>;  -- P1-approved person label; NONE until approved
DEFINE FIELD OVERWRITE holder_approved_at ON msg_device TYPE option<datetime>;
```

**Why one table, not one per device:**
- With the device as the first ID element, each device's rows are one contiguous key range. A per-device range scan (`msg_index:[$d, NONE]..=[$d, ..]`, [probe 4.0.1] parameter form) gives partitioning locality for free.
- One table per device would need DDL per new phone, `UNION` reads across devices, and duplicated indexes.

**Check at scale.** The Activity streams the parse and keeps no file in memory; it holds only the current batch:
1. Hash every record as it streams (§B). Send only hash plus metadata, never the raw bytes or the MMS base64.
2. Batches of 1,000 records [hypothesis: ~150 KB request; the old surreal-intake 700 KB `/sql` cap is not known to apply to surreal-analysis]. One read finds the hashes not yet indexed for this device:
   ```surql
   RETURN $batch.filter(|$r| !record::exists(type::record('msg_index', [$device, $r.h]))).map(|$r| $r.h);
   ```
   [probe 4.0.1 for the filter/exists/type::record form; cost per 1,000 point reads untested]
3. One write transaction per batch: `INSERT IGNORE INTO msg_index $new_rows` plus the occurrence upserts in Q5. Only the returned "not yet indexed" hashes go on to normalization (Q2). That is Matt's "only extract the messages that aren't there".
4. Close the file: `msg_index_pass.records_seen` must equal the parser's count and, when present, the XML root `count`. `state = 'complete'` only when they reconcile. A mismatch fails the pass loudly; no silent cap.

## Q2. One normalized row per side, linked to every occurrence

- **Per-side identity is `[device_key, match_key]`.** It reuses the owner-ruled 2026-10-02 same-device key in `modules/Probata/probata/scripts/2026-10-02-message-occurrence-same-device.sql`:
  - fields: device | platform | sorted distinct parties | sender | UTC time truncated to the second | body sha256;
  - Matt, 15:40 that day: "If it's a real duplicate from the exact same type of file from the exact same device, then we don't need it."
  - Port the string construction byte-for-byte so old and new keys agree.
- **A byte variant of the same message gets the same `conv_message`.** This covers a later backup that rewrote `contact_name` or `readable_date` (§A). The variant is a second `msg_index` row whose `message` link points to the existing row. The second normalized row that "one version per side" forbids is never created.
- **Links, not edges, for index → message and occurrence → index.**
  - Each relation is many-to-one, has no properties and needs no lifecycle of its own.
  - At cumulative-backup volume, edges would add one edge record per occurrence; one occurrence row per message per kept backup is in the millions [hypothesis].
  - `REFERENCE` plus a `COMPUTED <~(table FIELD field)` reverse field gives the backward walk without storing arrays [import 4.0.1: the same forms are live in `platform_store.surql`]. "Every backup holding this message" is `conv_message:x.records.occurrences`, or an indexed `WHERE` on `msg_index.message` and then `msg_occurrence.index_row`.
- **The engine's sibling is `conv_message` (`modules/engine/surrealsink/writes.go`). It is not live:** it is not among the 38 tables [probe 4.0.1].
  - Re-key it rather than add a parallel table. Its ID becomes `[device_key, match_key]`, and `source_version_id`/`ordinal` drop out of the identity (kept as "first seen" provenance only). Options under "Decisions for Matt".

```surql
DEFINE TABLE IF NOT EXISTS conv_message SCHEMAFULL COMMENT 'One normalized message per side (device); id = [device_key, match_key]';
DEFINE FIELD OVERWRITE device      ON conv_message TYPE record<msg_device> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE match_key   ON conv_message TYPE string;
DEFINE FIELD OVERWRITE kind        ON conv_message TYPE string;
DEFINE FIELD OVERWRITE occurred_at ON conv_message TYPE option<datetime>;
DEFINE FIELD OVERWRITE raw_time    ON conv_message TYPE option<string>;
DEFINE FIELD OVERWRITE sender      ON conv_message TYPE option<string>;
DEFINE FIELD OVERWRITE recipients  ON conv_message TYPE array<string> DEFAULT [];
DEFINE FIELD OVERWRITE body        ON conv_message TYPE option<string>;
DEFINE FIELD OVERWRITE attachments ON conv_message TYPE array<object> FLEXIBLE DEFAULT [];   -- canonical_message.v1 entries, §C
DEFINE FIELD OVERWRITE native      ON conv_message TYPE object FLEXIBLE;                      -- the chosen variant's native row
DEFINE FIELD OVERWRITE records     ON conv_message COMPUTED <~(msg_index FIELD message);
DEFINE INDEX IF NOT EXISTS conv_message_time ON conv_message FIELDS device, occurred_at;
DEFINE INDEX IF NOT EXISTS conv_message_body ON conv_message FIELDS body FULLTEXT ANALYZER platform_text BM25;
```

## Q3. Cross-side link (Matt's phone ↔ Katrina Kinzel's phone)

Two rows stay separate (Matt 02:10, "Technically, it's a different message … different containers even"). They are linked by an edge, because the link needs identity, basis, confidence and Matt's decision, which a field cannot carry cleanly:

```surql
DEFINE TABLE IF NOT EXISTS same_message SCHEMAFULL TYPE RELATION IN conv_message OUT conv_message ENFORCED
  COMMENT 'Same communication seen from two devices; proposal until Matt decides; id = [in, out, method_version]';
DEFINE FIELD OVERWRITE basis          ON same_message TYPE object FLEXIBLE;   -- body_equal, send_delta_ms, parties_mirror, attachment_sha_overlap, export ids
DEFINE FIELD OVERWRITE method         ON same_message TYPE string;
DEFINE FIELD OVERWRITE method_version ON same_message TYPE string;
DEFINE FIELD OVERWRITE confidence     ON same_message TYPE float ASSERT $value >= 0 AND $value <= 1;
DEFINE FIELD OVERWRITE state          ON same_message TYPE string DEFAULT 'proposed' ASSERT $value IN ['proposed','confirmed','rejected'];
DEFINE FIELD OVERWRITE decided_by     ON same_message TYPE option<string>;
DEFINE FIELD OVERWRITE decided_at     ON same_message TYPE option<datetime>;
DEFINE INDEX IF NOT EXISTS same_message_pair ON same_message FIELDS in, out UNIQUE;
```

- **Writing a proposal:**
  ```surql
  INSERT RELATION IGNORE INTO same_message { id: [$a, $b, $v], in: $a, out: $b, … };
  ```
  - `in` is always the lower record ID, so the pair has one direction.
  - `IGNORE` means a rerun never overwrites Matt's `state`. Use it, not `RELATE … OR UPDATE`; the RELATE page contradicts itself on re-running an existing edge ID [doc].
- **Match basis for SMS [hypothesis; check on real files]:**
  - The two bodies are byte-equal.
  - The parties mirror: the sender on one side is the other device's number.
  - The receiving side's `date_sent` is within a stated tolerance of the sending side's `date`.
  - For MMS, attachment sha256 values overlap.
  - Anything weaker stays `proposed` with a lower confidence. Nothing is merged.
- **Shared fields (Matt: "conserve a field and reference the same field").** The edge is the shared reference. A shared `message_text` record keyed by body sha256 is an optional extra (option Q3-B). It saves little for SMS-sized bodies.

## Q4. Supersession check and receipt

**Preconditions, all required:**
1. Both files' devices are the same `msg_device` with a P1-approved holder.
2. The newer file has `msg_index_pass.state = 'complete'` with reconciled counts.
3. The older file has `rejected_incomplete = 0`. An incomplete rejected record can't be proven by hash, so the older file stays.
4. The older file's backup date is earlier.
5. A pre-filter: `older.distinct_hashes <= newer.distinct_hashes`.

**Containment check.** It is paged in hash order by record-ID range, so no secondary index and no full sort is needed [parameter-in-range form: probe 4.0.1; ordering cost at 100k: hypothesis, check with `EXPLAIN`].

```surql
-- Older file already indexed: page through its own occurrence prefix.
LET $page = (SELECT VALUE record::id(id)[1] FROM msg_occurrence:[$older, $after]..=[$older, ..]
             ORDER BY id LIMIT 5000);
RETURN {
  n: array::len($page),
  last: array::last($page),
  missing: $page.filter(|$h| $h != $after AND !record::exists(type::record('msg_occurrence', [$newer, $h])))
};
```

- If the older file was never indexed (newest-first ordering, the cheap path), the Activity streams the older file's hashes and runs the same `record::exists` filter per batch.
- Either way, write nothing for the older file unless it turns out to hold something new.
- **Duplicates inside one file.** A hash that occurs k times in the older file and at least once in the newer counts as present, because byte-identical repeats carry no extra message. The receipt still reports every multiplicity drop so Matt can see it. This is my default; option Q4-B requires multiplicity ≤ the newer file's.

**Receipt** (SurrealDB, the data fact):

```surql
DEFINE TABLE IF NOT EXISTS msg_supersession SCHEMAFULL COMMENT 'id = [device_key, older_source_key, newer_source_key, check_version]; audit record';
-- fields: device; older{source, package, backup_date, records_seen, distinct_hashes, hash_set_sha256, file_sha1/size from Unity};
--         newer{same}; found_count; missing_count (must be 0); multiplicity_drops[]; near_misses (same match_key, different hash);
--         record_canon; check_version; parser (SBV version); generations; checked_at; move_journal_id (PostgreSQL); state.
```

- The verified move goes through the existing workflow: copy, verify, then remove. Its row goes in PostgreSQL journaling (OWNER-RULES "Data boundary": "move and verification receipts"). Unity's writer records the new placement.
- B2 keeps the old version as a hidden version, and Matt purges those himself.
- State count and size before the move (global transfer rule).

## Q5. Idempotency and retries (Temporal Activities)

| Write | Key | Statement form | Retry behaviour |
|---|---|---|---|
| index row | `[device_key, record_sha256]` | `INSERT IGNORE INTO msg_index …` | A second identical insert is skipped [doc]. Fields are pure functions of bytes + device. |
| occurrence | `[source_key, record_sha256]` | `UPSERT type::record('msg_occurrence', [$src, $h]) SET …, positions = array::union(positions, $pos)` | Union makes a replay a no-op [probe: `array::union`]. Every required field is set on each UPSERT, because a creating UPSERT reports missing ones [doc]. |
| normalized row | `[device_key, match_key]` | `INSERT IGNORE INTO conv_message …`, then `UPDATE msg_index:[…] SET message = …` | Concurrency-safe by key. Corrections Matt makes later are never overwritten, because IGNORE never updates. |
| cross-side edge | `[in, out, method_version]` | `INSERT RELATION IGNORE` | Never touches a decided edge. |
| pass / supersession | `[source_key]` / `[device, older, newer, version]` | `UPSERT … SET` counts | Recomputed values only. Decision fields are written once. |

- **Activity input:** `source_key`, generation, device, batch range. Heartbeat details hold the last committed ordinal, or the last hash cursor for the check.
- **Atomicity:** one batch is one `BEGIN … COMMIT`. A conflict inside an explicit transaction surfaces as an error and Temporal retries the batch. Single statements outside a transaction are re-run by the server up to 10 times [doc].
- **Ordering:** serialize per device with one workflow ID per device (e.g. `msg-index-<device_key>`). A supersession check then never races an index pass of the same device.
- **Default order inside a device:** largest backup first, so later checks are read-only and older files write nothing.

## Q6. Conflicts with the repo and the layout ruling

1. **`docs/planning/messaging-elt-20261113/DEDUPLICATION.md` (2026-11-14)** puts one canonical message across both phones once matched. That conflicts with Matt 2026-11-16 02:10–02:12 (two messages, one per side). Newest wins: the edge replaces the merge. Its "store shared text once" point survives only as option Q3-B.
2. **`DATA-CONTRACT.md`: "Keep each export occurrence even when another export contains a matching message"** conflicts with removing a superseded binary (02:08). Default: keep the superseded file's `msg_occurrence` rows as provenance, since they point at a B2 hidden version, unless Matt says drop them (Decision D2).
3. **Per-generation tables duplicate across backups.**
   - Live `context_record` is keyed `generation_key, ordinal` [probe 4.0.1: UNIQUE index `context_record_ordinal`; 225 rows; full `payload` + `payload_json` per row].
   - The engine `conv_message` is keyed by source version + ordinal.
   - Publishing every row of every cumulative backup there breaks "only extract the messages that aren't there". For SMS backups, E1 S2c/S2e must publish only the new records, or the SMS route must skip `context_record`. This changes E1, so the E1 owner decides.
4. **`canonical_message.v1` / `MessageRecord`** (`additionalProperties: false`) has no `record_sha256`, `record_canon`, `bytes_complete`, `export_msg_id`, `date_sent` or device. S8 needs a schema version bump (`canonical_message.v2`) or a sibling index record. Device stays a label, consistent with the file's own rule.
5. **`platform_store.surql` blocks removing a superseded package.**
   - Derived rows reference `package` with `ON DELETE REJECT`, and `membership_revision.actor` must be `'matt'`.
   - So retiring the older package is a Matt-approved membership change, not an Activity delete. That is fine, but it means "supersede" ends in a proposal for Matt.
   - The new tables above use `REJECT` on `package` for the same reason.
6. **That file's header still says "SurrealDB 3.3.4" / surreal-case.** Live is 4.0.1 on surreal-analysis. This is doc drift; fix the header when the file is next touched.
7. **The no-hashing-in-working-steps note (owner 2026-10-02) vs "fucking hash them" (02:11).**
   - Newest wins for this purpose.
   - Name the field `record_sha256` with its canon tag, keep it out of `evidence.*` and custody semantics, and reuse `custodyhash.HashRecordH2` only as the function.
8. **Live `propria/platform` has 38 tables, not the 15 of the schema file** [probe 4.0.1].
   - The extras include the `context_*` set and **eight `overleaf_probe_20261114_*` tables**, which look like test data never purged (live-testing rule). Flagged, not touched.
   - `PLATFORM_STORE` remains open question Q2 in E1 §6b.
9. **The repo's embedded test engine is 3.0.0b10** (`AGENTS.md` table; messaging-elt `GOTCHAS.md` A3). The `msg_device` array IDs, `COMPUTED <~`, `INSERT RELATION IGNORE` and 4.0 range semantics must be tested on 4.0.1 in the devbox, not against that pin.
10. **The PostgreSQL sibling `working.message_occurrence` / `working.message_match_key` / `working.message_device_key` (2026-10-02)** is the earlier version of this exact design. Its data role moves to SurrealDB (OWNER-RULES 2026-10-30, 11-09).
    - Port its key construction and its device rule (`/sms-backup-restore/<number>/`).
    - Do not run S8 through `working.*`.
    - Its `pairLockKey` advisory lock maps to the per-device workflow serialization.
11. **The detector boundary is respected.** Everything above runs after adoption, inside `PackageProcessWorkflow` processing. No file is split, and the XML plus its `.attachments/` and `.derived/` folders stay one package.

## Blocking design points

### §A. Byte identity across backups is unmeasured

- Matt says a newer backup is "literally bite for byte identical, just with a couple extra days"; no receipt checks it.
- SMS Backup & Restore elements carry attributes that can change between backups: `contact_name`, `readable_date` (locale and zone dependent), `read`, `seen`, `locked` [hypothesis].
- A changed attribute changes the record hash. The design fails safe: the older file is not superseded, and the variant still lands on one `conv_message` through `match_key`.
- **Measurement to run before building the remover** (read-only, devbox, two real backups of one device):
  - stream both through the SBV importer and compute per-record sha256;
  - report how many older hashes are present in the newer file;
  - for absent ones, report how many share a `match_key` with a newer record, and diff their attributes by name;
  - report element counts against the root `count`.
- This settles whether supersession will actually fire on Matt's files.

### §B. Which bytes are hashed

- **SMS and call:** the start-tag bytes from `<` to `/>` (`sms_xml_importer.go:126`, `readXMLStartElement`), carried in `Record.Raw`.
  - `sha256(Raw)` equals SBV `HashRecordH2`, canon `h2-rawelement-v1` (`pkg/custodyhash`).
  - That canon matches the legacy `parser.go:930` `trimLeadingXMLSpace` span, because the parse-only importer starts at `<` [code read; equality not run].
- **MMS:** always spooled (`sms_xml_importer.go:627-630`). `Raw` is empty, and the hash is `PrecomputedH2`, a streaming sha256 over the whole element including base64. In the parse-only facade it surfaces as `RawLocator.ContentHash` after `storeArtifact` stages the bytes. That staging is a local spool, against the "no server-disk staging" rule; flag it.
- **Rejected records:** bytes are captured up to `maxRawRecordBytes` (64 MiB) with a `complete` flag. Index them too (`status = 'rejected'`, `bytes_complete`), or "never lose a message" and the counts break.
- **Gap:** the facade without an artifact sink stops at the first MMS (E1 §2i, D3 receipt), so a check-only pass needs a hash-only mode. That is SBV fork work, not a shim.

### §C. MMS attachments against "extract only new, remove the old binary"

E1 §2i puts parts beside the XML they came from (`<stem>.attachments/<locator>/…`). A message first normalized from an older backup points into a folder that is a dependent of that older XML, and the folder moves with it. Options:

- **C-A (default):** before a supersession move, B2 server-side copy each referenced part into the newer XML's attachments folder at the newer file's locator. Then repoint `conv_message.attachments[].relative_path`, verify the sha256 values match, and move the older package whole.
- **C-B:** process newest-first always, so carried messages are extracted from the kept file. This fails when an older file arrives first.
- **C-C:** address parts by content hash in a container-level store. This breaks Matt's "relative link next to the binary".

### §D. Where the device key comes from

- Parser output carries no device (`canonical_message.v1` by design).
- The key comes from the casevault device folder (`SourceCorpus/messaging/sms-backup-restore/<number>/`), proposed at S2g and approved at P1, as in the 2026-10-03 device-holder rule.
- **Fill the index only after P1 approves the device.** Holder corrections change `msg_device.holder` and re-key nothing.
- If Matt later reassigns a file to another device, a re-key job removes that `source_key`'s occurrences and re-runs the pass. Index rows left with no occurrence are dropped in the same job. Idempotent keys make this a re-run.

## Decisions for Matt (lettered, default first)

- **D1, normalized table:** (A) re-key the engine's `conv_message` (not live yet) to `[device, match_key]`; (B) a new table beside it.
- **D2, superseded file's occurrence rows:** (A) keep them as provenance; (B) drop them after the receipt. Claude's default stays (A); it fits Matt's 16:29 answer at file level ("we will have a record of the other files and it's metadata"), which does not speak to occurrence rows.
- **D3, attachments:** C-A / C-B / C-C as in §C.
- **D4, in-file duplicates:** (A) presence counts; (B) multiplicity must not drop.
- **D5, cross-side tolerance:** the `date_sent` window and the confidence tiers, set after a real-file sample.

## Open risks

- Every throughput figure is a hypothesis: per-batch `record::exists` cost, the range-plus-`ORDER BY id` plan, and `INSERT IGNORE` at 1,000 rows. Measure on the devbox against 4.0.1 with `EXPLAIN`, or on a throwaway 4.0.1 instance, before sizing.
- `INSERT RELATION IGNORE` and the `COMPUTED <~` reverse fields on new tables are doc- or import-verified, not run.
- The match-key time truncation is to the second. Two different messages with the same parties, sender, second and body on one device would collapse into one row [rare; inherited from the 2026-10-02 rule].
- A newer backup made after a phone reset can hold less than an older one. The rule only supersedes older ⊆ newer, so both stay. Report it to Matt instead of guessing.
- Leftover `overleaf_probe_*` tables in `propria/platform`.

## What I made up (Matt can disqualify any)

- Table and field names: `msg_index`, `msg_occurrence`, `msg_index_pass`, `msg_device`, `msg_supersession`, `same_message`, `parties_key`, `bytes_complete`, `record_canon`.
- ID shapes: `[device_key, record_sha256]`, `[source_key, record_sha256]`, `[device_key, match_key]`.
- The batch size of 1,000 and page size of 5,000.
- Indexing only after P1 approval.
- Newest-first ordering.
- Presence-not-multiplicity in the containment proof.
- Rejected-incomplete records block supersession.
- The receipt split between SurrealDB and PostgreSQL.
- Re-keying `conv_message`.
- Options C-A/C-B/C-C.
- The cross-side match basis and the use of `date_sent`.

## Verification done vs not

- **Done:** code reads (SBV importer, custodyhash, engine `surrealsink`, `message_record.go`, the PostgreSQL match-key SQL, `platform_store.surql`); 4.0 docs above; read-only probes and table inspection on 4.0.1 listed above.
- **Not done:**
  - any DDL parse on 4.0.1, which was forbidden live;
  - the §A byte-identity measurement;
  - the cross-side basis on real files;
  - all performance numbers;
  - an Engram record of this advice, which is pending and is for the parent session to file.
