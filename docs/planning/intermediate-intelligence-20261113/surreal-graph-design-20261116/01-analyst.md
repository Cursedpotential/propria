# 01 Analyst evidence (stage 1 of 3): analysis graph in SurrealDB 4.0.1

> Byline: Claude Code · Sonnet 5.5 (surreal-analyst) · 2026-11-16. Evidence only, no design. Repo commit ef75f7f81 (clean). Engram NOT written (parent records the run). No DDL, no writes, no live reads run by me.
> Labels: [observed] read in a file or output this session; [documented] stated in a repo doc; [inferred]; [not checked].

## Answer first

1. No live reads were run. The devbox (`devbox-pd3xc78a...`) has `curl`, `surreal` and a working route to 100.91.190.107:8479 (HTTP 200 on /health), but holds NO SurrealDB credential: no `~/.secrets`, and no SURR*/TOKEN env names. Earlier reads (geo_info.sh, sq*.sh) used `/root/.secrets/...` on the ovh-files HOST, not the devbox. Per the constraints I skipped E1 live counts. All counts below are [documented] with source and date, or [not checked].
2. The `platform_bldr_query.py` index could not be pulled via the devbox: it needs the host rclone remote `b2` and the host checkout (`/home/ubuntu/platform-bldr/...`); the devbox rclone lists only `openlist:`. The Unity API answers from the devbox (200) but its table metadata gives no indexed commit. Indexed commit: UNKNOWN. I fell back to bounded `ug`/Glob/Read.
3. The registry dump Matt mentioned (21:29) was NOT found. `main` confirmed it has no path either. Only on-record figure: 2 people, 31 phone aliases [tonight-notes-20261116.md:90, an earlier adviser live read]. Open item for Matt: locate or make a registry export.
4. Contradictions with the brief (details at the end): `analysis/geo` already holds BOTH the old `geo_*` family and the graph (geo2-style) tables (84 tables in one INFO FOR DB), which docs call two databases; `platform_store.surql` is written for 3.3.4, not 4.0.1; the earlier adviser's 15-predicate list does not match `relationship.schema.json`; the "37-family, 432-predicate" vocabulary exists but does not contain most relationship names in RELATIONSHIPS.md.

## E1. Live inventory (surreal-analysis 4.0.1)

Server declaration [observed] `modules/Probata/probata/deploy/surreal-analysis.yaml:1-60`: image `surrealdb/surrealdb:v4.0.1`, surrealkv, host ports 8479, 8471, 8472 (Docstore alias), 8473 (Intake alias) to one container; `SURREAL_GENERATION_ALLOCATION_LIMIT=24`; mem_limit 14g; block cache 4 GiB.

Namespaces/databases (not re-read; [documented] `HANDOFF-20261115.md:151-163`, read 2026-11-15 by an earlier session):
- `propria.platform`: defines `container`/`package`/`conversation`/`turn` and they are EMPTY. Populated, no fixed schema: `context_record` 225, `context_source` 1, `context_generation` 1, `context_unit_catalog` 1, `intermediate_publication` 4, `intermediate_revision` 813 (chatgpt container `ctr_b13dad3e...`). COVERAGE.md:72 adds 153 `source_account`, 214 `source_span`, 61 `draft_work`/`draft_revision` [documented, adviser read 2026-11-16].
- `container_studio.workspace`: 93 containers, 1,618 packages (tables `cs_container`, `cs_package`, `cs_meta`; `2026-11-16-name-key.surql` says 1 working container and 1 adopted package on 2026-11-16, so the 93/1,618 figure covers other record kinds).
- Others (tables/non-empty): `intake.context` 14/10, `consignatio.intake` 53/28, `court_filing_system.documents` 9/7, `probata.docs` 33/28, `probata_memory.memory` 5/3.
- `analysis`: "`geo` and `geo2` (29 of 84 tables copied)" [documented, same line; meaning of "copied" unclear, see E2].
- `brain`: Brain tenant `context` holds zero documents or facts from the chatgpt package; knowledge tables empty; 20 `job_run` rows pending [documented HANDOFF-20261115.md:149]. `brain.brain_tenant_context` not re-read.
- `propria.index`: COVERAGE/HANDOFF mention a 14 GB import (deploy yaml comment) and 447,730 vectors [documented]; table list not read.

