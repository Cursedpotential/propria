# 07 Normalization flow after conversation selection (view or written table), SurrealDB 4.0.1

> Byline: Claude Code · Opus 5.5 (surreal-graph-adviser) · 2026-11-20. E16 and step 3 of C-W revised the same day against main `33ee8a607` (SBV keeps every attribute), at the parent session's request.

**Status: Advice only, not applied; Matt has not chosen view vs written table.**

Nothing was applied to any database. No other repo file was edited and no case data was opened. Engram was searched once and held nothing newer than the 2026-11-16 19:34–19:36 rulings; nothing was written to it.

**Readiness: provisional.** No statement was parse-checked on a 4.0.1 server: the surreal MCP is unauthenticated and no fixture was authorized. Every form is tagged:

- **[DOC: page]** = taken from the current surrealdb.com page fetched 2026-11-20. The releases page names 4.0.1 (Nov 9 2026) as latest stable, and the 4.0.1 notes change nothing about views.
- **[UNVERIFIED: check]** = not settled by any page fetched.

The fetched pages were saved to the session scratchpad (`define_table`, `define_field`, `define_indexes`, `define_function`, `select`, `insert`, `upsert`, the string/array/time/count function pages, `casting`, `record-ids`, the 4.0 release notes). They were not copied into the repo.

Owner request this answers (Matt, 2026-11-20 14:10–14:11, verbatim, from `docs/OWNER-RULES.md`): "Create a normalization flow. For after I select. Which conversations? And it will extract. Those conversations from Raw Normalize them into. A table that will have all of the messages, all of the human messages by you know who they're with." / "Or do we create that as a view instead? With a joint or whatever, however. Fucking surreal handles it."

## Answer first

1. **Matt's 14:11 question ("a view instead?"): no.** The "all human messages by who they're with" table should be the **written `message` table that `05` §1.3 already defines**, filled by one workflow step (option B). It is not a new table and not a renamed one.
2. **Why not a view (`DEFINE TABLE … AS SELECT`) on 4.0.1:**
   - It refreshes only when its own `FROM` table changes. A changed selection, number-to-name (`identifies`), holder or provenance row leaves it stale until someone re-runs `DEFINE TABLE OVERWRITE`, which is a schema change made at run time.
   - It is read-only, so Matt's corrections and the `05` links that point at `message` cannot sit on it.
   - It cannot read the context store, which is a different database, and that is where the unselected raw records live.
3. **Selection happens once, at the extract.** Only records of chosen conversations are copied from the context store into the analysis raw tables. The `message` rows, and anything that reads them, therefore never need to look the selection up.

---

## A. View or written table: what 4.0.1 views can and cannot do here

| Question | 4.0.1 behaviour | Source |
|---|---|---|
| Can a view read only one source table? | The syntax says `FROM @tables` (plural). What happens with two tables (`sms_backup_sms`, `sms_backup_mms`), including whether each one triggers updates, is not documented. A view may not read its own table. | [DOC: define/table, syntax]; [DOC: 4.0.0 changelog]; two-table refresh [UNVERIFIED: define a view `FROM a, b`, write to `b`, read the view] |
| Can the projection follow links or graph edges (a join)? | Yes ("both graph relations and record links are supported"). But a write to the linked table does not update the view. Example from the page: delete a `product` and it "will still show up". | [DOC: define/table, "Pre-computed table views", 2nd limitation] |
| Can the `WHERE` read the selection table, and does the view change when the selection changes? | The `WHERE` can contain a subquery. A selection write does **not** re-evaluate the view: only the `FROM` table triggers. A stale view is fixed only by `DEFINE TABLE OVERWRITE`, which re-runs the full query. | [DOC: define/table, refresh rule and "Filling a view from existing records"] |
| Can several raw copies collapse into one message row? | Yes, in two ways. (a) A projected `id` (since 4.0) lets "several source records feed one row"; a later write moves or overwrites the row. What happens when one of two contributing raw rows is deleted is not documented. (b) `GROUP BY device, match_key`. Which aggregates are maintained incrementally, other than `count()` and `math::sum/min/max/mean`, is not documented. | [DOC: define/table "Choosing the id of a view row"]; delete semantics [UNVERIFIED]; `array::group` / `time::min` kept up to date in a view [UNVERIFIED] |
| Can a view read another database or namespace? | No. A record link stays inside one database, and a view is one `SELECT` inside its own database. The full SBV records for unselected conversations sit in the context store (`propria/platform`, opened by `context/runtime.py:21-25`), not in `analysis/main`. | [DOC: record-links, as cited in `05` §1.3]; code read |
| Are rows that already exist filled in when the view is defined? | Yes: defining it runs the query over the existing rows. Writes made under `OPTION IMPORT` skip the view, and re-running `DEFINE TABLE OVERWRITE` refills it. | [DOC: define/table "Filling a view from existing records"] |
| Can a view have its own indexes? | A view can have its own fields: 4.0.0 fixed "`DEFINE TABLE OVERWRITE` dropping a view's own fields". Whether `DEFINE INDEX` (B-tree or FULLTEXT) on a view table is accepted and maintained is not documented. | [DOC: 4.0.0 changelog]; index [UNVERIFIED] |
| What happens on UPDATE or DELETE of a source row? | It propagates incrementally. Writes against the view itself (`CREATE`, `INSERT`, `UPSERT`, `UPDATE`, `DELETE`, `RELATE`) are rejected. | [DOC: define/table, 3rd limitation] |
| Does a view restrict its source table? | Yes. "A migration cannot change … a field of a view or of a view's source table." A view over the raw tables would freeze their fields against `ALTER … MIGRATE`. | [DOC: define/field, "Migrating existing records"] |
| Can other tables link to view rows? | `05` points at `message` from `sms_backup_sms.message … REFERENCE ON DELETE REJECT`, `same_message` and `evidence_relation` endpoints, `claim.anchor_sources … REFERENCE ON DELETE REJECT`, `timeline_entry.basis`, and the `message_body` FULLTEXT index. View rows are recomputed and can move key. Whether a REFERENCE or ENFORCED edge to a view row survives a refill is not documented, and a REJECT reference would block the view's own maintenance writes. | [UNVERIFIED]; design risk |
| What does it cost at 30k–500k messages per backup? | Definition and every refill run the whole `SELECT`, including one identifier→person lookup and one holder lookup per row. Every identity, holder or selection change means a full refill. The written table re-touches only the affected rows, through `message_counterpart_time` / `message_device_time`. | [DOC: define/table, 1st limitation]; no timing measured |

