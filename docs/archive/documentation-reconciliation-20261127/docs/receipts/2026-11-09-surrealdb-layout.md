# SurrealDB live layout and overlaps (chunk S1)

_Byline: Claude Code · Sonnet · 2026-11-09_

Read-only inventory taken 2026-11-09 about 14:40 EST. Nothing was changed: only `INFO FOR ROOT/NS/DB/TABLE` and `SELECT count() … GROUP ALL` were run, over HTTP `/sql` from the host, with credentials read on the server and never printed. Scripts were piped over SSH stdin, so no temp files remain on either server. No count timed out (slowest was under 5 s), so every table is counted.

## 1. Headline

- **One real SurrealDB** holds everything: `surreal-case` on ovh-files. 14 namespaces, 37 databases, 540 tables, 1,194,560 rows, on disk 1.4 GB (`/data/probata/volumes/surreal-consolidated`).
- **19 of the 37 databases are completely empty** (10 empty `main` databases plus 9 empty `geo` databases, created automatically by connections).
- **4 namespaces are restore-drill test copies**, 3 databases are filing-system verification runs and 1 namespace is a chat-RAG test. Together about 330 rows. Nothing running points at them.
- **Same data in two places:** Vestigia `geo` (80,296 rows, 9 tables) exists twice inside `analysis`.
- **One running service points at a SurrealDB host that is dead** (Platform API `SURREALDB_URL` → `ovh-data`, offline 81 days).
- Growth since the 2026-10-28 upgrade readback (16 databases, 300 tables, 849,441 rows, Codex receipt in Engram `conv_kKc4v0bq-tz8m1zmllEI4`): +21 databases, +240 tables, +345,119 rows. Most of that is the Brain tenant database and container_studio.

## 2. Instances

| Server | Container | Image / version | Mode | Ports | Data path | On disk |
|---|---|---|---|---|---|---|
| ovh-files | `surreal-case-qkcbapa8ozh4ynda2u69055z-20261028T125409` (Coolify app `qkcbapa8ozh4ynda2u69055z`, alias `surreal-case`) | `surrealdb/surrealdb:v3.3.4`, up 12 days | RocksDB, authenticated | 100.91.190.107:**8471, 8472, 8473** all map to container port 8000 (one instance, three published ports) | bind `/data/probata/volumes/surreal-consolidated` → `/data` (`case.db`); bind `/data/probata/exchange/surreal-docs` → `/exchange` (8 KB, empty) | 1.4 GB (plus a 50 MB `quarantine-probata-docs-from-surreal-case-20260910.surql` dump sitting in the same folder) |
| ovh-files | `surreal-ziqumophzp4bmqjrkxwm7mwn` | `surrealdb/surrealdb:v3.3.4`, up 4 days | **in-memory, `--unauthenticated`** | none published | anonymous Docker volumes only (0 B) | 0, data is lost on restart |
| ovh-files | `surreal-intake-backup-uxi5cmgxztxwq3gfbse4drgv-20261104T073849` | `docker:29-cli` (a backup job, not a database) | — | — | mounts `/mnt/b2` and the Docker socket | — |
| ovh-app | none | — | — | — | — | — |

Notes:

- The brief expected several `surreal-case-` containers. There is one; 8471/8472/8473 are three host ports on it (8471 Proffer/fct, 8472 Docstore, 8473 Intake/Container Studio/Brain, per the service env below).
- `surreal-ziqumo…` holds namespace `main` (empty) and `trial` with database `messages` (tables `message`, `thread`; 2 tables, a trial). It is a Coolify service stack with a `reader-ziqumo…` companion. Nothing found referencing it.
- The backup job's first run failed on 2026-11-04 (no `surreal-intake` container to find), and the old host timer has failed since at least 11-03. Per `memory/HANDOVER-2026-11-04-propria-5c.md` item 3, **the Surreal data has no working backup**. Not rechecked today beyond the container still being up. That belongs to the backup chunk, noted here because it affects every layout option.
- Platform API (ovh-app) env has `SURREALDB_URL=ws://100.119.96.29:8000/rpc`, `SURREALDB_NS=agno`, `SURREALDB_DB=platform`. 100.119.96.29 is `ovh-data`, **offline, last seen 81 days ago**. No such namespace `agno` exists on `surreal-case`. This setting is dead and should be removed or repointed.