`analysis/geo` tables (84, [observed] `geo_info_out.txt` TABLEDEFS lines 26-109, INFO FOR DB at 22:00 2026-11-16, read via host port 8471 by an earlier session). TYPE/SCHEMA, all SCHEMAFULL, PERMISSIONS NONE:
- RELATION (ENFORCED unless noted): `flagged` (in visited|trip|track, out review_flag), `followed_by` (visited->visited), `geo_leg` (geo_visit->geo_visit, no ENFORCED), `geo_next`, `geo_radar_match`, `geo_trip` (geo_location_stats->geo_location_stats), `geo_within`, `grouped_as` (location->semantic_group), `listed_as` (location->place), `lived_at` (person->location), `recorded` (person->export), `resolved_to` (location|track_point->address), `trip` (person->location), `trips_to` (location->location), `visited` (person->location).
- TYPE ANY SCHEMALESS: `geo_radar_stage`, and 13 views (`geo_view_*`, `visits_by_month`), views are `AS SELECT`.
- NORMAL SCHEMAFULL (rest): `accuracy_check, address, export, geo_activity(_d,_t), geo_analysis_result, geo_analysis_run, geo_enrichment_source, geo_event(_t), geo_exception, geo_gap, geo_home_base, geo_location_stats, geo_parameter, geo_path(_d,_t), geo_place, geo_point(_d,_t), geo_radar, geo_radar_cell, geo_radar_copy, geo_radar_dup, geo_radar_key, geo_report_view, geo_review, geo_schema_state, geo_source, geo_visit(_d,_t), location, parse_error, person, place, position, recorded_place, report_def, report_run, report_section, review_flag, route_estimate, rule, semantic_group, track, track_point, track_step, trip_memory, verified_location_assignment, verified_location_change, verified_location_origin, verified_location_state, verified_place, verified_place_revision`.
- Functions: ~290 `fn::*` names listed in the same file (geo_*, canonical_*, location_*, report_*, dd_*, verified_*, build_*).
- Row counts for analysis/geo [documented only, her export, LOG.md 3909-3919 and `2026-11-13-one-geo-database.md`, 2026-11-13]: 20,160 segments; visit 7,236; activity 6,379; path 6,545; point 39,974 (old geo_* family). Graph family: `visited` 7,236; `trip` 6,375 (6,218 vehicle, 111 walking, 8 cycling, 38 unknown); `track` 6,545; `track_point` 39,974; `track_step` 33,429; `trip_memory` 4; `position` 67,196; `followed_by` 6,583; `trips_to` 2,659; `listed_as` 760; `grouped_as` 755; spot label cache 4,317; `review_flag` 3 owner flags; `visits_by_month` 232 rows. No count was taken tonight.
- Live-read gap: no per-table counts for any database tonight; `analysis/geo2` INFO not read; `brain`, `intake`, `propria.index/platform` not read.

## E2. geo vs geo2

- Documented history [documented `docs/plans/2026-11-13-one-geo-database.md`, LOG.md 3914]: `geo` (2026-11-09) = one raw table per record type plus `_d`/`_t` derived tables, loaded by `ops/explode_timeline_duckdb.py` + `load_timeline_surreal.py`; `geo2` (2026-11-10) = graph (person, export, location, visited, trip, track, track_point), built from `geo` by `ops/build_graph.py`. Plan: `geo2` is the survivor, `geo` retired with owner's yes, one export/import to rename (SurrealDB has no rename).
- Code default [observed] `server/geo/__init__.py:80-82`: `PROPRIA_GEO_GRAPH_DATABASE` default `geo2`; reads `geo` for older routes. README.md of the module (2026-11-12) still names both.
- CONTRADICTION [observed]: tonight's INFO FOR DB on database `analysis/geo` (geo_info.sh targets `surreal-db: geo`) lists both families, including `export`, `visited`, `track`, `trip`, `position`, `person`. So the graph tables also exist in `geo`. Whether `geo2` still exists, is identical, or was copied/moved is [not checked]; `HANDOFF-20261115.md:163` "29 of 84 tables copied" and `GAPS.md:78` item 20 "`analysis.geo2` copy (A2) [Matt's call]" are open. Current database for the graph reads: code says geo2; schema evidence says geo holds it too. No ADR resolves it.
- Table DDL [observed] (geo_info_out.txt):
  - `person`: one field `name string`; id `person:katrina_kinzel`. Comment "The subject".
  - `place`: Google Place Details; id = Google place id; fields address, canonical record<geo_place>, empty bool, name, point geometry<point>, primary_type COMPUTED, raw FLEXIBLE, source TYPE `provenance`, types, url.
  - `location`: id = "lat,lng" 4-decimal key text; in-edges visited/trip/lived_at; out-edges resolved_to, listed_as, grouped_as, trips_to (DDL not fetched, comment only).
  - `address`: geocoder answer keyed by the key text sent; nested per provider.
  - `lived_at` (person->location): from, to datetime (to = 9999-12-31 while current), address string, confidence, note, source `provenance`; index (in, from, to). Count not read (comment says six homes).
  - `listed_as` (location->place): Google listed spot as place. `followed_by` (visited->visited): distance_m, gap_s, same_place; UNIQUE index on `in`. `recorded` (person->export): unique (in,out). `visited`: see E11.