**Option A, a view.**
- Gains: no write step for the basics, and copies collapse automatically.
- Losses:
  - stale names, holders and selection until a run-time `DEFINE TABLE OVERWRITE`;
  - no corrections;
  - two views, or an unverified two-table view;
  - unverified indexes;
  - the raw tables' fields frozen;
  - every `05` link into `message` (knowledge anchors, `same_message`, `evidence_relation`, `timeline_entry.basis`) put at risk.

  It also still needs the cross-database extract step, so it saves no workflow step.

**Option B, a written table (default).** One workflow step writes `05`'s `message`.
- Re-projection is targeted.
- Corrections and links behave as `05` designed.
- The cost is one extra statement group per page.

**Where a view does fit later:** a read-only summary that groups `message` by `thread` (count, first and last time), if the selection screen ever needs one. It has one source table and nothing links to it. It is not proposed now.

---

## B. DDL (default = option B), in `analysis/main`, with `05`'s names

**What is reused unchanged:**
- `05` §1.3 `sms_backup_sms` / `sms_backup_mms` (every SyncTech attribute verbatim, plus `extra`, `parts.*`, `addrs.*`, `kept_in.*`, `record_sha256`, `message`);
- `05` §1.3 `thread`, `message`, `source_file`;
- `05` §1.2 copies of `identifier`, `identifies`, `device` (`line`, `third_party_device`) and `holder_of`;
- `05` §1.6 `review_decision`.

Below is only what is added or changed, plus `message` re-listed in the requested column order. Apply in its own transaction, before any write, because of the known gotcha: a record cannot be updated in the transaction that defines its index.

### B0. Functions, defined once in `analysis/main` and once in `propria/platform`

Functions belong to one database. The `propria/platform` copy changes the context store's schema (`platform_store.surql` owner): see E15.

```surql
-- [DOC: define/function (typed args, -> type, IF { } inside a body); fn_string (lowercase, trim, replace with <regex>, len,
--  starts_with, ends_with, contains, split); fn_array (filter, map, distinct, sort, join, len); casting (<int> "42"); fn_time (from_millis)]
DEFINE FUNCTION OVERWRITE fn::sbr_party($a: string) -> string {
	LET $t = string::lowercase(string::trim($a));
	IF string::contains($t, '@') { RETURN $t; };                     -- email or RCS address, kept as written (lowercased)
	LET $d = string::replace($t, <regex>'[^0-9]', '');
	IF string::len($d) = 0 { RETURN $t; };                           -- an alphanumeric sender stays as written
	IF string::len($d) = 10 { RETURN '+1' + $d; };                   -- [Claude] North-American default (E1)
	IF string::len($d) = 11 AND string::starts_with($d, '1') { RETURN '+' + $d; };
	IF string::starts_with($t, '+') { RETURN '+' + $d; };
	RETURN $d;                                                       -- short codes and anything else: digits only
} COMMENT 'Normalized party value for identifier ids; the verbatim address is always kept on the raw row';

DEFINE FUNCTION OVERWRITE fn::sbr_party_kind($p: string) -> string {
	IF string::ends_with($p, 'rcs.google.com') { RETURN 'handle'; };
	IF string::contains($p, '@') { RETURN 'email'; };
	IF string::len($p) <= 6 { RETURN 'short_code'; };
	RETURN 'phone';
};

DEFINE FUNCTION OVERWRITE fn::sbr_identifier($a: string) -> record<identifier> {
	LET $p = fn::sbr_party($a);
	RETURN type::record('identifier', [fn::sbr_party_kind($p), $p]);
};

DEFINE FUNCTION OVERWRITE fn::sbr_join_parties($list: array<string>, $own: array<string>) -> string {
	LET $p = array::sort(array::distinct($list
		.filter(|$x| $x != '' AND $x != 'null' AND $x != 'insert-address-token')
		.map(|$x| fn::sbr_party($x))
		.filter(|$x| $x NOTINSIDE $own)));                             -- [UNVERIFIED: custom fn inside a closure]
	IF array::len($p) = 0 { RETURN 'self'; };
	RETURN array::join($p, '~');
};

-- The conversation key, from SyncTech's own rules (synctech-xml-fields.md:55, 83, 87-90):
--   `address` is the ~-joined participant list; fall back to <addr> when it is missing;
--   an @rcs.google.com address is the RCS chat itself; insert-address-token is the phone's own number.
--   thread_id is not on SyncTech's page and is never a key (E3).
DEFINE FUNCTION OVERWRITE fn::sbr_conversation_key($address: option<string>, $addrs: array<string>, $own: array<string>) -> string {
	LET $a = string::trim($address ?? '');
	IF string::ends_with(string::lowercase($a), 'rcs.google.com') { RETURN string::lowercase($a); };
	IF $a != '' AND $a != 'null' AND $a != 'insert-address-token' { RETURN fn::sbr_join_parties(string::split($a, '~'), $own); };
	RETURN fn::sbr_join_parties($addrs, $own);
};

DEFINE FUNCTION OVERWRITE fn::sbr_ms($v: option<string>) -> option<datetime> {
	IF $v = NONE OR $v = '' OR $v = '0' OR $v = 'null' { RETURN NONE; };
	RETURN time::from_millis(<int> $v);                              -- the server converts; no SDK datetimes (known 4.0.1/SDK 3.0.0b10 gotcha)
};

DEFINE FUNCTION OVERWRITE fn::sbr_box($code: option<string>) -> string {      -- SMS `type` / MMS `msg_box` (synctech :34, :57)
	IF $code = '1' { RETURN 'received'; }; IF $code = '2' { RETURN 'sent'; };  IF $code = '3' { RETURN 'draft'; };
	IF $code = '4' { RETURN 'outbox'; };   IF $code = '5' { RETURN 'failed'; }; IF $code = '6' { RETURN 'queued'; };
	RETURN 'other';
};
DEFINE FUNCTION OVERWRITE fn::sbr_direction($code: option<string>) -> string {
	IF $code = '1' { RETURN 'received'; }; RETURN 'sent';            -- 'sent' = written on this device; `box` says whether it went (E8)
};

DEFINE FUNCTION OVERWRITE fn::sbr_counterpart($key: string) -> option<record<identifier>> {   -- one-to-one only
	IF $key = 'self' OR string::contains($key, '~') { RETURN NONE; };
	IF string::ends_with($key, '@rcs.google.com') AND !string::ends_with($key, '@bot.rcs.google.com') { RETURN NONE; };  -- RCS group chat
	RETURN type::record('identifier', [fn::sbr_party_kind($key), $key]);
};

DEFINE FUNCTION OVERWRITE fn::sbr_label($ids: array<record<identifier>>) -> string {          -- name when known, else the number (Matt 19:41)
	RETURN array::join($ids.map(|$i| ($i->(identifies WHERE state != 'proposed')->person.name)[0] ?? record::id($i)[1]), ', ');
};   -- [UNVERIFIED: graph read inside a closure; record::id on an array id]

DEFINE FUNCTION OVERWRITE fn::sbr_sms_sender($code: option<string>, $address: option<string>, $line: option<record<identifier>>) -> option<record<identifier>> {
	IF $code = '1' { RETURN fn::sbr_identifier($address ?? ''); }; RETURN $line;
};
DEFINE FUNCTION OVERWRITE fn::sbr_sms_recipients($code: option<string>, $address: option<string>, $line: option<record<identifier>>) -> array {
	IF $code = '1' { RETURN [$line]; };
	RETURN string::split($address ?? '', '~').filter(|$x| $x != '').map(|$x| fn::sbr_identifier($x));
};
-- MMS: <addr type> 137 = from, 151 = to, 130 = cc, 129 = bcc (synctech :84); insert-address-token = this phone's line
DEFINE FUNCTION OVERWRITE fn::sbr_addr($a: string, $line: option<record<identifier>>) -> option<record<identifier>> {
	IF $a = 'insert-address-token' { RETURN $line; }; RETURN fn::sbr_identifier($a);
};
DEFINE FUNCTION OVERWRITE fn::sbr_mms_sender($addrs: array<object>, $line: option<record<identifier>>) -> option<record<identifier>> {
	LET $f = $addrs.filter(|$x| $x.type = '137');
	IF array::len($f) = 0 { RETURN NONE; }; RETURN fn::sbr_addr($f[0].address, $line);
};
DEFINE FUNCTION OVERWRITE fn::sbr_mms_recipients($addrs: array<object>, $line: option<record<identifier>>) -> array {
	RETURN $addrs.filter(|$x| $x.type INSIDE ['151', '130', '129']).map(|$x| fn::sbr_addr($x.address, $line));
};
```