## 3. Instance → namespace → database → rows → used by

Instance for every row below is `surreal-case` (ovh-files). "Used by" is taken from running container env (`docker inspect`, names only, ovh-files + ovh-app), the Vestigia and Container Studio docs, and `memory/HANDOVER-2026-11-04-propria-5c.md`. **Inferred** means no running service references it and the name or content is the evidence.

| Namespace | Database | Tables | Rows | Used by |
|---|---|---|---|---|
| analysis | brain_system | 92 | 175 | `tool-runtime` (ovh-app): `BRAIN_SURREALDB_NAMESPACE=analysis`, `…SYSTEM_DATABASE=brain_system`, via port 8473; users `brain_caller`, `brain_deployer` |
| analysis | brain_tenant_propria | 101 | 80,470 | same `tool-runtime` (`BRAIN_SURREALDB_TENANT_PREFIX=brain_tenant_`); contains a copy of the 9 Vestigia geo tables |
| analysis | geo | 9 | 80,296 | Vestigia loader `ops/load_timeline_surreal.py`, user `vestigia_geo` (Vestigia `AGENTS.md`, owner 2026-11-05). No running service reads it |
| analysis | main | 0 | 0 | nothing (auto-created) |
| chatrag_test | chat_corpus | 6 | 0 | nothing; test. Table `source` also in `fct.case`, `chunk/entity/mentions` also in `probata.docs` |
| chatrag_test | geo, main | 0 | 0 | nothing |
| consignatio | intake | 53 | 779,075 | Intake backend graph client config (user `intake_runtime`, `consignatio`/`intake`, `modules/Consignatio/Intake/backend` tests). **No running container env points here.** 92% of the rows are dated timeline tables `tl_*_20260918` / `_20260919` |
| consignatio | geo, main | 0 | 0 | nothing |
| container_studio | workspace | 11 | 175,775 | Container Studio: `CS_DB_NAMESPACE=container_studio`, `CS_DB_DATABASE=workspace`, user `container_studio`, in `platform-api` (ovh-app) and `superindex-worker` (ovh-files), port 8473 |
| container_studio | geo, main | 0 | 0 | nothing |
| court_filing_system | documents | 9 | 20 | Inferred: court filing system app (no running env references it) |
| court_filing_system | verification_20261014 | 9 | 18 | test run, same 9 tables |
| court_filing_system | verification_20261014_v2 | 9 | 57 | test run, same 9 tables |
| court_filing_system | geo, main | 0 | 0 | nothing |
| fct | analysis | 11 | 0 | `proffer-worker` / `proffer-starter`: `ANALYSIS_SURREAL_NAMESPACE=fct`, `ANALYSIS_SURREAL_DATABASE=analysis`, port 8471 and `http://surreal-case:8000`. In use by config, **empty** |
| fct | case | 46 | 533 | `proffer-worker`: `SURREAL_CASE_NAMESPACE=fct`, `SURREAL_CASE_DATABASE=case`, port 8471. Has 2048-d HNSW on message/event/memo/note/eval |
| fct | geo, main | 0 | 0 | nothing |
| intake | context | 14 | 1,329 | `superindex` + `superindex-worker` (ovh-files) and `platform-api` (ovh-app): `PROPRIA_WORKSPACE_NAMESPACE=intake`, `…_DATABASE=context`, user `propria_workspace`, port 8473. Has a 1536-d HNSW on `file.embedding` and a full-text index on `file.content` |
| intake | geo, main | 0 | 0 | nothing |
| main | geo, main | 0 | 0 | nothing (server default namespace) |
| probata | docs | 33 | 76,485 | Docstore (`docstore-ywo2…`, `SURREAL_DOCS_URL` port 8472; search reports namespace `probata`, database `docs`). 2048-d HNSW on `chunk` (21,412 chunks), full-text indexes |
| probata | geo, main | 0 | 0 | nothing |
| probata_memory | memory | 5 | 80 | Inferred: agent memory (`decision_log`, `episode`, `supersedes` …). No running env references it |
| probata_memory | geo, main | 0 | 0 | nothing |
| restore_drill_20260912 | restore_drill_20260912 | 33 | 0 | nothing; test |
| restore_drill_bridge_20260912 | same name | 33 | 92 | nothing; test |
| restore_drill_graph_20260912 | same name | 33 | 76 | nothing; test |
| restore_drill_ordered_20260912 | same name | 33 | 79 | nothing; test |