- Names that would collide in a shared analysis database (exact match with a likely identity/message/event/place/timeline name):
  - identity: `person` (exists, one field `name`), `recorded` (person->export), `export` (the source-file record, id = sha256).
  - place: `place`, `location`, `address`, `trip`, `track`, `position`, `semantic_group`, `recorded_place`, `verified_place`.
  - event/time: `geo_event` (flat events), `trip_memory`, `position`, `visited`, `followed_by`.
  - review/rule: `review_flag`, `flagged`, `rule`, `geo_review`, `report_run`, `report_def`, `report_section`, `accuracy_check`.
  - Field-level: `place.source` and `lived_at.source` use TYPE `provenance` (a defined type; its definition is [not checked]); so a table named `provenance`-like or a type of that name matters.
  - Also in other stores: Container Studio `package`, `container`, `conversation`, `turn`, `chunk`, `member`, `tag`, `extraction`, `created_work`, `proposal` (propria.platform, E5); phase1 runner defines `review_decision`, `walk`, `walk_checkpoint`; Brain has `candidate`, `source_document`, `source_chunk`, `knowledge_fact/entity/edge`.

## E3. Raw-columns precedent

- ADR-0005 [not located]: `vestigia/docs/adr/` is documented as retired PostgreSQL-era reference (module README); I did not open ADR-0005. Statement from the module's own docs instead [observed]:
  - Owner ruling 2026-11-12 23:32 "No deduping: every source record is in the database"; "Never change her original records; derived values live in `derived{}` or their own tables" (`2026-11-13-one-geo-database.md`).
  - DDL [observed]: `geo_point.raw TYPE none | object FLEXIBLE` + `raw_json_pointer none | string`; migration block `"guaranteed":["raw","raw_json_pointer"]`; `geo_visit.raw TYPE object FLEXIBLE` (required); `visited.raw object FLEXIBLE` comment "The segment as exported"; `visited.derived none|object FLEXIBLE` "Rebuilt by function"; `place.raw`; `geo_source.raw_metadata`, `raw_restored`, `source_locator` all FLEXIBLE with `guaranteed` migration marker; `geo_source.file_names array<string>`, `sha256` UNIQUE index. `parse_error` "A segment the loader could not read; kept whole". `geo_exception` same idea.
  - Gap [documented]: paths had no verbatim JSON in either DB (`one-geo-database.md` problem 5).
  - Pattern: verbatim `raw` FLEXIBLE object on each row + derived values in a separate `derived{}` or `_d` table with the same id key + `source` link to `geo_source`/`export` keyed by sha256 + id arrays led by the export sha256.

## E4. The 31 typed contracts [observed]

Common envelope `AnalyticalRecord` (`intermediate_graph.py:53-66`): item_id, revision_id (both identity), matter_ref, container_ref?, `temporal: TemporalBindings`, `provenance`, review_state (candidate|source_checked|reviewed|rejected), sensitivity (case_sensitive|restricted_analysis), uncertainties, parent_revision_refs, source_role, topics. `RevisionRef` = {item_id, revision_id} is the only reference type; every `*_ref(s)` below is RevisionRef (target type not enforced). `TemporalBindings`: occurrence_time_refs, statement_time_refs, applicability_time_refs (lists of RevisionRef), knowledge_snapshot_ref (required RevisionRef), unresolved[]. `Provenance`: origin, author_ref, source_span_refs, input_revision_refs, run_ref; requires spans or inputs. No datetime fields in the envelope. factual_status exists only on payload `assertion`; sensitivity is on every record.

Extension types (intermediate_graph.py), per type: references / enums:
| Type | Reference fields | State enums |
|---|---|---|
| behavior_observation | account_statement_refs, actor_refs, recipient_refs, context_span_refs, event_candidate_refs, observed_outcome_refs | knowledge_basis |
| behavior_annotation | observation_refs, definition_ref | classification |
| association_candidate | members[{record_ref, role}], temporal_evaluation_ref | relation, motive_status |
| evidence_relation | evidence_ref, target_ref, origin_chain_refs | stance, evaluated_question, independence |
| pattern_hypothesis | definition_ref, episode_refs, evidence_relation_refs, counterexample_refs, coverage_receipt_ref | evaluation |
| conversation_analysis_packet | conversation_ref, context_span_refs, extracted_record_refs, proposed_link_refs, retained_prior_review_refs, processing{input_snapshot_ref, raw_output_ref}, coverage{included/omitted/failed_source_refs} | outcome |
| event_reconciliation | candidate_ref, compared_event_refs, match/conflict_evidence_refs, selected_event_refs, application_decision_ref | proposed_resolution |
| evidence_assessment | proposition_ref, evidence_relation_refs, next_question_refs | assessment |
| issue_analysis | issue_ref, proposition_refs, assessment_refs, adverse_material_refs, gap_refs, legal_research_refs | none |
| investigation_gap | target_refs, custodian_refs, task_ref, closure_evidence_refs | status |
| change_impact | triggering_revision_refs, affected[{target_ref, dependency_path}], disposition_refs | state |