### B1. Additions to the `05` raw tables (`sms_backup_sms`; the same four on `sms_backup_mms`)

```surql
BEGIN;
DEFINE FIELD OVERWRITE conversation_key ON sms_backup_sms TYPE none | string
  COMMENT 'fn::sbr_conversation_key(address, addrs, own lines of the device); the thread is thread:[device, ''sms'', conversation_key]';
DEFINE FIELD OVERWRITE match_key ON sms_backup_sms TYPE none | array
  COMMENT '[kind, address as written, fn::sbr_direction(type), date as written, crypto::sha256(body)]; one message per side (03 §key table; D4b)';
DEFINE FIELD OVERWRITE kept_in.*.generation     ON sms_backup_sms TYPE string COMMENT 'SBV generation_id the copy came from';
DEFINE FIELD OVERWRITE kept_in.*.generation_key ON sms_backup_sms TYPE string COMMENT 'propria/platform context_record.generation_key (plain value: no cross-db link)';
DEFINE INDEX OVERWRITE sms_backup_sms_conversation ON sms_backup_sms FIELDS device, conversation_key;
DEFINE INDEX OVERWRITE sms_backup_sms_match        ON sms_backup_sms FIELDS device, match_key;
COMMIT;
-- sms_backup_mms: the same four fields and two indexes. Its match_key is
--   ['mms', address ?? '', fn::sbr_direction(msg_box), date, crypto::sha256(<text/plain parts joined by '\n'>)]
```

- `match_key` is written by the step (C-W, step 4), not by a `VALUE` clause. That keeps it out of the untested VALUE-with-closure form (`05` U3).
- `05`'s third element "sender as written" is folded into direction. The rank element of `03` is dropped (E11).

### B2. Additions to the `05` `thread`

```surql
BEGIN;
DEFINE FIELD OVERWRITE conversation_key  ON thread TYPE string COMMENT '= native_thread_id in the id [device, ''sms'', conversation_key]';
DEFINE FIELD OVERWRITE participants_raw  ON thread TYPE array<string> DEFAULT [] COMMENT 'Addresses as SyncTech wrote them, for display';
DEFINE FIELD OVERWRITE selected          ON thread TYPE bool DEFAULT false COMMENT 'Written together with selection; true when the latest decision is select';
DEFINE FIELD OVERWRITE counterpart_label ON thread TYPE none | string COMMENT 'fn::sbr_label(counterparts)';
DEFINE INDEX OVERWRITE thread_selected ON thread FIELDS selected;
COMMIT;
-- thread.selection (05) stays required: record<review_decision>, the latest decision. Excluded conversations get no thread row (05 rule)
```

### B3. `message`, re-listed in order: identifiers, then times, then parties, then content

The table is empty, so `OVERWRITE` is a plain redefinition. `05` fields are kept by name. **New** is marked.

