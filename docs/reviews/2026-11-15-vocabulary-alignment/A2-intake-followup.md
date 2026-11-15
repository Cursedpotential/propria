_Byline: Claude Code · Sonnet · 2026-11-15 (slice A follow-up, read-only)_

# A2: intake follow-up of the five NOT CHECKED items in A-intake.md

Paths relative to `E:/AI_Workspace/Projects/Propria/`. `CS` = `modules/Consignatio/ContainerStudio/src/propria_containerkit`. `ENG` = `modules/Probata/probata/modules/engine`. `SBV` = `modules/Probata/probata/modules/forks/sbv`. Static reads for items 1-3; live read-only SurrealQL for items 4-5.

## Brief checks (where the brief and reality differ)

| Brief said | Found |
|---|---|
| SurrealDB `surreal-case`/`surreal-analysis` on ovh-files ports 8471-8473 | `~/.secrets/surreal-case-admin.env` header: "2026-11-13: surreal-case moved to surreal-analysis (SurrealDB 4.0.1); same URL". Live: `GET http://100.91.190.107:8479/version` returns `surrealdb-4.0.1`. I connected on 8479 only. 8471-8473 not probed (blocked: not needed; the 2026-11-09 layout receipt `docs/receipts/2026-11-09-surrealdb-layout.md` describes the older 3.3.4 single instance on those ports). |
| `propria` has databases `platform`, `index` | Confirmed, plus an empty `main`. |
| `brain` has `brain_system`, `brain_tenant_context` | Confirmed, plus empty `main`. |
| `analysis` (geo) | `analysis` has `geo` AND a second database `geo2` (36 tables, a subset of `geo`'s). Not in the brief. |
| `container`, `package`, `conversation` tables hold chatgpt container | They exist (schemafull) but are EMPTY in `propria.platform`. See item 5. |

Access: the service root login `root_analysis` from `~/.secrets/surreal-analysis.env` (parsed with a regex, never sourced, no value printed). Queries run: `INFO FOR ROOT`, `INFO FOR NS`, `INFO FOR DB`, `INFO FOR TABLE`, `SELECT count() ... GROUP ALL`, `SELECT ... LIMIT 1`, `GROUP BY` counts. No writes, no DDL. Network client call from the workstation only.

## 1. ADR-0101 amendment of 2026-11-04 (Container Studio)

Source: `docs/decisions/2026-10-30-adr-0101-containers-packages-conversations.md`, heading "Amendment (owner, 2026-11-04): Container Studio" at line 142, three bullets, the last bullet ends the file. `docs/OWNER-RULES.md`: `grep -n -iE "amend|2026-11-04|device holder|holder"` returned only line 76 (SurrealDB layout) and 77 (Unity), neither about holders. Engram search not run (not needed: the repo text is the amendment in full; the plan of record is `docs/planning/container-studio-20261104/PLAN.html`, not read).

| Amendment bullet | What it changes | Effect on package metadata / device holder / parties / naming |
|---|---|---|
| Section 1 | A container is the whole logical group of one export as it arrived (archives, extracted trees, sibling representations). A package may be files, ZIP entries or a record range inside a shared JSON (one Snapchat counterpart in `chat_history.json`). Scattered pieces are reassembled and moved into one Case Vault folder. | Package granularity only. Says nothing about holder, parties or naming. |
| Section 4 | Manifests live in the container's `.propria/` folder: `container.yaml`, `manifest.json`, `inventory.parquet`, `verification.json`, `transfer-receipt.json`, `packages/<id>/`. Replaces `<name>.propria.json`. | Resolves A-intake finding A2: the code layout `.propria/` is the amendment, not a mismatch. Still defines no per-package metadata fields. |
| Section 5 placement | `casevault/containers/<type>/<subtype>/<container folder>/` with `compressed/`, `uncompressed/`, `.propria/`; `SourceCorpus/` renamed `containers/`. | Storage layout only. |

Not changed by the amendment: sections 7-9 (parties, explicit naming, device handling, ADR lines 65-101). Package device holder, device id, platform, source party, acquisition, timezone (section 8/9) remain required and are still not recorded by Container Studio (A-intake finding A1 stands). Naming bans ("me", "them", "other", "receiver", `unresolved: <raw id>`) are unchanged. No later amendment found in the ADR file (it has exactly three amendment/addendum headings: 2026-10-30 addendum, 2026-10-31, 2026-11-04).

## 2. SBV fork importers (`SBV/internal/`)

Format ids: SBV uses hyphenated ids (`SBV/internal/importer.go:28-41`); the platform facade `SBV/pkg/parseonly/parseonly.go:26-62` maps them to snake_case (`formatMappings`, line 46). ChatGPT is mapped from the literal `"chatgpt-official-json"` (`chatgptJSONFormat`, `chatgpt_json_importer.go:22`).

| Importer (file) | Platform format id | Sender | Recipients | Direction | Thread | Timestamp | Timezone | Device | Holder / party / named persons / `self` |
|---|---|---|---|---|---|---|---|---|---|
| SMS/MMS + calls XML (`sms_xml_importer.go:834-870`) | `smsbackuprestore_xml` (calls handled by the same adapter, aliases in `ENG/adapters/sbv/sbv.go:116-120`) | address, or `self` when Type 2/4/5/6 | addresses, or `self` role `to` when Type 1 | numeric `Type` (1 recv, 2 sent, ...) in Message model | `ThreadID`, `Addresses[]` | one `Date` (`OccurredAt`) | none | `SubID`, `SimSlot`, `SubscriptionID` only | `self`; no holder, no party. Calls set no sender or recipients. |
| ChatGPT official JSON (`chatgpt_json_importer.go:170-200`) | `chatgpt_official_json` | none set; `Participants=[author role]` | none | none (role in metadata) | `conversation_id`, `conversation_title` in metadata | `unixFloatTime(create_time)`, else conversation create time | none | none | raw role (user/assistant), no names. |
| Facebook Messenger JSON (`facebook_json_importer.go:585-605`) | `facebook_messenger_json` | `senderDisplay` (display name) | all other participants (role `to`, or `group` when more than one) | none | participants of the thread file | `timestamp_ms` | none (epoch ms) | none | display names, no holder, no `self`. Recipients are "everyone else", a guess for groups. |
| Facebook Messenger HTML (`messaging_html_importers.go:36-`) | `facebook_messenger_html` | not read in detail (not checked) | not checked | not checked | not checked | `parseMessagingTime` of the page text | none (see below) | none | not checked |
| iMessage HTML (`messaging_html_importers.go:19, 206-221`) | `imessage_html` | `self` when outbound, else the label | `self` role `to` when inbound | metadata `direction` inbound/outbound inferred from owner-role label | none | `parseMessagingTime(timestamp)` | none | none | `self`; `ownerRole` label decides outbound. |
| iMessage TXT / transcript (`messaging_txt_importers.go:24, 43, 130-166`) | `imessage_txt`, `messages_transcript` | `self` when outbound | `self` role `to` when inbound | metadata `direction`, `platform`, `format:"txt"` | none | `parseMessagingTime` | none | none | `self`; `ownerRole`. |
| Google Voice HTML (`google_voice_html_importer.go:81-102`) | `google_voice_html` | `self` when outbound, contact when inbound | `self` role `to` when inbound | metadata `direction` from regex incoming/outgoing/received/placed/sent | none | `parseMessagingTime` | none | none | `self`; `Participants = contact, tel`. |
| Google Chat JSON (`google_chat_importer.go:205-228`) | `google_chat_json` | creator email, else creator name | none | none | none (comment: `bundle_context: unresolved_missing_group_info`) | `created_date`/`create_time`/`timestamp` | none | none | no `self`; emails and names raw. |
| Generic messaging CSV (`messaging_csv_importer.go:188-257`) | `csv` | `self` when outbound or label "me"/"you" | `self` role `to` when inbound | metadata `direction` | none | not checked | none | none | `self`; rewrites "me"/"you" to `self`. |
| NDJSON (`ndjson_importer.go:24, 163-165`) | `ndjson` | variable `sender` | `recipients` | not checked | not checked | not checked | not checked | not checked | not checked beyond the struct fill |
| Email EML / MBOX (`email_importers.go:215-262`) | `email_eml`, `email_mbox` | header-derived (`emailParties`) | header-derived | none | none | RFC5322 `Date` (keeps zone offset via `mail.ParseDate`) | only the header offset | none | named by headers; no holder. |

Cross-cutting facts:

- `parseMessagingTime` (`SBV/internal/messaging_importer_helpers.go:25-51`): integer strings go through `unixImportTime`; text layouts go through `time.Parse` with no location, so a zoneless text time is taken as UTC, then `.UTC()`. No device timezone is read anywhere in the importers (`grep -iE "timezone|LoadLocation|America/"` over the listed files returned nothing). Contrast: the DuckDB template for Facebook HTML hard-codes `America/Detroit` (A-intake section 5).
- Device holder/party: no importer sets one. `self` is the neutral stand-in in SMS, iMessage, Google Voice and CSV; `SourceRecord` comment says self markers wait for "source principal resolution" (A-intake section 6). No named persons are produced except display names/emails taken verbatim from the source.
- Engine wiring: adapters for 11 formats are built by `NewAll` (`ENG/adapters/sbv/sbv.go:98-103`: SMS XML, NDJSON, CSV, transcript, iMessage TXT, iMessage HTML, Facebook HTML, Google Voice, Google Chat, Facebook JSON, ChatGPT JSON) and registered in `ENG/profferworker/worker.go:764` and `ENG/cmd/parser-activity-runtime/main.go:109`. Email is excluded (`sbv.go` comment: importer exposes only streamed hashes). Route table (`ENG/packageprocess/routes.go`): only `smsbackuprestore_xml` and `callsbackuprestore_xml` route to `RouteSBV`; `imessage_html`, `imessage_txt`, `google_voice_html`, `google_chat_json` are `RouteNeedsParser` with the note "SBV has an importer, but no streaming Activity exists for it yet" (lines 106-109), `facebook_messenger_json/html`, `messages_transcript`, `csv`, `ndjson`, `chatgpt_official_json` route to DuckDB templates. So the SBV adapters for those formats exist and are registered but the package route does not select them (whether another entry point such as `parser-activity-runtime` calls them directly: not checked).
- The facade's `Formats()` (`parseonly.go`, 13 constants lines 26-40) vs the route table: SBV has no `callsbackuprestore_xml` constant, the route table does; ChatGPT, Facebook, transcript exist in both vocabularies with identical snake_case ids (no mismatch for these).

## 3. Container Studio providers and grouping

Provider manifests: `CS/providers/<name>/plugin.json` (contract `CS/plugin_sdk.py`, `API_VERSION '1.0'`, builtin aliases `phone`, `facebook`, `unknown`).

| Provider | package_kinds | source_indexes | record_strategy | Detector |
|---|---|---|---|---|
| `sms_backup` | human_conversation, call_log | `sms-*.xml <smses>`, `calls-*.xml <calls>` | one_package_per_number_or_group_with_record_pointers_into_shared_backups | `detectors/sms_backup.py` |
| `generic_phone_messages` | human_conversation | ZIP/index.html, TXT/Attachment(s) | whole_number_stem_file_group | `detectors/phone.py` |
| `facebook_meta` | human_conversation | message_N.json, message_N.html | message_thread_segments_and_attachments | `detectors/facebook.py` |
| `snapchat` | human_conversation, snap_activity, media_collection | index.html, html/chat_history.html, html/snap_history.html, memories/memories.html | username_keyed_shared_json_with_record_pointers | `detectors/snapchat.py` |
| `google_takeout` | service_collection | archive_browser.html | whole_export_across_multipart_zip | `detectors/takeout.py` |
| `ai_chat` | ai_conversation | conversations.json | one_context_only_package_per_shared_export_with_one_record_pointer_entry_per_conversation | `detectors/ai_chat.py` |
| `generic_unknown` | none | none | never_classify_without_review | `detectors/unknown.py` |

Grouping (`CS/grouping.py`, 238 lines): provider names accepted by `group_containers` (line 110): `auto, phone, google_takeout, snapchat, facebook, ai_chat, sms_backup, generic`. `infer_provider` (line 91) order: phone stem, sms_backup, google_takeout, snapchat, facebook, else `generic`. `provider_for_root` (line 76) names facebook, snapchat, takeout from the root folder name (folder names, which AGENTS.md says never decide what counts, though here they only select a provider). `CS/sms_sets.py` (229 lines): one container per person across all backups; owner found from the FROM address of a sent MMS in the file head (16 MiB), mapped via `providers/sms_backup/people.json` (Matt Salem: three numbers; Katrina Kinzel: one number); unknown numbers become `Owner +1...`, undetermined go to the staging container "Owner not determined" (`sms_sets.py:1-24`). This is the only place a person is attached to a device, and it is a container-level grouping, not a package field. `CS/takeout_sets.py` (127 lines): multipart Takeout series (not read further).

Vocabulary alignment with the Go engine:

| Concept | Container Studio | Go engine | Aligned? |
|---|---|---|---|
| Format ids | AI chat only: `chatgpt_native_json`, `claude_conversations_json`, `gemini_*`, `perplexity_gdpr_json`, `ai_generic_json`, `ai_markdown_transcript` (A-intake section 4); messaging packages carry no format id | `smsbackuprestore_xml`, `facebook_messenger_json/html`, `chatgpt_official_json`, `claude_ai_export_json`, `imessage_*`, `google_*` (`ENG/packageprocess/routes.go`, `parseonly.go:26-40`) | No. Names differ for AI chats; messaging packages have no field to carry the Go id. |
| Package kinds | human_conversation, call_log, ai_conversation, snap_activity, media_collection, service_collection | source kinds: human_messaging, ai_conversation, image, document (`routes.go` `sourceKinds`) | Partly: `ai_conversation` is the same word; `human_conversation` vs `human_messaging` differ; `call_log` has no Go kind (calls map to human_messaging); `snap_activity`, `media_collection`, `service_collection` have no Go counterpart. |
| Providers vs formats | provider = export family (Snapchat, Takeout, phone-number groups) | format = bytes detected | Different axes; no mapping table found in `CS/` or `ENG/packageprocess` (searched `grouping.py`, `plugin_sdk.py`, `routes.go` only). |
| Snapchat, Takeout | detected by CS | no Go format | Go has no route (A-intake A7). |

## 4. Live canonical store schemas (surreal-analysis 4.0.1, `100.91.190.107:8479`)

Root level: namespaces `analysis, brain, consignatio, container_studio, court_filing_system, intake, main, probata, probata_memory, propria` (`INFO FOR ROOT`). `fct` namespace is gone (consistent with `docs/OWNER-RULES.md` line 76). Row counts are from `SELECT count() ... GROUP ALL`, taken 2026-11-15.

### 4a. `propria` namespace

| Database | Tables | Notes |
|---|---|---|
| `index` | `chunk` 447,730; `chunk_file` 479,886; `chunk_text` 0 | `chunk` fields: `embedding`, `locators`, `model`. `chunk_file` fields: `candidates, catalog_original_location, catalog_version, chunk, file_id, locator_path, mapped_at, match, sha1`. Search vectors and locators only, as OWNER-RULES says. |
| `platform` | 38 tables (below) | |
| `main` | 0 | empty |

`propria.platform` tables with data: `agent_chat_session` 7, `context_generation` 1, `context_record` 225, `context_source` 1, `context_unit_catalog` 1, `intermediate_publication` 4, `intermediate_revision` 813, plus 8 `overleaf_probe_20261114_*` tables with 1-2 rows each (test/probe tables; their own names say probe). Empty (0 rows): `brain_link, chunk, command_receipt, container, context_container_catalog, context_container_entry, context_container_member, context_package_member, context_source_annotation, context_stream_receipt, context_unit_source_lookup, conversation, created_work, extraction, intermediate_review, member, membership_entry, membership_revision, package, proposal, tag, tagged, turn`.

Schema vocabulary (`INFO FOR TABLE`), the two groups are different designs coexisting:

| Group | Tables | Typing | Key fields |
|---|---|---|---|
| Container Studio model (schemafull, empty) | `container`, `package`, `membership_entry`, `conversation`, `turn` | fields defined | `container`: `approved_at/by/fingerprint, from_candidate, label, membership_revision, packages, proposal, provider, schema_version, where_it_is{bucket,prefix,volume}`. `package`: `accepted_revision, adopted_from, brain_processed_at, candidate_fingerprint, detector, extract_scope, first_at, last_at, group_key, identity, kind, member_count, members[*]{file{bucket,key,sha1,size,unity_file,version_id},metadata,ordinal,path,record_pointer,role,uri}, owner, package_revision, processing_generation, representation, stats`. `conversation`: `brain_processed_at, container, conversation_id, native_pointer, package, source, source_sha256, started_at, title, turn_count, turns`. `turn`: `at, attachments, container, content, conversation, message_index, native_json_pointer, package, role`. `membership_entry`: `association_id, decision, decision_json, package, required, revision, role, source`. |
| Context pipeline (schemaless, populated) | `context_*`, `intermediate_*` | only `context_record` has fields `generation_key, ordinal` defined | See item 5 for shapes. |

Vocabulary observations: `package.identity` is still a free object (same as A-intake A1); there is no field for device holder, device id, source party, acquisition, or timezone on `package`. `package.kind` and `conversation.turns`/`turn.role` mirror the Container Studio models. Context pipeline uses `unit_id` (`pkg_...`), `matter_id`, `scope`, `attribution`, `source_kind` and `native.fields.source_role`, i.e. the Go-side vocabulary.

### 4b. `brain` namespace

| Database | Tables | Functions | Populated tables (rows) |
|---|---|---|---|
| `brain_system` | 92 | 15 | `api_key` 1, `brain_temporal_meta` 1, `leader_lease` 1, `schema_migrations` 174, `stats_community_total` 1, `stats_entity_total` 1, `tenant_registry` 1 (`companyId: context`, status `active`, created 2026-11-11, last seen 2026-11-12), `throttle_bucket` 2 |
| `brain_tenant_context` | same 92-table schema | 15 | `brain_temporal_meta` 1, `domain_pack` 7, `extraction_pattern` 49, `forgotten_entity` 9, `job_run` 20 (all `pending`), `knowledge_predicate` 375, `operator_action` 46, `schema_migrations` 174, `stats_community_total` 1, `stats_entity_total` 1 |
| `main` | 0 | 0 | empty |

Brain knowledge vocabulary (tables, all empty): `knowledge_entity, knowledge_fact, knowledge_edge, knowledge_artifact, knowledge_predicate (375 seeded), semantic_belief, episode, episode_segment, source_document, source_chunk, source_item, source_agent, source_connection, source_trust, evidence_asset, evidence_fragment, processing_run, projection, conversation_digest, memory_*`. No device-holder or party table; `external_identity`, `external_principal`, `entity_external_ref`, `publisher_profile` exist (empty) and are the nearest to named parties.

### 4c. `analysis` namespace

| Database | Tables | Notes |
|---|---|---|
| `geo` | 84 | `geo_point` 39,974; `geo_event` 21,983; `geo_visit` 7,236; `geo_path` 6,545; `geo_trip` 2,429; `address` 8,843; `position` 67,196; `track` 6,545; `track_point` 39,974; `person` 1; `rule` 30; `report_def` 31; `semantic_group` 6; `verified_*` 5 tables; `location` 4,317; `place` 643; many `geo_*_d` / `_t` / `_view_*` derived tables |
| `geo2` | 36 | 29 of the same table names with identical counts (e.g. `address` 8,843, `position` 67,196, `trip` 6,375); a second copy |
| `main` | 0 | empty |

Not covered (outside the brief): `intake`, `consignatio`, `container_studio`, `court_filing_system`, `probata` (docs), `probata_memory` namespaces were not opened beyond `INFO FOR ROOT`.

## 5. Live spot-check: `chatgpt` container `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`

Queries: per table `SELECT count() AS n FROM <t> WHERE string::contains(<string>$this,'ctr_b13dad3e16caf1f2af7e7d6d6632b8f1') GROUP ALL;` in `propria.platform`, plus `GROUP BY` counts for shapes. Matter id on every row: `01a0f751-e07b-75cc-9ad5-63ad9449a8ba`; scope `intake-probata-rebuild-20261029`.

| Table (propria.platform) | Rows mentioning the container | Total rows | What it holds |
|---|---|---|---|
| `container`, `package`, `membership_entry`, `membership_revision`, `conversation`, `turn`, `context_container_*`, `context_package_member`, `created_work`, `extraction` | 0 | 0 | The Container Studio model tables exist and are empty: the container is NOT represented as a `container` or `package` row, and no `conversation`/`turn` rows exist. |
| `context_source` | 1 | 1 | `attribution: owner_ai`, `source_kind: ai_conversation`, `metadata.role: container_source`, `metadata.path: chatgpt/_TO_SORT/export_2025-12-20_hash.zip`, `archive_member: conversations.json` (1,186,606 bytes processed, 495,086 source bytes), `source_ref: b2://salem-data/vault/propria-containers/ctr_b13dad3e.../...`, `unit_id: pkg_b0acbecdf0d6dcf6ec5f3edd`, `provider_version_id` of a B2 version |
| `context_generation` | 1 | 1 | `parser_id: duckdb_structured_elt` v2.0.0, `template: chatgpt_json_array`, `record_count: 225`, `input_array_values: 4`, `destination: hosted_surreal`, `disk_staging: False`, `all_native_columns_preserved: True`, duckdb 2.0.0 |
| `context_record` | 0 by container id; 225 by `unit_id = pkg_b0acbecdf0d6dcf6ec5f3edd` | 225 | Canonical records: `payload.kind` `duckdb.message` 217 (role assistant 99, user 73, system 23, tool 22) and `duckdb.object` 8. Native fields: `body, conversation_id, message_id, record_kind, source_created_at, source_role`. `payload.occurred_at` is ISO UTC converted from `raw_time` (epoch seconds, e.g. 1766104415.396467). No sender/recipient, direction, party, holder or timezone fields. |
| `context_unit_catalog` | 1 | 1 | `account/category/device/medium: unknown`, `platform: mixed`, `source_kind: ai_conversation`, `date_start 2025-12-08`, `date_end 2025-12-19`, `revision 3`, `missing_metadata: [package_membership, platform, source_dates]` (the catalog itself says it lacks platform, package membership and source dates). |
| `intermediate_publication` | 4 | 4 | `intent: source_extraction`, `phase: context`, `contract: 0.2-proposed`, record counts 16, 17, 149, 97 (sum 279), `evidence_promoted: False`, `factual_status: not_assessed`, `membership_revision: 5`, coverage `captured_input_set`. |
| `intermediate_revision` | 813 | 813 | By `body.kind`: `source_span` 214, `native_source_time` 153, `source_turn` 153, `conversation` 4, `knowledge_snapshot` 4, `processing_run` 4, `actor` 1, `processing_generation` 1, no kind 279. `native_source_time` retains `raw_time` as `retained_native_value`. |
| `agent_chat_session` | 0 | 7 | Unrelated workspace chat sessions. |

Brain tenant `context` (`brain.brain_tenant_context`): no document or fact from this container. Counts: `source_document` 0, `source_chunk` 0, `source_item` 0, `knowledge_fact` 0, `knowledge_entity` 0, `knowledge_edge` 0, `knowledge_artifact` 0, `episode` 0, `memory_file` 0, `processing_run` 0. `job_run` has 20 rows, all `pending` (not checked whether they reference this container: the per-row content was not read). `brain_system.tenant_registry` has the single tenant `context`. Brain-side processing has not produced anything.

Net state: context-stage canonical data exists (225 records, 4 publications), derived intermediates exist, the Container Studio model tables hold nothing, and Brain holds nothing.

## What this changes in A-intake.md's findings

| A-intake finding | Update |
|---|---|
| A2 (manifest naming differs from ADR) | Closed: amendment 2026-11-04 section 4 supersedes `<name>.propria.json` with `.propria/`. |
| A1 (no ADR section 8/9 metadata on packages) | Stands. Amendment does not touch sections 7-9; the live `package` schema still has only free-form `identity`. |
| A8 (format names differ, no mapping) | Stands; no mapping table found in the provider/grouping code. SBV and Go engine formats DO agree (the facade maps SBV hyphen ids to the same snake_case ids as the route table). |
| A5 (needs_parser for formats SBV recognizes) | Refined: SBV adapters for iMessage HTML/TXT, Google Voice, Google Chat are built and registered (`NewAll`); only the package route still sends them to `needs_parser`. |
| Surreal conv_* schema stale (section 7) | Confirmed from live: the platform uses `conversation`/`turn` (empty) plus schemaless `context_*`; no `conv_*` tables on `propria.platform`. |
| Time labels | SBV importers produce one occurrence time and never a device timezone; live `context_record` has `occurred_at` UTC plus retained raw epoch in `intermediate_revision(native_source_time)`; no "known" or "recorded" time per record. |

## Not checked / blocked

- Engram search for the amendment: not run (repo text is complete).
- `docs/planning/container-studio-20261104/PLAN.html`: not read.
- SBV Facebook HTML, NDJSON and CSV time/sender details beyond the lines cited.
- Whether `parser-activity-runtime` routes SBV formats other than SMS without `packageprocess/routes.go`.
- Ports 8471-8473: not probed (instance addressed on 8479 per the 2026-11-13 secrets header).
- Contents of Brain `job_run` rows; other Surreal namespaces (`intake`, `consignatio`, `container_studio`, `probata`, `probata_memory`).

## B1 answers (2026-11-15)

_Byline: Claude Code · Sonnet 5.5 · 2026-11-15 (phase B1, read-only)_

Live reads against SurrealDB 4.0.1 at `100.91.190.107:8479` (root login parsed with a regex from `~/.secrets/surreal-analysis.env`, no value printed): `INFO FOR ROOT/NS/DB/TABLE`, `SELECT count() ... GROUP ALL`, `GROUP BY` counts, `SELECT * ... LIMIT`. No writes, no DDL. Case text was not read; row shapes show field names and kinds only.

### 1. Container Studio `PLAN.html` (v2, 2026-11-04)

Read in full (`docs/planning/container-studio-20261104/PLAN.html`). It is a plan "for owner sign-off, nothing built". What it fixes that the vocabulary work needs:

| Plan item | Content | Live state (2026-11-15) |
|---|---|---|
| D2 | Container Studio working DB is hosted SurrealDB, namespace `container_studio`, database `workspace`, port 8473 | Exists on 8479 (the 4.0.1 instance): 17 tables, all non-empty (item 5). The plan's port 8473 is the pre-2026-11-13 address. |
| D7 and section 3 | Platform catalog = `context_unit_catalog` and `context_unit_source_lookup` in SurrealDB `intake/context`; the Superindex only marks "these copies are package Y in container X" | `intake.context` exists and holds those tables (item 5). A2 section 4 only looked at `propria.platform`, which holds a second set of `context_*` tables. Two homes for the catalog tables are live. |
| Section 3 | Container Studio tables `cs_container, cs_package, cs_occurrence, cs_finding, cs_edge, cs_audit, cs_outbox` | Present and populated (item 5). |
| Section 4 and 10 | `.propria/` folder manifests replace `<name>.propria.json` | Confirms A2 item 1. |
| Section 2a | A container is reassembled from evidence only; a package may be ZIP entries or a record range in a shared JSON; a container never spans folders in the Case Vault | Consistent with the provider table in A2 section 3. |
| Sections 6, 7 | C0 to C8 phases; C4 "Accept" writes the platform catalog record; C8 retires the PR 49 marks (`context_container_*`) | `intake.context.context_container_catalog` 1 row and `context_container_member` 1 row exist: the old marks are still written. |
| Missing | The plan names no package metadata field for device holder, device id, party, acquisition or timezone | Confirms A-intake A1 (stands). |

Open conflict for Matt: the plan puts the platform catalog in `intake/context`; the Go engine and A2's chatgpt readback use `propria/platform`. Recorded in GAPS E16.

### 2. SBV importers (`SBV` = `modules/Probata/probata/modules/forks/sbv/internal`)

| Importer | Sender | Recipients | Direction | Timestamp | Timezone | Holder / party |
|---|---|---|---|---|---|---|
| Facebook Messenger HTML (`messaging_html_importers.go`, `projectFacebookHTML`) | Card layout (`_a6-g`): text of `_a6-h`. Legacy layout (`message`/`meta`): the part of the meta line before the last " - ". "me" or "you" (case-insensitive) becomes `self`, else the display label. | `self` role `to` when inbound; none when outbound. No per-thread participant list is read, so group recipients are not captured. | metadata `direction` inbound/outbound, set only from the "me"/"you" label | text from `_a72d` (card) or after the last " - " (legacy), parsed by `parseMessagingTime` | None. Zoneless text is taken as UTC. Raw text kept in metadata `raw_timestamp`. | `self` only. `Participants = ["self", label]`. No holder, no party, no device. Kind is always `message`. Attachments from href/src links. A record with no sender, or no content and no attachment, is rejected. |
| NDJSON (`ndjson_importer.go`, `decodeNDJSONRecord`) | first non-empty string among `sender`, `author`, `from` | keys `to`, `cc`, `bcc`, `group`, each a string or string array, role = the key | none read | first parseable of `occurred_at`, `timestamp`, `datetime`, `created_at`, `date`: RFC3339Nano, integer string or JSON number; above 1e11 is milliseconds, else seconds; always UTC | None. | None. Whole object kept in `Metadata`. Kind from `kind`/`record_type`/`type`, else `object`. Detected by `.ndjson`/`.jsonl` extension or two valid JSON objects in the head. |
| Generic CSV (`messaging_csv_importer.go`, 188-257) | sender column, else sender-id column; "me"/"you" or outbound becomes `self` | outbound: recipient column, else sender column; inbound: `self` | `csvDirection(row)` from the direction columns | `parseMessagingTime` over the first time column found | None. | `self` only. Kind `call` when the text matches a call-token list, else `message`. Platform guessed from the service column (imessage, sms, mms, whatsapp). |

Facebook JSON (`facebook_json_importer.go`) was not re-read; A2's row stands.

### 3. Does `parser-activity-runtime` route non-SMS SBV formats?

The runtime has no format table of its own. `cmd/parser-activity-runtime/main.go:105-125` registers every adapter from `NewAllWithArtifactSink`, builds a `parser.Registry` and serves `ParserActivities` (`activities/parser_runtime.go`). `SelectParser` picks the adapter from the `DeclaredFormat` the caller sends (`Registry.Select`, `parser/registry.go:63`), so any registered SBV format (iMessage HTML/TXT, Google Voice, Google Chat, Facebook, ChatGPT, CSV, NDJSON, transcript) runs there if a Proffer flow supplies that format id. The routing gap in GOTCHAS A-8 is therefore in `packageprocess/routes.go` only (it never hands those formats to a parser). Which Proffer flows exist and which formats they send: not checked (`engine/temporal/flowbinding.go` not traced); recorded in GAPS E16.

### 4. Brain `job_run` (`brain.brain_tenant_context`, 20 rows)

Schema (21 fields): `runId` string, `jobType` string, `status` string, `triggeredBy` string default `cron`, `triggeredByActor` option string, `attempts` int default 0, `cancelRequested` bool default false, `startedAt` datetime, `visibleAfter` datetime, `updatedAt` datetime, `dedupKey` option string, `payload`/`progress`/`result`/`error` option flexible objects, `claimEpoch` option int, `claimedAt`, `claimedBy`, `heartbeatAt`, `leaseUntil`, `finishedAt`, `traceparent`. Seven indexes (claim, dedup, lease, runId, status, type+started, updated).

The 20 rows are 5 scheduled maintenance job types, 4 rows each, all `status = pending`, `triggeredBy = cron`, `attempts = 0`, `startedAt` one per day from 2026-11-12 03:xx to 2026-11-15 03:xx UTC:

| jobType | rows |
|---|---|
| `calibration_refit` | 4 |
| `candidate_sweeper` | 4 |
| `compaction` | 4 |
| `recompose` | 4 |
| `source_trust_refit` | 4 |

Each row carries only `attempts, cancelRequested, dedupKey, id, jobType, runId, startedAt, status, triggeredBy, updatedAt, visibleAfter`. No payload, claim, lease or result field is set. They are cron enqueues no worker has claimed, and they reference no container or case content. The Brain has never run a job, which matches the empty `knowledge_*` and `source_*` tables in A2 section 4b.

### 5. Other SurrealDB namespaces (names and table counts)

Table counts from `INFO FOR DB`; row counts from `count() GROUP ALL`.

| Namespace.database | Tables | Non-empty | Largest tables (rows) |
|---|---|---|---|
| `intake.context` | 14 | 10 | `context_native_chatgpt` 1,316; `file` 5; `context_container_catalog`, `context_container_member`, `context_native_chatgpt_receipt`, `context_package_member`, `context_source`, `context_source_annotation`, `context_unit_catalog`, `context_unit_source_lookup` 1 each |
| `consignatio.intake` | 53 | 28 | `tl_event_20260919` 106,496; `tl_to_20260919` 119,303; `tl_next_20260919` 106,325; `tl_from_file_20260919` 106,496; `tl_in_20260919` 106,496; `tl_sent_20260919` 106,495; `tl_event_20260918` 21,106; `alias` 5,795; `occurrence` 1,105; `stored_at` 1,104 (a timeline graph with dated 2026-09-18/19 table names) |
| `container_studio.workspace` | 17 | 17 | `cs_edge` 275,316; `cs_occurrence` 273,698; `cs_finding` 1,810; `cs_package` 1,618; `cs_container` 93; `cs_alias` 54; `cs_meta` 14; `tag` 13; `cs_membership_entry` 11; `cs_membership_revision` 10; `cs_audit` 7; `file` 6; `cs_proposal` 4; `tagged` 3; `cs_outbox` 2; `container` 1; `package` 1 |
| `court_filing_system.documents` | 9 | 7 | `cfs_chunk` 5, `cfs_document` 5, `cfs_version` 5, `cfs_task_version` 2, `cfs_case` 1, `cfs_case_version` 1, `cfs_task` 1 |
| `probata.docs` (Docstore) | 33 | 28 | `chunk` 25,672 and `chunk_of` 25,672; `asserts` 10,295; `statement` 10,140; `entity_alias` 10,710; `about` 8,927; `entity` 6,170; `document` 2,154; `decision_log` 766; `adr` 101; `docstore_document` 172 |
| `probata_memory.memory` | 5 | 3 | `memory` 62; `decision_log` 12; `supersedes` 6 |
| `main.main`, and every namespace's `main` database | 0 | 0 | empty |

`container_studio.workspace`, grouped:

- `cs_container` 93 by provider: `google_takeout` 47, `phone` 15, `generic` 15, `facebook` 5, `snapchat` 5, `ai_chat` 3, `sms_backup` 2, none 1.
- `cs_package` 1,618 by kind: `human_conversation` 745, `service_collection` 381, `call_log` 227, `ai_conversation` 200, `snap_activity` 63, `media_collection` 2.
- Its `container` row (1) has fields `approved_by, id, label, membership_revision, membership_revision_id, packages, payload, record_kind, stage, where_it_is`. Neither it nor the `package` row carries device-holder, party or timezone fields (field names only; no values read).

Consequence for GOTCHAS A-9 and GAPS E17: the "empty `container`/`package` tables" finding is true of `propria.platform` only. Container Studio's own working store holds 93 containers and 1,618 packages in the provider and package-kind vocabulary of A2 section 3, plus one accepted `container`/`package` pair. Nothing has been written from there into `propria.platform`.

### 6. A-intake "not checked" items not covered above

| Item | Answer |
|---|---|
| Does any route copy `HumanAssertions` onto a Container Studio package, or map CS formats to Go formats? | No. A search for `device_custodian`, `source_principal` and `HumanAssertions` over `modules/Consignatio/ContainerStudio/src` found 0 matches. Under `server/`, only `analysis/ai_content.py` and `context_chunks/generation.py` name `chatgpt_official_json` (the Go id); `chatgpt_native_json` appears nowhere under `server/`. No translator found. GOTCHAS A-7 stands. |
| PG `working.*` column lists, live | Blocked: needs PostgreSQL, outside this phase's read-only SurrealDB scope. GAPS E16. |
| `CS/catalog.py`, `CS/triage.py` | Not read. GAPS E16. |
| Ports 8471-8473 | Not probed; the 4.0.1 instance on 8479 holds every namespace above including `container_studio`. |
| Engram search for the 2026-11-04 amendment | Not run; the ADR text and `PLAN.html` agree. |