Foundation payload types (`intermediate_payloads.py`; envelope `type` + `payload`), per type: references / time / state:
| Type | Payload references | Time-like payload fields | State |
|---|---|---|---|
| source_account | none (external_locator string, speaker string) | captured_at str? | source_kind, synthetic |
| assertion | none (asserted_by string) | event_time (RecordEffectiveInterval) | stance, knowledge_basis, factual_status |
| recollection | none | event_time | none (knowledge_basis free text; recorded_memory_uncertainty, prompt_context, later_influence) |
| event_candidate | account_refs; participants strings | event_time | resolution_state |
| issue | none | none | none |
| interest | none | none | none |
| lead | none | none | state |
| question | target[] | none | answer_state |
| interpretation | none | none | none |
| theory | support[], contrary[] | none | theory_kind, lifecycle |
| condition | basis[] | evaluated_at str | state |
| assessment | target, basis[] | as_of str | assessment_kind |
| strategy | assessment_refs, authorization_refs, alternatives, condition_expression (tree of ConditionLeaf refs) | none | lifecycle, viability, selection, authorization |
| decision | target | effective_at str | decision_kind, explicitness |
| task | prerequisites, authorization_ref, completion_evidence | none | state |
| draft_work | none | none | none |
| draft_revision | work, parent_draft_revisions, strategy_basis, approval_refs | none | status; content_sha256 |
| review | target | none | review_kind, checks[{result}] |
| report | included_revisions, review_refs | as_of str | none |
| correction | target | none | none |
`RecordEffectiveInterval`: start?, end?, precision (exact|day|month|year|range|unknown), timezone?, basis; strings, not datetimes. `RecordSourceRefsItem` (source RecordRef, locator unicode_codepoint_range start/end, exact_text) is defined but not referenced by any record class (only `source_span_refs` RevisionRefs on Provenance) [observed]. Identity for all 31 = (item_id, revision_id). Count: 11 graph + 20 payload = 31.
Gaps vs Matt's tri-temporal: no `discovered_at`/`recorded_at` field exists in any contract; `knowledge_snapshot_ref` is the only knowledge-time hook; precision enum has no "relative"/"season"/"approximate" (COVERAGE L05 needs relative dates). [observed]

Handoff-original differences: `analysis_contracts.py:23-37` TemporalBindings identical to repo (`intermediate_graph.py:24`); the handoff's `foundation/contracts/models.py` uses `recorded_at/effective_interval` envelope which the repo deliberately did not install (`intermediate_payloads.py:3-7`) [observed]. Predicates in `relationship.schema.json` [observed]: supports, contradicts_candidate, repeats, elaborates, narrows, broadens, competes_with, replaces, forks_from, depends_on, reopens, expresses, assesses, records_decision_about, corrects (15; `link_id`, subject/object RevisionRef, basis[], reason, status proposed|reviewed|rejected, created_at).

## E5. Writers and stores