```surql
BEGIN;
DEFINE TABLE OVERWRITE message TYPE NORMAL SCHEMAFULL COMMENT 'One message per side; id = [device, match_key]; written by the normalization step from raw + identity + holder; rebuildable' PERMISSIONS NONE;
-- identifiers
DEFINE FIELD OVERWRITE device          ON message TYPE record<device>;
DEFINE FIELD OVERWRITE thread          ON message TYPE record<thread> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE platform        ON message TYPE string;
DEFINE FIELD OVERWRITE kind            ON message TYPE 'sms' | 'mms' | 'chat' | 'email' | 'other';
DEFINE FIELD OVERWRITE sms_records     ON message COMPUTED <~(sms_backup_sms FIELD message);   -- link back to raw rows → kept_in.*.file.package_id, .generation
DEFINE FIELD OVERWRITE mms_records     ON message COMPUTED <~(sms_backup_mms FIELD message);
DEFINE FIELD OVERWRITE projection_run  ON message TYPE none | string;            -- NEW: workflow run that last wrote the row
-- times
DEFINE FIELD OVERWRITE occurred_at     ON message TYPE none | datetime COMMENT 'from `date` (Java ms)';
DEFINE FIELD OVERWRITE occurred_native ON message TYPE none | string   COMMENT '`date` verbatim';
DEFINE FIELD OVERWRITE sent_at         ON message TYPE none | datetime COMMENT 'NEW: from `date_sent`; NONE when 0';
DEFINE FIELD OVERWRITE sent_native     ON message TYPE none | string   COMMENT 'NEW: `date_sent` verbatim';
DEFINE FIELD OVERWRITE tz_offset_min   ON message TYPE none | int;
DEFINE FIELD OVERWRITE tz_source       ON message TYPE none | string;
DEFINE FIELD OVERWRITE discovered_at   ON message TYPE none | datetime;
-- parties
DEFINE FIELD OVERWRITE holder            ON message TYPE none | record<person>;
DEFINE FIELD OVERWRITE direction         ON message TYPE 'sent' | 'received';
DEFINE FIELD OVERWRITE box               ON message TYPE 'received' | 'sent' | 'draft' | 'outbox' | 'failed' | 'queued' | 'other';   -- NEW
DEFINE FIELD OVERWRITE sender            ON message TYPE record<identifier>;   -- required: device.line must be set at P1, or the write fails loudly
DEFINE FIELD OVERWRITE recipients        ON message TYPE array<record<identifier>> DEFAULT [];
DEFINE FIELD OVERWRITE counterpart       ON message TYPE none | record<identifier> COMMENT 'one-to-one only; groups via thread.counterparts';
DEFINE FIELD OVERWRITE counterpart_label ON message TYPE none | string COMMENT 'NEW: name when identifies knows it, else the number';
-- content
DEFINE FIELD OVERWRITE body            ON message TYPE none | string;
DEFINE FIELD OVERWRITE attachments     ON message TYPE array<record<source_file>> DEFAULT [];
DEFINE FIELD OVERWRITE copies          ON message TYPE int DEFAULT 1;
-- 05 indexes kept: message_device_time, message_thread_time, message_counterpart_time, message_sender_time, message_discovered, message_body (FULLTEXT)
COMMIT;
```

### B4. Selection records: no new table

`05`'s `review_decision` already has `verdict 'select' | 'noise'`, `surface 'sbv_preview'` and `anchor.package_id / generation / conversation`.

- **Per conversation:**
  - `target` = `thread:[device, 'sms', conversation_key]` (that row may not exist yet);
  - `target_field` = `'selection'`;
  - `verdict` = `'select'` or `'noise'`;
  - `anchor` = {package_id, generation, conversation: conversation_key};
  - `basis` = the earlier decisions it was carried forward from.
- **Partner memory:**
  - derived from `thread.counterparts` of threads where `selected = true`, widened to the same person through `identifies`;
  - plus explicit rows with `target` = the `identifier` or `person`, `target_field` = `'relevant_partner'`, `verdict` = `'keep'` or `'noise'`.
- **Numbers and aliases table:** `05`'s `identifier` / `identifies` (§1.1, copied into `analysis/main` per §1.2).

### B5. The delta for option A (only if Matt prefers a view)

Do not redefine `message`. Add two read-only views beside it. Every `05` link stays on the written `message`, which would then be filled only for messages that knowledge cites.

```surql
DEFINE TABLE OVERWRITE message_sms_view TYPE NORMAL AS
  SELECT [device, match_key] AS id, device, conversation_key, 'sms' AS kind,
         fn::sbr_ms(date) AS occurred_at, date AS occurred_native, fn::sbr_ms(date_sent) AS sent_at, date_sent AS sent_native,
         fn::sbr_direction(type) AS direction, fn::sbr_box(type) AS box,
         fn::sbr_counterpart(conversation_key) AS counterpart, body, id AS raw
  FROM sms_backup_sms WHERE match_key != NONE;   -- [DOC: projected id since 4.0]; custom fn in a view [UNVERIFIED]
-- message_mms_view: the same over sms_backup_mms WHERE m_type != '134'.
-- holder and counterpart_label are left out on purpose: they would go stale (A).
-- Reading both: SELECT … FROM message_sms_view, message_mms_view ORDER BY occurred_at   [DOC: 4.0.1 notes, "several tables"]
```

---

## C. Queries (bind parameters; every one is a top-level statement, never inside `FOR`, a block or a function: 4.0.1 index notes)

### C1. Selection screen: the conversations of one package, with counts and a date range, no message text

Runs in `propria/platform`. It reads the context records the SBV publisher wrote: `payload.kind`, `payload.occurred_at`, and `payload.native.sbv_record.Metadata`, whose keys are the Go field names of `SMSEntry`/`MMSEntry` (`forks/sbv/internal/parser.go`, marshalled by `structMetadata` in `sms_xml_importer.go`). From parser 1.5.0, the same values are also under `Metadata.Attributes.address` and `Metadata.Addrs[*].Attributes`.

