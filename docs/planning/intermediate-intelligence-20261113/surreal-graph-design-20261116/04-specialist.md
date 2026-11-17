# 04 Specialist (stage 3 of 3): SurrealQL forms in the graph design, checked against SurrealDB 4.0.1

> Byline: Claude Code · Opus 5.5 (surreal-specialist; skill bundle bylined OpenAI dot / GPT-6.1 / 2026-11-11) · 2026-11-16
>
> - **Advice only.** No DDL was applied, nothing was written to any database, and nothing in the repo changed. **Engram was not written**; the parent records the run.
> - **Scope:** I rule on whether each form in `03-graph-adviser.md` is valid and safe on 4.0.1, and I correct the ones that are wrong. I do not redesign the graph.
> - **Live reads this pass:** `INFO FOR DB` and `INFO FOR TABLE` on `propria/platform`, `propria/index`, `analysis/geo2` and `analysis/main`, plus one `SELECT count() FROM chunk GROUP ALL` on `propria/index`.
>   - They ran inside the devbox, with the credential piped on stdin and never printed.
>   - Script: `spec_read.sh`. Output: `spec_read_out.txt`, 879 lines, both in this folder.
>   - `/version` returned `surrealdb-4.0.1`.
> - **Docs basis:** `https://download.surrealdb.com` returned `v4.0.1`, and `https://surrealdb.com/releases/4.0` names 4.0.1 "LATEST STABLE" (released Nov 9, 2026). So the current docs at surrealdb.com/docs describe the deployed version. I fetched them on 2026-11-16 as `.md` pages; the copies are in `docs/` in this folder.
> - **Not run:** no `EXPLAIN`, no `RETURN` probes, no writes, and no throwaway instance (all forbidden by the brief). Every runtime-behaviour question that the docs do not settle is marked UNTESTED, with the exact check it needs.

## Answer first

### Verdict counts

| List | SEEN LIVE | DOCUMENTED | WRONG | UNTESTED | Total |
|---|---|---|---|---|---|
| A: the adviser's §11 | 6 | 10 | 3 | 8 | 27 |
| B: orchestrator/main list | 5 (B1, B2, B5, B6, B8) | 0 | 1 (B7) | 1 (B4) | 9, including 2 split items |

B's split items:
- **B3 THROW:** SEEN LIVE for the form; rollback and root documented; the unchanged UPDATE untested.
- **B9 cross-database:** ruled per sub-question. (a) and (c) are documented as not possible; (b) is documented as possible.

The line-by-line pass (§C) found 8 more defects that are not §11 forms. They are WRONG or unsafe on 4.0.1, with corrections: C1, C2, C3, C7 (`value`), C8, C9, C10b and C12. Items 4 to 8 of the list below come from that pass.

### WRONG forms and their corrections (details in §A, §B, §C)

1. **Index on an array field for `CONTAINS` (A5).**
   - `DEFINE INDEX claim_anchor_src ON claim FIELDS anchor_sources` is **not used** by `CONTAINS` or `CONTAINSANY`; the query scans the table.
   - Correct form: `FIELDS anchor_sources.*`, with the element form in the query: `anchor_sources.* CONTAINSANY $msgs`.
   - The same fix applies to `kept_in.*.file`, `thread.counterparts.*` and `event_reconciliation.compared_event_refs.*`.
   - Source: define/indexes "Indexing an array field"; 3x-to-4x "`CONTAINS` over an array-element index".
2. **A datetime inside a record ID sorts as text, not by time (A13, B7).**
   - The migration page says: "A datetime inside a record id keeps the text order on every release."
   - So `review_decision:[target, field, decided_at]` is **not** "in time order" when two values in the same second have a different number of fractional digits.
   - Correction: use the range only to select the set, and order explicitly with `ORDER BY decided_at`. Or put an orderable int (epoch nanoseconds) or a ULID in the ID instead of the datetime.
3. **`AND NOT string::starts_with(…)` in the lock's WHEN clause (A27).**
   - `NOT` is not a unary operator in SurrealQL. It appears only among the Relation operators, as `NOT IN`. The unary operator is `!`.
   - Correction: `WHEN ($event = 'UPDATE' OR $event = 'DELETE') AND !string::starts_with($before.request_key, 'test:')`.
4. **Plain objects on SCHEMAFULL tables refuse their keys (§C1, C2).** These definitions reject every key written into them:
   - `kept_in TYPE array<object>`, `parts TYPE array<object>`, `addrs TYPE array<object>`;
   - `claim.place TYPE none | object`;
   - `brain: none | object` inside the `item_provenance` type.

   Correction: either an object-literal type, `FLEXIBLE`, or nested `DEFINE FIELD x.*.y` definitions. The live `package.members` uses the nested form.
5. **Adding required fields to the live `person` table (§C3).**
   - Every database here is at `compatibility: 4` (seen live). At level 4, "a new field whose type does not accept `NONE` … is refused while the table holds records. A `DEFAULT` does not change this."
   - These fields therefore fail wherever `person` holds rows (`geo`, `geo2`, and the home after the geo move): `ref_rev int DEFAULT 1`, `changed_at datetime VALUE …`, `retired bool DEFAULT false` and `copied_at datetime VALUE …`.
   - Correction: `MIGRATE EXISTING ROWS AS <name> USING <value>`, or option types.
   - The adviser's §3c sentence "the existing `person:katrina_kinzel` row stays valid" is wrong as written.
6. **`array::union` takes exactly two arrays (§C, query g).** `array::union(a, b, c)` fails. Nest the calls: `array::union(array::union(a, b), c)`.
7. **`$before` and `$after` as window parameters (query d).**
   - From 4.0 these names are protected inside blocks and functions.
   - At the top level they work only because nothing else binds them there, and they break when the query moves into a `DEFINE FUNCTION` or a block.
   - Rename them, for example to `$lead` and `$lag`.
8. **Query (f) reads `same_message` in one direction only.** The edge is written with `in` = the lower ID, so `->same_message->message` misses every pair where `$m` is the `out` side. Read both directions (§C9).

### Forms that block parts of the design until checked