Totals: 14 namespaces, 37 databases (18 with tables, 19 empty), 540 tables, 1,194,560 rows. Server default session target (`INFO FOR ROOT` defaults) is `analysis`/`geo`.

Root users: `root`, `matt`, `fct`, `intake_root` (all OWNER at root level). The service containers log in with the root-level `fct` user or per-namespace users such as `propria_workspace`, `container_studio`, `brain_caller`, `vestigia_geo`.

Full per-table row counts are in the appendix below.

## 4. Overlaps

1. **Vestigia geo data is held twice.** The 9 `geo_*` tables with identical row counts (`geo_point` 39,974, `geo_next` 19,503, `geo_visit` 7,236 …, 80,296 rows) exist in both `analysis.geo` and `analysis.brain_tenant_propria`. Owner ruling 2026-11-05 (Vestigia `AGENTS.md`): geo lives in `analysis` in its own database "until the Brain is sorted". The copy in the Brain tenant database is the extra.
2. **Four restore-drill namespaces plus three filing verification databases are test leftovers** (about 330 rows). The four drills each hold the same 33-table schema as `consignatio.intake` (32 shared table names), a Sept 12 restore rehearsal. `court_filing_system` holds the same 9 tables three times (`documents`, `verification_20261014`, `…_v2`). `chatrag_test.chat_corpus` is 6 empty tables.
3. **Three places hold "Intake" content under different names.** `consignatio.intake` (53 tables, 779k rows, the old graph/timeline projection, nothing running reads it), `intake.context` (14 tables, 1.3k rows, what the platform actually runs on, matches the AGENTS.md "fresh start" scope), and `container_studio.workspace` (11 tables, 176k rows, `cs_edge`/`cs_occurrence` are 87k and 86k). Container Studio's own architecture note names `intake/context` as the target, so `container_studio.workspace` is a second namespace for what is meant to be one catalog.
4. **`fct` is a namespace the owner said is not a platform namespace** (2026-11-05, Vestigia `AGENTS.md`), yet Proffer still runs on `fct.case` (533 rows) and `fct.analysis` (11 tables, 0 rows). `fct.analysis` is empty but referenced by config.
5. **Brain system versus tenant databases share 91 table names by design** (`brain_system` 175 rows, `brain_tenant_propria` 80,470). That is a template-per-tenant pattern, not a duplicate, but it means the Brain wants its own database layout in `analysis`.
6. **Same table name in different homes:** 151 of 279 distinct table names appear in more than one database. After removing the Brain template pairs, restore drills and filing verification runs, the real collisions are: `chunk`, `entity`, `mentions` (`probata.docs` vs `chatrag_test`), `decision_log`, `supersedes` (`probata.docs` vs `probata_memory`), `episode` (`probata_memory` vs both Brain databases), `derived_from` (`fct.analysis` vs `probata.docs`), `about` (`fct.case` vs `probata.docs`), `source` (`fct.case` vs `chatrag_test`), `contains` (`consignatio.intake`, `fct.analysis`, restore drills).
7. **Vector dimensions disagree.** Existing platform vectors are 2048-d (`nvidia/nemotron-3-embed-1b`): `probata.docs.chunk` and the five `fct.case` tables. `intake.context.file.embedding` is **1536-d** (a different embedder; 1,329-row database, so effectively unloaded). Any shared index for B4 must be 2048-d, so the 1536-d `file` index is the odd one.
8. **Two instances, one real.** The in-memory `surreal-ziqumo…` has no authentication and no persistence and holds only a 2-table `trial.messages`.
9. **A dead pointer.** Platform API `SURREALDB_URL` → `ovh-data` (offline) and `SURREALDB_NS=agno` / `SURREALDB_DB=platform`, none of which exist here.
10. **Orphans nothing running uses (inferred, not proven):** `consignatio.intake`, `court_filing_system.*`, `probata_memory.memory`, `analysis.geo` (loader-only), `chatrag_test`, `restore_drill_*`, `trial`.

## 5. Proposed layouts (for Matt to choose; nothing has been done)