- `server/analysis/intermediate/store.py` [observed]: namespace/database fixed `propria`/`platform` (line 60). Tables `intermediate_revision`, `intermediate_publication`, `intermediate_review`, all `DEFINE TABLE IF NOT EXISTS ... SCHEMALESS` plus `by_container(container_ref)` index; unique `review_sequence(target_key, sequence)`. ID scheme: `intermediate_revision:<storage_key>` where key = fingerprint({matter_ref, container_ref, ref, role}); publication id = `"intermediate_" + fingerprint(body)`; review id = `"review_" + fingerprint({scope, actor, request_key})`. Immutability: digest compare, THROW on content conflict; reviews append-only with sequence. Stores `body` and `body_json` (verbatim string). Context phase only (`bundle.phase != "context"` raises). Reviews cannot set review_state; factual_status "not_assessed". Counts live: 813/4/0 [documented].
- `modules/engine/surrealsink/` [observed]: two generations. (a) `writes.go:15-19` `conv_thread`, `conv_message`, `conv_extraction_run`, `conv_entity`, `conv_event` into surreal-case (header says 3.2.4; env `SURREAL_CASE_*`), UPSERT by deterministic record id. (b) `context_graph_schema.go`/`approved_graph_schema.go`: `ctx_*` (e.g. `ctx_approved_record`, `ctx_approved_source_version`, edges `ctx_approved_provenance`, `ctx_approved_record_source` RELATION), `ana_projection_generation`, `ana_approved_projection`; all `TYPE NORMAL|RELATION SCHEMAFULL PERMISSIONS NONE`, ids from `type::record(table, $key)`; generated DDL "never overwrites existing definitions". Target propria/platform; live status of ctx_/ana_ tables [not checked]. HANDOFF notes `approvedwalkflow` and `SendToSurrealWorkflow` are walk/send leftovers.
- `ContainerStudio/schema/platform_store.surql` [observed, 265 lines]: header "propria.platform on surreal-case (SurrealDB 3.3.4)", probed on 3.3.4 (so NOT proven on 4.0.1 by this file). Tables: proposal, container, package, member, tag, tagged (RELATION container|package -> tag ENFORCED), membership_revision, membership_entry, command_receipt, extraction, conversation, turn, chunk, created_work, brain_link. Forms used: `REFERENCE ON DELETE REJECT|CASCADE`, `ASSERT $value.exists()`, `VALUE package.owner READONLY`, `COMPUTED <~(turn FIELD conversation)`, FULLTEXT index with analyzer `platform_text` BM25, array record ids ([package, conv_ordinal, message_index]). Per HANDOFF these tables are defined and empty on 4.0.1, so the forms parse there [documented, inference that they were imported].
- `2026-11-16-name-key.surql` [observed]: targets surreal-analysis 4.0.1, ns `container_studio`, db `workspace`, tables `cs_container`, `cs_package`, `cs_meta`; `DEFINE FIELD OVERWRITE ... VALUE IF ... { label.lowercase() }`, UNIQUE index; "NOT RUN BY THIS COMMIT".
- Other `.surql` [observed list from `git ls-files`]: Intake `0001_filesystem_graph.surql`, `alias.surql`; casebible `comm_timeline_mvp/surreal_schema_20260918/19.surql` (tl_* dated tables, SCHEMALESS, ns consignatio db intake); `vector_index/propria_index.surql`; phase1 runner `001_phase1_t0.surql`; Brain migrations 0001-0070+ (98 DEFINE TABLE lines); `docstore-handoff-write-fix`. Names seen: archive_part, atomic_unit, occurrence, representation, projection_snapshot, review_decision, walk, walk_checkpoint, identity_assertion, third_party_message, third_party_conversation, supersedes_decision, tl_person, tl_event, tl_sent.
- Geo loaders: `vestigia/ops/*.py` and `vestigia/db/{surreal,graph}/*.surql` (credential `vestigia_geo` user).

## E6. Messaging source fields

SBV `internal/parser.go:27-100` structs [observed] (this is the plain `ParseSMSBackup` path; `sms_xml_importer.go:875 structMetadata` JSON-marshals these structs, so only these Go fields reach metadata):
- `sms` (15): address, date, type, body, read, thread_id, subject, protocol, toa, sc_toa, service_center, status, sub_id, readable_date, contact_name.
- `mms` (17 + children): address, date, msg_box (as Type), read, thread_id, sub, tr_id, ct_t, rr, read_status, m_id, m_size, m_type, sim_slot, readable_date, contact_name, body; `part` (7): seq, ct, name, chset, cl, text, data; `addr` (3): address, type, charset.
- `call` (8): number, duration, date, type, presentation, subscription_id, readable_date, contact_name.
Dropped (attributes SMS Backup & Restore writes that have no Go field): [inferred from the tool's format, not present in repo docs; the repo has no sample XML read] sms `date_sent`, `locked`, `seen`, `error_code`, `reply_path_present`, `deleted`; mms `date_sent`, `locked`, `seen`, `text_only`, `sub_cs`, `ct_l`, `v`, `pri`, `d_rpt`, `exp`, `resp_st`, `resp_txt`, `retr_st`, `retr_txt`, `st`, `msg_box` is kept but `address` of group MMS is in addrs only; part `cid`, `fn`, `ctt_s`, `ctt_t`, `depth`; call `post_dial_digits`, `features`, `data_usage`, `phone_account_*`, `is_read`, `geocoded_location`. COVERAGE.md:58 also cites `date_sent`, `locked`, `seen`, `error_code` as unlisted. A real-XML attribute census is [not checked] (it is exactly S2's exit test).
- `parseonly.Record` [observed `pkg/parseonly/parseonly.go:195-214`]: Status, StatusReason, Kind, SourcePos, `Raw []byte` (original element bytes kept), OccurredAt *time.Time, Participants, Sender, Recipients, Content, Metadata map, RawLocator, Attachments (children persisted losslessly), AttachmentReferences, AttachmentFailures, CapturedAttachments. "no hash is calculated here".
- `engine/packageprocess/message_record.go:25-100` [observed]: `MessageRecord` fields schema_version, source_format, parser, native_id (= SourcePos), ordinal, kind (message|call|other), status, status_reason, conversation_id, sender, recipients, participants, speaker_role, body *string, occurred_at *time, raw_time, attachments[{ordinal,name,mime,byte_count,sha256,relative_path,version_id,uri,missing}], `native` = whole parseonly.Record JSON. So the full captured record rides in one `native` blob and the rest of the fields are a projection.
- Time/zone [documented `HANDOFF-20261115.md:171`]: no SBV importer records device holder, party or timezone; zoneless times read as UTC; SMS/iMessage/Google Voice/CSV use sender `self`. Routing: iMessage, Google Voice, Google Chat adapters exist but route to `needs_parser`.
- Existing message tables elsewhere: casebible `si_comm_events_20260918` 551,877 rows (retired Superindex PG; dump on B2); Intake `tl_*` tables.

