Byline: Claude Code · Opus 5.5 · 2026-11-24

Not applied; advisory.

## Identity table review: SurrealDB 4.0.1, `reference/case` and `analysis/main`

Nothing was applied or committed. I made no database writes and no repo changes. The only file written is a parse-check input in the scratchpad: `C:\Users\matts\AppData\Local\Temp\claude\a7fe8bcb8e6180d0\85ed5c1e-205c-4eba-95a5-1cbd90c3dfd6\scratchpad\identity_delta_check.surql`.

**Brief check.** The brief matches the files. Counts match the receipt: 2 people, 40 aliases (32 phone, 8 name), 38 identifiers, 43 history rows (`docs/receipts/2026-11-24-identity-migration-dry-run.md:21-32`). Three small mismatches, none blocking:
- The skill path in the brief does not exist. The skill is at `E:/AI_Workspace/__FUCKYOUplugins/plugins/surrealdb/skills/surreal-specialist/SKILL.md`.
- `reference_revision` already exists (`2026-11-22-01-reference-identity.surql:18`). Draft 07 only adds five fields to it.
- The `[kind, value, platform(, account_scope)]` key exists only in a comment (`07:42`). The loader never produces it (`identity_registry_to_surreal.py:298`).

**Live state (read-only, `surrealdb-4.0.1`).**
- Files 01, 02 and 05 are applied.
- `person`, `identifier`, `identifies` and `message` hold 0 rows in both databases.
- So changing a key or a value list now costs no data migration.

---

### Verdict
**Keep the shape, with cuts.**

Keep `identifier <-identifies- person`. The edge is the right SurrealDB pattern here:
- There are 40 dated assertions on 38 identifiers.
- One number carries two assertions with different periods. 810-275-1930 has "2024-11" and "2022-11-08..2025-05-21" (receipt:82-83); 810-353-5467 is the same case (receipt:91-92).
- So the "who, when, why" must be one row per assertion. That is exactly a relation table.

The simpler options both fail:
- **A link from identifier to person** cannot hold two assertions or a number reassigned to someone else.
- **An array of dated objects on person** duplicates the identifier keys that `message.sender` must link to (`03:90`). Every alias edit would then rewrite the person row.

What to cut and fix:
- Cut most of the new typed fields and all six new events.
- Take kind subtypes out of the identifier key.
- Give the edges real date bounds.
- Fix `fn::sbr_label` and the shared normaliser.

---

### Recommended DDL
This passed `surreal validate` with the local 4.0.1 binary (`surreal 4.0.1 for windows`). It has not been applied anywhere.

It replaces draft 07. Run the same block in `analysis/main`, changing only the USE line. The applied `copied_at` fields stay there.