**Option A (recommended): two namespaces on `surreal-case`, as already decided (`intake` + `analysis`).**
- Keep instance `surreal-case` and its three ports. Retire the in-memory `surreal-ziqumo…` stack.
- `intake`: `context` stays the one platform catalog and the target for B4 vectors (one `chunk` table, 2048-d HNSW). Fold `container_studio.workspace` (11 tables) into `intake.context` or a second `intake` database, and fold what is useful of `probata.docs` (Docstore) into `intake.docs`.
- `analysis`: `brain_system`, `brain_tenant_propria`, `geo` stay; remove the geo tables from `brain_tenant_propria` (or from `geo`, whichever Matt keeps).
- Retire: `consignatio`, `fct` (after repointing Proffer), `chatrag_test`, `court_filing_system` verification databases, the four `restore_drill_*`, `main`, all 19 empty databases, `probata_memory` (merge `memory` into `analysis` first if it is agent memory in use).
- Result: 2 namespaces, about 6 to 7 databases, versus 14 and 37 today. Biggest move: `consignatio.intake` (779k rows) archived to B2 and dropped, not migrated, per the fresh-start rule.

**Option B: tidy in place, keep today's names.**
- Delete only the clear test and empty items (restore drills, filing verification, chatrag_test, empty `main`/`geo` databases, the in-memory instance, the dead Platform API setting). Keep `consignatio`, `fct`, `probata`, `probata_memory`, `container_studio` as they are.
- Smallest risk and no repointing, but it leaves the overlaps in items 3, 4 and 6 and does not give B4 one clean home.

**Option C: one namespace `propria`, one database per concern.**
- `propria.catalog` (containers/packages/chunks/vectors), `propria.docs`, `propria.brain_*`, `propria.geo`, `propria.case`. Everything else retired.
- Cleanest, but it overrides the two-namespace decision and every service's configured namespace changes at once.

Whichever option is chosen: archive to B2 with verified checksum before any retirement (the rule against server-side archives), and get a working backup first (Section 2 note).

## 6. How this was taken, and what was not

- Counted with `SELECT count()` per table, all within a minute. No table was skipped.
- Indexes: counts and the HNSW/full-text definitions were read; the appendix marks tables with any index.
- The code search tool (CCC) is stopped on this desktop (safety fault), so "used by" for the code side came from running container env, `claude-context` semantic search hits and the module docs, not a full code sweep. Inferred items are marked as such.
- Trial host (`ovh-data`) not queried; it is offline.
- Prior work reused: Engram `conv_kKc4v0bq-tz8m1zmllEI4` (2026-10-28 upgrade receipt: 16 databases, 300 tables, 849,441 rows), `memory/HANDOVER-2026-11-04-propria-5c.md` (namespace list, backup failure), `modules/vestigia-geodata_processor/vestigia/AGENTS.md` (geo placement). The 2026-10-20 audit and the 2026-10-27 backup (10 namespaces, 16 databases) were not located in Docstore or memsearch searches, so their numbers are not used.
- Engram `conv_2eDhMiJt6nFhRbkdjki10` and `conv_1NThjqJ8u8oYTRn1Dok2F` (named in the brief): only `conv_1NThjqJ8u8oYTRn1Dok2F` surfaced (SurrealFS reminder, two-namespace `intake`/`analysis` decision lineage). The other was not opened.

---

## Appendix: every table (rows; `*` = has indexes, HNSW/FTS named above)

Instance `surreal-case` for all. Empty tables shown as `name:0`.

### `analysis` / `brain_system` — 92 tables, 175 rows

schema_migrations:173*, brain_temporal_meta:1, leader_lease:1*