## E7. Identity

- `engine/postgres/case_identity_store.go` [observed]: reads/edits PostgreSQL `registry.person` (joined `registry.entity` on id), `registry.entity_alias` (id uuid, entity_id, normalized, status), `registry.entity_alias_current`, `registry.identity_change` (before/after/who/idempotency_key/recorded_at), `registry.vw_identifier_dismissed`, `registry.matter`, `registry.court_case`, `registry.norm_identifier(raw)`. Every change appends one `identity_change`; alias statuses include `retired`; unassigned identifiers are counted from message events (`grouped ... entity, src, events, first_at, last_at`). `case_identity_placeholders.go` [documented in COVERAGE row K06; file not opened by me beyond name]: placeholder logic exists; Matt 19:41 supersedes it.
- Store location: PostgreSQL = wrong store per owner rule (COVERAGE K05).
- Dump: NOT FOUND. Searched (bounded): `docs/receipts` (Glob `*registry*|*identity*|*dump*`: none), `docs/**` + `modules/Consignatio/casebible/tools` + `modules/Consignatio/docs` with ug for `entity_alias|identity_change` in json/jsonl/csv/sql/dump: only `docs/probata/planning/forensic-db-reconciliation/RECONCILED_SCHEMA.sql`, `migrations/0005_forensic_reconciliation.sql`, `docs/probata/schema/catalog.json` (schema, not data). Related but not it: `casebible/tools/msg_identity_*_20260924*.sql`, `identity_registry_fdw_20261001.sql`, `identity_event_counts_20261001.sql` (queries, not dumps); `docs/receipts/2026-11-09-b0-superindex-backup.md` (si tables only). `main` confirmed no path in LOG.md.
- Counts: 2 people, 31 phone aliases with period and basis [documented, tonight-notes-20261116.md:90, from an earlier adviser live read; counts by person and identifier kind NOT available; emails/accounts: not read].

## E8. The Brain as copy source

- Live: tenant `context` empty for chatgpt package; `brain_tenant_context` not re-read [documented 2026-11-15].
- Declared shapes [observed `inite-brain/src/db/migrations`]:
  - `knowledge_fact` (0001): entityId record<knowledge_entity>, predicate string, object string, objectMeta option<object> FLEXIBLE, confidence float 0..1, validFrom datetime (required, cannot be NONE), validUntil, recordedAt DEFAULT time::now(), retractedAt/Reason/By, supersededBy, `source` object FLEXIBLE, derivedFrom array<record<knowledge_fact>>, status (active|competing|retracted|superseded|compacted), embedding.
  - `knowledge_edge` (0001): RELATION knowledge_entity->knowledge_entity, kind string, weight, `source` object FLEXIBLE, createdAt, invalidatedAt.
  - `candidate` (0049): docId record<source_document>, runId record<indexer_run>, chunkSeq int, kind (entity|fact|relation), `payload` object FLEXIBLE (fact: entityIndex, predicate, object, clause?, indexerId, extractionEntropy?, extractionAgreement?; relation: fromEntityIndex, toEntityIndex, kind, clause?, indexerId; plus provenance {packVersion, executionMode, model}), confidence, status (pending|committed|merged|duplicate|rejected|expired), statusReason, commitRef, createdAt, decidedAt.
  - `source_document`, `source_chunk` (0048). Spans: "exact spans" are carried in candidates held for review (RUNTIME.md:32, `CANDIDATE_HOLD_FOR_REVIEW=1`; only `POST /v1/documents/:id/review` commits). How a span is stored in `payload`/`source`: field names [not checked]; TEMPORAL.md:28 mentions "quote spans".