```surql
SELECT conversation_key,
       count() AS records, count(is_mms) AS mms_records,
       time::min(at) AS first_at, time::max(at) AS last_at,          -- [UNVERIFIED: time::min/max as GROUP BY aggregates]
       array::group(parties) AS parties, array::group(names) AS contact_names
FROM (
  SELECT fn::sbr_conversation_key(payload.native.sbv_record.Metadata.Address,
                                  payload.native.sbv_record.Metadata.Addrs.*.Address ?? [], $own_lines) AS conversation_key,
         payload.native.sbv_record.Metadata.Parts != NONE AS is_mms,
         <datetime> payload.occurred_at AS at,
         string::split(payload.native.sbv_record.Metadata.Address ?? '', '~') AS parties,
         [payload.native.sbv_record.Metadata.ContactName] AS names
  FROM context_record
  WHERE generation_key = $generation_key AND payload.kind = 'message'      -- index context_record_ordinal (prefix)
)
GROUP BY conversation_key ORDER BY last_at DESC;                          -- [DOC: select GROUP BY alias; array::group]
-- Calls and rejected/malformed rows: SELECT payload.kind AS kind, count() AS n FROM context_record WHERE generation_key = $generation_key GROUP BY kind;
```

**Pre-tick data**, in `analysis/main`. These are two requests; the app joins them.

```surql
LET $sel_ids  = array::distinct(array::flatten((SELECT VALUE counterparts FROM thread WHERE selected = true)));   -- thread_selected
LET $people   = (SELECT VALUE out FROM identifies WHERE in INSIDE $sel_ids AND state != 'proposed');
LET $same_ids = (SELECT VALUE in FROM identifies WHERE out INSIDE $people AND state != 'proposed');            -- identifies_person
RETURN {
  relevant_identifiers: array::union($sel_ids, $same_ids),
  partner_decisions: (SELECT target, verdict, decided_at FROM review_decision WHERE target_field = 'relevant_partner' ORDER BY decided_at DESC),
  device_threads: (SELECT id, conversation_key, selected, selection.verdict AS last_verdict, selection.decided_at AS last_at
                   FROM thread:[$device, 'sms', NONE]..=[$device, 'sms', ..])    -- [DOC: record-ids ranges]
};
```

Pre-tick rule [Claude, E6], in this order:
1. The thread's own latest decision wins.
2. Otherwise, a conversation is ticked when any of its parties is a relevant identifier, unless the latest explicit `relevant_partner` decision is `noise`.
3. Otherwise it is unticked.

### C2. Writing a selection (the screen's submit), one transaction in `analysis/main`

```surql
BEGIN;
LET $at = time::now();          -- one minted time for every id and decided_at (05 C10b)
-- $rows: [{ thread, conversation_key, verdict: 'select'|'noise', counterparts: [identifier], participants_raw, is_group, basis: [review_decision], reason }]
INSERT INTO review_decision $rows.map(|$r| {
  id: type::record('review_decision', [$r.thread, 'selection', $at]), target: $r.thread, target_field: 'selection',
  verdict: $r.verdict, decided_value: { v: { conversation_key: $r.conversation_key } },
  anchor: { package_id: $package_id, generation: $generation, conversation: $r.conversation_key },
  basis: $r.basis, reason: $r.reason, surface: 'sbv_preview',
  request_key: string::join(':', 'sbv_preview', $submission_id, $r.conversation_key),
  decided_by: 'matt', decided_at: $at });                         -- [DOC: insert array]; closure building ids [UNVERIFIED]
INSERT INTO thread $rows.filter(|$r| $r.verdict = 'select').map(|$r| {
  id: $r.thread, device: $device, platform: 'sms', conversation_key: $r.conversation_key, counterparts: $r.counterparts,
  participants_raw: $r.participants_raw, is_group: $r.is_group, selected: true,
  selection: type::record('review_decision', [$r.thread, 'selection', $at]), counterpart_label: fn::sbr_label($r.counterparts) })
ON DUPLICATE KEY UPDATE selection = $input.selection, selected = true, counterparts = $input.counterparts,
  counterpart_label = $input.counterpart_label;                   -- [DOC: insert ON DUPLICATE KEY UPDATE, $input]
UPDATE thread SET selection = type::record('review_decision', [id, 'selection', $at]), selected = false
  WHERE id INSIDE $rows.filter(|$r| $r.verdict = 'noise').map(|$r| $r.thread);
COMMIT;
```

### C3. The normalized messages with one person or number, in time order (`analysis/main`)

```surql
LET $ids = IF record::tb($who) = 'person' { (SELECT VALUE in FROM identifies WHERE out = $who AND state != 'proposed') } ELSE { [$who] };  -- [UNVERIFIED: IF as an expression]; or bind $ids from the app
SELECT id, kind, thread, occurred_at, occurred_native, sent_at, sent_native, holder, direction, box,
       sender, recipients, counterpart, counterpart_label, body, attachments, copies
FROM message WHERE counterpart INSIDE $ids AND thread.selected = true ORDER BY occurred_at;   -- message_counterpart_time
-- Group threads with the same person:
SELECT id, kind, thread, occurred_at, sent_at, direction, sender, recipients, thread.counterpart_label AS with_whom, body
FROM message WHERE thread INSIDE (SELECT VALUE id FROM thread WHERE counterparts.* CONTAINSANY $ids AND selected = true)
ORDER BY occurred_at;                                                                          -- thread_counterparts, message_thread_time
```

If `EXPLAIN` shows a table scan, use `05` (b)'s fallback: one statement per identifier, merged by `occurred_at`.

### C4. Which raw rows hold the same message across overlapping backups (`analysis/main`)

```surql
SELECT id, occurred_at, occurred_native, copies,
  sms_records.{ id, record_sha256, `read`, status, multiplicity,
                kept_in: kept_in.{ generation, generation_key, positions,
                                   file: file.{ id, package_id, file_name, xml_root.backup_date } } } AS sms_copies,
  mms_records.{ id, record_sha256, `read`, multiplicity,
                kept_in: kept_in.{ generation, positions, file: file.{ id, package_id, file_name } } } AS mms_copies
FROM ONLY $message;
```

- Byte-identical copies are one raw row with several `kept_in` entries.
- Copies that differ (for example, `read` changed between backups) are separate raw rows with the same `match_key`, under one message.
- Every position in every backup is a point lookup in `propria/platform` with `generation_key` and `ordinal` from `kept_in`.

---

## C-W. The one place the workflow step calls, in order