Empty (89): access_policy, admin_baseline, answer_cache, api_key, audit_event, brain_temporal_version, calibration_table, candidate, changefeed_state, collapse_pattern, community_build_state, community_member, community_node, conversation_digest, corroborate_checked, debug_trace, derived_representation, domain_pack, dream_emit, embedding_space_state, entity_external_ref, entity_merge_log, episode, episode_segment, episode_subscription, evidence_access, evidence_asset, evidence_blob_gc, evidence_fragment, evidence_grant, external_identity, external_principal, extraction_pattern, fact_usage, focus_calibration, focus_signal_sample, forgotten_entity, indexer_run, ingest_dead_letter, job_run, knowledge_artifact, knowledge_edge, knowledge_entity, knowledge_fact, knowledge_predicate, lens_suppression, memory_decision, memory_episode, memory_episode_member, memory_file, memory_outcome, memory_outcome_stat, memory_support, merge_lock, mri_snapshot, operator_action, platform_setting, policy_binding, policy_decision, policy_meta, procedural_memory, processing_run, projection, publisher_profile, registry_pack, registry_pack_meta, retrieval_feedback, revoked_subject, scene_dirty_conversation, scope_epoch, semantic_belief, source_agent, source_chunk, source_connection, source_document, source_item, source_oauth_client, source_oauth_grant, source_oauth_state, source_registry, source_trust, source_trust_history, stats_community_total, stats_entity_total, stats_fact_by_status, strategy_memory, tenant_registry, throttle_bucket, tool_observation

### `analysis` / `brain_tenant_propria` — 101 tables, 80,470 rows

geo_point:39,974*, geo_next:19,503*, geo_visit:7,236*, geo_path:6,545*, geo_activity:6,379*, geo_within:652*, schema_migrations:173*, geo_parameter:6, brain_temporal_meta:1, geo_source:1*


Empty (91): access_policy, admin_baseline, answer_cache, api_key, audit_event, brain_temporal_version, calibration_table, candidate, changefeed_state, collapse_pattern, community_build_state, community_member, community_node, conversation_digest, corroborate_checked, debug_trace, derived_representation, domain_pack, dream_emit, embedding_space_state, entity_external_ref, entity_merge_log, episode, episode_segment, episode_subscription, evidence_access, evidence_asset, evidence_blob_gc, evidence_fragment, evidence_grant, external_identity, external_principal, extraction_pattern, fact_usage, focus_calibration, focus_signal_sample, forgotten_entity, geo_exception, indexer_run, ingest_dead_letter, job_run, knowledge_artifact, knowledge_edge, knowledge_entity, knowledge_fact, knowledge_predicate, leader_lease, lens_suppression, memory_decision, memory_episode, memory_episode_member, memory_file, memory_outcome, memory_outcome_stat, memory_support, merge_lock, mri_snapshot, operator_action, platform_setting, policy_binding, policy_decision, policy_meta, procedural_memory, processing_run, projection, publisher_profile, registry_pack, registry_pack_meta, retrieval_feedback, revoked_subject, scene_dirty_conversation, scope_epoch, semantic_belief, source_agent, source_chunk, source_connection, source_document, source_item, source_oauth_client, source_oauth_grant, source_oauth_state, source_registry, source_trust, source_trust_history, stats_community_total, stats_entity_total, stats_fact_by_status, strategy_memory, tenant_registry, throttle_bucket, tool_observation

### `analysis` / `geo` — 9 tables, 80,296 rows

geo_point:39,974*, geo_next:19,503*, geo_visit:7,236*, geo_path:6,545*, geo_activity:6,379*, geo_within:652*, geo_parameter:6, geo_source:1*


Empty (1): geo_exception

### `chatrag_test` / `chat_corpus` — 6 tables, 0 rows

(all empty)


Empty (6): chunk, entity, has_chunk, mentions, session, source

### `consignatio` / `intake` — 53 tables, 779,075 rows

tl_to_20260919:119,303, tl_event_20260919:106,496*, tl_from_file_20260919:106,496, tl_in_20260919:106,496, tl_sent_20260919:106,495, tl_next_20260919:106,325, tl_from_20260918:51,475, tl_event_20260918:21,106*, tl_in_20260918:21,106, tl_sent_20260918:20,971, alias:5,795*, tl_about_20260919:3,569, occurrence:1,105*, stored_at:1,104*, tl_alias_20260919:221*, tl_has_alias_20260919:221, tl_person_20260919:220*, tl_conversation_20260919:171, tl_source_20260919:125*, tl_source_20260918:120, tl_conversation_20260918:80, tl_person_20260918:37, projection_snapshot:9*, store:9*, operation_run:7*, occurrence_has_content:6*, produced_by:5*, content:2*