- Time carrying [documented `propria/TEMPORAL.md:3,34`, `HANDOFF-20261115.md:141,186-191`]: `asOf` = valid time; new `knownAt` selects state learned (replay of the Brain's own write journal, i.e. recorded time, "No actor-discovery clock exists"); the message time is written as `validFrom`; `knowledge_time` stamped at ingest. `discovered_at` is NOT a Brain field; VOCABULARY.md §2 (owner 2026-11-15 14:21) says Matt approves `discovered_at` per file and S2b carries it onto every Brain document and fact (not built).
- So a kept-item copy can carry: payload, confidence, source/objectMeta (FLEXIBLE), validFrom/validUntil, recordedAt, status, candidate chunkSeq/docId/runId, packVersion/model. It cannot carry a native discovered_at from the Brain today.

## E9. Predicate vocabulary

- "37 families, 462 family entries, 432 unique predicates" is [observed] `docs/planning/workbench-rebuild-20261018/references/graph-vocabulary.json` (`graph_families` = 37, unique edge names = 432 by my count; also `GRAPH-FAMILY-COVERAGE.csv`, `references/graph-vocabulary.md`; quoted at `donor-reconciliation-20261029/CHOSEN-SYNAPSE-AUDIT.md:105`). Status in file: `source_defined_vocabulary_not_deployable_ddl`; source document "Complete Custody-Analysis Graph and Agent System Design.md".
- `modules/engine/extraction/model/retained-vocabulary.json` is a DIFFERENT, smaller file: 2 families (Account and proposition graph, 14 edges: asserts, denies, alleges, quotes, reports, describes, attributes_to, spoken_by_asserted, supported_by, conflicted_by, qualified_by, superseded_by, repeats_from, independent_of; Parent-child relationship graph, 18 edges). Also lists `core_record_types` (ctx_*, ana_*, legal_*, handoff_*).
- Match against RELATIONSHIPS.md names, in the 432-predicate set [observed]: describes yes; mentions yes; asserts yes; corrects yes. NOT present: said_by, recollects, participated_in, occurred_before, reported_to, holder_of, supports, repeats, revises, contradicts, same_event_as, evidence_relation. (Family names include Source and lineage, Identity and alias, Timeline, Event, Location-claim, Geospatial-observation, Dependency and invalidation, Review and audit graphs.) So the vocabulary does not cover most of the relationship names; `relationship.schema.json` has its own 15 predicates (E4).

## E10. Real volumes (numbers with source and date)

- Geo (Katrina Kinzel's one export "K- Timeline.json", 2017-09-20 to 2024-08-05, 13 MB): see E1 counts [documented 2026-11-13]. Matt's own export (55 MB) is not loaded; "No GPS of Matt's own found in SurrealDB" [documented COVERAGE.md:365, 2026-11-16].
- AI chats: chatgpt package: 4 conversations, 217 messages (roles assistant 99, system 23, user 73, tool 22), 225 canonical records, 153 text turns [observed `LIVE-READBACK-20261114.md:16`, 2026-11-14]. Other AI-chat volumes: [not checked].
- Messages per device, thread counts, call records per device: NOT FOUND in any receipt I could search. Related figures: 23,709 "potentially affected messages" for a re-filing dry run (reported correction scope, not a device count) [documented `PROPRIA-60-DAY-HISTORY-2026-10-30.md:782`; Matt's 21:?? note calls it the Katrina-device audit, 2026-10-03; not verified as a per-device count]; retired Superindex normalized messages ~887k rows across 9 tables, incl. `si_comm_events_20260918` 551,877 [documented `2026-11-10-b2-folder-inventory.md:9`, dump 2026-11-09]; 447,730 text vectors and 28,733 image vectors (same row). HTML thread example: 219 messages in one thread [documented `2026-11-15-mvp-wave1-D2.md:101`]. The catalog (Unity `casevault.index.files`) was not queried (no access from here); a per-device message census is not on record.

## E11. Temporal representations in use

- Geo [observed DDL]: `geo_point.time_utc datetime`; `geo_visit.start_utc/end_utc datetime` + `start_offset_min/end_offset_min none|int`; `visited.start/end datetime` + offsets, COMPUTED `start_et`/`end_et` via `fn::et`, `date`, `hour`, `weekday` (Eastern display derived by function); `geo_event` stores `start_et` as string, `date_local` string, `start_utc` datetime; `lived_at.from/to datetime` with `to = 9999-12-31` sentinel; `geo_source.first_start/last_end/loaded_at DEFAULT time::now()`; `review_flag.raised_at DEFAULT time::now()`; `export` carries `format`, `person`, optional `device` (E in the plan). No `discovered_at`. UTC + offset minutes + derived Eastern.
- Messages: SMS `date` is a source string; MessageRecord has `occurred_at *time.Time` and `raw_time` string; zoneless read as UTC; no device time zone, no discovered_at [documented/observed above].
- Contracts: TemporalBindings is ref-only (E4); `RecordEffectiveInterval` strings with precision `exact|day|month|year|range|unknown` and `timezone`; `captured_at`, `evaluated_at`, `as_of`, `effective_at` strings. No relative/approximate representation beyond `precision`/`unresolved[]`; no field for original words except `exact_text` on the unused source-ref class.
- Brain: validFrom/validUntil/recordedAt/knownAt (E8). VOCABULARY.md §2: three clocks `occurred_at`, `discovered_at`, `recorded_at`; hindsight = query filter `discovered_at <= horizon`; HANDOFF notes six forms of "hindsight" and three precision vocabularies (not enumerated by me).

## Coverage, unrun reads, not checked

- Read: COVERAGE.md top, §2a/§8/§12, steps, DRIFT, open questions; HANDOFF-20261115 lines 140-199; the earlier adviser file `adviser-graph-design-20261116.md` (its proposed DDL is a proposal, not evidence); geo_info_out.txt in full; one-geo-database plan; intermediate_graph.py, intermediate_payloads.py, store.py in full; platform_store.surql and name-key.surql (parts); SBV parser structs, parseonly Record, message_record.go; Brain 0001/0049 DDL; retained and graph vocabularies; relationship.schema.json; analysis_contracts.py lines 15-40.
- Not read: `foundation/contracts/models.py` (handoff), `Graph_Semantics.md` beyond one line, `Intermediate_Record_Model.md`, `Implementation_Checklist.md`, ADR-0005, `case_identity_placeholders.go` body, `sms_xml_importer.go` beyond `structMetadata`, `analysis/geo` per-table DDL beyond the 12 tables in geo_info_out, `provenance` type definition, the Brain live INFO, `propria.index`/`brain` tables, `intake` namespace, unity `casevault.index.files`.
- Live reads run: NONE against SurrealDB. Devbox probes only (no data): `which curl surreal python3 uv`, env-name grep, `ls`, `curl /health` (HTTP 200) and `curl` GET of Unity `.../tables/platform_bldr.code.runs` (metadata). No INFO/SELECT statements were sent by me. Statements an authorized run would need once a devbox credential exists: `INFO FOR NS;` and `INFO FOR DB;` per db, then `SELECT count() FROM <t> GROUP ALL;` for each table of interest (person, export, visited, trip, track, track_point, position, geo_visit, geo_point, review_flag, lived_at, plus any `geo2` equivalents).
- Needs a decision to unblock: a read-only SurrealDB credential reachable inside the devbox (or Matt's go-ahead to pass the host credential through), the registry dump location, and the real-XML attribute census for E6.

## Contradictions with the brief

1. Brief says `analysis` databases are geo, geo2, main. [observed] Tonight's INFO on `analysis/geo` shows the graph tables inside `geo` itself; code default reads graph from `geo2`. Exact relation of the two unresolved. Database `main` under `analysis`: no mention found anywhere in the repo or HANDOFF (HANDOFF lists only geo and geo2); [not checked live].
2. Brief says `platform_store.surql` is "already imported into 4.0.1". [observed] file header says 3.3.4 and `container`/`package`/`conversation`/`turn` are empty in `propria.platform` on 4.0.1 per HANDOFF; no receipt in this evidence shows the file was applied to 4.0.1.
3. Brief says the 31 contracts include `review_state`/`factual_status` per contract. [observed] `review_state` and `sensitivity` are on every record; `factual_status` appears only on `assertion` (payload) and the `assessment` enum on evidence_assessment.
4. The earlier adviser's relation list (`revises`, one table per predicate) does not match `relationship.schema.json` [observed]: schema has `supports` and no `revises`. Its `_d` naming and `person.full_name` addition would also change the live `person` table (one field `name`).
5. Brain `discovered_at`: brief implies the Brain carries it; [observed] it does not (E8).
6. `retained-vocabulary.json` (2 families) is not the "37-family, 432-predicate" vocabulary; that is `graph-vocabulary.json`/csv under `workbench-rebuild-20261018/references`.
7. Brief says attributes "currently captured vs dropped" from `sms_xml_importer.go` `structMetadata`; the mechanism is JSON marshal of Go structs, so capture = struct fields; the dropped list is inferred from the file format, not observed.

## Handoff

- STATUS: PARTIAL (repo/doc evidence complete for E4-E6, E8-E9, E11; E1 live counts, E7 dump counts, E10 per-device volumes not obtained).
- Next role: surreal-graph-adviser with this file; carry forward as constraints: existing `geo` names (E2), contract identity = (item_id, revision_id) and no discovered_at (E4), relationship.schema.json 15 predicates (E4), Brain has no discovered_at (E8), raw/derived precedent (E3).
- UNRESOLVED: live INFO/counts (credential missing in devbox); registry dump location (Matt); geo vs geo2 status; `provenance` type definition; per-device message/thread/call volumes (Unity catalog read needed); real SMS XML attribute census.
- Analyzed only. Implemented, tested, committed, deployed: none.
