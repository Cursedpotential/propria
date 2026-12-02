# SurrealDB storage design: one analysis database, separated by table (2026-12-02, rev 2)

Byline: Claude Code · Opus 5.5 · 2026-12-02 (surreal-orchestrator lane, Stele TASK-299 / TASK-21 / TASK-20). **DESIGN ONLY.** Nothing here is applied: no DDL, no data moved, no code, no commit. Rev 2 replaces rev 1 (same path, uncommitted) after Matt's 15:55-16:02 layout ruling.

Evidence tags:
- **[LIVE]** checked read-only against surreal-analysis (SurrealDB 4.0.1) on 2026-12-02. Only `INFO`, `SELECT count()`, `RETURN`/`LET` and one `surreal export` of the 3-row `run` table were used. The export file was deleted.
- **[DOC]** SurrealDB 4 docs, with the URL given.
- **[UNTESTED]** must be proven before rollout.

---

## 0. The ruling, and why separate databases are drift

**Matt, 2026-12-02 (EST, verbatim):**
- 15:55: "We have all of the shit that's not. Ingested yet? That's holdings. We have everything else. And then we'll have evidence later. But that can all be sent through API or whatnot."
- 15:55: "Geo will get. Brought over into the analysis database in due time."
- 15:56-15:57: "There's no way for the databases to communicate with each other." / "It's not able to reference. The other document stores.??"
- 16:00: "THERE HAS TO BE A BETTER WAY". He rejected Surreal extensions as the bridge between databases.
- 16:01: "YES GO" to this layout:
  - one database, `analysis/main`, holding the raw run tables, the cells with their buckets and the adopted-source index, and the normalized tables, separated by **table**, not by database;
  - Holdings (DuckLake/Tantivy) stays separate, and evidence comes later; both talk through the API;
  - geo moves in "in due time", not now.
- 16:02: "FOR THE RECOD THAT WAS A;LREADY DECIDED".

**The earlier ruling this restores:**
- Matt 2026-11-15 21:56: "we have the analysis tables which in theory should have the Geo. data. The normalized messaging. And the knowledge and experiences … now that's all sitting in the same … home."
  - Source: `docs/archive/documentation-reconciliation-20261127/docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/00-common-constraints.md:36`.
  - Also 21:53: "you were supposed to build the analysis databases in the analysis database next to the fucking Geo. stuff. That was … the contract."
- It was settled as **D1 = `analysis/main`** "per Matt's ruling 4" in `.../surreal-graph-design-20261116/05-graph-adviser-rev.md:950`, with the options in `03-graph-adviser.md` §8 and §10.

**Drift.** `analysis/raw` (created for the SMS raw copy, 2026-12-02) and the cell and platform stores in their own namespaces (`container_studio/workspace`, `propria/platform`) depart from that ruling. Rev 1 of this design built on the drift:
- it put buckets in `propria/platform`;
- it passed raw rows into functions as arguments;
- it used string back-links.

Rev 2 removes all three.

**Out of scope (left where they are):**
- Holdings: DuckLake and Tantivy.
- Evidence: later.
- `analysis/geo` and `analysis/geo2`: "in due time".
- `reference/case`: see open question Q-N9.
- `propria/index` (vectors): Q-N10.
- The other namespaces on the server: `brain`, `cnf`, `consignatio`, `intake`, `main`, `probata`, `probata_memory`, `unified_thinking`, `court_filing_system` and a `propria_test_analysis_20261124_*` leftover [LIVE `INFO FOR ROOT`].

---

## 1. What exists today [LIVE]

**One server.** surreal-analysis 4.0.1 is published on ports 8479, 8471, 8472 and 8473. All four map to container port 8000 (`modules/Probata/probata/deploy/surreal-analysis.yaml:62-67`). The Docker alias `surreal-case` points at the same container (`:81`).

The shared variables (`config/shared-variables.json`):
- `SURREAL_ANALYSIS_URL` = `:8479`;
- `SURREAL_CASE_URL` = `:8471`;
- `SURREAL_WORKSPACE_URL` = `:8473`;
- `PROPRIA_CONTEXT_SURREAL_URL` = `:8473`.

So `CS_DB_URL` (= `SURREAL_WORKSPACE_URL`, `proffer-worker.yaml:216`) and `PROPRIA_PLATFORM_SURREAL_URL` (= `http://surreal-case:8000`, `proffer-worker.yaml:192`) both reach surreal-analysis. The port mapping is read from the yaml; I did not confirm the running ports live.

**Correction to rev 1.** Cell heads (`cs_container`, `cs_package`, …) live in **`container_studio/workspace`**, not in `propria/platform`:
- `propria/platform` has no `cs_*` table [LIVE].
- Its `container`, `package`, `member`, `membership_*` and `proposal` tables hold **0 rows** [LIVE].
- Container Studio reads `CS_DB_NAMESPACE=container_studio` and `CS_DB_DATABASE=workspace` (`proffer-worker.yaml:217-218`, `workspace.py:279-280`). These are also shared variables `CS_DB_NAMESPACE` and `CS_DB_DATABASE`.

Rev 1 said otherwise in §1, §2.2, §2.3, §5 and §6.1. All of those claims are withdrawn.

