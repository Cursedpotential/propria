_Byline: Claude Code · Sonnet · 2026-11-15 (inventory slice A, read-only)_

# Slice A: intake side vocabulary inventory

Scope: Container Studio detectors and manifests (S0, S1), Go engine format detection and routing (S0, S2), DuckDB ELT templates (S2), SBV native contracts (S2), and the canonical record the platform writes (S2, S3). Compared with ADR-0101 sections 7-9 (`docs/decisions/2026-10-30-adr-0101-containers-packages-conversations.md`, lines 65-101) and the tri-temporal label need.

Paths are relative to `E:/AI_Workspace/Projects/Propria/`. `CS` = `modules/Consignatio/ContainerStudio/src/propria_containerkit`. `ENG` = `modules/Probata/probata/modules/engine`.

Brief check: the brief's item 5 names "ContextStore / context_* tables in propria.platform" under `server/`. No such Python class was found. The canonical write path is Go: `ENG/postgres/first_party_context_store.go` (working.normalized_record, context.*) and `ENG/contextthread/types.go`. The Surreal-era shape (conv_* tables) is `modules/Probata/probata/sql/surreal/conversations_20261002.surql`, written 2026-10-02 and never executed per its own header. The current owner store roles (SurrealDB = actual data) were not matched to a live schema file (not checked).

## 1. Container Studio detectors (S0 detect, S1 package proposal)

All detectors implement `detect(container, reader) -> (packages, issues)` (`CS/detectors/base.py:6-9`). None records any ADR-0101 section 8/9 package field.