Name the step for the implementer, for example `sbr_normalize_selected`, in the Go engine (one engine). The SBV publish of the C2 submit triggers it. Every numbered request is separate; each write page is one `BEGIN…COMMIT` under 1 MiB, about 500 records.

0. **DDL**, once and separate from all writes: B0 in both databases, then B1, B2, B3.
1. **C2**, the selection transaction.
2. **Read** `propria/platform`, paged:
   ```surql
   SELECT ordinal, payload.native.sbv_record.Metadata AS metadata, payload.native.sbv_record.SourcePos AS source_pos,
          payload.native.sbv_record.Raw AS raw, payload.native.sbv_record.RawLocator AS raw_locator,   -- for record_sha256 only
          payload.native.sbv_record.Attachments AS attachments, payload.native.sbv_attachment_relative_paths AS attachment_paths
   FROM context_record
   WHERE generation_key = $generation_key AND ordinal > $after AND ordinal <= $after + 500 AND payload.kind = 'message'
     AND fn::sbr_conversation_key(payload.native.sbv_record.Metadata.Address,
           payload.native.sbv_record.Metadata.Addrs.*.Address ?? [], $own_lines) INSIDE $selected_keys
   ORDER BY ordinal;
   ```
3. **Map the attributes (code, not a statement). Revised 2026-11-20 against main `33ee8a607`.**
   - **Generation 1.5.0 and later:** read the raw-row attributes from `Metadata.Attributes`. No re-decoding of `Raw` is needed. The code on main confirms why:
     - `parser.go`: each of `SMSEntry`, `MMSEntry`, `MMSPart`, `MMSAddr` and `CallEntry` has `UnmarshalXML`, which sets `Attributes = attributeMap(start.Attr)`. That is every start-tag attribute, under its original name, entity-decoded, empty values kept.
     - `sms_xml_importer.go`: the MMS path decodes with `xml.NewDecoder(sanitized).Decode(&entry)`, which calls those unmarshalers, including those of the nested parts and addrs. `structMetadata` marshals the entry to JSON, and `Attributes` has no JSON tag, so it is exported under the key `Attributes`.
   - **What goes where:**
     - every `<sms>` / `<mms>` attribute: a declared field when SyncTech's page names it, otherwise `extra`;
     - `Metadata.Parts[*].Attributes` → `parts.*`;
     - `Metadata.Addrs[*].Attributes` → `addrs.*`;
     - `Metadata.BackupRoot` (`Element`, `Count`, `BackupSet`, `BackupDate`, `Type`, `Attributes`, `HeaderComment`) → `source_file.xml_root` and `xml_prolog.comment`.
   - **Exception, `<part data>`:** its value is always `""` in `Attributes`. The bytes are the decoded attachment artifact (`Attachments[*]`), which becomes `parts.*.file` and `parts.*.relative_path` (`05` D11). The stylesheet line is not in `BackupRoot`; `xml_prolog.stylesheet` stays unfilled from this source.
   - **Still computed here:** `record_sha256`, from `Raw` or the raw artifact (the 02:11 ruling's "hash of the record's original bytes"), and the attachment `source_file` ids.
   - **Generations from parser 1.4.0 and earlier** have no `Attributes`. Re-run the package under 1.5.0 (a new generation) before normalizing it; do not mix generations.
4. **Write** `analysis/main`, one transaction per page:
   ```surql
   INSERT IGNORE INTO identifier $new_identifiers;      -- created_by 'message_projection' (E14)
   INSERT INTO sms_backup_sms $sms_rows ON DUPLICATE KEY UPDATE kept_in = array::union(kept_in, $input.kept_in),
     multiplicity = math::max([multiplicity, $input.multiplicity]);
   INSERT INTO sms_backup_mms $mms_rows ON DUPLICATE KEY UPDATE kept_in = array::union(kept_in, $input.kept_in),
     multiplicity = math::max([multiplicity, $input.multiplicity]);
   UPDATE sms_backup_sms SET conversation_key = fn::sbr_conversation_key(address, [], $own_lines),
     match_key = ['sms', address ?? '', fn::sbr_direction(type), date ?? '', crypto::sha256(body ?? '')]
     WHERE id INSIDE $sms_ids AND match_key = NONE;     -- crypto::sha256 not fetched today [UNVERIFIED form]
   UPDATE sms_backup_mms SET conversation_key = fn::sbr_conversation_key(address, addrs.*.address ?? [], $own_lines),
     match_key = ['mms', address ?? '', fn::sbr_direction(msg_box), date ?? '',
       crypto::sha256(array::join(parts.filter(|$p| $p.ct = 'text/plain').map(|$p| $p.text ?? ''), '\n'))]
     WHERE id INSIDE $mms_ids AND match_key = NONE;
   ```
5. **Project** `analysis/main`, one transaction per page:
   ```surql
   INSERT IGNORE INTO message (SELECT
       type::record('message', [device, match_key]) AS id, device,
       type::record('thread', [device, 'sms', conversation_key]) AS thread, 'sms' AS platform, 'sms' AS kind, $run AS projection_run,
       fn::sbr_ms(date) AS occurred_at, date AS occurred_native, fn::sbr_ms(date_sent) AS sent_at, date_sent AS sent_native,
       (SELECT VALUE in FROM holder_of WHERE out = $parent.device
          AND (valid_from = NONE OR valid_from <= fn::sbr_ms($parent.date))
          AND (valid_to = NONE OR valid_to > fn::sbr_ms($parent.date)) LIMIT 1)[0] AS holder,       -- holder_of_device
       fn::sbr_direction(type) AS direction, fn::sbr_box(type) AS box,
       fn::sbr_sms_sender(type, address, device.line) AS sender,
       fn::sbr_sms_recipients(type, address, device.line) AS recipients,
       fn::sbr_counterpart(conversation_key) AS counterpart,
       type::record('thread', [device, 'sms', conversation_key]).counterpart_label AS counterpart_label,
       body, [] AS attachments
     FROM sms_backup_sms WHERE id INSIDE $sms_ids AND message = NONE);   -- [DOC: insert INTO … (SELECT …); IGNORE]
   -- MMS: the same from sms_backup_mms WHERE id INSIDE $mms_ids AND message = NONE AND m_type != '134', with
   --   kind 'mms', fn::sbr_box(msg_box), fn::sbr_direction(msg_box), fn::sbr_mms_sender(addrs, device.line),
   --   fn::sbr_mms_recipients(addrs, device.line), body = the text/plain parts joined by '\n', attachments = attachment_files
   UPDATE sms_backup_sms SET message = type::record('message', [device, match_key]) WHERE id INSIDE $sms_ids AND message = NONE;
   UPDATE sms_backup_mms SET message = type::record('message', [device, match_key]) WHERE id INSIDE $mms_ids AND message = NONE AND m_type != '134';
   UPDATE message SET copies = array::len(sms_records) + array::len(mms_records) WHERE id INSIDE $touched_messages;
   ```
   The message id is an array id whose elements are a record and an array: `05` U5 [UNVERIFIED].
6. **Checks:** run D.

**Re-projection** (identity or holder changed; not a new run):
```surql
UPDATE message SET counterpart_label = fn::sbr_label([counterpart]) WHERE counterpart = $identifier;
UPDATE thread SET counterpart_label = fn::sbr_label(counterparts) WHERE counterparts.* CONTAINS $identifier;
UPDATE message SET holder = (…same holder subquery…) WHERE device = $device;   -- message_device_time
```

---

## D. Completeness checks (what should be in the normalized output vs what is)

**D1. Per package and per year**, in `analysis/main`. `SPLIT` and `GROUP` cannot share a statement [DOC: select, "SPLIT and GROUP are mutually exclusive"], so `SPLIT` sits in the inner query.

```surql
LET $keys = (SELECT VALUE conversation_key FROM thread:[$device, 'sms', NONE]..=[$device, 'sms', ..] WHERE selected = true);
SELECT kept_in.file.package_id AS package_id, time::year(fn::sbr_ms(date)) AS year,
       count() AS raw_rows, count(message != NONE) AS normalized,
       count(kind = 'mms' AND m_type = '134') AS receipts_not_messages,
       count(message = NONE AND !(kind = 'mms' AND m_type = '134')) AS missing      -- must be 0
FROM (
  SELECT kept_in, date, message, 'sms' AS kind, NONE AS m_type FROM sms_backup_sms WHERE device = $device AND conversation_key INSIDE $keys SPLIT kept_in
)
GROUP BY package_id, year ORDER BY package_id, year;
-- The same over sms_backup_mms ('mms' AS kind, m_type). [DOC: count(any) counts truthy; time::year]
-- Year NONE or year < 1990 = a date that did not convert as milliseconds (E18).
```

**D2. Context store vs analysis raw, per generation** (two requests).

```surql
-- propria/platform: records the selection should have brought over
SELECT count() AS expected FROM context_record
WHERE generation_key = $generation_key AND payload.kind = 'message'
  AND fn::sbr_conversation_key(payload.native.sbv_record.Metadata.Address,
        payload.native.sbv_record.Metadata.Addrs.*.Address ?? [], $own_lines) INSIDE $selected_keys
GROUP ALL;
-- analysis/main: positions stored for that generation (expected = sum, per type)
SELECT math::sum(array::len(kept_in.positions)) AS stored FROM (
  SELECT kept_in FROM sms_backup_sms WHERE device = $device SPLIT kept_in
) WHERE kept_in.generation_key = $generation_key GROUP ALL;      -- plus the same over sms_backup_mms
```

**D3. Rows that should be normalized and are not.** This must return only MMS delivery receipts:

```surql
SELECT id, conversation_key, date, type FROM sms_backup_sms WHERE device = $device AND conversation_key INSIDE $keys AND message = NONE;
SELECT id, conversation_key, date, msg_box, m_type FROM sms_backup_mms WHERE device = $device AND conversation_key INSIDE $keys AND message = NONE;
```

**D4. Messages without a sender** (`device.line` missing), or in a thread that is not selected:

```surql
SELECT count() FROM message WHERE device = $device AND thread.selected != true GROUP ALL;
```

The `05` attribute completeness check (attributes in the source = declared fields set + `extra` keys) still runs at step 4. From parser 1.5.0 its source side is the key set of `Metadata.Attributes` per element type, plus `Metadata.BackupRoot.Attributes` for the root.

---

## E. Assumptions Matt has not made, and changes to `05`

**Assumptions, each his to veto:**
1. **Number normalization:** strip everything but digits; 10 digits → `+1…`; 11 digits starting with 1 → `+…`; emails and RCS lowercased; ≤6 digits is a short code. The raw address always stays verbatim.
2. **A conversation** is per device, keyed by the sorted normalized parties minus the phone's own lines, joined with `~`. SMS and MMS with the same party share one thread, so `thread.platform = 'sms'` for both. An RCS group is keyed by its `@rcs.google.com` address. A thread with only own numbers is keyed `'self'`.
3. **`thread_id`:** the Go struct reads it (`parser.go`, `SMSEntry.ThreadID` / `MMSEntry.ThreadID`) but it is not on SyncTech's page. It goes to `extra` (it is in `Attributes` when present) and is never the key.
4. **Scope of a selection:** one decision applies to the conversation on that device across every backup (package) of the device. The package it was made on is recorded in `anchor.package_id`. It is not a per-package choice.
5. **Exclusion** is recorded as verdict `'noise'`, following Matt's 16:30 "noise filter is me deciding".
6. **Pre-tick:**
   - The rule and its precedence are as in C1.
   - Conversations with no history start unticked. Matt's 16:33 wording ("whole conversations … excluding certain") could mean everything starts ticked; his call.
   - Matt's submit is the decision; the carried-forward tick is not recorded as his until he submits.
7. **Partner relevance** = the counterparts of selected threads, widened to the same person through `identifies` (`state != 'proposed'`), plus explicit `relevant_partner` decisions.
8. **Drafts, outbox, failed and queued** messages are normalized with `direction 'sent'` and the new `box` field. Unknown codes become `box 'other'` with `direction 'sent'`.
9. **MMS delivery receipts** (`m_type 134`) are not normalized; they are counted in D1.
10. **MMS body** = the text/plain parts joined by `'\n'`, in document order.
11. **`match_key`** = `[kind, address as written, direction, date as written, body sha256]`. The rank element of `03` is dropped because full-millisecond native time makes it moot. The body sha256 stays under `05` D4b. Copies that differ only in `read` or `contact_name` merge into one message.
12. **`counterpart_label`** takes the first non-proposed person name and ignores the `identifies` validity window; a group label is names or numbers joined by ", ".
13. **`date_sent` of `'0'`, empty or `'null'`** becomes `sent_at = NONE`.
14. **Unknown numbers** become `identifier` rows (`created_by 'message_projection'`, no `identifies` edge) in the `analysis/main` copy. How they reach `reference/case` (the one numbers table, Matt 19:42) is open.
15. **The `fn::sbr_*` functions** must also be defined in `propria/platform`, which is a context-store schema change owned by `modules/Consignatio/ContainerStudio/schema/platform_store.surql`. The alternative is to have SBV emit the conversation key at parse time, which needs a new parser version and generation.
16. **SBV attribute capture: now fixed for new generations; revised 2026-11-20 against main `33ee8a607` (merged 14:33 EST).**
    - **As first delivered:** `Metadata` was only the JSON of the named Go fields. It lacked `date_sent`, `locked` and `s_chat` on `<sms>`; `date_sent`, `locked`, `sub_id`, `status`, `text_only`, `restricted` and the "Other columns" on `<mms>`; `post_dial_digits` and `subscription_component_name` on `<call>`. Every attribute existed only in `Raw`.
    - **On main now, confirmed in `modules/Probata/probata/modules/forks/sbv/internal/parser.go` and `sms_xml_importer.go`:**
      - every start-tag attribute of `sms`, `mms`, `part`, `addr` and `call` is kept under its original name in an `Attributes` map on the record's `Metadata`;
      - named fields were added (`DateSent`, `Locked`, `SChat`, `TextOnly`, `Restricted`, `SubID`, `Status`, `SubCS`, `CTL`, `Exp`, `Pri`, `RespSt`, `CID`, `SubscriptionComponentName`, `PostDialDigits`);
      - `Metadata.BackupRoot` (root attributes plus the header comment) is on every record;
      - the streaming parser is 1.5.0 (`sbv_context.py` `PARSER_VERSION = "1.5.0"`, `workflow.go:328`), so each re-run is a new generation.
    - **What remains:**
      - `<part data>` is emptied in `Attributes` by design; its bytes are the attachment artifact.
      - `BackupRoot` holds no stylesheet line.
      - Generations from 1.4.0 and earlier lack `Attributes`; normalize only 1.5.0+ generations.
      - Not checked here: whether a 1.5.0 generation has been published for any package yet.
17. **Selection runs before the raw copy.** The 2026-11-20 14:10 words "extract those conversations from Raw" are read as: Raw = the full SBV context records in `propria/platform`; analysis raw = chosen threads only (`05` §1.3, `03` §3d "When a raw row is created").
18. **MMS `date` / `date_sent` are taken as milliseconds,** as SyncTech's page states (`synctech-xml-fields.md:56`). D1's year check is the only guard; no file was scanned (Matt's 2026-11-17 refusal).
19. **Plugin path.** The adviser skill was found at `E:\AI_Workspace\__FUCKYOUplugins\plugins\surrealdb\skills\surreal-graph-adviser\SKILL.md`. The documented path, `E:\AI_Workspace\plugins\plugins\surrealdb\…`, does not exist, so the plugins folder has been renamed and the routing docs and skill references point at a missing path.

**What this changes in `05`** (additions; nothing renamed or removed):
- `sms_backup_sms` / `sms_backup_mms`: add `conversation_key`, `match_key`, `kept_in.*.generation`, `kept_in.*.generation_key`, and indexes `*_conversation` and `*_match`.
- `thread`: add `conversation_key` (it fills the id's `native_thread_id`), `participants_raw`, `selected`, `counterpart_label`, and index `thread_selected`. The id's platform value is `'sms'`.
- `message`:
  - add `sent_at`, `sent_native`, `box`, `counterpart_label`, `projection_run`;
  - `direction` now means "written on this device or received";
  - the column order is re-listed;
  - `match_key` composition is pinned (rank dropped).
- `review_decision`: two `target_field` values in use, `'selection'` and `'relevant_partner'`. No DDL change.
- 15 new `fn::sbr_*` functions, in `analysis/main` and `propria/platform`.
- **Untested forms added:**
  - a custom function inside a closure;
  - graph reads inside a closure;
  - `IF` as an expression (C3 only; the app can bind `$ids` instead);
  - `time::min`/`max` and `array::group` as GROUP BY aggregates;
  - `crypto::sha256` (not fetched today);
  - the `05` U5 array-in-array message id;
  - for option A only: views over two tables, indexes on views, and REFERENCE or ENFORCED edges to view rows.

  Each is settled by one fixture write and read-back on the real empty `analysis/main` before the first ingest. No `EXPLAIN` has been run (`05` U8 still open).

**Files read:**
- the adviser skill and its `references/handoff.md`, plus the graph-modeling and graph-research skills, under `E:\AI_Workspace\__FUCKYOUplugins\plugins\surrealdb\skills\`
- `README.md`, `05-graph-adviser-rev.md`, `06-readiness.md` and `03-graph-adviser.md` (§3d and the key table) in this folder
- `docs/OWNER-RULES.md`
- `docs/references/files/sms-backup-restore/synctech-xml-fields.md`
- `modules/Consignatio/Intake/backend/src/casebible_index/context/store.py`, `context/runtime.py`, `investigation/sbv_context.py`
- `modules/Probata/probata/modules/forks/sbv/internal/parser.go`, `sms_xml_importer.go`, `pkg/parseonly/parseonly.go` (re-read on main `33ee8a607` for E16 and step 3)

**What Claude added that Matt did not say:** every item in E1–E18, the `fn::sbr_*` names and logic, the `box`, `counterpart_label`, `projection_run`, `selected` and `participants_raw` fields, the `'relevant_partner'` decision field, and the pre-tick precedence.