| NS / DB | Tables | Rows | Other objects |
|---|---|---|---|
| `analysis/raw` | 10: `run`, and for runs `run_2642174d82e9`, `run_5bf596951dde`, `run_f6de6415ab96` the `<run>`, `<run>_import_records` and `<run>_import_attachments` tables. All `TYPE ANY SCHEMALESS`, no fields | 16,343 | bucket `run_f6de6415ab96` (see below). No functions, params or users |
| `container_studio/workspace` | 17: `cs_alias`, `cs_audit`, `cs_container`, `cs_edge` (RELATION), `cs_finding`, `cs_membership_entry`, `cs_membership_revision`, `cs_meta`, `cs_occurrence`, `cs_outbox`, `cs_package`, `cs_proposal` (all schemaless), plus SCHEMAFULL `container`, `package`, `file`, `tag`, `tagged` (RELATION) | 45,656 | 14 functions `fn::sfs_*` (SurrealFS permissions and search); analyzer `fts_simple`; event `evt_file_hash` on `file`; user `container_studio` (DATABASE, EDITOR) |
| `propria/platform` | 41 (list in §7.1) | 20,221 | analyzer `platform_text`; events `membership_revision_immutable` and `proposal_decided_final`; users `analysis_projection` (EDITOR), `container_studio` (EDITOR, definition identical to workspace's), `platform_reader` (VIEWER), `processing` (EDITOR) |
| `analysis/main` (target) | 75 (DDL 01-11, typed 01-04) | 10,860 | 21 functions (`fn::sbr_*`, alias resolver); analyzer `case_text`; 8 `DEFINE TYPE`s; users `s5_analysis_reader` (VIEWER), `s5_analysis_writer` (EDITOR); no buckets |

**Other live facts that shape the design:**
- **The legacy bucket is dead.** `analysis/raw` bucket `run_f6de6415ab96` (`s3://…/salem-data?…prefix=vault/propria-containers/ctr_d9feba22…/20251102230302/attachments/run_f6de6415ab96`, `PERMISSIONS FULL`) now answers `file::exists` with **"Bucket is unavailable"**. `SURREAL_GLOBAL_BUCKET_ENFORCED=true` went live at 15:48 (ADR `docs/decisions/2026-12-02-cells-are-surreal-buckets-on-b2.md`). The `stored_path` strings in `run_f6de6415ab96_import_attachments` therefore point at a bucket that no longer works.
- **Moving data across namespaces in one request works.** `USE NS propria DB platform; LET $x = …; USE NS analysis DB main; RETURN $x` returned the value in `analysis/main` [LIVE, read-only]. The coordinator separately verified raw → main within one namespace.
- **What an export file contains.** `surreal export --only --tables run --records true` writes `OPTION IMPORT;`, then `DEFINE DATABASE OVERWRITE $session.db … COMMENT '<raw's comment>'`, then `DEFINE TABLE run …`, then `INSERT [ { …, id: run:run_2642174d82e9, … } ]`. **Ids are kept** [LIVE]. The `DEFINE DATABASE OVERWRITE` line would overwrite main's comment unless `--database-definition false` is passed [DOC https://surrealdb.com/docs/surrealdb/cli/export].
- **Normalized rows already exist in `analysis/main`.** `message` holds 4,011 rows built from `sms_backup_sms` (158) and `sms_backup_mms` (3,853), keyed `[device, [kind, sha]]`. The raw runs `run_2642174d82e9` and `run_f6de6415ab96` also hold 4,011 message rows each. After the move, the same SMS appear three times in one database. That they are the same messages is inferred from the counts only (Q-N7).

---

## 2. Target layout: `analysis/main`, separated by table

### 2.1 Table naming per layer

| Layer | Tables | Rule |
|---|---|---|
| **Raw** (copied once, never changed) | `run` (one row per run, id = run id); `run_holder` (one row per run, same id); per run `run_<12 hex>` (SBV `messages`), `run_<id>_import_records`, `run_<id>_import_attachments`, `run_<id>_import_attachment_references` | Matt's raw rulings unchanged: table = run, row id = index, only an identifier added. The `run_` prefix is the raw layer's namespace inside main. No existing main table starts with `run` [LIVE] (`processing_run` is a normalized-side table). |
| **Cells** (Container Studio) | `cs_*` (12 tables), plus Container Studio's own `container`, `package`, `file`, `tag`, `tagged` | Names as Container Studio defines them at connect (`workspace.py:56-161`), so its code runs unchanged. No clash with main [LIVE]. |
| **Cell files** | one bucket per cell, named `ctr_<32 hex>`, backend `global://vault/propria-containers/<home_folder>` | Unchanged from the ADR. Buckets are database-scoped, so all of them now sit in main beside every pointer that names them. |
| **Adopted-source index / platform** | the `propria/platform` tables Matt keeps (§7.1 classes A and B) | Same names. Four names clash with Container Studio's tables; see §7.2. |
| **Normalized** | existing DDL 01-11 tables (`person`, `identifier`, `identifies`, `device`, `holder_of`, `thread`, `message`, `call`, `source_file`, …) and typed knowledge | Unchanged, plus the raw links in §4. |

### 2.2 Keeping raw create-only

**Table `PERMISSIONS` cannot do this on their own.** "They do not restrict system users at the root, namespace, or database level, as those users are governed by roles instead" [DOC https://surrealdb.com/docs/surrealql/statements/define/table]. Every writer here is a system user: the platform API's root OWNER, the worker's `SURREAL_ANALYSIS_USER`, and `container_studio` as a database EDITOR. There is no `DEFINE ACCESS` and there are no record users [LIVE]. A clause such as `FOR update, delete NONE` would bind nobody who writes today. It is still worth writing, because it covers any future record user.

**The guard that binds everyone is an event.** It is modelled on the live `membership_revision_immutable` in `propria/platform`:

```surql
DEFINE EVENT raw_create_only ON {{t}} WHEN $event IN ["UPDATE", "DELETE"]
  THEN { THROW "raw is create-only: {{t}} rows are never changed or deleted" };
```

- Synchronous events "are triggered automatically within the current transaction" [DOC https://surrealdb.com/docs/surrealql/statements/define/event]. A transaction with an error "fail[s] and roll[s] back". So a THROW should undo the UPDATE or DELETE.
  - [UNTESTED] The page does not say outright that the triggering write fails. Prove it on a scratch table before rollout.
- **Limits:**
  - An OWNER or EDITOR can still `REMOVE EVENT` or `REMOVE TABLE`.
  - "Events are not triggered when data is imported" [DOC]. The copy-once in §7 relies on that.
  - Database roles have no per-table scope. So `container_studio` (EDITOR on main) and `s5_analysis_writer` can write raw tables apart from this guard.
- **`REFERENCE … ON DELETE REJECT`** on the normalized → raw links (§4) is a second, independent block on deleting a raw row that is in use.
- **Which tables it covers:**
  - It applies to the four per-run tables only.
  - `run` must stay updatable: the sink `UPSERT … MERGE`s the run row at start and end (`surreal_sink.go:404,443`), and `fail()` sets `status = 'failed'` (`smsraw.go:209`).
  - `run_holder` is set and corrected later.
  - Per-run rows are written with plain `INSERT INTO` (`surreal_sink.go:143`), so the guard does not touch the copy.
- **Conflict:** create-only reverses rev 1's "raw rows stay mutable" (Matt's standing "nothing immutable until evidence"). It arrived as a coordinator requirement, not as a Matt quote, so it is listed in §9 for his word. One consequence: a bad run can no longer be corrected row by row. It can only be removed as whole tables, by an owner.

### 2.3 Users in `analysis/main`

| User | Today | In main |
|---|---|---|
| `container_studio` (DATABASE, EDITOR) | defined identically in `container_studio/workspace` and `propria/platform` [LIVE: definitions equal] | Copied once from the workspace export (with `--users true`; root can export PASSHASH [DOC export]), so the same password file (`/run/secrets/container-studio-password`) keeps working. Container Studio then signs in with `CS_DB_NAMESPACE=analysis`, `CS_DB_DATABASE=main`. At connect it runs `DEFINE TABLE IF NOT EXISTS` / `DEFINE FIELD OVERWRITE` for `cs_*`, `container`, `package`, `tag`, `tagged` (`workspace.py:56-161`). EDITOR may define tables. |
| `analysis_projection`, `processing` (EDITOR), `platform_reader` (VIEWER) | `propria/platform` | Copied if the platform tables move (§7.1). `PROPRIA_PLATFORM_SURREAL_*` and `ANALYSIS_SURREAL_*` repoint (§8). |
| `s5_analysis_reader`, `s5_analysis_writer` | main | Unchanged. |

**What EDITOR on main means:** each of these users can change any table in main, normalized included. The only guard is §2.2's raw event. Q-N8.

---

## 3. Storage: each cell is a bucket, all in `analysis/main`

This section is unchanged from the ADR except for where the buckets live:
- **One global B2 backend, live:** `SURREAL_GLOBAL_BUCKET=s3+${B2_S3_ENDPOINT}/${SOURCE_BUCKET}?region=${B2_REGION}`, `SURREAL_GLOBAL_BUCKET_ENFORCED=true`, `AWS_*` linked to `{{project.B2_KEY_ID}}` and `{{project.B2_APPLICATION_KEY}}` (commit 08f116241; `surreal-analysis.yaml:50-54`).
- **One bucket per cell**, defined when the cell is created. The **folder is never the cell id.** It is the stored `home_folder` `<Label>__<ctr_id[:12]>`, read back through `where_it_is()` (ADR, Matt 15:41). Legacy id-named folders are a bug to fix, not a pattern to copy.

```surql
-- Template, run by the platform API on its root session right after Container Studio's create() commits.
-- {{cell}} = ctr_<32 hex>; {{home}} = where_it_is() of that cell. Not SurrealKit-managed (runtime object).
DEFINE BUCKET IF NOT EXISTS {{cell}}
  BACKEND "global://vault/propria-containers/{{home}}"
  PERMISSIONS WHERE $action IN ["get", "head", "list", "exists", "put"]
  COMMENT "Cell {{cell}}: every file in its B2 folder (originals, repaired copies, attachments, derived works). B2 only.";
```

- **Where.** `analysis/main`, the same database as the `cs_*` heads, the raw attachment rows and the normalized `source_file` / `message` rows. A file pointer in any of them dereferences directly, because "a file pointer cannot reach a bucket at another level" [DOC define/bucket], and now nothing is at another level. Rev 1's Q3 is gone.
- **Who defines it.** Only a root user can give a bucket a `global://` backend [DOC]. Container Studio's `container_studio` session cannot. The platform API defines the bucket on its root session within the `POST /v1/cells` request. If that fails, `discard_new()` removes the just-created cell.
- **Permissions.** Bucket actions are `put, get, head, delete, copy, rename, exists, list, presign_get, presign_put`, and the clause binds system users too [DOC define/bucket]. delete, copy and rename are refused for everyone until Matt says how to restrict them to himself (Q7). presign is refused (Q8). Writers use `file::put_if_not_exists` or `If-None-Match: *`.
- **Addressing.** `type::file("<cell>", "/<package folder>/<path>")`. Never the `f"…"` literal, which rejects spaces [LIVE].
- **Nothing moves.** A bucket is a view on the existing B2 folder. Tracking is `file::list` and `file::head`, read from B2.
- **Existing cells.** Each cell head gets its bucket once, from the template and its stored `where_it_is()`. Live `container` holds 3 cells (`ctr_56ebca1a…`, `ctr_b13dad3e…`, `ctr_d9feba22…`); `cs_container` holds 95 rows (heads plus history) [LIVE]. The list of cells to bucket is the head rows, read at move time.

---

## 4. Raw → normalized as real record links

With one database, rev 1's string back-links (`raw_run` string, `raw_index` int) and "raw rows are passed into functions" are dropped. Instead:

| On | Field | Type | Meaning |
|---|---|---|---|
| `message` | `raw` | `option<record>` + `REFERENCE ON DELETE REJECT` | The raw message row, e.g. `run_f6de6415ab96:17`. Untyped `record`, because per-run table names are created at runtime and a field type cannot list them. ASSERT `record::tb($value)` starts with `run_` [UNTESTED form]. |
| `message` | `raw_run` | `option<record<run>>` | The run row (`run:run_f6de6415ab96`). Gives holder, source and cell in one hop: `raw_run.*`, `type::record("run_holder", record::id(raw_run))`. |
| `thread` | `raw_run` | `option<record<run>>` | The run that selected the thread. |
| `source_file` | `raw` | `option<record>` + `REFERENCE` | The raw attachment row (`run_<id>_import_attachments:<n>`). |
| `source_file` | `file` | `option<file>` | Pointer into the cell bucket. |
| `run` | `source` | `option<file>` | The original backup file in its cell bucket. |
| `run` | `cell` | `option<record<cs_container>>` | The cell head [UNTESTED: whether `cs_container` ids are the `ctr_` ids or revision ids; read before typing]. |
| `run_holder` | `device_owner`, `backup_holder` | `option<record<person>>` | Rev 1 stored strings because `person` was in another database. It no longer is. |

- **Back-links from raw are computed, not stored.** For example `DEFINE FIELD messages ON run_<id> COMPUTED <~message`, which adds no column to the raw rows. Whether a computed field may be added to a create-only raw table is a definition change, not a row change. Matt decides whether even that is allowed (Q-N6).
- **Mapping functions read raw directly.** `fn::raw_to_message($row: record)`:
  - `LET $run = record::tb($row)`;
  - `LET $rec = type::record($run + "_import_records", record::id($row))`;
  - the attachments come from `SELECT * FROM type::table($run + "_import_attachments") WHERE record_seq = $rec.seq`;
  - then the body in Appendix A.4, built on DDL 05 `fn::sbr_*` and DDL 10 `fn::resolve_*`.
  - The worker calls `fn::raw_to_message(run_x:1)` instead of reading and passing rows.
  - `$line` (the phone's own line) is NONE until Q11-Q12 settle how `run_holder` reaches the device line identifier; it is no longer passed in by the worker.
- **Graph edges** are still built only from normalized tables (analysis-graph.md §2). Raw rows carry none.
- **`sms_backup_sms/mms/call`** (verbatim, `[device, record_sha256]`) remain a second raw store inside the same database. Its computed back-links `message.sms_records` / `mms_records` stay. Q-N7 asks whether it is kept, retired, or becomes a run.

---

## 5. Write and read paths; what changes in the API spec's storage notes

- **Rows.** HTTP `POST /sql` as today, with `Surreal-NS: analysis`, `Surreal-DB: main`. The SBV sink and smsraw set the database in code (`smsraw.go:63,92`; `sms_routes.py:67`), and those lines change from `raw` to `main`.
- **File bytes.** `PUT /ns/analysis/db/main/bucket/<cell>/<key>` with `If-None-Match: *`.
- **Reads.** The platform API proxies `GET /ns/analysis/db/main/bucket/<cell>/<key>` (with `Range`) at `GET /v1/files/{cell_id}/content?path=` on its root session.
- **Notes for `docs/specifications/platform-api-spec.md`.** Listed for whoever updates the spec after approval; I have not edited it.
  - `:27` "raw is `analysis/raw`, and normalized data is `analysis/main`" becomes: everything (raw run tables, cells with their buckets, adopted-source index, normalized) is in `analysis/main`, separated by table.
  - `:98` "Storage: `cs_container` and `cs_package`, plus the Cell bucket" should add: in `analysis/main` (moved from `container_studio/workspace`).
  - `:105` file content comes from the cell bucket in `analysis/main`.
  - `:128` "`analysis/raw` run tables" becomes `run_<id>` tables in `analysis/main`, create-only.
  - `:134` normalize: the mapping functions read the raw rows directly and write record links (`message.raw`, `message.raw_run`).

---

## 6. DDL (text only, not applied)

**Where it lives.** One SurrealKit project for one database: `modules/Probata/probata/database/analysis-main/` (proposal; Q14).
- Static objects are SurrealKit-managed: `run`, `run_holder`, params, functions, the §4 fields.
- Runtime objects (per-run tables, cell buckets) come from one template each.
- Q10 (does `sync` prune objects missing from `database/schema`?) is now critical. Runtime raw tables and buckets share `analysis/main` with the SurrealKit-managed schema, so a pruning `sync` could remove them. Test on an isolated namespace first.

**Static (main):**
- `run` and `run_holder` as in Appendix A.1, which already has these changes:
  - `cell` becomes `option<record<cs_container>>` and `source` is `option<file>`;
  - `run_holder.device_owner` and `backup_holder` become `option<record<person>>`;
  - `USE NS analysis DB main`.
- `$sbv_record_types` param, unchanged.

**Per-run template** `raw_run_tables.surql`. Field lists in Appendix A.2, with these differences (already applied there):
- `USE NS analysis DB main`;
- each of the four tables gets `PERMISSIONS FOR select, create FULL, FOR update, delete NONE` (binds record users only) and the §2.2 `raw_create_only` event;
- `stored_path` stays `TYPE file`, written as `type::file(<cell>, <key>)` once the bucket is in main.

**Normalized additions:**

```surql
USE NS analysis DB main;
DEFINE FIELD OVERWRITE raw     ON message TYPE option<record> REFERENCE ON DELETE REJECT
  ASSERT $value = NONE OR string::starts_with(record::tb($value), "run_")
  COMMENT "The raw SBV messages row this message was built from (run_<id>:<index>)";
DEFINE FIELD OVERWRITE raw_run ON message TYPE option<record<run>> COMMENT "The raw copy run";
DEFINE INDEX OVERWRITE message_raw ON message FIELDS raw;
DEFINE FIELD OVERWRITE raw_run ON thread TYPE option<record<run>> COMMENT "The run that selected this thread";
DEFINE FIELD OVERWRITE raw  ON source_file TYPE option<record> REFERENCE ON DELETE REJECT COMMENT "The raw attachment row";
DEFINE FIELD OVERWRITE file ON source_file TYPE option<file> COMMENT "Pointer into the cell bucket";
```

None of the §6 text has been through a parser. Several forms need a 4.0.1 parse check:
- `REFERENCE` on an untyped `record`;
- `ASSERT` with `OR THROW`;
- `string::starts_with`;
- the event THROW behaviour.

---

## 7. The move: copy once into `analysis/main`

### 7.1 Inventory of the sources [LIVE `INFO FOR DB` / `INFO FOR TABLE` / counts]

**`analysis/raw`.** Move all of it.

| Table | Rows |
|---|---|
| `run` | 3 |
| `run_2642174d82e9` | 4,011 |
| `run_2642174d82e9_import_records` | 4,011 |
| `run_2642174d82e9_import_attachments` | 145 |
| `run_5bf596951dde` | 2 |
| `run_5bf596951dde_import_records` | 2 |
| `run_5bf596951dde_import_attachments` | 2 |
| `run_f6de6415ab96` | 4,011 |
| `run_f6de6415ab96_import_records` | 4,011 |
| `run_f6de6415ab96_import_attachments` | 145 |

- Total 16,343 rows. All tables are schemaless, with no fields, indexes or events. There are no functions, params, users or accesses.
- Bucket `run_f6de6415ab96` is unavailable and is not copied (§9 item 4).

**`container_studio/workspace`.** Move all of it.

| Table | Rows |
|---|---|
| `cs_alias` | 54 |
| `cs_audit` | 34 |
| `cs_container` | 95 |
| `cs_edge` | 21,765 |
| `cs_finding` | 1,814 |
| `cs_membership_entry` | 15 |
| `cs_membership_revision` | 22 |
| `cs_meta` | 39 |
| `cs_occurrence` | 21,149 |
| `cs_outbox` | 7 |
| `cs_package` | 619 |
| `cs_proposal` | 7 |
| `container` | 3 |
| `package` | 3 |
| `file` | 14 |
| `tag` | 13 |
| `tagged` | 3 |

- Total 45,656 rows.
- Functions `fn::sfs_*` ×14, analyzer `fts_simple`, event `evt_file_hash`, user `container_studio`. No accesses.

**`propria/platform`** (20,221 rows), classified against the 16:01 ruling. The class is my reading; Matt decides (Q-N1).

| Class | Tables (rows) |
|---|---|
| **A. Named by the ruling ("adopted-source index")** | `container` 0, `package` 0, `member` 0, `membership_entry` 0, `membership_revision` 0, `proposal` 0, `command_receipt` 0. This is the platform-store cell schema of `ContainerStudio/schema/platform_store.surql:1` ("propria.platform on surreal-case (SurrealDB 3.3.4)"). All empty; the live cells are in workspace. |
| **B. Not named; "everything else" per 15:55** | `context_record` 19,329, `context_generation` 3, `context_source` 4, `context_stream_receipt` 2, `context_unit_catalog` 3, `context_container_catalog` 0, `context_container_entry` 0, `context_container_member` 0, `context_package_member` 0, `context_source_annotation` 0, `context_unit_source_lookup` 0, `intermediate_revision` 813, `intermediate_publication` 4, `intermediate_review` 0, `agent_chat_session` 7, `package_chunk_plan` 1, `schema_catalog` 41, `schema_migrations` 4, `brain_link` 0, `chunk` 0, `conversation` 0, `created_work` 0, `extraction` 0, `turn` 0, `tag` 0, `tagged` 0 |
| **C. Leftovers** | `overleaf_probe_20261114_74f9…_{commit 2, docs 1, partial 2, pipeline 1, receipts 1, ttl 1}`, `overleaf_probe_20261114_deb0…_{docs 1, pipeline 1}` |

- Platform objects: analyzer `platform_text`; events `membership_revision_immutable` (on `membership_revision`) and `proposal_decided_final` (on `proposal`); users `analysis_projection`, `container_studio`, `platform_reader`, `processing`.
- Platform record links are internal: `brain_link`, `chunk`, `conversation`, `created_work`, `extraction`, `turn` → `container`/`package`. Copying with ids kept preserves them.

### 7.2 Name clashes [LIVE, computed across all four databases]

- **With `analysis/main`: none.** No table, function, analyzer, user, param or type in raw, workspace or platform shares a name with main.
- **Platform against workspace:**
  - Tables `container`, `package`, `tag`, `tagged` have the same names and **different schemas**. Platform `container` has 18 fields and links to `membership_revision`/`proposal`. Workspace `container` has 18 fields including `where_it_is` and `COMPUTED <~package`. Platform `package` has 40 fields; workspace `package` has 33.
  - User `container_studio` has an identical definition in both, so there is no real conflict.
- **Proposal (Q-N2):** workspace's four tables (live data, written by Container Studio at connect) keep their names. Platform's four are empty. Either:
  - **(a)** they are not copied, and the platform code that defines them (`platform_store.surql`, platform schema setup `server/temporal/platform_schema.py:23`) is retired; or
  - **(b)** they are renamed (e.g. `pf_container`), with every linking field and the code changed.

  Pointing the platform schema setup at main unchanged would redefine Container Studio's tables [UNVERIFIED which statements it runs; read `package_chunk_plan_activities.TABLE_DDL` and `platform_store.surql` before choosing].
- `analysis/geo` and `geo2` are not moved now; their clash check happens when Matt lifts the hold.

### 7.3 Copy method per piece (ids kept)

**Order:**
1. Stop writers: the proffer-worker SMS copy lane, the Container Studio writes in the platform API and worker, and the platform worker store steps.
2. Copy.
3. Check counts.
4. Repoint env (§8).
5. Redeploy.
6. Verify live.

| Piece | Method | Why |
|---|---|---|
| Users | `container_studio` from the workspace export (`--users true`). `analysis_projection`, `processing`, `platform_reader` from the platform export only if class A/B move. Never `container_studio` twice. | One definition per user. Password hashes travel with root's export [DOC]. |
| `analysis/raw` 10 tables | `surreal export --ns analysis --db raw --only --tables <10> --records true --database-definition false -- raw.surql`, then `surreal import --ns analysis --db main raw.surql` | Proven shape [LIVE]: `INSERT [{…, id: run:…}]` keeps ids. `OPTION IMPORT` skips events and field processing, so the copy is verbatim. The in-query `USE`+`LET` route also works [LIVE coordinator] but would need paging for 4,011-row tables. |
| `container_studio/workspace` 17 tables, functions, analyzer | export with `--only --tables <17> --records true --functions true --analyzers true --users true --database-definition false`, then import | Carries `evt_file_hash`, `COMPUTED <~package`, the RELATION tables (`cs_edge`, `tagged`) and the `fn::sfs_*` the `file` permissions call, exactly as defined. Paged `INSERT` would not. Cross-namespace `USE` also works [LIVE] if export cannot be used. |
| `propria/platform` classes A/B (Matt's choice) | export with `--only --tables <chosen> --records true --analyzers true --users <see row 1> --database-definition false`, then import | Carries both guard events and the internal links. Class C is not copied unless Matt says. |
| Cell buckets | Not copied. Defined fresh in main from the §3 template, one per cell head, from its stored `where_it_is()`. | Buckets hold no data. Backend credentials are always `[REDACTED]` in exports [DOC]. |
| `run_f6de6415ab96` bucket | Not copied (unavailable). | §9 item 4. |

**Row-count checks:**
- Per table, `(SELECT count() FROM <t> GROUP ALL)[0].count` in the source and in main must be equal, with the source figures in §7.1. Main's own 75 tables must keep their figures (10,860 rows; e.g. `message` 4,011, `identifier` 1,404, `person` 388).
- Spot check: `SELECT * FROM <t>:<id>` on a few ids per table, compared field by field.
- `INFO FOR DB` in main must list the moved functions, analyzers, events and users.

**When the sources go away.** Matt decides; this design does not do it. Steps, once he says:
1. `REMOVE DATABASE raw` in NS `analysis`, which also removes the dead bucket definition.
2. `REMOVE DATABASE workspace` in NS `container_studio` (and the empty `container_studio/main`).
3. `REMOVE DATABASE platform` in NS `propria` (and the empty `propria/main`; `propria/index` stays unless Q-N10 says otherwise).
4. Remove the namespaces when they are empty.

Until then, the sources are frozen and only read.

---

## 8. Everything that names the old databases

Grep over the repo, excluding tests, worktrees and archive. I did not read the live Coolify app env, so the values in Coolify are unverified; the deploy yamls and `config/shared-variables.json` are what was read.

**Shared variables** (`config/shared-variables.json`):

| Variable | Value | Change |
|---|---|---|
| `CS_DB_NAMESPACE` (line 66) | `container_studio` | `analysis` |
| `CS_DB_DATABASE` (line 60) | `workspace` | `main` |
| `SURREAL_CASE_NAMESPACE` (line 324) | `fct` | conflicts with the yaml default |
| `SURREAL_CASE_DATABASE` (line 318) | `case` | conflicts with the yaml default |
| `SURREAL_WORKSPACE_URL` | `:8473` | no change, same server |
| `SURREAL_CASE_URL` | `:8471` | no change, same server |
| `SURREAL_ANALYSIS_URL` | `:8479` | no change |

- The `SURREAL_CASE_*` conflict: `proffer-worker.yaml:344-345` defaults them to `propria`/`platform`, but the shared values are `fct`/`case`, and namespace `fct` does not exist on the server [LIVE]. Which value the running worker uses depends on whether Coolify links them (unverified).
- Out of scope, noted only: `SURREALDB_NS=agno` / `SURREALDB_DB=platform` (exec.yaml:213-217) point at `${OVH3_HOST}:8000`, another server. `PROPRIA_CONTEXT_SURREAL_DATABASE=context` is on `:8473`, namespace `intake`.

**Deploy yamls** (`modules/Probata/probata/deploy/`):

| File:line | Names | Change |
|---|---|---|
| `proffer-worker.yaml:158-163` | `ANALYSIS_SURREAL_URL=http://surreal-case:8000`, `ANALYSIS_SURREAL_NAMESPACE: propria`, `_DATABASE: platform` | `analysis`/`main` |
| `proffer-worker.yaml:188-191` | `PACKAGE_ANALYSIS_SURREAL_*` (`s5_analysis_writer`, main) | none |
| `proffer-worker.yaml:192-195` | `PROPRIA_PLATFORM_SURREAL_URL=http://surreal-case:8000`, database-level login | pinned to propria/platform in code; repoint |
| `proffer-worker.yaml:164,169,173,198` | comments and settings naming propria/platform | review |
| `proffer-worker.yaml:212-223` | `CS_DB_MODE`, `CS_DB_URL=${SURREAL_WORKSPACE_URL}`, `CS_DB_NAMESPACE:-container_studio`, `CS_DB_DATABASE:-workspace`, `CS_DB_USERNAME:-container_studio`, `CS_DB_AUTH_LEVEL: database`, `CS_DB_PASSWORD_FILE` | defaults to `analysis`/`main` |
| `proffer-worker.yaml:290-296` | `SMSRAW_SURREAL_URL/USER/PASSWORD`, `SMSRAW_BUCKET`, `SMSRAW_OWN_LINES` (literal phone number in the yaml) | database is set in code, see below |
| `proffer-worker.yaml:343-345` | `SURREAL_CASE_URL/NAMESPACE/DATABASE` defaults `propria`/`platform` | `analysis`/`main` |
| `proffer-worker.yaml:129`, `exec.yaml:329` | `PROPRIA_WORKSPACE_ENDPOINT=${SURREAL_WORKSPACE_URL}` | endpoint only |
| `exec.yaml:179,187-194` | `SEARCH_SURREAL_URL`, `PROPRIA_PLATFORM_SURREAL_URL=${SURREAL_CASE_URL}`, `_USER: propria_admin`, `_AUTH_LEVEL: root` | repoint database in code |
| `exec.yaml:266-270` | `ANALYSIS_SURREAL_NAMESPACE: analysis`, `_DATABASE: main` | none |
| `exec.yaml:295` | `CS_DB_PASSWORD_FILE` | none |
| `exec.yaml:339-346` | SMS raw reads comment "analysis/raw", `SMSRAW_SOURCE_PREFIX`, `SMSRAW_COPY_SECONDS` | comment |

**Code that hard-codes the database** (file:line):
- **SMS raw**
  - `modules/Probata/probata/modules/engine/smsraw/smsraw.go:1,63,83,92` (`"analysis", "raw"`, `Surreal-DB: raw`)
  - `modules/Probata/probata/modules/forks/sbv/internal/surreal_sink.go:9`, `forks/sbv/pkg/rawcopy/rawcopy.go:1`, `forks/sbv/cmd/sbv-surreal-dump/main.go:1`
  - `modules/Probata/probata/server/api/sms_routes.py:5,60,67,69` (`Surreal-DB: raw`)
  - `modules/Probata/probata/modules/engine/profferworker/sms_raw.go:17-63` (env only)
- **Container Studio**
  - `modules/Consignatio/ContainerStudio/src/propria_containerkit/workspace.py:208-209,279-285` (defaults `container_studio`/`workspace`)
  - `ContainerStudio/examples/config.example.toml:6-7,13-14`
  - `modules/Probata/probata/server/studio/live.py:4,120-122`
  - `server/studio/steps.py:13-14`
  - `server/studio/mount.py:8,77-81`
  - `server/ai_chat_pilot/models.py:97-98`
  - `server/studio/workspace_snapshot.py:102`
  - `modules/workbench/api/app/config/settings.py:121` (`search_studio_ns = "container_studio"`)
  - `modules/engine/studioproposal/activities.go:59-61`
  - `Intake/backend/src/casebible_index/investigation/studio_membership.py:41-65`
  - `scripts/clear_run_leftovers.py:7,40,43`
  - `modules/Probata/probata/scripts/jev_eval/aichat_turns_export.py:8,27-28`
- **propria/platform**
  - `modules/Consignatio/Intake/backend/src/casebible_index/platform_connection.py:3,25-26,41,46-51,66-69,82,107`
  - `casebible_index/investigation/synapse_activity.py:62,85,87,339,445-449` (`CATALOG_STORE = ("propria", "platform")`)
  - `casebible_index/projections/surrealfs_runtime.py:61`
  - `modules/Probata/probata/server/agent_chat/store.py:1,73-74,80,97-98,103,345,371`
  - `server/analysis/intermediate/store.py:3,60-61`, `server/analysis/intermediate/connection.py:15-16,24,32-33,49`
  - `server/context_chunks/brain_handoff.py:47,121`
  - `server/review/plan_routes.py:153,157,173,185,217,384`, `server/review/held_batch.py:92,97,199,227-228`
  - `server/temporal/platform_schema.py:23`, `server/temporal/package_run_clear.py:18,87-104,313`
  - `server/temporal/package_chunk_plan_activities.py:18-19,104,179-180,196,452-495,538,591,641,657-659`
  - `server/temporal/package_brain_activities.py:94,119-120,133,305,308,329`
  - `server/temporal/package_analysis_publish.py:126,128,214,232`, `server/temporal/package_analysis_projection.py:269,286-292,365-366,633,645`
  - `modules/engine/surrealsink/context_graph.go:17-38`, `context_graph_schema.go:71`, `approved_graph_sink.go:18,54`, `approved_graph_schema.go:18,22`, `approved_graph_projections.go:102`, `client.go:27-45`
  - `modules/engine/cmd/context-graph/main.go:3`, `modules/engine/activities/context_graph.go:42,74-75`
  - `modules/engine/packageprocess/{workflow_reviews.go:223, types.go:234, reviews_types.go:48,405,421,461,520, python_steps.go:37-44,82-90, clear.go:118,145,363,442,653-692, activities_reviews.go:27-55, activities.go:34}`
  - `modules/engine/profferworker/{worker.go:331, package_process.go:75, steps.go:36-40}`
  - `modules/engine/postgres/proffer_schema_probe.go:253`
  - `modules/workbench/api/app/config/settings.py:173`
  - `modules/workbench/web/src/lib/review-client.ts:87`, `intake-client.ts:55`
  - `modules/forks/sbv/internal/intakeview/threadkey.go:2`
  - `ContainerStudio/schema/platform_store.surql:1`
  - `scripts/clear_run_leftovers.py:5,36-37`, `scripts/apply_0036_live.py:303`, `scripts/validate_0036_live.py:498` (and their copies under `modules/Probata/probata/scripts/`)
- **Second tier**: files that read `ANALYSIS_SURREAL_*`, `SURREAL_CASE_*`, `PROPRIA_CONTEXT_SURREAL_*` or `PROPRIA_WORKSPACE_*`. These were grepped by name only. Each needs a read to see which database it opens.
  - `server/studio/{approvals.py, detection.py, placement.py, queue.py, uploads.py}`, `server/temporal_bridge.py:8,50,52`, `server/review/{clear_routes.py, temporal_client.py:188}`, `server/intake/mount.py:218`
  - `modules/workbench/api/app/repo/analysis_store.py:3,42-55`
  - `modules/engine/{agent/config.go:41, superindex/messenger_selection.go:121-142}`
  - `Intake/backend/src/casebible_index/{datasets/runtime.py, surrealfs_api.py, surrealfs_webdav.py:30,35, investigation/{container_api.py:263, native_chatgpt_api.py:203, package_process.py:460-541, synapse_api.py:65, unit_catalog.py:442-475}}`
  - `scripts/u17_surreal_real_server.py:183`

**Container Studio in `analysis/main`.** Three changes make it work:
- `CS_DB_NAMESPACE=analysis` and `CS_DB_DATABASE=main` (shared variables and yaml defaults);
- the copied `container_studio` user (same password file);
- `workspace.py` defaults updated, so no silent fallback to the old database. "No implicit server fallback" is already its rule (`workspace.py:276`).

Its connect-time DDL then runs against main. That is safe only once Q-N2 is settled.

---

## 9. Conflicts and open questions

**Conflicts (each needs Matt's word):**
1. **Create-only raw vs "nothing immutable until evidence."** The guard in §2.2 makes the per-run tables create-only. Rev 1 and the standing rule kept raw mutable.
2. **The "adopted-source index" is empty.** It is the platform tables in class A; the real cells are Container Studio's in `container_studio/workspace`. The ruling's words name platform; its intent (cells in main) points at workspace.
3. **Two cell schemas.** `container`, `package`, `tag`, `tagged` exist in both workspace and platform with different shapes (Q-N2).
4. **Dead legacy bucket.** `run_f6de6415ab96` `stored_path` values (`run_f6de6415ab96:/1_47_7795`) point at an unavailable bucket. Options:
   - **(a)** define a `global://` bucket of the same name in main over the same prefix (`vault/propria-containers/ctr_d9feba22…/20251102230302/attachments/run_f6de6415ab96`), which keeps the copied rows verbatim and readable;
   - **(b)** leave them dangling;
   - **(c)** drop that run.
5. **Three copies of the same SMS in one database** (`sms_backup_*`, run 2642, run f6de) once moved (Q-N7). Holdings/DuckLake still overlaps the buckets for files inside cell folders (listing, size, etag); DuckLake keeps everything outside cells and before adoption, locator history, dedup and Parquet analytics. Nothing is removed.
6. Unchanged from rev 1:
   - SBV dates are unix seconds, and ms sit only in `metadata`;
   - the sink change for `metadata`/`participants`/`recipients` and `stored_path`;
   - the P1 `device`/`sender` gate in DDL 03.

**Answered and dropped:** Q1 (restart, done 15:48), Q2 (ENFORCED applied under 15:10), Q3 (buckets live in `analysis/main`), Q4 (composed from existing variables), Q5 (folder = stored `home_folder`, never the id), the seven Cell-route mismatches (ADR 15:41-15:43, including "ADD DESCRIPTION").

**Still open:**
- Q6. Exact key for repaired copies and derived works in the package folder.
- Q7. How to restrict bucket delete/copy/rename to Matt (refused for all until then).
- Q8. Surreal presigned URLs: off, or allowed somewhere?
- Q9. Should the sink write `metadata`/`participants`/`recipients` as objects?
- Q10. Does SurrealKit `sync` prune runtime tables and buckets? (Now blocking, since they share main.)
- Q11. "Katrina will have her own tables": per-holder tables, or one `message` with `holder`?
- Q12. Drop the P1 `device`/`sender` requirement? This changes the `message`/`thread` ids.
- Q13. `message.attachments`: `record<source_file>` or file pointers?
- Q14. SurrealKit for the existing DDL streams (baseline 01-11)?

**New:**
- Q-N1. Which `propria/platform` tables move: class A (empty cell schema), class B (context, intermediate, chat, catalog), class C (overleaf probes)?
- Q-N2. Platform vs workspace `container`/`package`/`tag`/`tagged`: skip platform's empty ones and retire their code, or rename them?
- Q-N3. Are the overleaf probe tables leftovers to drop?
- Q-N4. Copy the three existing runs as they are (schemaless), or only new runs on the SCHEMAFULL template? `run_2642174d82e9` has dead attachment paths.
- Q-N5. Legacy bucket: options (a), (b) or (c) of conflict 4.
- Q-N6. Create-only raw: confirm, and confirm that computed back-link fields may be added to raw tables.
- Q-N7. `sms_backup_*`: keep beside the runs, retire, or turn into a run?
- Q-N8. Accept that database EDITORs (`container_studio`, `s5_analysis_writer`, `processing`, `analysis_projection`) can write all of main, with only the raw event guarding raw?
- Q-N9. `reference/case` stays its own database? The ruling does not mention it; `person` and `identifier` already exist in main.
- Q-N10. `propria/index` (vectors): move in, or stay?
- Q-N11. `SURREAL_CASE_NAMESPACE/DATABASE` are `fct`/`case` in the shared variables but `propria`/`platform` in the yaml. Which is live?

**[UNTESTED] before rollout:**
- the event THROW rolls back the write;
- `REFERENCE` on an untyped `record`;
- `ASSERT` forms;
- `surreal import` into a database that already has tables;
- export `--users` carrying the PASSHASH;
- `cs_container` ids are the `ctr_` ids;
- what platform schema setup would define in main;
- get on an existing key with spaces;
- SurrealKit pruning.

---

### Things in this design Matt didn't say (veto any)

- Workspace (`container_studio/workspace`) is part of the move, because that is where the cells actually are.
- The `run_` prefix is the raw layer's table namespace inside main; `run` and `run_holder` stay updatable.
- Raw create-only is enforced by a `raw_create_only` event plus `REFERENCE … ON DELETE REJECT`. Table `PERMISSIONS` alone bind no current writer.
- Record links `message.raw`, `message.raw_run`, `thread.raw_run`, `source_file.raw`, `source_file.file`; `run.cell` as `record<cs_container>`; `run_holder` person fields as `record<person>`.
- Mapping functions take a raw record id and read raw themselves.
- Computed back-links on raw tables.
- The copy method is `surreal export --only … --database-definition false` | `surreal import`, with writers stopped first.
- `container_studio` comes from the workspace export only.
- Default for the clash: keep Container Studio's table names, and do not copy platform's empty ones.
- My A/B/C classification of the platform tables.
- Cell buckets are defined fresh for every existing cell head.
- Option (a) for the dead legacy bucket is listed first.
- One SurrealKit project at `modules/Probata/probata/database/analysis-main/`.
- The source databases are removed only on Matt's word, in the order in §7.3.
- Everything carried from rev 1: the proxy route `/v1/files/{cell}/content`, HTTP `/sql` for rows, `put_if_not_exists`, the `$sbv_record_types` param, the `discard_new()` rollback.

---

## Appendix A. DDL text (not applied, not parsed)

Carried from rev 1 (which was never committed) and changed for one database.
- **Where the SBV field types come from:** live row `run_5bf596951dde:1`, SBV's SQLite DDL (`forks/sbv/internal/database.go:81`, `custody.go:413,492,529`) and the sink (`surreal_sink.go:274-339`). The Go struct `LegacyMessage` is the final word; check it when the template is written.
- **What was run live:** the expression forms `x OR THROW "…"`, `$row.{ a, c: b }`, `file` / `file<bucket>`, `1 | 2 | 3` and `time::from_millis`, each as a pure `RETURN` or `LET`.
- **What was not parsed:** their use inside `DEFINE FIELD … ASSERT`.

### A.1 Static raw tables (SurrealKit-managed)

```surql
USE NS analysis DB main;

DEFINE PARAM OVERWRITE $sbv_record_types VALUE { sms: 1, mms: 2, call: 3 }
  COMMENT "SBV messages.record_type codes (database.go:81 comment)";

DEFINE TABLE OVERWRITE run TYPE NORMAL SCHEMAFULL
  COMMENT "Raw layer: one row per raw copy run; id = run_id. Updatable (status). Matt: add whatever you want to the run table"
  PERMISSIONS NONE;
DEFINE FIELD OVERWRITE run_id      ON run TYPE string READONLY
  ASSERT $value = record::id($this.id) OR THROW "run_id must equal the record key" COMMENT "run_<12 hex>; also the prefix of its tables";
DEFINE FIELD OVERWRITE created_at  ON run TYPE option<datetime> DEFAULT time::now() READONLY COMMENT "First write (absent on run_2642174d82e9)";
DEFINE FIELD OVERWRITE status      ON run TYPE option<"running" | "completed" | "failed"> COMMENT "Copy state";
DEFINE FIELD OVERWRITE error       ON run TYPE option<string> COMMENT "Failure text when status = failed";
DEFINE FIELD OVERWRITE format      ON run TYPE option<string> COMMENT "SBV importer format";
DEFINE FIELD OVERWRITE cell        ON run TYPE option<record<cs_container>> COMMENT "The cell head (id form to verify, section 4)";
DEFINE FIELD OVERWRITE package     ON run TYPE option<string> COMMENT "Package folder inside the cell";
DEFINE FIELD OVERWRITE source      ON run TYPE option<file> COMMENT "Pointer to the original backup in the cell bucket";
DEFINE FIELD OVERWRITE source_file_name  ON run TYPE option<string> COMMENT "Backup file name";
DEFINE FIELD OVERWRITE source_b2_address ON run TYPE option<string> COMMENT "b2:<bucket>/<key>, as written today";
DEFINE FIELD OVERWRITE source_file_size  ON run TYPE option<int> COMMENT "Bytes";
DEFINE FIELD OVERWRITE source_head ON run TYPE option<string> COMMENT "Leading bytes up to the first record";
DEFINE FIELD OVERWRITE selected_threads ON run TYPE array<string> DEFAULT [] COMMENT "Thread keys Matt selected";
DEFINE FIELD OVERWRITE own_lines_used_for_key ON run TYPE array<string> DEFAULT [] COMMENT "SMSRAW_OWN_LINES used for thread keys";
DEFINE FIELD OVERWRITE threads    ON run TYPE object FLEXIBLE DEFAULT {} COMMENT "Per thread key: messages, sms, mms, attachments, participants";
DEFINE FIELD OVERWRITE row_counts ON run TYPE object FLEXIBLE DEFAULT {} COMMENT "Rows written per run table";
DEFINE FIELD OVERWRITE claimed_count     ON run TYPE option<int> COMMENT "Records the file's root declares";
DEFINE FIELD OVERWRITE encountered_count ON run TYPE option<int> COMMENT "Records SBV read";
DEFINE FIELD OVERWRITE selected_count    ON run TYPE option<int> COMMENT "Records copied";
DEFINE FIELD OVERWRITE tables ON run TYPE array<string> DEFAULT [] COMMENT "Names of the run's tables";
DEFINE FIELD OVERWRITE parse_started_at  ON run TYPE option<datetime> COMMENT "SBV parse start";
DEFINE FIELD OVERWRITE parse_finished_at ON run TYPE option<datetime> COMMENT "SBV parse end";
DEFINE INDEX OVERWRITE run_source ON run FIELDS source_b2_address;

DEFINE TABLE OVERWRITE run_holder TYPE NORMAL SCHEMAFULL
  COMMENT "Raw layer: device owner and backup holder, one row per run, id = run_id; joined, never a gate" PERMISSIONS NONE;
DEFINE FIELD OVERWRITE run_id        ON run_holder TYPE string READONLY
  ASSERT $value = record::id($this.id) OR THROW "run_id must equal the record key" COMMENT "The run this row belongs to";
DEFINE FIELD OVERWRITE device_owner  ON run_holder TYPE option<record<person>> COMMENT "Owner of the phone";
DEFINE FIELD OVERWRITE backup_holder ON run_holder TYPE option<record<person>> COMMENT "Who held the backup";
DEFINE FIELD OVERWRITE set_by        ON run_holder TYPE option<string> COMMENT "Principal that set it";
DEFINE FIELD OVERWRITE set_at        ON run_holder TYPE datetime DEFAULT time::now() COMMENT "When it was set";
```

### A.2 Per-run template `raw_run_tables.surql`

The worker runs this before the first INSERT. `{{run}}` = `run_<12 hex>`.

```surql
USE NS analysis DB main;
BEGIN TRANSACTION;

DEFINE TABLE {{run}} TYPE NORMAL SCHEMAFULL COMMENT "Raw: SBV messages rows of run {{run}}; id = row index; create-only"
  PERMISSIONS FOR select, create FULL, FOR update, delete NONE;
DEFINE EVENT raw_create_only ON {{run}} WHEN $event IN ["UPDATE", "DELETE"] THEN { THROW "raw is create-only: {{run}}" };
DEFINE FIELD record_type    ON {{run}} TYPE 1 | 2 | 3 COMMENT "SBV record_type: 1 SMS, 2 MMS, 3 call";
DEFINE FIELD address        ON {{run}} TYPE string COMMENT "SBV address";
DEFINE FIELD body           ON {{run}} TYPE option<string> COMMENT "SBV body";
DEFINE FIELD type           ON {{run}} TYPE int COMMENT "SBV type (SMS box; MMS msg_box)";
DEFINE FIELD date           ON {{run}} TYPE int COMMENT "SBV date: unix SECONDS; native ms is in import_records.metadata.Attributes.date";
DEFINE FIELD `read`         ON {{run}} TYPE int COMMENT "SBV read 0/1";
DEFINE FIELD thread_id      ON {{run}} TYPE int COMMENT "SBV thread_id";
DEFINE FIELD subject        ON {{run}} TYPE option<string> COMMENT "SBV subject";
DEFINE FIELD media_type     ON {{run}} TYPE option<string> COMMENT "SBV media_type (bytes not copied)";
DEFINE FIELD protocol       ON {{run}} TYPE option<int> COMMENT "SBV protocol";
DEFINE FIELD status         ON {{run}} TYPE option<int> COMMENT "SBV status";
DEFINE FIELD service_center ON {{run}} TYPE option<string> COMMENT "SBV service_center";
DEFINE FIELD sub_id         ON {{run}} TYPE option<int> COMMENT "SBV sub_id";
DEFINE FIELD contact_name   ON {{run}} TYPE option<string> COMMENT "SBV contact_name";
DEFINE FIELD sender         ON {{run}} TYPE option<string> COMMENT "SBV sender";
DEFINE FIELD content_type   ON {{run}} TYPE option<string> COMMENT "SBV content_type";
DEFINE FIELD read_report    ON {{run}} TYPE option<int> COMMENT "SBV read_report";
DEFINE FIELD read_status    ON {{run}} TYPE option<int> COMMENT "SBV read_status";
DEFINE FIELD message_id     ON {{run}} TYPE option<string> COMMENT "SBV message_id; may be the literal 'null'";
DEFINE FIELD message_size   ON {{run}} TYPE option<int> COMMENT "SBV message_size";
DEFINE FIELD message_type   ON {{run}} TYPE option<int> COMMENT "SBV message_type (m_type)";
DEFINE FIELD sim_slot       ON {{run}} TYPE option<int> COMMENT "SBV sim_slot";
DEFINE FIELD addresses      ON {{run}} TYPE option<string> COMMENT "SBV addresses, comma-joined";
DEFINE FIELD content_hash   ON {{run}} TYPE string COMMENT "SBV content hash";

DEFINE TABLE {{run}}_import_records TYPE NORMAL SCHEMAFULL COMMENT "Raw: SBV import_records of {{run}}; id = message row index; create-only"
  PERMISSIONS FOR select, create FULL, FOR update, delete NONE;
DEFINE EVENT raw_create_only ON {{run}}_import_records WHEN $event IN ["UPDATE", "DELETE"] THEN { THROW "raw is create-only: {{run}}_import_records" };
DEFINE FIELD seq               ON {{run}}_import_records TYPE int COMMENT "SBV seq";
DEFINE FIELD kind              ON {{run}}_import_records TYPE string COMMENT "SBV kind";
DEFINE FIELD format            ON {{run}}_import_records TYPE string COMMENT "SBV format";
DEFINE FIELD status            ON {{run}}_import_records TYPE string COMMENT "SBV status";
DEFINE FIELD source_pos        ON {{run}}_import_records TYPE string COMMENT "SBV source_pos";
DEFINE FIELD record_hash       ON {{run}}_import_records TYPE string COMMENT "SBV record_hash";
DEFINE FIELD record_hash_canon ON {{run}}_import_records TYPE string COMMENT "SBV record_hash_canon";
DEFINE FIELD occurred_at       ON {{run}}_import_records TYPE option<int> COMMENT "SBV occurred_at, unix seconds";
DEFINE FIELD participants      ON {{run}}_import_records TYPE option<array<string>> COMMENT "SBV participants (sink change: array, Q9)";
DEFINE FIELD sender            ON {{run}}_import_records TYPE option<string> COMMENT "SBV sender";
DEFINE FIELD recipients        ON {{run}}_import_records TYPE option<array<string>> COMMENT "SBV recipients (sink change: array, Q9)";
DEFINE FIELD content           ON {{run}}_import_records TYPE option<string> COMMENT "SBV content";
DEFINE FIELD legacy_row_id     ON {{run}}_import_records TYPE int COMMENT "SBV legacy_row_id = message row index";
DEFINE FIELD raw_size          ON {{run}}_import_records TYPE int COMMENT "SBV raw_size";
DEFINE FIELD metadata          ON {{run}}_import_records TYPE option<object> FLEXIBLE COMMENT "SBV metadata (sink change: object, Q9); keys differ per importer";
DEFINE FIELD metadata.Parts    ON {{run}}_import_records TYPE option<array<object>> FLEXIBLE COMMENT "SMS XML: MMS <part> Attributes verbatim";
DEFINE FIELD metadata.Addrs    ON {{run}}_import_records TYPE option<array<object>> FLEXIBLE COMMENT "SMS XML: MMS <addr> Attributes verbatim";
DEFINE INDEX {{run}}_records_seq ON {{run}}_import_records FIELDS seq;

DEFINE TABLE {{run}}_import_attachments TYPE NORMAL SCHEMAFULL COMMENT "Raw: SBV import_attachments of {{run}}; id = attachment index; create-only"
  PERMISSIONS FOR select, create FULL, FOR update, delete NONE;
DEFINE EVENT raw_create_only ON {{run}}_import_attachments WHEN $event IN ["UPDATE", "DELETE"] THEN { THROW "raw is create-only: {{run}}_import_attachments" };
DEFINE FIELD record_seq         ON {{run}}_import_attachments TYPE int COMMENT "Joins import_records.seq";
DEFINE FIELD record_hash        ON {{run}}_import_attachments TYPE string COMMENT "SBV record_hash";
DEFINE FIELD original_name      ON {{run}}_import_attachments TYPE option<string> COMMENT "SBV original_name";
DEFINE FIELD mime_type          ON {{run}}_import_attachments TYPE option<string> COMMENT "SBV mime_type";
DEFINE FIELD decoded_hash       ON {{run}}_import_attachments TYPE option<string> COMMENT "SBV decoded_hash";
DEFINE FIELD byte_count         ON {{run}}_import_attachments TYPE int COMMENT "SBV byte_count";
DEFINE FIELD stored_path        ON {{run}}_import_attachments TYPE file COMMENT "Pointer into the cell bucket in this database: type::file(cell, key)";
DEFINE FIELD conversion_status  ON {{run}}_import_attachments TYPE string COMMENT "SBV conversion_status";
DEFINE FIELD derived_path       ON {{run}}_import_attachments TYPE option<string> COMMENT "SBV derived_path";
DEFINE FIELD derived_hash       ON {{run}}_import_attachments TYPE option<string> COMMENT "SBV derived_hash";
DEFINE FIELD derived_mime_type  ON {{run}}_import_attachments TYPE option<string> COMMENT "SBV derived_mime_type";
DEFINE FIELD derived_byte_count ON {{run}}_import_attachments TYPE int COMMENT "SBV derived_byte_count";
DEFINE FIELD conversion_error   ON {{run}}_import_attachments TYPE option<string> COMMENT "SBV conversion_error";
DEFINE INDEX {{run}}_att_seq ON {{run}}_import_attachments FIELDS record_seq;

DEFINE TABLE {{run}}_import_attachment_references TYPE NORMAL SCHEMAFULL COMMENT "Raw: SBV import_attachment_references of {{run}}; create-only"
  PERMISSIONS FOR select, create FULL, FOR update, delete NONE;
DEFINE EVENT raw_create_only ON {{run}}_import_attachment_references WHEN $event IN ["UPDATE", "DELETE"] THEN { THROW "raw is create-only: {{run}}_import_attachment_references" };
DEFINE FIELD record_seq              ON {{run}}_import_attachment_references TYPE int COMMENT "SBV record_seq";
DEFINE FIELD record_hash             ON {{run}}_import_attachment_references TYPE string COMMENT "SBV record_hash";
DEFINE FIELD kind                    ON {{run}}_import_attachment_references TYPE option<string> COMMENT "SBV kind";
DEFINE FIELD uri_original            ON {{run}}_import_attachment_references TYPE option<string> COMMENT "SBV uri_original";
DEFINE FIELD uri                     ON {{run}}_import_attachment_references TYPE option<string> COMMENT "SBV uri";
DEFINE FIELD display_text            ON {{run}}_import_attachment_references TYPE option<string> COMMENT "SBV display_text";
DEFINE FIELD resolution_status       ON {{run}}_import_attachment_references TYPE string COMMENT "SBV resolution_status";
DEFINE FIELD safe_relative           ON {{run}}_import_attachment_references TYPE int COMMENT "SBV safe_relative 0/1";
DEFINE FIELD source_reported_missing ON {{run}}_import_attachment_references TYPE int COMMENT "SBV source_reported_missing 0/1";
DEFINE FIELD resolved_hash           ON {{run}}_import_attachment_references TYPE option<string> COMMENT "SBV resolved_hash";

COMMIT TRANSACTION;
```

### A.3 Normalized additions

See section 6.

### A.4 Mapping function: reads raw directly

```surql
USE NS analysis DB main;
DEFINE FUNCTION OVERWRITE fn::raw_to_message($row: record) -> object {
    LET $run = record::tb($row);
    IF !string::starts_with($run, "run_") { THROW "raw_to_message: not a raw run row: " + <string> $row };
    LET $msg  = $row.*;
    LET $rec  = type::record($run + "_import_records", record::id($row)).*;
    LET $atts = SELECT * FROM type::table($run + "_import_attachments") WHERE record_seq = $rec.seq;
    LET $line = NONE;   -- placeholder until Q11/Q12 settle how run_holder reaches the device's own line identifier
    LET $a     = $rec.metadata.Attributes;
    LET $addrs = ($rec.metadata.Addrs ?? []).map(|$x| $x.Attributes);
    LET $mms   = $msg.record_type = 2;
    LET $code  = IF $mms { $a.msg_box } ELSE { $a.type };
    RETURN $msg.{ body } + {
        raw:             $row,
        raw_run:         type::record("run", $run),
        kind:            IF $mms { "mms" } ELSE { "sms" },
        occurred_native: $a.date,
        occurred_at:     fn::sbr_ms($a.date),
        sent_native:     $a.date_sent,
        sent_at:         fn::sbr_ms($a.date_sent),
        box:             fn::sbr_box($code),
        direction:       fn::sbr_direction($code),
        sender:          IF $mms { fn::sbr_mms_sender($addrs, $line) } ELSE { fn::sbr_sms_sender($code, $a.address, $line) },
        recipients:      IF $mms { fn::sbr_mms_recipients($addrs, $line) } ELSE { fn::sbr_sms_recipients($code, $a.address, $line) },
        attachments:     $atts.map(|$x| $x.stored_path)
    };
};
```

- **`$line`.** DDL 05's helpers take the phone's own line as `option<record<identifier>>`. It will be read from `run_holder` through `device` / `holder_of` once Q11-Q12 are settled. Until then it is NONE: the helpers' "line not set" path, nothing guessed.
- **Waiting on Q11-Q12:** `thread`, `device`, `holder`, `counterpart` and the record id. DDL 03's id `[device, match_key]` needs `device`.
- **`attachments`** is `array<record<source_file>>` in DDL 03, not file pointers (Q13).