```surql
USE NS reference DB case;
BEGIN TRANSACTION;

ALTER TABLE person COMMENT 'A real person in the case. id = the registry entity UUID, stable, never a name. name is display only; two people with one name stay two records. A merged person points at its survivor through merged_into. Revised, never deleted';
DEFINE FIELD OVERWRITE short_name  ON person TYPE none | string COMMENT 'registry.person.short_name (Matt, Katrina)';
DEFINE FIELD OVERWRITE merged_into ON person TYPE none | record<person> COMMENT 'The survivor when this person was merged; readers follow it';
DEFINE FIELD OVERWRITE source_refs ON person TYPE array<object> FLEXIBLE DEFAULT [] COMMENT 'registry.entity.provenance: every {system, native_id, locator} as read';
DEFINE FIELD OVERWRITE registry    ON person TYPE none | object FLEXIBLE COMMENT 'Every other registry.entity and registry.person column, verbatim under its own name';

ALTER TABLE identifier COMMENT 'One number, address or name as it appears in messages. id = [kind, value] for phones, emails, RCS handles and short codes (both parts come from fn::sbr_party, so they are never corrected by hand); id = [name, value, scope] for a name, where scope is the place it is unique: a platform (facebook), a device key for per-export labels such as Me, or any for a registry name with no stated place. Finer name kinds (legal, maiden, nickname) live on identifies.source_kind. An unknown number is just this row, with no identifies edge (Matt 19:41)';
DEFINE FIELD OVERWRITE kind ON identifier TYPE 'phone' | 'email' | 'account' | 'handle' | 'short_code' | 'device_line' | 'ai_assistant' | 'name';

DEFINE FIELD OVERWRITE state         ON identifies TYPE 'confirmed' | 'from_contacts' | 'proposed' | 'retired' COMMENT 'retired = no longer believed; never used to label';
DEFINE FIELD OVERWRITE raw_value     ON identifies TYPE none | string COMMENT 'The identifier exactly as the source spelled it';
DEFINE FIELD OVERWRITE source_kind   ON identifies TYPE none | string COMMENT 'registry alias_kind verbatim (name, legal, phone, ...)';
DEFINE FIELD OVERWRITE period_stated ON identifies TYPE none | string COMMENT 'The period exactly as given; valid_from and valid_to are read from it (half-open, America/Detroit days)';
DEFINE FIELD OVERWRITE source_refs   ON identifies TYPE array<object> FLEXIBLE DEFAULT [] COMMENT 'registry.entity_alias.provenance as read';
DEFINE FIELD OVERWRITE registry      ON identifies TYPE none | object FLEXIBLE COMMENT 'registry.entity_alias status, confidence, normalized, recorded_by and created_at, verbatim';

-- Shared normaliser: one file, applied unchanged to reference/case and analysis/main.
DEFINE FUNCTION OVERWRITE fn::sbr_party($a: string) -> string {
	LET $t = string::lowercase(string::trim($a));
	IF string::contains($t, '@') { RETURN $t; };
	LET $all = string::replace($t, <regex>'[^0-9]', '');
	IF string::len($all) = 0 { RETURN $t; };
	LET $d = IF (string::starts_with($t, '*') OR string::starts_with($t, '#')) AND string::len($all) > 11 {
		string::slice($all, string::len($all) - 10, string::len($all))
	} ELSE { $all };
	IF string::len($d) = 10 { RETURN '+1' + $d; };
	IF string::len($d) = 11 AND string::starts_with($d, '1') { RETURN '+' + $d; };
	IF string::starts_with($t, '+') { RETURN '+' + $d; };
	RETURN $d;
} COMMENT 'Address key for phones, emails and RCS handles. Never used for names';

DEFINE FUNCTION OVERWRITE fn::sbr_name($a: string) -> string {
	RETURN string::lowercase(string::trim(string::replace($a, <regex>'[ \t\r\n]+', ' ')));
} COMMENT 'Name key: lowercase, trimmed, inner spaces collapsed';

DEFINE FUNCTION OVERWRITE fn::sbr_name_identifier($a: string, $scope: string) -> record<identifier> {
	RETURN type::record('identifier', ['name', fn::sbr_name($a), $scope]);
};

DEFINE FUNCTION OVERWRITE fn::sbr_holders($id: record<identifier>, $at: option<datetime>) -> array<record<person>> {
	RETURN array::distinct(($id->(identifies WHERE state IN ['confirmed', 'from_contacts']
		AND ($at = NONE OR ((valid_from = NONE OR valid_from <= $at) AND (valid_to = NONE OR $at < valid_to))))->person)
		.map(|$p| $p.merged_into ?? $p));
} COMMENT 'Who held this identifier at $at (any time when $at is NONE). Retired and proposed edges never count';

DEFINE FUNCTION OVERWRITE fn::sbr_label($ids: array<record<identifier>>, $at: option<datetime>) -> string {
	RETURN array::join($ids.map(|$i| {
		LET $who = fn::sbr_holders($i, $at);
		IF array::len($who) = 0 { RETURN <string> record::id($i)[1] };
		array::join($who.map(|$p| $p.name), ' / ')
	}), ', ');
} COMMENT 'Name when known at $at, else the number or name as written (Matt 19:41). Two holders show as A / B';

COMMIT TRANSACTION;
```

`fn::sbr_identifier`, `fn::sbr_party_kind` and the other file-05 functions stay as they are. Move them into this same shared file so `reference/case` gets them too.

---

### The three queries

**(a) Who is it, given a number or name and a date:**
```surql
LET $id = fn::sbr_identifier($raw);           -- or fn::sbr_name_identifier($raw, 'facebook')
SELECT out AS person, out.name AS name, raw_value, state, valid_from, valid_to, period_stated, basis
FROM identifies
WHERE in = $id AND state IN ['confirmed', 'from_contacts']
  AND (valid_from = NONE OR valid_from <= $at) AND (valid_to = NONE OR $at < valid_to);
-- short form: RETURN fn::sbr_holders($id, $at);
```