- **A7, `$before` inside a field `ASSERT` (the copies' `ref_rev` guard).** It is not documented for ASSERT. Use the event form, which is SEEN LIVE, until a probe settles it.
- **A6, an index on `occurred.start` inside a named-type field on a SCHEMAFULL table.**
  - It may fail with "field does not exist".
  - Query (h) also needs the same index on `event`.
  - Fallback: top-level `occurred_start` and `occurred_end` fields filled by `VALUE`, then indexed.
- **A24, `SPATIAL` on `none | geometry<point>`.** Every live SPATIAL index is on a required `geometry<point>`. This affects `timeline_point`.
- **A9, a relation's OUT naming relation tables (`lane_mismatch`).** IN-side relation tables are SEEN LIVE; the OUT side is untested.
- **A16, a bare `?` after an edge name** (`in->said_by->?`, `$i<-said_by<-?`). It is not in the docs; write the node position as `(?)`.
- **A18, `INSIDE $array` on a composite index (queries b, d, g).**
  - The 4.0.1 release notes say that inside a block, loop or function an array parameter, `IN` or a compound index "still reads the whole table".
  - The queries are safe only as top-level statements, and that still needs `EXPLAIN`.
- **A26, the Unity hash.** Live `propria/platform.package.members.*.file` carries `sha1` only, and the index's `chunk_file.match` allows `'sha1'`. That is a live hint that the catalog key is sha1, not sha256. It bears on `source_file:⟨sha256⟩` and the `export` join.

---

## A. The adviser's §11 list (27 forms)

**Locator key:** `spec_read_out.txt:<line>` is tonight's INFO output. `geo_info_out.txt` is the 22:00 INFO read of `analysis/geo`. Doc pages are surrealdb.com/docs paths, all current for 4.0.1 (see the header).

| # | Form | Verdict | Evidence | Correction or note |
|---|---|---|---|---|
| 1 | `DEFINE TYPE … AS { … }` holding `record` and literal unions | **DOCUMENTED** | `statements/define/type` (since 4.0.0): "An object body lists the fields of an object, in the same way as an object literal type on a field". Live geo has `DEFINE TYPE provenance AS { file: string, sha256: none \| string }` (`spec_read_out.txt` types block) | (a) An object type "refuses an object with a missing field or an extra one". Optional members must be `none \| x`, which the design already uses. (b) Types are **per database**, and a type cannot name a type "that does not exist yet", so each database defines its types before the fields that use them. (c) A bare `object` member is strict; see §C2 |
| 2 | A user type as a field type, including `none \| postal_address` | **SEEN LIVE** | `place.source TYPE provenance`, `lived_at.source TYPE provenance`, `visited.semantic TYPE semantic` (geo, geo2). `option<address>` is the define/type example | None |
| 3 | `array<source_anchor>`, an array of a user object type | **DOCUMENTED** | define/type: a named type is usable "in the same places as a built-in type such as `int`" | Not seen live. Cheap probe later: `INFO FOR TABLE` after define |
| 4 | `array<record> REFERENCE ON DELETE REJECT` (untyped record) | **DOCUMENTED** (typed form SEEN LIVE) | Live: `brain_link.chunks TYPE array<record<chunk>> DEFAULT [] REFERENCE ON DELETE REJECT` (`spec_read_out.txt:165`). Record-references doc: "a top-level field of type `record` or array of records". Record IDs doc: `option<array<record>>` | Write `record`, never `record<any>` (record-ids: `<any>` means a table named `any`). INFO will also print an `x.*` sub-definition. Optional: fill `anchor_sources` with `VALUE anchors.source`; the record-references doc documents a VALUE-collected `REFERENCE` array (the `caption_objects` example) |
| 5 | A non-unique index on an array field, used by `CONTAINS` / `CONTAINSANY` | **WRONG** | define/indexes: "An index declared as `FIELDS tags` is not used for `CONTAINS`, and the query scans the table instead". The plain form also "reads the table instead" when "any record has stored … a record link in the field" | `DEFINE INDEX claim_anchor_src ON claim FIELDS anchor_sources.*;` and query `anchor_sources.* CONTAINSANY $msgs`. Confirm with `EXPLAIN` that it is an `IndexScan` or `UnionIndexScan` |
| 6 | An index on a nested field `occurred.start` | **UNTESTED** | define/indexes shows nested array paths (`emails.*.address`) only over defined subfields. On SCHEMAFULL a column that is not a defined field fails ("The field '…' does not exist" is the documented message for method columns). Here `occurred` is a named-type field with no `DEFINE FIELD occurred.start` | Probe on an authorized fixture: define it and read `INFO FOR TABLE`. Fallback: `DEFINE FIELD occurred_start ON claim TYPE none \| datetime VALUE occurred.start;` (and `occurred_end`), index those, and add the same pair to `event` for query (h) |
| 7 | `$before` inside a field `ASSERT` | **UNTESTED** | Documented only for field `VALUE` ("`$before`, which is the field's value before the statement") and field `PERMISSIONS FOR update`. Parameters doc: "Represent the values before and after a mutation on a field". Not shown for ASSERT | Fallback with a live precedent: `DEFINE EVENT ref_rev_monotonic ON <t> WHEN $event = 'UPDATE' AND $after.ref_rev < $before.ref_rev THEN { THROW 'stale ref_rev' };` (event-form `$before` SEEN LIVE: `membership_revision_immutable`, `spec_read_out.txt:327`) |
| 8 | `COMPUTED <~(sms_backup_sms FIELD message)` over `none \| record<message>` | **SEEN LIVE** | `track.points COMPUTED <~(track_point FIELD track)` with `track_point.track TYPE none \| record<track> … REFERENCE ON DELETE REJECT` (geo2, `spec_read_out.txt:700, 715`). Also `container.packages COMPUTED <~(package FIELD owner)` (`:204`) | One computed field per raw table. It is computed on read: do not filter on it (adviser §9 agrees) |
| 9 | A RELATION whose OUT includes relation tables, with `ENFORCED` | **UNTESTED** (IN side SEEN LIVE) | Live: `flagged TYPE RELATION IN visited \| trip \| track OUT review_flag ENFORCED` (geo2 `:540`). Docs refuse only "a lightweight edge as the endpoint of another relation", which implies a classic edge is allowed | Probe: define, then `INFO FOR TABLE lane_mismatch`. ENFORCED is deferred on import (define/table) |
| 10 | `record<claim \| message \| …>` | **SEEN LIVE** | `position.source TYPE record<track_point \| visited \| trip>` (`:616`); `tagged.in TYPE record<container \| package>` (`:443`) | None |
| 11 | `DEFINE EVENT … THROW`: rollback, root, unchanged UPDATE | **SEEN LIVE** for the form; behaviour split | Form: `proposal_decided_final`, `membership_revision_immutable` (`:327, :412`). Rollback DOCUMENTED (define/event: sync events run "within the current transaction"; diagram text "if the event fails the write rolls back too"; throw: "Execution of the query will be aborted"). Root DOCUMENTED (define/event: events run "without any permission checks"; `$auth` is `NONE` "for a change made by a system user such as root", so they fire for root). Import DOCUMENTED: "Events … are not triggered when data is imported" | **Unchanged UPDATE: UNTESTED.** No doc sentence covers it. Check on an authorized fixture: an UPDATE that sets the same value, then count rows of an event-written log. A no-op UPDATE is harmless to the lock either way |
| 12 | `ASSERT $value = 'matt'` + `READONLY` + `DEFAULT time::now()` on one table | **SEEN LIVE** | `container` holds `approved_by … READONLY ASSERT $value = 'matt' …` and `created_at … DEFAULT time::now() READONLY` (`:198, :200`); `brain_link.at TYPE datetime DEFAULT time::now() READONLY` (`:161`) is the exact `decided_at` shape | None |
| 13 | Array IDs `[record, string, datetime]` and `t:[$r, NONE]..=[$r, ..]` | Range form **DOCUMENTED**; the time-order claim is **WRONG** | Record-ids "Record ranges": `temperature:['London', NONE]..=['London', ..]`; ranges compare "whole IDs in their sort order". 3x-to-4x "Datetimes in an index": "A datetime inside a record id keeps the text order on every release" | Keep the range for "every decision on (target, field)". Get time order from `ORDER BY decided_at` (the field, which a 4.0-built B-tree index stores numerically). Do not rely on ID order for "latest" |
| 14 | An array ID whose first element is an array-ID record (`claim:[chat_turn:[…], 120, 188, 1]`) | **DOCUMENTED** | Record-ids: array IDs hold arbitrary values. define/table LIGHTWEIGHT shows record IDs inside an array ID (`follows:[person:one, person:two]`) with "record ranges and ordering" working | A nested array-keyed record inside one is not shown. Cheap parse check later (`INFO`-only is impossible; needs an authorized fixture). Long keys cost key bytes on every index entry |
| 15 | `$node<-edge[WHERE …].{ in.{…}, … }` | **DOCUMENTED** | Idioms (destructuring); relate: `->knows[WHERE has_dated]->person` is valid | Performance: relate says the bracket form is "the generic array filter applied after walking every edge"; `<-(describes WHERE status != 'rejected')` makes it "the edge scan's own predicate". Prefer the parenthesised form |
| 16 | `->?` and `<-?` | **UNTESTED** in the positions the design uses | Documented positions: from a node, `->?`, `<-?` and `<->?` return **edge records** (idioms: "Retrieves all outgoing relationships"). After an edge name, the documented node position is always `(?)`: `->has->(?)`, `<->(?)` (idioms recursion examples, relate). A bare `?` after an edge name appears nowhere in the fetched docs (grep of all 37 pages) | Write the node position as `(?)`: `in->said_by->(?)` (query a), `$i<-said_by<-(?)` and `$i<-mentions<-(?)` (query g), and `->(said_by WHERE …)->(?)`. Bare `->?` from a node is fine when edge records are wanted |
| 17 | `body @1@ $terms` with `search::score(1)` beside other `WHERE` filters | **DOCUMENTED** (syntax); planning **UNTESTED** | search functions: `WHERE text @1@ 'graph'` with `search::score(1)`; operators: multiple MATCHES and AND conditions fixed in 3.3.1; 4.0 BM25 scores are always above 0 | `EXPLAIN` needed to see whether the FULLTEXT index and the composite index are both used or one is a residual filter |
| 18 | `INSIDE $array` on the leading field of a composite index | **UNTESTED** | 4.0.1 release notes: in a block, loop or function, "a parameter holding … array or object still reads the whole table, as do a range, `IN`, a compound index". Top-level `LET` values exist before the next statement is planned | Keep queries (b), (d) and (g) as top-level statements, never inside `DEFINE FUNCTION` or `FOR`, until `EXPLAIN` shows index use. The adviser's per-identifier fallback is right |
| 19 | `record::tb()`, `.filter(\|$r\| …)`, `.map()`, `.flatten()` | **DOCUMENTED** | Record functions; array method chains; closures are allowed in queries (the closure limits apply only to schema clauses, define/field "Clauses that must not have effects") | None |
| 20 | `FROM ONLY $record` with subqueries using `$parent` | **DOCUMENTED** | Parameters: "`$parent` the value one level up when a subquery runs inside another statement". The 4.0 protection covers only `LET $parent` inside a block | None. The `$parent` uses in (f) and (h) are correct |
| 21 | `INSERT IGNORE` / `UPSERT` on array IDs containing records | **DOCUMENTED** (semantics); runtime **UNTESTED** | 3x-to-4x: `INSERT IGNORE` skips only an existing ID or a UNIQUE conflict, and other errors fail; "`UPSERT` that creates a record checks the schema" | The copier's UPSERT must supply every required field when it creates. A `READONLY` field cannot change once set |
| 22 | `DEFINE FIELD … VALUE time::now()` on every write | **SEEN LIVE** | `container.updated_at TYPE datetime VALUE time::now()` (`:210`). define/field: VALUE "runs on every write to the record, not only on writes that set the field" | It also runs on a write that sets nothing, as intended for `changed_at` and `copied_at` |
| 23 | Cross-database link impossible; `USE` between statements | **DOCUMENTED** | record-links "Links stay within one database"; see B9 | See B9 |
| 24 | `SPATIAL` on `none \| geometry<point>` | **UNTESTED** | All live SPATIAL indexes (`location_point`, `track_point_point`, `address_request`, `geo_point_location`) are on **required** `geometry<point>`. define/indexes "Spatial index" (since 4.0.0) says nothing about optional fields | Probe on a fixture. Fallback: a required `point` on a side row that exists only when a point is known |
| 25 | `EXPLAIN` on real data for (b), (c), (d), (e), (g); S8 §A; S2 census | **UNTESTED** | Not allowed in this pass | Needs an authorized read with `EXPLAIN` (plain, not FULL) after data exists |
| 26 | Which initial hash Unity holds | **UNTESTED** (outside SurrealDB) | Live hints: `package.members.*.file.sha1 TYPE none \| string`, with no sha256 member (`spec_read_out.txt:353-366`); `chunk_file.match ASSERT $value INSIDE ['path_original', 'path_current', 'sha1', 'none']` (`:477`) | Query Unity `casevault.index.files` columns before fixing `source_file`'s key |
| 27 | Event WHEN reading `$before.request_key` | Form **SEEN LIVE**; the clause as written is **WRONG** | `$before.state` in WHEN (`:327, :412`); `string::starts_with` live in ASSERT (`:201`). Operators: `NOT` is listed only among Relation operators (`NOT IN`); unary is `!`. Binding power: `AND` binds tighter than `OR` | Choose the intent, then write it with `!`. **(i) Exempt test rows from DELETE only** (what the adviser's text means once parsed, and enough for a purge): `WHEN $event = 'UPDATE' OR ($event = 'DELETE' AND !string::starts_with($before.request_key, 'test:'))`. **(ii) Exempt them from both:** `WHEN ($event = 'UPDATE' OR $event = 'DELETE') AND !string::starts_with($before.request_key, 'test:')`. Default (i): the purge only deletes. `request_key` is a required string, so no `??` is needed |

---

## B. The orchestrator/main list

**B1. `COMPUTED <~table` and `<~(table FIELD f)`, including on `none | record<x>` fields: SEEN LIVE.**
- Live: `container.packages COMPUTED <~(package FIELD owner)` (platform `:204`); `conversation.turns COMPUTED <~(turn FIELD conversation)` (`:253`); `track.points COMPUTED <~(track_point FIELD track)` over `none | record<track>` (geo2 `:700, :715`).
- Documented rules (record-references):
  - The referencing field must be top-level and carry `REFERENCE`.
  - `<~` works only when the incoming field has `REFERENCE`.
  - The default `ON DELETE` is `IGNORE`, so `<~` keeps listing deleted referrers unless the clause is `REJECT`, `CASCADE` or `UNSET`.

**B2. `READONLY`: SEEN LIVE** (`brain_link.at`, `container.*`, `proposal.*`, `schema_migrations.applied_at`).
- define/field: READONLY "prevent[s] any updates to a field".
- A READONLY field in an array ID's companion field must be written once with its final value. This matters for `review_decision.decided_at` (§C10).

**B3. `THROW` inside `DEFINE EVENT`.**
- **Form:** SEEN LIVE (`proposal_decided_final`, `membership_revision_immutable`).
- **Aborts and rolls back the write:** DOCUMENTED. Sync events run in the same transaction (define/event), and a failure fails that transaction.
  - Caveat, documented: an `ASYNC` event runs later in its own transaction, so a THROW there does **not** roll back the write. The design's events have no `ASYNC`, which is correct.
- **Fires for root:** DOCUMENTED. Event bodies run "without any permission checks", and `$auth` is `NONE` "for a change made by a system user such as root".
- **Does not fire on import:** DOCUMENTED. The define/event note and the import page say an export's `OPTION IMPORT` line suppresses events, and ENFORCED and field checks are deferred too.
- **An UPDATE that changes nothing:** UNTESTED. No doc covers it (exact check in A11).

**B4. A field `ASSERT` that uses `$before`: UNTESTED** (A7, with the event-form fallback).

**B5. Unions.**
- `record<a> | record<b>` and `record<a | b>`: SEEN LIVE.
  - The server prints `record<a | b>`; `geo_event.next_event` is `none | record<geo_visit | geo_activity | geo_path>`.
- `IN a | b`: SEEN LIVE, with ENFORCED and with relation tables on the IN side (`flagged`, `resolved_to`, `tagged`).
- OUT unions: DOCUMENTED (define/table, `OUT post|video`).
- **A relation table as an OUT target: UNTESTED** (A9).

**B6. `FULLTEXT ANALYZER … BM25`.**
- **Form:** SEEN LIVE. The server prints `FULLTEXT ANALYZER platform_text BM25(1.2,0.75)` on `chunk_content`, `turn_content`, `created_work_content` and `chunk_text_ft`. The design's `case_text` analyzer body is byte-identical to the live `platform_text` and `chunk_en`.
- **`@1@` and `search::score(1)`:** DOCUMENTED (search functions).
- **Combined with other indexed filters:** UNTESTED. Planner choice needs `EXPLAIN`.
- **4.0 facts:**
  - BM25 now gives every match a positive score, so any fixed threshold must be re-checked.
  - `ORDER BY search::score(1) DESC LIMIT n` skips blocks that cannot reach the top results, on indexes defined or rebuilt on 4.0.
  - One FULLTEXT index serves one field.

**B7. Record ranges on array IDs that contain datetimes and records.**
- **Range form:** DOCUMENTED (`[x, NONE]..=[x, ..]`).
- **Records as elements:** DOCUMENTED (LIGHTWEIGHT IDs `follows:[person:one, person:two]`).
- **Records nested as the first element of another array ID:** DOCUMENTED in general; the nesting itself is unprobed.
- **WRONG wherever the design relies on ID order for chronology:** datetimes inside IDs sort as text (A13).
  - Within one second, `…:00Z` sorts **after** `…:00.152Z`, and `.12Z` sorts after `.123Z`.
  - A range bounded by datetimes is therefore exact across whole seconds but not inside one.

**B8. HNSW at 2048 dimensions.**
- **SEEN LIVE:** `DEFINE INDEX chunk_hnsw ON chunk FIELDS embedding HNSW DIMENSION 2048 DIST COSINE TYPE F32 EFC 200 M 16 M0 32 LM 0.36067376022224085f`.
  - The field is `embedding TYPE array<float, 2048>`.
  - Database: `propria/index` on this server (`spec_read_out.txt:462, 468`).
  - 447,730 rows (counted tonight).
- **Documented:**
  - There is no HNSW dimension cap. The only stated cap is DiskANN `I8`/`U8` ≤ 33025.
  - The default `TYPE` is F32.
  - "The HNSW graph itself is held in memory: it is loaded on first use and is not bounded" by `SURREAL_HNSW_CACHE_SIZE`, which is one 256 MiB budget shared by every HNSW index.
  - DiskANN is the documented choice when the graph will not fit in RAM.
- **Arithmetic:** F32 × 2048 = 8,192 bytes of vector per row. The live index alone holds about 3.67 GB of raw vectors (447,730 × 8 KiB) under a 14 GB container cap (cutover receipt). A second 2048-d HNSW for analysis items shares that memory and that cache.
- **Syntax notes:**
  - The adviser's later form (`item_vector:[item, model]`, `HNSW DIMENSION <model's>`) is valid.
  - One index has one dimension, so two models of different widths need two fields or tables, each with its own index.
  - 4.0.1 refuses `<|K,EF|>` on a field with no HNSW or DiskANN index; it no longer returns empty.
  - The fixed `DIMENSION 2048` that the adviser removed matches the live embedder width (`array<float, 2048>` above).

**B9. Across databases.**

| Sub-question | Verdict | Basis |
|---|---|---|
| (a) A `record<>` field or a `RELATE` endpoint in another database | **Not possible: DOCUMENTED** | record-links "Links stay within one database": "A record ID holds a table and a key, but no namespace or database, so a link always points to a record in the database the query runs in. There is no syntax for a link to another database." Repo: local deployments skill `SKILL.md:116` ("Graph edges never cross databases") |
| (b) One request reading two databases with `USE` between statements | **Possible: DOCUMENTED** | `USE` applies "for the subsequent SurrealQL statements". record-links: "Parameters are not tied to a database, so a value read in one database can be used after `USE` switches to another … This applies to a parameter set with `LET` in the same query". Each statement is its own transaction unless in `BEGIN`/`COMMIT`. **UNTESTED:** `USE` inside `BEGIN … COMMIT` |
| (c) A `->` traversal across databases | **Not possible** (follows from a, which is documented) | Edges are records whose `in` and `out` are record IDs, resolved in the current database |
| Events or `REFERENCE` across databases | **Not possible for REFERENCE (follows from a); events UNTESTED** | `USE` inside an event body (a block) is not documented. The adviser's §7 "an event cannot write into another database" is consistent with the docs but not stated by them |

The owner note of 2026-11-05 ("cross-database joins in queries are fine") is (b). Both claims hold: joining in a query works, and links and edges do not cross.

Hazard (DOCUMENTED, statements/use): **`USE` creates a database it names if the user may define it**, so a misspelled `USE` with the admin credential creates an empty database and succeeds.

---

## C. Line-by-line pass over §3 DDL and §4 queries

Each defect: what happens on 4.0.1, the source, and the corrected text. "Cosmetic" means the server accepts it but prints it differently, which matters for read-back compares (§E).

**C1. `array<object>` without FLEXIBLE or subfields on SCHEMAFULL tables: WRONG.**
- Affected: `sms_backup_sms.kept_in`, `sms_backup_mms.parts`, `sms_backup_mms.addrs`, `association_candidate.members`, `change_impact.affected`.
- define/field: "On a `SCHEMAFULL` table, every `object` is schemafull by default". define/table: undefined keys are rejected since 3.0.
- Corrected (choose per field; the first is the live house style, `package.members`):
  ```surql
  DEFINE FIELD kept_in ON sms_backup_sms TYPE array<object> DEFAULT [];
  DEFINE FIELD kept_in.*.file ON sms_backup_sms TYPE record<source_file>;
  DEFINE FIELD kept_in.*.positions ON sms_backup_sms TYPE array<string>;
  DEFINE INDEX sms_backup_sms_kept_file ON sms_backup_sms FIELDS kept_in.*.file;
  -- parts/addrs keep unknown attributes, so they are FLEXIBLE (only extra keys are free; defined subfields stay typed):
  DEFINE FIELD parts ON sms_backup_mms TYPE array<object> FLEXIBLE;
  DEFINE FIELD parts.*.file ON sms_backup_mms TYPE none | record<source_file>;
  DEFINE FIELD addrs ON sms_backup_mms TYPE array<object> FLEXIBLE;
  ```
- `REFERENCE` is refused on nested fields (record-references). The nested `file` links are therefore plain links. If "which raw rows cite this file" must be a reverse walk, collect them into a top-level `VALUE kept_in.*.file … REFERENCE` array (the documented `caption_objects` pattern).

**C2. Bare `object` inside a value that must hold keys: WRONG.**
- `item_provenance.brain: none | object`.
  - Documented: a bare `object` on a SCHEMAFULL table is strict, and `FLEXIBLE` reaches "object literals" in a field's type.
  - UNTESTED: whether that strictness or `FLEXIBLE` reaches an `object` inside a **named** type.
  - Either way, this correction is safe: drop `brain` from the type and add `DEFINE FIELD provenance_brain ON <t> TYPE none | object FLEXIBLE;` (the live form `none | object FLEXIBLE` is on `visited.derived` and `place.raw`).
- `claim.place TYPE none | object`. Correction:
  ```surql
  DEFINE TYPE place_ref AS { name: none | string, address: none | postal_address, location: none | record, place: none | record };
  DEFINE FIELD place ON claim TYPE none | place_ref;
  ```
  Use `record` until geo's `location` and `place` exist in the same database. Typing a link to a table that is not defined there is UNTESTED at define time, and errors when followed on 4.0.
- `source_provenance.value`, `review_decision.value` and `review_decision.previous_value` use `TYPE any`. FLEXIBLE "cannot be used with … `any`", and whether an object stored in an `any` field on SCHEMAFULL keeps its keys is **UNTESTED**. Probe it with an object value on a fixture before relying on it.

**C3. New required fields on a populated table: WRONG** (§3b and §3c on `person`).
- Source: define/field "Adding a field to a table with existing records" (compatibility level 4): "a new field whose type does not accept `NONE` … is refused while the table holds records … A `DEFAULT` does not change this".
- Live: `compatibility 4` on `propria/platform`, `propria/index`, `analysis/geo2`, `analysis/main` and `analysis/geo` (geo_info_out).
- Corrected:
  ```surql
  DEFINE FIELD ref_rev    ON person TYPE int      DEFAULT 1 MIGRATE EXISTING ROWS AS person_add_ref_rev USING 1;
  DEFINE FIELD changed_at ON person TYPE datetime VALUE time::now() MIGRATE EXISTING ROWS AS person_add_changed_at USING time::now() FALLBACK d'1970-01-01T00:00:00Z';
  DEFINE FIELD retired    ON person TYPE bool     DEFAULT false MIGRATE EXISTING ROWS AS person_add_retired USING false;
  ```
- The migration name makes a re-run skip it (define/field "Running a schema script again"). It applies to `copied_at` likewise. On a fresh, empty table plain definitions are fine.
- The FALLBACK rule is documented ("include a FALLBACK unless the statement is accepted without one"). Whether `time::now()` is allowed in `USING` is UNTESTED; it calls a built-in, which is documented as allowed.

**C4. `FIELDS anchor_sources` (and `kept_in.file`, `thread.counterparts`, `compared_event_refs`): WRONG.** Use the `.*` forms (A5).
- Query (g): `WHERE kept_in.*.file CONTAINS $f` and `WHERE anchor_sources.* CONTAINSANY $msgs`.
- Query (a): `compared_event_refs.* CONTAINS $e` needs `DEFINE INDEX event_reconciliation_compared ON event_reconciliation FIELDS compared_event_refs.*;`.

**C5. `DEFINE INDEX claim_occurred ON claim FIELDS occurred.start`: UNTESTED** (A6). Use the top-level fallback, and give `event` the same, because query (h) filters `event.occurred.start`.

**C6. `ASSERT $before = NONE OR $value >= $before`: UNTESTED** (A7). Use the event fallback.

**C7. Field names that are keywords.**
- `DEFINE FIELD value ON …` (identifier, source_provenance, review_decision): the server prints this name back-quoted, as `` DEFINE FIELD `value` ON rule `` (geo2, seen live).
- Write `` `value` `` in DDL and in every query (`` $x.`value` ``), or rename it (for example `fact_value`).
- `when` (timeline_entry), `field` (review_decision), `action`, `read`, `row`, `text`: **UNTESTED** as bare identifiers. Back-quote them or rename (`when_stated`, `target_field`).
- Seen unquoted live: `type`, `in`, `out`, `from`, `end`, `start`, `group`, `kind`, `role`, `state`, `time`, `line`, `parent`, `content`, `date`, `file`, `path`, `label`, `decision`.

**C8. Query (d) parameters `$before` and `$after`: rename.**
- Source: parameters "Reserved variable names" and 3x-to-4x "Parameters that SurrealDB binds itself are protected".
- They work only at the top level and fail as soon as the query moves into a block or function.
- Correct: `occurred_at >= $t0 - $lead AND occurred_at <= $t1 + $lag`.

**C9. Query (f) `->same_message[WHERE state = 'confirmed']->message`: misses half the pairs.**
- The edges are stored with `in` = the lower ID (§3d).
- Correct:
  ```surql
  array::union(->(same_message WHERE state = 'confirmed')->message,
               <-(same_message WHERE state = 'confirmed')<-message) AS other_side
  ```

**C10. `review_decision` IDs `[target, field, decided_at]`.**
- **(a) Time order:** WRONG as a "time order" claim (A13). The projector's "latest decision per field" must be `SELECT … FROM review_decision:[$t, $f, NONE]..=[$t, $f, ..] ORDER BY decided_at DESC LIMIT 1`.
  - 3x-to-4x also says a `LIMIT` without `ORDER BY` returns *some* rows.
- **(b) Two clocks:** `decided_at DEFAULT time::now()` and the ID's datetime are evaluated separately, so they can differ. Mint once and use both:
  ```surql
  LET $at = time::now();
  CREATE type::record('review_decision', [$target, $field, $at]) SET decided_at = $at, …;
  ```
  The field stays `READONLY`, since it is set once at create.

**C11. The `[WHERE …]` edge filters in queries (a), (d) and (f): valid, slow path.**
- Source: relate (A15).
- Correct to `<-(describes WHERE status != 'rejected')`, `->(said_by WHERE status != 'rejected')->(?)`, `->(mentions WHERE status != 'rejected')->person`. The `(?)` node form is A16's correction.

**C12. `array::union` with three arguments in query (g): WRONG.**
- API: `array::union(array, $other: array) -> array` (array functions page).
- Correct:
  ```surql
  LET $cited = array::union(array::union(
      (SELECT VALUE id FROM claim WHERE anchor_sources.* CONTAINSANY $msgs),
      (SELECT VALUE id FROM evidence_relation WHERE in INSIDE $msgs)),
      (SELECT VALUE id FROM timeline_entry WHERE basis INSIDE $msgs));
  RETURN { messages: $msgs, cited: $cited, dependents: array::union(array::union($dep1, $dep2), $dep3) };
  ```

**C13. Missing indexes behind query predicates.** The results are correct but these predicates scan the table:
- `holder_of.out` (query f): tiny table, acceptable.
- `timeline_entry.basis` (query g): add `DEFINE INDEX timeline_basis ON timeline_entry FIELDS basis;`.
- `depends_on.out` (query g): the only index is `(in, out) UNIQUE`. Use graph reads instead of `WHERE out INSIDE`: `SELECT VALUE <-depends_on<-(?) FROM $cited` per hop. Or bounded recursion, using the documented `.{1..3+collect}` form (idioms): `SELECT VALUE @.{1..3+collect}(<-depends_on<-(?)) FROM $cited`.
- Query (g) `$msgs` can contain `NONE` (raw rows with no message): add `.filter(|$m| $m != NONE)`.

**C14. Per-database prerequisites.**
- `DEFINE ANALYZER case_text` is shown only in the reference block. Analyzers are per database, so the analysis home needs it before `message_body` and `claim_quote`.
- The four `DEFINE TYPE`s must precede every field that names them. define/type: "a field … that names a missing type is refused".

**C15. `ENFORCED` relations naming tables that do not exist in that database yet** (`visited`, `position` in `evidence_relation` and `lane_mismatch`).
- The adviser already defers them until geo moves.
- When adding them, widen IN or OUT with `DEFINE TABLE OVERWRITE`. Widening is allowed; narrowing is refused only for LIGHTWEIGHT, per define/table.

**C16. Cosmetic differences between the DDL as written and what INFO prints** (read-back compare, §E). INFO normally:
- prints `option<x>` as `none | x`, and `IN` as `INSIDE` (seen live);
- appends `PERMISSIONS FULL` to fields;
- adds `ON DELETE IGNORE` to a bare `REFERENCE`;
- adds `x.*` element definitions for typed arrays (seen live: `embedding.*`, `message_indexes.*`, `members.*`);
- prints `BM25` with its parameters, as `BM25(1.2,0.75)`;
- back-quotes `value`;
- adds `WHEN true` to an event with no WHEN;
- prints a type-level `PERMISSIONS FULL`.

**C17. Items in the brief's list that the design does not trip.**
- `GROUP BY` (non-grouped fields as arrays; 4.0 now gives a constant once): not used.
- `array::concat`: not used.
- `$x =` reassignment: not used.
- KNN with a parameter field: none yet; when added, 4.0.1 requires an HNSW or DiskANN index for `<|K,EF|>`.
- `$parent`: used correctly (A20).
- `??` binds less tightly than every other operator, including AND and OR (operators "binding power"). The `??` chains in (d) are whole `LET` values, so they are correct; never put `??` inside an AND without parentheses.

**C18. Clause order** (`… ENFORCED SCHEMAFULL COMMENT … PERMISSIONS NONE`, `TYPE … DEFAULT … READONLY`): accepted. The server's own output uses the same order (seen live). 4.0 refuses a repeated table clause (define/table).

**C19. Event `no_self_evidence` and the `review_decision` lock: valid forms** (A11). The only defect in them is A27's `NOT`.

---

## D. Main's design points, on capability grounds

**D1. One relation table per predicate, or one typed link table.**

| Capability on 4.0.1 | Per-predicate tables | One `link` table with a `predicate` field |
|---|---|---|
| Endpoint rules | Per table: `IN … OUT …` unions plus `ENFORCED`, refused at write (define/table, DOCUMENTED) | Only the union of every predicate's endpoints in `IN`/`OUT`. Per-predicate rules need an `ASSERT` on `in`/`out` keyed on `predicate` (documented pattern `DEFINE FIELD in ON follows … ASSERT …`), checked per write |
| Traverse one predicate | `->supports->theory`, the native edge scan | `->(link WHERE predicate = 'supports')->theory`; documented as the edge scan's own predicate, so still bounded per record |
| Traverse all predicates | `->?` / `<-?` return every edge record (DOCUMENTED), including other edge tables on the node; `->?->(?)` for the nodes is UNTESTED (A16) | `->link->(?)` |
| Indexes and uniqueness | One `UNIQUE (in, out)` per table | One `UNIQUE (in, out, predicate)` |
| Adjacency cache | `INLINE EDGES n` per table (define/table, 3.3+, cap 256) | One cache shared by every predicate; caps fill faster |

Verdict: both are expressible. Only per-predicate tables give **schema-enforced** endpoint constraints with no ASSERT logic. The adviser's choice stands on capability grounds.

**D2. A `current` flag, or latest by ID range.**
- `item_revision:[$i, NONE]..=[$i, ..]` holds `rev` as an int, and ints sort numerically (record-ids "Sort order"). So `ORDER BY id DESC LIMIT 1` over the range is exact.
- 4.0 requires the explicit `ORDER BY`. Whether the planner reads the range backwards rather than sorting is UNTESTED (`EXPLAIN`).
- A flag needs two writes per revision (unset the old, set the new) in one transaction, plus an index.
- The adviser's node-is-current design avoids both, and the range read is fine for one item.

**D3. Append-only by event when root bypasses PERMISSIONS.** Facts, all DOCUMENTED:
- Events fire for every writer, root included, in the same transaction.
- They do **not** fire on import.
- Any **EDITOR or OWNER** at database, namespace or root level can `REMOVE EVENT` or `DEFINE EVENT OVERWRITE`.
  - define/user: EDITOR "Can view and edit any resource on the user's level or below".
  - The roles "cannot be limited to particular tables".
  - Live: `analysis_projection`, `container_studio` and `processing` are database EDITORs on `propria/platform`, and `vestigia_geo` is OWNER on geo2.

So the event stops accidents and code bugs, and nothing more. What can actually protect the table:
1. Writers that are record users (`DEFINE ACCESS … TYPE RECORD`) with table `PERMISSIONS` that refuse UPDATE and DELETE (define/user points there for per-table limits).
2. A recurring `INFO FOR TABLE` check that the event text is unchanged.
3. The nightly export to B2 as an outside copy.

The adviser's statement in §10 is accurate.

**D4. `message` ID `[device, match_key]` with native time at full precision, or `[device_key, occurred_at, match_hash]`.**
- A record's ID cannot change after creation (record-ids "Changing a record's ID"). So a correctable UTC `occurred_at` in the ID forces a delete and re-create plus edge repointing.
- A datetime in an ID orders as text inside a second (A13), while a 4.0-built B-tree index on `occurred_at` orders it numerically and exactly.
- The geo note's "ID range ~1000× faster" is real for bounding, but the time order would not be exact.
- So capability favours the adviser's `[device, match_key]` plus `(device, occurred_at)` index.
- 4.0 also allows naming ID components (`DEFINE FIELD id ON message TYPE [device: record<device>, match_key: string]`), which turns `WHERE device = $d` into an ID range (define/field, since 4.0). An earlier release cannot read such a table, which is irrelevant here.

**D5. `timeline_entry` key `[subject, lane, basis]` with a `(subject, start)` index.**
- The same immutability point applies: dates can be unknown or resolved later, so they cannot be in the ID.
- `start = NONE` rows are listed separately by query (c).
- A composite non-unique index holds them. Whether `start = NONE` uses the index is UNTESTED (`EXPLAIN`); the result is correct either way.

---

## E. Deployment-readiness facts (before any of this DDL is applied on 4.0.1)

**Hold first.** Matt's 11:22 "nothing moves yet" covers moves, copies and placements. A backup export is a copy, so even the pre-DDL export below waits for his go.

**E1. Export and backup method, and B2 placement.**
- The 4.0 path is `POST /export` with `Surreal-NS` and `Surreal-DB` headers, by a system user with VIEWER, EDITOR or OWNER at database level or above (http-protocol).
  - The devbox CLI is 1.2.0 and cannot export 4.0. Use HTTP or a 4.0 `surreal db export`.
  - An export holds the current state only; `--versions` is refused.
  - User password hashes are included only when the exporter is OWNER at that level.
  - Access keys are not restored.
  - A database with COMMENT, CHANGEFEED or STRICT starts its dump with `DEFINE DATABASE OVERWRITE`, which needs a namespace or root user to import.
  - `/export` is not documented as single-snapshot; `/kvexport` is. So export with the writers quiet.
- **Precedent on this server:**
  - The `surreal-intake-backup` job exports every database of `surreal-analysis` daily and reads back the sha256 (cutover receipt `docs/receipts/2026-11-13-surreal-v4-cutover/README.md:48`).
  - Its target is `b2:salem-data/server-staging/ovh-files/backups/surrealdb/surreal-analysis/<UTC>/<ns>.<db>.surql`, with a `.sha256` beside each. Source: commit `ddb352370`, `surreal-intake-backup.yaml`, `B2_PREFIX` and its header comment.
  - On-demand dumps went to `b2:salem-data/db_backups/surrealdb/<label>-<date>/` with sha256 (`docs/receipts/2026-11-09-surrealdb-layout.md:253`).
  - Before DDL: one fresh export each of `analysis/geo`, `analysis/geo2` and `analysis/main`, plus per-table counts, sha256, and a read-back, streamed to B2. The owner's no-server-archives rule applies.

**E2. `IF NOT EXISTS` versus `OVERWRITE`** (define/event, define/type, define/indexes, define/field).
- A plain DEFINE fails if the item exists.
- `IF NOT EXISTS` leaves the existing definition **unchanged** and succeeds. A changed definition is silently not applied ("a changed definition in the statement is never applied").
- `OVERWRITE` replaces it.
  - From 4.0, an unchanged `DEFINE INDEX OVERWRITE` keeps the index without rebuilding it.
  - `DEFINE TYPE OVERWRITE` cannot change a union's values while a field uses the type (use `ALTER TYPE`).
  - At compatibility 4, `DEFINE FIELD OVERWRITE` that narrows a field on a table with rows needs `MIGRATE EXISTING ROWS`, and `REMOVE FIELD` deletes stored values.
- Recommendation for a re-runnable script: `OVERWRITE` for tables, fields, indexes and events; `IF NOT EXISTS` for types and analyzers; named migrations for fields added to populated tables (§C3).

**E3. Atomicity of a multi-statement DDL file.**
- Without `BEGIN`/`COMMIT`, each statement is its own transaction, and a failure leaves the earlier ones applied (transactions guide: "each one is its own transaction").
- With `BEGIN … COMMIT` as top-level statements, the work commits or rolls back as a whole. The transactions guide says this in general ("the work inside a transaction either commits as a whole or rolls back with no partial effect"). define/indexes says it specifically for indexes: "If the transaction is cancelled or fails, the definition is removed with it".
- For `DEFINE TABLE`, `FIELD`, `TYPE` and `EVENT` inside a transaction, no page states it specifically. That they roll back too is **inferred** from the general statement. Check it after any failed apply with `INFO FOR DB`.
- 4.0 restrictions inside one transaction (define/indexes "Defining an index inside a transaction"):
  - A non-`CONCURRENTLY` `DEFINE INDEX` is refused if the same transaction already wrote records of that table.
  - On a table that already holds records, the index's build commits before the transaction, and the transaction cannot use or change the indexed entries.
- Empty new tables have none of these problems. After the geo move, define indexes on populated tables with `CONCURRENTLY` or in their own statement.
- `POST /sql` caps the body at **1 MiB** (http-protocol "Request size limits"). Split the DDL by database or layer.
- `/import` is **not atomic**: it commits statement by statement, continues past failures, and returns 422 on any failure.

**E4. Who may apply DDL.**
- `DEFINE TABLE`, `FIELD`, `INDEX`, `EVENT` and `TYPE` require OWNER or EDITOR at root, namespace or database level (each define page, "Requirements").
- Live users:
  - `vestigia_geo` is database OWNER on geo2 (and geo).
  - `analysis/main` has **no users** (`users 0`).
  - `INFO FOR NS` on `analysis` and on `propria` (read tonight) lists **no namespace users**.
  - So `propria_admin` is a root-level user; the cutover receipt `:34` lists it among the users recreated on `surreal-analysis`. Its role was not read, because `INFO FOR ROOT` is outside the allowed statements. Whether it can apply DDL is therefore **not verified**.
  - Name the applying user, and confirm its role, before any apply.
- 4.0: a write that would create a table needs `DEFINE TABLE` rights, so the DDL must exist before any Activity writes.
- Root bypasses table PERMISSIONS but not events (D3).
- A new `reference` namespace and `case` database would be created implicitly by a DEFINE or a `USE` from an EDITOR or OWNER. Prefer an explicit `DEFINE NAMESPACE` and `DEFINE DATABASE`, then check `INFO FOR ROOT` or `INFO FOR NS`, because of the typo hazard in B9.

**E5. Moving or renaming a database (geo under D1).**
- SurrealDB has no rename. The route is export from the source plus import into the target, which the plan already budgets.
- Import facts:
  - The `/import` cap is 4 GiB per request by default (`SURREAL_HTTP_MAX_IMPORT_BODY_SIZE`), cumulative over a chunked stream. Measured geo2 was 106,555,253 bytes before step C.
  - The import commits per statement with no rollback, and returns 422 if any statement failed. So import into the empty target and switch only after the counts match.
  - Events, views and ENFORCED and field checks are deferred during import (`OPTION IMPORT`). Before 3.3.0, ENFORCED edges were silently dropped; 4.0.1 is fixed.
  - An import replays `DEFINE FIELD` with query-time checks.
  - Users are re-created only if exported by an OWNER; otherwise `DEFINE USER vestigia_geo ON DATABASE … ROLES OWNER` is needed on the target.
- Repoint the coupling points the adviser lists (§8).

**E6. Reading back after each step.**
- Per database: `INFO FOR DB`. Compare the key sets of `tables`, `types`, `analyzers`, `functions` and `users` with the script, and check that `compatibility` is 4.
- Per table: `INFO FOR TABLE <t>`. Compare each `fields`, `indexes` and `events` string with the expected **server-canonical** text, normalised as in §C16. Also check that `migrations` lists the named migrations.
- `INFO FOR DB STRUCTURE` lists types as objects.
- `INFO FOR INDEX` gives the build status (`building.status`, and `building.compacting` for vector indexes).
- For data steps (the geo move): per-table `SELECT count() … GROUP ALL` before and after, plus the plan's 87-read baseline.
- A read-back passes when every expected definition is present byte-for-byte after normalisation, nothing unexpected is present, and every count matches.

---

## Claim-to-source ledger

| Claim | Source (fetched 2026-11-16; docs = 4.0.1 latest stable) | Kind |
|---|---|---|
| Server is 4.0.1; the four databases I read (platform, index, geo2, main) are at compatibility 4, and so is `analysis/geo` | `/version`; `spec_read_out.txt`; geo from `02-orchestrator-live-read.md` | live |
| No namespace users on `analysis` or `propria` | `INFO FOR NS`, tonight (`spec_ns.sh`) | live |
| Links stay within one database; `LET` values survive `USE` | `reference/query-language/language-primitives/record-links` | doc |
| Backup target for `surreal-analysis` | commit `ddb352370` (`surreal-intake-backup.yaml`) | repo |
| `COMPUTED <~(t FIELD f)` over `none \| record<x>` | geo2 `track.points`, `track_point.track` (`spec_read_out.txt:700,715`) | live |
| `READONLY`, `DEFAULT time::now() READONLY`, `ASSERT $value = 'matt'` | platform `brain_link.at`, `container.*`, `membership_revision.actor` (`:161,198,200,312`) | live |
| EVENT … THROW, with `$before.<field>` in WHEN | platform `membership_revision_immutable`, `proposal_decided_final` (`:327,412`) | live |
| `record<a \| b>`; relation IN unions with relation tables and ENFORCED | geo2 `position.source`, `flagged`, `resolved_to`; platform `tagged` | live |
| FULLTEXT BM25(1.2,0.75) and the analyzer body | platform `chunk_content`, `turn_content`; index `chunk_text_ft` | live |
| HNSW DIMENSION 2048 COSINE F32; 447,730 rows | index `chunk_hnsw` (`:468`); count tonight | live |
| `` `value` `` printed back-quoted | geo2 `` DEFINE FIELD `value` ON rule `` | live |
| Nested `array<object>` subfield definitions | platform `package.members.*` (`:353-366`) | live |
| SPATIAL only on required geometry | geo2 `location_point`, `track_point_point`, `address_request`; geo `geo_point_location` | live |
| Events: same transaction, rollback, fire for root, skipped on import, ASYNC is separate | `reference/query-language/statements/define/event` | doc |
| THROW aborts | `…/statements/throw` | doc |
| Protected names `$parent`, `$before`, `$after` inside blocks | `…/language-primitives/parameters` "Reserved variable names"; `build/migrating/from-old-surrealdb-versions/3x-to-4x` | doc |
| `$before` in field VALUE and PERMISSIONS | `…/statements/define/field` "Altering a passed value", "Checking the new value of a field" | doc |
| SCHEMAFULL objects strict; FLEXIBLE rules; undefined fields rejected | define/field "Flexible data types"; define/table "Schemafull tables" | doc |
| New non-NONE field refused on populated SCHEMAFULL at level 4; MIGRATE EXISTING ROWS | define/field "Adding a field…", "Migrating existing records" | doc |
| Named types: per database, must exist first, object strictness | `…/statements/define/type` (since 4.0.0) | doc |
| Array index needs `.*` for CONTAINS | define/indexes "Indexing an array field"; 3x-to-4x "`CONTAINS` over an array-element index" | doc |
| Datetime inside a record ID keeps text order | 3x-to-4x "Datetimes in an index" | doc |
| Record ranges and sort order; ID immutable; undefined-table link error | `…/language-primitives/data-types/record-ids` | doc |
| REFERENCE top-level only; record or array of records; ON DELETE default IGNORE | `…/language-primitives/record-references` | doc |
| ENFORCED, LIGHTWEIGHT, deferred on import | `…/statements/define/table` | doc |
| `->?`, `<-?`, `(edge WHERE …)` fast path | `…/language-primitives/idioms`; `…/statements/relate` | doc |
| `@1@`, `search::score`; 4.0 BM25 | `…/functions/database-functions/search`; operators; 3x-to-4x "Full-text scores" | doc |
| `NOT` not unary; binding power (`??` loosest) | `…/language-primitives/operators` | doc |
| `array::union` takes two arrays | `…/functions/database-functions/array` | doc |
| 4.0.1: block/function params with IN, arrays or compound indexes read the whole table; KNN needs an index | `https://surrealdb.com/releases/4.0` (4.0.1) | release notes |
| HNSW memory model; no HNSW dimension cap stated | define/indexes "HNSW", "Memory cache usage"; `learn/data-models/vector-search/vector-indexes` | doc |
| USE creates databases; statements own transactions | `…/statements/use`; `learn/querying/concepts-and-guides/transactions` | doc |
| Roles; EDITOR edits any resource | `…/statements/define/user` | doc |
| Export and import limits and semantics | `reference/cli/db/commands/export`, `…/import`; `reference/rest-api/http-protocol` | doc |
| Nightly backup to the B2 mount; dump precedent | cutover receipt `:48`; `HANDOVER-2026-11-04-propria-5c.md:197`; `2026-11-09-surrealdb-layout.md:253` | repo |

## What I could not check

- **Every runtime question the docs leave open:**
  - an unchanged UPDATE firing an event;
  - `$before` in ASSERT;
  - an index on a nested named-type path;
  - SPATIAL on an optional geometry;
  - a relation-table OUT target;
  - an object kept inside an `any` field;
  - nested array-ID records;
  - `USE` inside `BEGIN … COMMIT`;
  - a bare `?` in the node position (A16);
  - a datetime link to an undefined table at define time;
  - keyword field names other than `value`.

  Each needs an authorized isolated fixture. The brief forbids instances, and these checks are not INFO reads.
- **All query plans.** `EXPLAIN` was not allowed.
- **The Unity catalog's hash columns.** Outside SurrealDB.
- **The `/kvexport` snapshot semantics versus `/export`.** Docs state single-snapshot for `/kvexport` only.
- **The adviser's own read outputs.** Its `adv_read*.sh` printed to the terminal and saved no output file, so I re-read the forms myself.
- **The role of `propria_admin`.** `INFO FOR ROOT` is not an allowed statement.
- **Skills not loaded.** Of the official skills the brief names, I loaded only `surrealdb:surrealql`. I did not load `surrealdb:surrealdb`, `surrealql-performance`, `surrealdb-vector`, `surrealdb-deployments` (the plugin copy), `surrealkit` or `surrealdb-docs`.
  - I used the version-matched docs pages directly, because the surrealql skill's own references target 3.x.
  - I read the local `surrealdb-deployments/SKILL.md` by grep, and it is out of date: it still names `surreal-case`.
  - surrealkit may bear on E (schema apply tooling) and was not checked.

## What I added that Matt did not say

- **New names:** `place_ref`, `provenance_brain`, `occurred_start`, `occurred_end`, `$lead`, `$lag`, `fact_value`, `when_stated`, `target_field`, `ref_rev_monotonic`, `sms_backup_sms_kept_file`, `event_reconciliation_compared`, `timeline_basis`, and the migration names `person_add_ref_rev`, `person_add_changed_at`, `person_add_retired`.
- **The E2 recommendation:** `OVERWRITE` for tables, fields, indexes and events; `IF NOT EXISTS` for types and analyzers.
- **The A27 default (i):** exempt test rows from DELETE only.
- **My reading of the 11:22 hold:** a backup export counts as a copy, so it waits for Matt.
- **The E6 pass rule:** what a read-back must match.
- **The C3 FALLBACK date** `1970-01-01`.

## Housekeeping (disclosed)

- **New files in this folder:**
  - `spec_read.sh`, `spec_read_out.txt` (the INFO pass);
  - `spec_count.sh` and `spec_ns.sh` (one count, two `INFO FOR NS`);
  - `spec_extract.py`, a local grep helper;
  - `docs/`, 38 fetched doc pages.
- **Left in the devbox:** the read script wrote `/tmp/spec_db.json` there (INFO output only, no credential). Nothing else was written anywhere.
- **Engram not written.**