| Detector (file:line) | Detects | Package kind(s) | Identity fields recorded | Time fields | Mismatch vs ADR-0101 / time labels |
|---|---|---|---|---|---|
| FacebookDetector `detectors/facebook.py:266` | Messenger thread folders under inbox / archived_threads / filtered_threads / message_requests | `human_conversation` | `thread_folder`, `native_thread_paths`, `participants` (display names from JSON), `title`, `account_id`; representation `mixed` or `media_fragment` | none | No device holder, party, platform, export tool, acquisition, timezone. Participants are raw display names, not resolved persons. |
| PhoneDetector `detectors/phone.py:365` | E.164-named TXT/PDF/ZIP/html phone exports | `human_conversation` | `counterpart_phone`, `verified_person: False` | none | Records only the counterpart; no holder. Member roles: `transcript_txt`, `rendering_pdf`, `source_zip`, `attachment`, `html_index`, `archive_*`. |
| SmsBackupDetector `detectors/sms_backup.py:219` | SMS Backup and Restore sms-*.xml and calls-*.xml | `human_conversation`, `call_log` | `backup_file`, `owner_numbers`, `verified_person: False`, `counterpart_phones`; per-counterpart rows in `stats.counterparts` (`conversation_key`, `counterpart_phone`, `record_count`, `first_occurred_at`, `last_occurred_at`) | `first_occurred_at`, `last_occurred_at` UTC only (`sms_backup.py:163`) | Uses `owner_numbers` and "owner"/"counterpart" wording (the owner is not always the holder: ADR says a second-party phone's holder is that person). `sms_sets.py` resolves holder via `providers/sms_backup/people.json` and a staging container "Owner not determined", the closest thing to a device-holder field, but it lives in grouping, not on the package. Type tables `received/sent/draft/outbox/failed/queued` and `incoming/outgoing/missed/voicemail/rejected/refused_list` are device-relative flags (ADR section 8 conversion not applied here). |
| SnapchatDetector `detectors/snapchat.py:47` | Username-keyed Snapchat export JSON and HTML | `human_conversation`, `snap_activity`, `media_collection` | `account_id`, `section`; `container.identity_basis = 'account.json username'` | none | No holder, no timezone. |
| TakeoutDetector `detectors/takeout.py:442` | Google Takeout multipart index | `service_collection` | `account_email_signals`, `export_index_locations` in container metadata | none | Account email is a signal, not a holder. |
| AiChatDetector `detectors/ai_chat.py:337` | AI chat exports: JSON, HTML, Markdown/text | `ai_conversation` (always `context_only: True`) | `platform`, `platform_basis` (content / name hint), `title`, `format` | none | Format IDs differ from the Go engine (section 4). Platforms: chatgpt, claude, gemini, perplexity, qwen, venice, unknown. Speaker regex uses "me" and "matt" as owner markers (`ai_chat.py:48`, detection only, not stored). |
| unknown detector `detectors/unknown.py` (7 lines) | fallback | none | none | none | not checked beyond size. |

Shared enums (`CS/models.py`):

| Item | Values | Line |
|---|---|---|
| Confidence | verified, probable, candidate, needs_review | 6 |
| Scope | container, package | 7 |
| Container.classification | default `export_collection` | 58 |
| Container.identity_basis | default `inferred` | 57 |
| Container.completeness | default `unknown` | 56 |
| Package.selection (validated `manifest.py:146`) | pending, keep, exclude, priority, review | manifest.py:146 |
| Package.representation | logical, json, html, mixed, media_fragment, xml_records, multi_representation, file, html_indexed_media, json_records | various |
| Package kinds in use | human_conversation, call_log, ai_conversation, snap_activity, media_collection, service_collection | detectors |
| Relationship types | SAME_CONVERSATION, SAME_ACTIVITY_GROUP | snapchat.py:210 |

Finding A1: `Package.identity` is a free dict, so every detector invents its own keys. None writes the ADR section 8/9 fields (holder, device id, platform for messaging, export tool, source party, acquisition date and method, device timezone/clock). `source_party`, `communication_party`, `holder`, `acquisition` and `timezone` appear nowhere in `CS/` (grep over the package: only `membership_api.py:28` "device subjects", which is auth, and `datetime.now(timezone.utc)` stamps). S1 package metadata is therefore missing in full.

## 2. Container Studio manifests, models and homes (S1)

| Item | Path:line | Fields / vocabulary | Notes |
|---|---|---|---|
| `.propria` sidecars (standalone writer) | `CS/manifest.py:150-227` | `schema_version 1.0.0`, `manifest_type` container_manifest / package_manifest; container.yaml; packages/<id>/manifest.json + package.yaml; inventory.parquet (`uri,path,size,sha256,version_id,kind,archive_uri,record_pointer,metadata_json`); verification.json | Package manifest = `Package.as_dict()`, so only what the detector put in `identity`. |
| Container home (`.propria/` in B2) | `CS/home.py:21`, schema `propria.container-home/v1` | container.yaml: `container_id,label,created_at,membership_revision(_id),membership_digest,home,counts,packages,unity{state,volume...},written_at`; per-package `package.json` pointer (`manifest`, `member_count`); manifest.json has `packages`, `files`; inventory columns `association_id,package_id,role,required,relative_path,record_pointer,uri,bucket,key,version_id,size,sha1,md5,sha256,version_state,source_occurrence_id` | The package definition lives only in `head["packages"]` of the container manifest. No party, holder, device, tz fields. |
| Document models | `CS/studio_models.py:40-175` | PackageSummary: `package_id,container_id,owner_container_id,candidate_container_id,kind,group_key,representation,confidence,selection,title,platform,format,context_only,record_pointer,source_uri,members_total,tags,adopted,processable,processing{extract_scope,brain_processed_at,brain_document_ids}` | `platform` and `format` documented as AI platform only; no messaging platform, holder or party field. `brain_document_ids` links to S3, good. |
| Turn model | `CS/studio_models.py:284` | `role` (user/assistant/system/tool or human/assistant), `at` ISO UTC, `at_native` | Role vocabulary differs per platform (ChatGPT user, Claude human). One timestamp plus raw. |
| Proposals | `CS/proposals.py:24-25` | kinds create_container, adopt_packages, edit_membership, reassign_package, rename_container, link_packages; states pending, approved, rejected, failed | Nothing for per-package metadata review (S2b). |
| Membership | `CS/membership.py:23` | contract `container-studio.membership/v1`; tables `cs_membership_revision`, `cs_membership_entry` | Stage S1. |
| DetectorDraft | `CS/models.py:107` | path_regex, required_json_fields, grouping_regex, group_kind, approval | S0 rule authoring; no metadata fields. |

Finding A2: manifest file naming differs. ADR-0101 section 4 proposes `<name>.propria.json` and `<name>.packages/<pkg>.propria.json` next to files; the code writes `.propria/` folders (container.yaml, manifest.json, package.json pointers). The ADR line is a proposal and the 2026-11-04 Container Studio amendment may supersede it (not read in full: not checked).

Finding A3: AGENTS.md lists "kit" as a retired word, while the Python package is `propria_containerkit`. Cosmetic.

## 3. Go engine source-format detection and routing (S0 / S2)

Detector: `ENG/sourceformat/detect.go:44` (bytes only, never filename; `ReadLimit` 8 MiB). Media detector: `ENG/packageprocess/detect.go:150-192`. Routing: `ENG/packageprocess/routes.go` (the only detected-format to route table).

Route constants (`routes.go:14-23`): `sbv`, `duckdb`, `deferred_embedded_material`, `needs_parser`.

| Format ID | Signature ID | Route | DuckDB template | Source kind (`routes.go:36`) |
|---|---|---|---|---|
| smsbackuprestore_xml | sms_backup_restore_smses_root_v1 | sbv | none | human_messaging |
| callsbackuprestore_xml | sms_backup_restore_calls_root_v1 | sbv | none | human_messaging |
| csv | delimited_rows_v1 | duckdb | csv | document |
| ndjson | newline_delimited_json_v1 | duckdb | ndjson | document |
| chatgpt_official_json | chatgpt_official_conversations_array_v1 | duckdb | chatgpt_json_array | ai_conversation |
| claude_ai_export_json | claude_ai_conversations_array_v1 / _conversation_object_v1 | duckdb | claude_ai_export_json | ai_conversation |
| messages_transcript | bracketed_message_transcript_v1 or apple_messages_timestamp_sender_body_v1 | duckdb | imessage_text (bracketed grammar gets `bracketed_message_transcript_v1`) | human_messaging |
| facebook_messenger_json | facebook_messenger_thread_json_v1 | duckdb | facebook_messenger_json | human_messaging |
| facebook_messenger_html | facebook_messenger_thread_html_v1 | duckdb | facebook_messenger_html | human_messaging |
| generic_html_document | html_document_root_v1 | duckdb | generic_html_document | document |
| text | utf8_text_v1 and code signatures | duckdb | plain_text_document | document |
| media_image / media_video / media_audio | magic-number signatures | deferred_embedded_material | none | image (image only), else document |
| imessage_html (imessage_message_html_v1), imessage_txt, google_voice_html, google_chat_json | imessage_html only produced by Detect | needs_parser | none | human_messaging |
| email_eml, email_mbox | not produced by `Detect` (route rows only) | needs_parser | none | human_messaging |
| chatgpt_markdown, claude_markdown, gemini_markdown | `*_markdown_v1` (`sourceformat/ai.go:15-21`) | needs_parser | none | ai_conversation |
| json, xml, pdf, docx, archive, binary, empty | generic | needs_parser | none | document |

Unrouted retained templates (`routes.go:96`): `sms_xml` (SBV owns it), `chatgpt_json_array_legacy`.

Findings:
- A4: Admission status (`sourceformat/admission.go`): empty, excluded_credentials, excluded_generated, excluded_code, archive_container, index_document (AI markdown "index only"). This is an admission-gate vocabulary; the AGENTS.md context-first rule says no admission gate for current ingestion. Whether this path is still on the current pipeline: not checked.
- A5: `needs_parser` covers eleven formats that Container Studio already detects as packages or that matter to the case (iMessage html/txt, Google Voice, Google Chat, email, AI markdown, pdf, docx). `imessage_html` is produced by `detectHTMLContent` (`sourceformat/html.go:98`) but has no route; `email_eml/email_mbox` are in the route table but `Detect` never emits them (checked `detect.go` and `html.go` only).
- A6: `source_kind` is only {human_messaging, ai_conversation, image, document}. There is no call-log kind: `callsbackuprestore_xml` is human_messaging.
- A7: No Go format for Snapchat, Google Takeout, Gemini JSON, Perplexity or AI Studio. The Container Studio detectors (section 4) name them.

## 4. Container Studio vs Go engine format names (S0 vs S2 hand-off)

| Concept | Container Studio `identity.format` (`detectors/ai_chat.py`) | Go `Detect` format ID | Aligned? |
|---|---|---|---|
| ChatGPT native export | `chatgpt_native_json` | `chatgpt_official_json` | No, different strings |
| Claude export | `claude_conversations_json` | `claude_ai_export_json` | No |
| Gemini Activity / AI Studio / generic Gemini JSON | `gemini_activity_json`, `gemini_ai_studio_json`, `gemini_json` | none | Go has no route |
| Perplexity GDPR | `perplexity_gdpr_json` | none | Go has no route |
| Generic role/content array | `ai_generic_json` | none (falls to `json`, needs_parser) | No |
| AI markdown | `ai_markdown_transcript` | `chatgpt_markdown`, `claude_markdown`, `gemini_markdown` | No |
| SMS XML | package kind human_conversation, representation xml_records | `smsbackuprestore_xml` | Different layer; no format ID on package |
| Facebook Messenger | package kind human_conversation, no format field | `facebook_messenger_json` / `_html` | Package has no `format` |

Finding A8: two independent format vocabularies for the same exports; the package never carries the Go format ID or signature ID, so S2 re-detects from bytes (consistent with "bytes decide", but nothing reconciles the names). No mapping table in either direction was found (not checked: any translator in `server/` or `packageprocess/activities.go`).

## 5. DuckDB ELT templates (S2)

Location: SQL embedded in Go (`ENG/postgres/elt_*.go`, `ENG/postgres/elt_templates/*.sql`) and exported by `DedicatedELTTemplates()` (`ENG/postgres/elt_structured_repository.go:677`) to `modules/Probata/probata/deploy/duckdb-elt/templates.json` (12 keys, below). All emit the common row `stored_bytes, native_fields, native_metadata` (plus `record_status, status_reason` for chatgpt and claude).

| Template | Route format | `native_fields` keys emitted | Sender / role handling | Time handling | Mismatch |
|---|---|---|---|---|---|
| csv | csv | row_value / raw_json | none | none | generic |
| ndjson | ndjson | doc, is_thread_line | none | none | generic |
| chatgpt_json_array (v2) | chatgpt_official_json | `record_kind, body, source_role, source_created_at, conversation_id, message_id` | `source_role` raw (user/assistant/system/tool) | `source_created_at` raw epoch | One timestamp, raw, no tz. Role named `source_role`, while Claude uses `sender` and "human". |
| chatgpt_json_array_legacy | none (unrouted) | n/a | n/a | n/a | legacy |
| claude_ai_export_json | claude_ai_export_json | `record_kind, body, sender, participants[], recipients[], occurred_at`; metadata `created_at, message_id` | `sender` raw "human"/"assistant" | `occurred_at` = `created_at` string | Same concept as ChatGPT `source_role`, different key. `recipients` and `participants` always empty. |
| imessage_text | messages_transcript | `record_kind, body, sender, participants[]` | `me` / `you` rewritten to the literal `self`; `participants = ['self', sender]`; system rows get sender `system` | `raw_timestamp` only in `native_metadata`; no `occurred_at` in native_fields | Violates ADR section 8 ("never me"): `self` stands in for an unresolved holder. No recipients. |
| bracketed_message_transcript_v1 | messages_transcript | `record_kind, body, sender, occurred_at` (raw string) | raw label | raw string | No recipients, no tz. |
| facebook_messenger_json | facebook_messenger_json | `record_kind, body, sender, recipients[] (participants minus sender), participants[], occurred_at, attachments[]` | raw display names | `ts_ms` to UTC ISO (`...Z`) | Recipients derived as "all others": right for 1:1, a guess for groups. No holder or tz, but epoch ms is absolute. |
| facebook_messenger_html | facebook_messenger_html | same as JSON plus `reactions[]` (`reaction, by, at_raw`) | raw names | `ts_local` parsed from text, then `AT TIME ZONE 'America/Detroit'` to UTC | Hard-coded zone `America/Detroit` in the template. ADR section 9 says each device's timezone is kept; here it is a constant, correct only for devices in that zone at that time. Reaction time left raw. |
| generic_html_document | generic_html_document | block_order, block_text, element, hrefs, srcs | n/a | none | document |
| plain_text_document | text | block_order, paragraph, source_encoding | n/a | none | document |
| sms_xml (unrouted, SBV owns) | none | `record_kind, body, sender, recipients, participants, occurred_at` | `message_type = '2'` gives `sender = 'self'`; received gives `recipients = ['self']` | `date_ms` to UTC | `self` marker again; "legacy structured-ELT path only". |

Finding A9 (largest cross-template conflict): the same message concepts have at least five spellings (`source_role`, `sender`, `sender_label`, `participants`/`recipients`, `source_created_at` / `occurred_at` / `ts_ms` / `raw_timestamp`). No template emits `direction`, `communication_party`, device holder, or a known/recorded time. Time is one field (occurrence only), with three different raw encodings.

Finding A10: no template emits a package-level metadata block (S2b input). `native_metadata` carries template name, indexes and raw source rows, not holder/device/tz.

## 6. SBV fork native contracts (S2)

Path: `modules/Probata/probata/modules/forks/sbv/internal/`.

| Contract | Path:line | Fields | Notes |
|---|---|---|---|
| `Message` | `models.go:5-37` | `ID, Address, Body, Type (1 received, 2 sent, 3 draft, 4 outbox, 5 failed, 6 queued), Date (time.Time), Read, ThreadID, Subject, MediaType, Protocol, Status, ServiceCenter, SubID, ContactName, Sender, ContentType, ReadReport, MessageID, MessageSize, MessageType, SimSlot, Addresses[], ContentHash (H2)` | Single `Date`; no timezone; direction is the numeric `Type`, relative to the device holder; no holder field. |
| `CallLog` | `models.go:39-51` | `Number, Duration, Date, Type (1 incoming, 2 outgoing, 3 missed, 4 voicemail, 5 rejected, 6 refused), Presentation, SubscriptionID, ContactName, ContentHash` | `callSourceRecord` (`sms_xml_importer.go` after line 834) sets no sender or recipients. |
| `SourceRecord` | `importer.go:74-100` | `Kind, SourcePos, Raw, RawCanon, OccurredAt, Participants[], Sender, Recipients[]SourceParty, Content, Metadata, Attachments, AttachmentReferences` | Comment: "self markers remain neutral until source principal resolution". |
| `SourceParty` | `importer.go` (after line 100) | `Identity, Role` | Role is always `to` in the SMS path. |
| `messageSourceRecord` | `sms_xml_importer.go:834` | Type 1: sender = address, recipient `self` role `to`. Types 2/4/5/6: sender `self`, recipients = addresses. | SBV deliberately keeps a neutral `self` and defers holder resolution to the caller. Consistent with ADR in intent, but nothing downstream replacing it was verified (section 7). |

SBV carries no device holder, no party label, no timezone, no device identifier (apart from `SubID`, `SimSlot`, `SubscriptionID`), no export tool or acquisition fields. Not checked: SBV `facebook_json_importer.go`, `chatgpt_json_importer.go`, `google_voice_html_importer.go`, `messaging_*_importers.go` (only the SMS contract was read).

## 7. Canonical context records written by the platform (S2 output, S3 input)

| Item | Path:line | Fields / vocabulary | Notes |
|---|---|---|---|
| `firstparty.Plan` / message rows | `ENG/firstparty/plan.go:68-142`, `ENG/postgres/first_party_context_store.go:792-850` | corpus: `first_party`, `acquired_third_party`; `SelfMarker = disclosure.SelfIdentifier`; message: `Sender, Recipients[], OccurredAt, Direction ('outbound','inbound','unknown'), OwnerTookPart, DisclosureTier, DisclosureBasis, RouteApproved`; participants `{Raw, Role ('from','to'), EntityID}`; attrs JSON: `platform, conversation_key, corpus, normalized_generation_id, record_ordinal, perspective_person_id, owner_took_part, direction, plan_digest` | Stage S2 to S3. `perspective_person_id` is the closest field to a device holder (the Oct 15 rule), but it is a plan-level identity, not a per-package metadata record. |
| Party vocabulary | `plan.go:76-77` | `first_party` / `acquired_third_party` | ADR-0101: first / second / third party. The code has two corpora and no "second party"; `acquired_third_party` conflates ADR second and third. `OwnerTookPart` is the nearest "communication party" and is a bool, not the three-way label. |
| `contextthread.SourceAssertion` | `ENG/contextthread/types.go` (struct after line 85) | `SourceVersionID, Platform, PlatformConversationKey, RepresentationKind, CaptureKind, DeclaredFormat, OriginatingDeviceID, CoverageFirstOccurredAt, CoverageLastOccurredAt, CoverageMessageCount, MetadataClockKind, MetadataTimestamp, MetadataTimezone, MetadataClockBasis, MetadataConfidence, MetadataReviewState, MetadataAmbiguity, RawMetadata, MetadataExtractorID/Version` | The only place on the intake side with a timezone, a device ID, a platform and a per-metadata review state (`unreviewed, approved, rejected, ambiguous`). Clock kinds: screenshot_capture, export_created, filesystem_observed, other. Representation kinds: native_export, screenshot, ocr_derived, pdf, html, json, xml, csv, other. Knowledge horizon: `KnowledgeAvailableFrom` (when it became known). No holder, export tool or acquisition method. |
| `sourcecontext.HumanAssertions` | `ENG/sourcecontext/types.go:21-35` | `source_class (first_party / acquired_third_party / unknown, validated runtimeapi/source_context.go:147), source_principal, other_party, acquired_at, acquisition_method, acquisition_authority, source_device, device_custodian, occurred_start, occurred_end, date_certainty, context, notes` | A package-level metadata vocabulary already shaped like ADR section 8/9 but with different names: `device_custodian` = holder, `source_device` = device id, `source_principal`/`other_party` = parties, `source_class` = source party (two values plus unknown, not three). Not linked to Container Studio packages: CS has no field with these names (not checked: whether any route copies them across). |
| Surreal conv_* schema | `modules/Probata/probata/sql/surreal/conversations_20261002.surql` | conv_message: `at, body, sender, recipients[], participants[], party, attachments, certainty, source_version_id, ordinal`; conv_thread: `participants, first_at, last_at, sent_at, sent_by`; conv_event: `occurred_at, precision` | Header says never executed; database decision pending; likely superseded by the 2026-11-09 SurrealDB layout in `docs/OWNER-RULES.md` (not read: not checked). Has `party` (single string) and `certainty`, but one time per message. |
| Chunk Message model | `modules/Probata/probata/server/context_chunks/model.py:12-31` | `id, at, sender (raw: number, name or "self"), body, source_version_id, sender_entity_id, sender_name, participant_entity_ids[], participant_names[]`; consts `CORPUS_FIRST_PARTY`, `CORPUS_THIRD_PARTY` | S3 input. `sender` stays raw by design; names carried separately. One time field `at`. No recipients, direction or party label. |
| Context PG tables | `ENG/postgres/context_human_source.sql`, `sql/bootstrap/normalized_participants_index_20261002.sql` | `context.normalized_record_identity.normalized_payload->participants[{identifier,...}]`; `record_type in (message, call, event, media)` | Live schema file `docs/planning/forensic-db-reconciliation/live-introspection/PG_live_schema.sql` is dated 2026-09-26; I did not find `working.message` / `normalized_record` column lists in it (not checked). |

Time-label coverage on the intake side:

| Label | Where it exists | Gap |
|---|---|---|
| When it happened | `OccurredAt` (SBV, firstparty), `occurred_at` (templates), `at` (turns, chunks) | Only one value per message; raw vs normalized differ per template; only the Facebook HTML template converts local time and it hard-codes `America/Detroit`. |
| When it became known | `contextthread` `KnowledgeAvailableFrom`, `HumanAssertions.acquired_at`, `CoverageLastOccurredAt` as availability | Not on Container Studio packages; `acquired_at` and `acquisition_method` exist only in the sourcecontext route. |
| When recorded | `recorded_at` on source-context receipts, `created_at`/`written_at` in CS manifests, `performed_at` | No per-message recorded time; B2 `version_id` and `modified_at` are on `ObjectInfo` only. |
| Device clock / timezone | `MetadataTimezone`, `MetadataClockKind` in `contextthread` | Absent from CS packages, templates and SBV. |

## 8. Cross-cutting mismatches against ADR-0101 naming rules

| Rule (ADR) | Status in code | Where |
|---|---|---|
| Package: device holder as a named person | Missing in CS packages. `device_custodian` exists in `sourcecontext.HumanAssertions`; `perspective_person_id` in firstparty plan; `sms_sets.py` resolves the owner via `people.json` | CS package.identity has `owner_numbers`, `verified_person: False` |
| Package: device identifier | CS none. `OriginatingDeviceID` (contextthread), `source_device` (sourcecontext) | names differ between the two Go structs |
| Package: platform | CS only for AI chats (`platform`); Go `platform` in plan source and SourceAssertion | Messaging packages (sms, phone, facebook) carry no `platform` field |
| Package: export tool and format | CS `format` only for AI chats; Go `DeclaredFormat`, format ID. No `export_tool` anywhere found | Mismatched format names (section 4) |
| Package: source party (first/second/third) | `source_class` first_party / acquired_third_party / unknown; `corpus` same two values | No second-party value |
| Package: acquisition date and method | `acquired_at`, `acquisition_method` in sourcecontext only | not on CS packages |
| Package: device timezone/clock | `MetadataTimezone` in contextthread only; templates hard-code Detroit | section 5 |
| Message: sender and every recipient as named persons plus raw identifiers | firstparty `Participant{Raw, Role, EntityID}` carries raw plus entity id; templates emit raw sender and a string array of recipients | Names resolved later; Claude and ChatGPT templates carry no recipients |
| Message: communication party | `OwnerTookPart` bool, `DisclosureTier`, conv_message `party` string | not the three-way ADR label |
| Never "me/them/other/receiver" | `self` marker is used in imessage_text, sms_xml templates, SBV, firstparty (`SelfMarker`); `me`/`you` rewritten to `self` in imessage_text; `owner`/`counterpart` in CS sms_backup; `other_party` in sourcecontext | `self` is a neutral marker pending resolution, not a person name; downstream replacement not verified |
| Unresolved identities `unresolved: <raw id>` | CS uses an `unresolved:` prefix for URIs (`detectors/base.py:14`), unrelated to identities. Placeholder people exist (`caseidentity.PlaceholderName`, `placeholderNumberRE`) | the literal `unresolved: <raw id>` identity string for message parties: not found |
| Sent/received converted using the device holder | SBV and the SMS template convert Type 2 to `self`, which assumes holder = owner | wrong for a second-party phone (ADR section 8 example) unless `perspective_person_id` redirects `self`; not verified |

## 9. Top mismatches, ranked

1. S1 packages carry no ADR section 8/9 metadata. The vocabulary exists on the Go side (`sourcecontext.HumanAssertions`, `contextthread.SourceAssertion`) but is unconnected to Container Studio's free-form `Package.identity`.
2. Two source-party vocabularies, neither equal to the ADR: `first_party` / `acquired_third_party` (+ `unknown`) vs first / second / third.
3. `self` as a stand-in speaker in templates, SBV and the firstparty plan, with the SMS conversion assuming holder = owner.
4. Format ID strings differ between CS and Go for the same AI exports, and Go has no routes for Gemini, Perplexity, AI Studio, Snapchat, Takeout.
5. Timezone: hard-coded `America/Detroit` in the Facebook HTML template; no tz on any other path except `MetadataTimezone`.
6. Message field names differ per template (`source_role` / `sender` / `sender_label`; `source_created_at` / `occurred_at` / `ts_ms` / `raw_timestamp`); no template emits direction, communication party or a recorded/known time.
7. `needs_parser` for iMessage, Google Voice, Google Chat, email and AI markdown, which CS or SBV already recognise.
8. Surreal conv_* schema (2026-10-02) is stale relative to current store roles; never executed.
9. Manifest layout: ADR proposes `<name>.propria.json`; code writes `.propria/` folders.

## 10. Not checked

- ADR-0101 Container Studio amendment of 2026-11-04 and section 6 in full.
- Whether any route copies `HumanAssertions` onto a CS package, or maps CS formats to Go formats.
- `docs/OWNER-RULES.md` current SurrealDB layout and the live canonical store schema (PG working.* column lists, Surreal analysis/intake tables).
- SBV importers other than SMS XML; `CS/providers/` and `plugin_sdk.py` hooks; `CS/catalog.py`, `grouping.py`, `triage.py`.
- Live data and counts for any claim above; this is a static read only. No code was executed.