**(b) Every identifier of a person, with dates.** This uses the applied index `identifies_person (out, valid_from)` (`01:40`):
```surql
SELECT in AS identifier, in.kind AS kind, record::id(in)[1] AS value, raw_value, source_kind, state,
       valid_from, valid_to, period_stated, basis
FROM identifies WHERE out = $person ORDER BY valid_from;
```

**(c) Messages with names, in time order.** This uses the applied index `message_thread_time` (`03:99`):
```surql
SELECT id, occurred_at, direction, body,
       fn::sbr_label([sender], occurred_at) AS sender_name,
       fn::sbr_label(recipients, occurred_at) AS recipient_names
FROM message
WHERE thread = $thread AND occurred_at >= $from AND occurred_at < $to
ORDER BY occurred_at LIMIT 500;
```
- Each row does one filtered edge walk from its identifier (usually one or two edges), then reads one person.
- The edge-filter form `->(edge WHERE …)->` is documented to filter during the scan, not after.
- For 1M rows, page by `occurred_at`.
- **Speed is not measured.** The tables are empty, so EXPLAIN and timing have to wait for real rows.

---

### Answers in brief

**Q2 – Identifier key.**
- Having kind inside the key is fine only when kind comes from the value itself. For phones, emails, RCS handles and short codes, `fn::sbr_party_kind` derives it, so nobody ever corrects it by hand. Keep `[kind, value]`; it is applied and the SMS projection mints it (`selected_sms_projection.surql:37,75,86`).
- The registry's finer name kinds are judgments, and one was already edited: Katrina's "name" became "legal" (receipt:105). Under the proposal that edit re-keys the record. Put those kinds on `identifies.source_kind`. Make every name `['name', fn::sbr_name(value), scope]`.
- Scope solves "same name, different people":
  - `'facebook'` for a Messenger sender name.
  - A device key for per-export labels like "Me" and "owner".
  - `'any'` for the 8 registry names, which state no platform. These never collide with a scoped message key, so "Me" and "owner" cannot mislabel Katrina Kinzel's exports (the risk named at receipt:52).

**Q4 – Dates.**
- Keep `period_stated` verbatim. Fill the applied `valid_from` / `valid_to` as half-open instants, computed in the loader at midnight America/Detroit and stored in UTC:

  | Stated | `valid_from` | `valid_to` (exclusive) |
  | --- | --- | --- |
  | `a..b` | a | b + 1 day |
  | `2024-11` | 2024-11-01 | 2024-12-01 |
  | `2024-11..12` | 2024-11-01 | 2025-01-01 |
  | `2025` | 2025-01-01 | 2026-01-01 |
  | `2021-2024` | 2021-01-01 | 2025-01-01 |
  | `to 2024` | NONE | 2025-01-01 |
  | empty | NONE | NONE |

- Then "who had it on this date" is the plain WHERE in (a).
- I did not use the existing `time_bound` type (`02:9-17`). It exists only in `analysis/main`, and the two datetime fields are already applied and indexed.

**Q5 – One normalisation rule.**
- Use E.164 (`+1` plus ten digits) from `fn::sbr_party`. Message rows already use it, and the loader already calls it (`identity_registry_to_surreal.py:397-401`).
- It lives in one `.surql` file, applied to both databases. SurrealDB functions belong to one database, so the same file has to be applied to each.
- Every writer computes keys inside its own query: the SMS projection, a future Messenger projection, the identity editor and the loader.
- I ported the `*67` / `#31#` case from the Go `caseidentity.NormIdentifier` (`modules/engine/caseidentity/types.go:742`) into it.
- At cutover, retire `NormIdentifier` and the PostgreSQL `registry.norm_identifier` (`scripts/2026-10-01-case-identity-registry.sql:74`).
- Names never go through `fn::sbr_party`. They use `fn::sbr_name`.

**Q6 – Corrected `fn::sbr_label`.** It is in the DDL above (`fn::sbr_label` plus `fn::sbr_holders`).
- The new `$at` argument is optional. The 4.0 docs say trailing `option<T>` arguments can be omitted, so the existing calls keep parsing.
- Change two of the three callers to pass `occurred_at`:
  - `modules/workbench/api/app/service/analysis_messages.py:15` → `fn::sbr_label([sender], occurred_at)`
  - `selected_sms_projection.surql:116`