Empty (25): alternate_representation_of, archive_part, archive_series, atomic_unit, belongs_to_account, confirms_extraction, contains, corroborates, decides_on, export_event, identity_assertion, machine_proposal, member_of, originated_from, part_of_series, possible_extraction_of, proposal_object, proposal_subject, proposed_duplicate_of, proposes_subject_for, representation, represents, review_decision, subject_account, supersedes_decision

### `container_studio` / `workspace` — 11 tables, 175,775 rows

cs_edge:86,928, cs_occurrence:85,616*, cs_finding:1,802*, cs_package:1,312*, cs_container:58, cs_alias:54, cs_meta:3, cs_audit:1, cs_outbox:1


Empty (2): cs_membership_entry, cs_membership_revision

### `court_filing_system` / `documents` — 9 tables, 20 rows

cfs_chunk:5, cfs_document:5*, cfs_version:5*, cfs_task_version:2*, cfs_case:1*, cfs_case_version:1*, cfs_task:1*


Empty (2): cfs_event, cfs_package

### `court_filing_system` / `verification_20261014` — 9 tables, 18 rows

cfs_case_version:5*, cfs_chunk:4, cfs_case:3*, cfs_version:3*, cfs_document:2*, cfs_event:1*


Empty (3): cfs_package, cfs_task, cfs_task_version

### `court_filing_system` / `verification_20261014_v2` — 9 tables, 57 rows

cfs_version:15*, cfs_document:13*, cfs_chunk:12, cfs_case_version:5*, cfs_task_version:4*, cfs_case:3*, cfs_event:2*, cfs_task:2*, cfs_package:1*

### `fct` / `analysis` — 11 tables, 0 rows

(all empty)


Empty (11): ana_projection_generation, authored_by_asserted, before, contains, ctx_content_unit, ctx_entity, ctx_source, ctx_source_version, depends_on, derived_from, has_version

### `fct` / `case` — 46 tables, 533 rows

reference:321*, source:193, factor:12, person:2, toolkit_service:2*, case_status:1, court:1, meta:1


Empty (38): about, child, contradicts_factor, court_event, deadline, draft, drafted_as, entered_at, eval, evaluates, event, evidence_log, evidences, exhibit, filed_in, filing, hearing, library_currency, library_file, library_file_alias, library_proposal, library_revision, library_sync_conflict, library_sync_observation, library_sync_outbox, library_sync_target, library_validation, logs, matches_pattern, memo, message, note, order, record_revision, responds_to, sent_by, sent_to, supports_factor

### `intake` / `context` — 14 tables, 1,329 rows

context_native_chatgpt:1,316*, file:5*, context_container_catalog:1*, context_container_member:1*, context_native_chatgpt_receipt:1, context_package_member:1*, context_source:1, context_source_annotation:1*, context_unit_catalog:1*, context_unit_source_lookup:1*


Empty (4): context_container_entry, context_generation, context_record, context_stream_receipt

### `probata` / `docs` — 33 tables, 76,485 rows

chunk:21,412*, chunk_of:21,412, entity_alias:5,521, asserts:5,201, statement:5,105, about:4,800, entity:3,382*, statement_mentions:3,090, cites:1,745*, document:1,676*, docstore_enrichment:624, decision_log:528*, links_to:516*, docstore_revision_event:233*, docstore_revision:232*, docstore_source_alias:168*, docstore_document:166*, docstore_flag_audit:157*, supersedes:141, docstore_flag:102*, adr:101*, derived_from:95, portal_observation:46, todo:16*, retrieval:8*, docstore_approval:5*, docstore_migration:2, docstore_meta:1


Empty (5): blocks, contradicts, mentions, related_to, supports

### `probata_memory` / `memory` — 5 tables, 80 rows

memory:62*, decision_log:12*, supersedes:6


Empty (2): episode, principal

### `restore_drill_20260912` / `restore_drill_20260912` — 33 tables, 0 rows

(all empty)


Empty (33): alternate_representation_of, archive_part, archive_series, atomic_unit, belongs_to_account, confirms_extraction, contains, content, corroborates, decides_on, export_event, identity_assertion, machine_proposal, member_of, occurrence, occurrence_has_content, operation_run, originated_from, part_of_series, possible_extraction_of, produced_by, projection_snapshot, proposal_object, proposal_subject, proposed_duplicate_of, proposes_subject_for, representation, represents, review_decision, store, stored_at, subject_account, supersedes_decision

### `restore_drill_bridge_20260912` / `restore_drill_bridge_20260912` — 33 tables, 92 rows

occurrence:34*, stored_at:34*, occurrence_has_content:6*, operation_run:4*, produced_by:4*, projection_snapshot:4*, store:4*, content:2*


Empty (25): alternate_representation_of, archive_part, archive_series, atomic_unit, belongs_to_account, confirms_extraction, contains, corroborates, decides_on, export_event, identity_assertion, machine_proposal, member_of, originated_from, part_of_series, possible_extraction_of, proposal_object, proposal_subject, proposed_duplicate_of, proposes_subject_for, representation, represents, review_decision, subject_account, supersedes_decision

### `restore_drill_graph_20260912` / `restore_drill_graph_20260912` — 33 tables, 76 rows

occurrence:31*, stored_at:31*, occurrence_has_content:4*, operation_run:3*, projection_snapshot:3*, store:3*, content:1*


Empty (26): alternate_representation_of, archive_part, archive_series, atomic_unit, belongs_to_account, confirms_extraction, contains, corroborates, decides_on, export_event, identity_assertion, machine_proposal, member_of, originated_from, part_of_series, possible_extraction_of, produced_by, proposal_object, proposal_subject, proposed_duplicate_of, proposes_subject_for, representation, represents, review_decision, subject_account, supersedes_decision

### `restore_drill_ordered_20260912` / `restore_drill_ordered_20260912` — 33 tables, 79 rows

occurrence:31*, stored_at:31*, occurrence_has_content:4*, operation_run:3*, produced_by:3*, projection_snapshot:3*, store:3*, content:1*


Empty (25): alternate_representation_of, archive_part, archive_series, atomic_unit, belongs_to_account, confirms_extraction, contains, corroborates, decides_on, export_event, identity_assertion, machine_proposal, member_of, originated_from, part_of_series, possible_extraction_of, proposal_object, proposal_subject, proposed_duplicate_of, proposes_subject_for, representation, represents, review_decision, subject_account, supersedes_decision

## fct archived for later (Matt, 14:48)

_Byline: Claude Code · Sonnet · 2026-11-09_

Matt, 14:48: FCT was deployed incorrectly; archive it for later. Done as an archive only: the live `fct` namespace, Proffer and all config are untouched, nothing was dropped.

Method: `GET /export` on `surreal-case` (namespace `fct`, each database), streamed through `tee` (sha256) into `rclone rcat` to B2. Nothing was written to the server's disk; no temp script left on the server.

| B2 object | Bytes | sha256 (upload = read-back) |
|---|---|---|
| `b2:salem-data/db_backups/surrealdb/fct-archive-20261109/fct-case.surql` | 11,805,628 | `94e7d9c797b2a3ab329e5b12f2eb8471ebb1aa855db080699b94c86b66654ef7` |
| `b2:salem-data/db_backups/surrealdb/fct-archive-20261109/fct-analysis.surql` | 28,142 | `98d0a4c5d0a41992e093a99af84067a01a348d09450fd1bded5b0c79afa2888a` |

Verified: both objects read back from B2 and the sha256 matches the one computed during upload. `fct-case.surql` has 46 `DEFINE TABLE` and 533 records in its 12 `INSERT` statements (matches the 46 tables / 533 rows counted above). `fct-analysis.surql` has 11 `DEFINE TABLE` and no records (matches 11 tables / 0 rows). Dropping `fct` from the live database is a separate decision Matt has not made.

## fct dropped from live (Matt, 17:50; run 18:15)

_Byline: Claude Code · Sonnet · 2026-11-09_

Matt approved dropping `fct` ("Yes on fct that was implemented wrong"). Archive was already in B2 with verified checksums (section above). Before dropping, `fct.case` was re-counted at 46 tables / 533 rows and `fct.analysis` at 11 tables / 0 rows, matching the archive. `REMOVE NAMESPACE fct;` returned OK on `surreal-case`. `INFO FOR ROOT` afterwards: namespaces 14 before, 13 after; `fct` gone; the other 13 unchanged. No other namespace, service or config touched; Proffer was not stopped or changed (it still has `fct` URL settings and will fail against the missing namespace until repointed).