- The thread label (`:52`) has no single date. It stays undated and shows every non-retired holder.

**Q7 – Copy versus reading Reference directly.**
- Keep `reference/case` as the source, per the owner ruling recorded in the review (`REVIEW-2026-11-24-shared-identity-surreal.md:234`).
- Keep the `analysis/main` copy. Messages link to identifiers, and the 4.0 docs say links never cross databases.
- The copy is not a pure mirror: the projection creates unknown-number identifiers there (`selected_sms_projection.surql:44,91`). So the refresh must upsert Reference rows and never wipe `identifier`.
- The simplest correct refresh is one query run after each identity edit (also in the validated file). Values read before `USE` carry over, as documented:
  ```surql
  USE NS reference DB case;
  LET $people = SELECT * FROM person; LET $ids = SELECT * FROM identifier; LET $edges = SELECT * FROM identifies;
  USE NS analysis DB main;
  BEGIN TRANSACTION;
  FOR $r IN $people { UPSERT $r.id CONTENT $r RETURN NONE; };
  FOR $r IN $ids { UPSERT $r.id CONTENT $r RETURN NONE; };
  DELETE identifies RETURN NONE;                -- only Reference ever creates these edges
  INSERT RELATION INTO identifies $edges RETURN NONE;
  COMMIT TRANSACTION;
  ```
- Freshness is the applied `copied_at`, plus the `(id, ref_rev)` read comparison the phase-4 README asks for (`phase4-20261122/README.md:24`).
- It needs a login that can read Reference and write Analysis. Today only root can read `reference/case` (receipt:13, :123).

---

### Cut list (draft 07)
- **`person` fields `07:13-36`** (canonical_name through system_to, 23 fields): replace with one `registry` FLEXIBLE object holding them verbatim. Nothing in Surreal reads them, and the values are kept. Several are gate-style flags (`requires_human_review`, `safe_for_legal_use`, `sensitivity_tier`, `data_tier`) that should stay as data, not become schema.
- **`person.merge_decision` `07:39`**: there are 0 merges. If one ever happens, the merge is already recorded in that revision's `reference_revision` row.
- **The 11 new `identifier.kind` values `07:43`** (screen_name, display_name, nickname, legal, maiden, misspelling, phonetic, initials, other): keep only `name`. Finer kinds go to `identifies.source_kind`, and scope goes in the key.
- **`identifier.account_scope` `07:44`**: replaced by the third key element, used for names only.
- **`identifier.registry_normalized` `07:45`**: it is a per-alias value, so it moves into `identifies.registry.normalized`.
- **`identifies.source_status, confidence, asserted_by, asserted_at` `07:51,53,55-56`**: move into `identifies.registry` verbatim. `source_status` maps 1:1 to `state`.
- **`reference_revision` fields `07:59-63`**: put them under `payload.source`. `payload` is already `object FLEXIBLE` (`01:64`), so no DDL is needed.
- **`ref_rev_expected` events `07:66-74`**: they do not do what they claim (see "Wrong" below). The real check is one guarded UPDATE in the one writer.
- **`ref_rev_copy_advances` events `07:128-136`**: they block a legitimate re-copy at the same revision, and the applied `ref_rev_monotonic` (`02:107-121`) already stops a copy going backwards.
- **The whole Analysis person block `07:84-110`**: replace with the same four-field delta as Reference.

### Keep list (non-obvious)
- **One `identifies` edge per alias UUID**: two numbers carry two dated assertions each (receipt:82-83, 91-92).
- **State `retired`**: the registry defines it as "no longer believed" (`scripts/2026-10-01-case-identity-registry.sql:88`), which is not the same as `proposed`.
- **`raw_value`, `source_kind`, `period_stated`, `source_refs` on the edge**: these are the source words and provenance the plans require.
- **The `reference_revision` table (applied)**: it holds the 43-row history with original actors and times, including Katrina's name-to-legal edit.
- **`person.merged_into`**: one field that keeps "one stable person ID" true if a duplicate is ever merged.
- **`ref_rev` and the applied `ref_rev_monotonic` events**: cheap, and the README's `(id, ref_rev)` comparison uses them.
- **Corrected comments on `person` and `identifier`**: `01:12` still says "id is the full-name key", which contradicts the owner's decision.

---

### Wrong in the proposal or the applied code
1. **Name keys break when a kind is edited.** `identity_registry_to_surreal.py:290,298` keys names by registry kind, giving `identifier:[legal, katrina kinzel]`. Editing kind re-keys the record, and no message can mint that key.
2. **`fn::sbr_party` and `fn::sbr_party_kind` (`05:11-27`) misread names and dial codes.** Live pure probe on 4.0.1:
   - "Katrina Kinzel" → kind `phone`
   - "Me" → `short_code`
   - "Katrina 2" → `"2"`
   - "*67 810-555-1234" → `678105551234` (Go gives `8105551234`)

   The loader avoids this for names (`:291`), but any Messenger path through `fn::sbr_identifier` would mint `identifier:['phone','katrina kinzel']`. No Messenger sender projection exists yet; only the SMS projection mints identifiers.
3. **`fn::sbr_label` ignores dates and counts retired edges** (`05:74-75`). Confirmed live in the applied definition. After the load, the retired number +18105223283 would read as Matt Salem (receipt:57).
4. **Stored labels go stale.** `thread.counterpart_label` and `message.counterpart_label` are stamped at projection time (`selected_sms_projection.surql:51-53, :116`). They never refresh after an identity edit. The page reader computes the label live (`analysis_messages.py:15`), so the stored ones can disagree with it. Compute at read time, or re-run the projection after every identity edit.
5. **`ref_rev_expected` (`07:66-74`) is not an expected-revision check.**
   - `UPDATE … SET ref_rev += 1` always passes without the writer naming the revision it read.
   - Any UPDATE that does not bump `ref_rev` throws.
   - The real check is `UPDATE $id SET …, ref_rev = $expected + 1 WHERE ref_rev = $expected`, then confirm one row came back.
6. **`ref_rev_copy_advances` (`07:128-136`) refuses legitimate refreshes.**
   - When the owner links a number the projection already created (ref_rev 1, `02:46`), the Reference copy also arrives at ref_rev 1. Any UPDATE or UPSERT of it throws.
   - Analysis `person.ref_rev` is `none | int` (`02:36`), so NONE-to-NONE updates may also throw. Not probed.
7. **`registry_normalized` keeps only the first alias's value.** `identity_registry_to_surreal.py:300-302` uses `setdefault`, so a per-alias value lands on a per-identifier row. No loss with today's data, because both duplicate pairs share the same value.

**Will draft 07 error on apply?** I found nothing that would. Its parse was validated per receipt:10. Not applied.

### Verification done and not done
- **Done:**
  - Live read-only INFO and row counts on both databases.
  - Pure RETURN probes of the label expression. Run on empty tables, they prove the parse and the fall-back to the number, not the name match. They showed `NONE <= datetime` is true, so the explicit NONE guards are required.
  - Pure probes of the corrected normaliser on 4.0.1. A first draft got the `*67` case wrong because in 4.0.1 `string::slice` takes (start, end); the DDL above uses that form.
  - `surreal validate` passed on the DDL, refresh and query file.
  - Docs checked for: optional trailing arguments, edge filters in parentheses, closures with block bodies, and links that stay inside one database.
- **Not done:**
  - A closure inside a defined function reading a function argument is not probed. My probe captured a LET variable instead.
  - No EXPLAIN or timing (no rows).
  - No Engram entry, because the brief is read-only.

### What I assumed that the owner did not say
- **Date windows are hard limits, with America/Detroit days.** The registry defines a period as "When the identifier was in use, as known" (`scripts/2026-10-01-case-identity-registry.sql:89`). 15 of the 24 full-day ranges cover two days or less (receipt:74-101), which looks like "seen on", not "held for". A strict window labels a message one day outside it with the number, never a wrong name. The owner may want those periods widened instead.
- **Loose periods get their widest reading.** "to 2024" ends at 2025-01-01.
- **`from_contacts` labels a person; `retired` never does,** even inside its own dates.
- **Name scope values:** `facebook`, a device key for "Me" and "owner", `any` for the 8 registry names.
- **Two holders on one date show as "A / B",** not one name.
- **Twenty-three registry person columns go into one verbatim object** instead of typed fields.
- **The `*67` / `#31#` handling is ported from Go** into the shared rule.
- **The Analysis copy is refreshed by one query after each identity edit,** with edges replaced whole.
- **Read-time labels are preferred over stored labels.**
