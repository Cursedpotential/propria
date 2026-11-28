-- Phase 4 review draft. Separate exact-statement approval is required before live use.
-- Defines `call`, which evidence_relation (typed-analysis 03:5) and timeline_entry.basis (04:432) already name.
-- Matt 2026-11-24 23:48: "so Define it. We have the schema." Shape copies 03's sms_backup_sms and message; no new conventions.
-- No hashes, seals or immutability (Matt 23:48: hashing waits for the evidence side): the raw key is the native attributes.
-- Source fields: SyncTech page docs/references/files/sms-backup-restore/synctech-xml-fields.md:92-107;
--   SBV parser modules/Probata/probata/modules/forks/sbv/internal/parser.go:226-239 (CallEntry, plus every attribute kept at :237).
-- Schema only. Runtime roles, data copies, and package execution are separate.
-- Byline: Claude Code · Opus 5.5 · 2026-11-24.

USE NS analysis DB main;

BEGIN TRANSACTION;

DEFINE TABLE OVERWRITE sms_backup_call TYPE NORMAL SCHEMAFULL COMMENT 'One distinct <call> record of one device; every attribute verbatim; id = [device, match_key]' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE call TYPE NORMAL SCHEMAFULL COMMENT 'One call per device side; id = [device, match_key]; written by the normalization step from raw + identity + holder; rebuildable' PERMISSIONS NONE;

-- raw: same pins as sms_backup_sms (03:105-112, 206-213)
DEFINE FIELD OVERWRITE device       ON sms_backup_call TYPE record<device>;
DEFINE FIELD OVERWRITE package_id   ON sms_backup_call TYPE none | string;
DEFINE FIELD OVERWRITE generation   ON sms_backup_call TYPE string;
DEFINE FIELD OVERWRITE kept_in ON sms_backup_call TYPE array<object> DEFAULT [];
DEFINE FIELD OVERWRITE kept_in.*.file           ON sms_backup_call TYPE record<source_file>;
DEFINE FIELD OVERWRITE kept_in.*.positions      ON sms_backup_call TYPE array<string>;
DEFINE FIELD OVERWRITE kept_in.*.generation     ON sms_backup_call TYPE string COMMENT 'SBV generation_id the copy came from';
DEFINE FIELD OVERWRITE kept_in.*.generation_key ON sms_backup_call TYPE string COMMENT 'propria/platform context_record.generation_key (plain value: no cross-db link)';
DEFINE FIELD OVERWRITE kept_in.*.package_id     ON sms_backup_call TYPE string;
DEFINE FIELD OVERWRITE kept_in.*.b2_version_id  ON sms_backup_call TYPE none | string;
DEFINE FIELD OVERWRITE kept_in.*.occurrences    ON sms_backup_call TYPE array<object> DEFAULT [];
DEFINE FIELD OVERWRITE kept_in.*.occurrences.*.source_pos        ON sms_backup_call TYPE string;
DEFINE FIELD OVERWRITE kept_in.*.occurrences.*.context_ordinal   ON sms_backup_call TYPE int;
DEFINE FIELD OVERWRITE kept_in.*.occurrences.*.context_record_id ON sms_backup_call TYPE string;
DEFINE FIELD OVERWRITE multiplicity ON sms_backup_call TYPE int DEFAULT 1;
-- verbatim attributes: exactly the <call> attributes SyncTech's page names, in its order, each under its own name
DEFINE FIELD OVERWRITE number                      ON sms_backup_call TYPE none | string;
DEFINE FIELD OVERWRITE duration                    ON sms_backup_call TYPE none | string COMMENT 'Seconds, as written';
DEFINE FIELD OVERWRITE date                        ON sms_backup_call TYPE none | string COMMENT 'Java date, milliseconds, as written';
DEFINE FIELD OVERWRITE type                        ON sms_backup_call TYPE none | string COMMENT '1 incoming, 2 outgoing, 3 missed; other Android values as stored';
DEFINE FIELD OVERWRITE presentation                ON sms_backup_call TYPE none | string COMMENT '1 allowed, 2 restricted, 3 unknown, 4 payphone';
DEFINE FIELD OVERWRITE subscription_id             ON sms_backup_call TYPE none | string;
DEFINE FIELD OVERWRITE subscription_component_name ON sms_backup_call TYPE none | string;
DEFINE FIELD OVERWRITE post_dial_digits            ON sms_backup_call TYPE none | string;
DEFINE FIELD OVERWRITE readable_date               ON sms_backup_call TYPE none | string;
DEFINE FIELD OVERWRITE contact_name                ON sms_backup_call TYPE none | string;
DEFINE FIELD OVERWRITE extra ON sms_backup_call TYPE object FLEXIBLE DEFAULT {}
  COMMENT 'Every attribute the page does not name (a newer app version, a phone-specific column), verbatim under its own name (capture guarantee)';
DEFINE FIELD OVERWRITE match_key ON sms_backup_call TYPE none | array
  COMMENT '[\'call\', number as written, type as written, date as written]; one call per side; native attributes, no hash';
DEFINE FIELD OVERWRITE call ON sms_backup_call TYPE none | record<call> REFERENCE ON DELETE REJECT;
DEFINE INDEX OVERWRITE sms_backup_call_call      ON sms_backup_call FIELDS call;
DEFINE INDEX OVERWRITE sms_backup_call_kept_file ON sms_backup_call FIELDS kept_in.*.file;
DEFINE INDEX OVERWRITE sms_backup_call_match     ON sms_backup_call FIELDS device, match_key;

-- normalized: the same fields message carries (03:73-102), less thread, body and attachments, which a call has none of
-- identifiers
DEFINE FIELD OVERWRITE device          ON call TYPE record<device>;
DEFINE FIELD OVERWRITE platform        ON call TYPE string;
DEFINE FIELD OVERWRITE projection_run  ON call TYPE none | string;
-- times
DEFINE FIELD OVERWRITE occurred_at     ON call TYPE none | datetime COMMENT 'from `date` (Java ms)';
DEFINE FIELD OVERWRITE occurred_native ON call TYPE none | string   COMMENT '`date` verbatim';
DEFINE FIELD OVERWRITE tz_offset_min   ON call TYPE none | int;
DEFINE FIELD OVERWRITE tz_source       ON call TYPE none | string;
DEFINE FIELD OVERWRITE discovered_at   ON call TYPE none | datetime;
DEFINE FIELD OVERWRITE duration_s      ON call TYPE none | int COMMENT 'from `duration`';
-- parties
DEFINE FIELD OVERWRITE holder      ON call TYPE none | record<person>;
DEFINE FIELD OVERWRITE direction   ON call TYPE 'sent' | 'received' COMMENT 'Same values as message: sent = placed from this device';
DEFINE FIELD OVERWRITE outcome     ON call TYPE 'incoming' | 'outgoing' | 'missed' | 'other' COMMENT 'from `type`; the raw row keeps the value as stored';
DEFINE FIELD OVERWRITE sender      ON call TYPE none | record<identifier> COMMENT 'The caller; NONE only when presentation hides the number';
DEFINE FIELD OVERWRITE recipients  ON call TYPE array<record<identifier>> DEFAULT [];
DEFINE FIELD OVERWRITE counterpart ON call TYPE none | record<identifier> COMMENT 'The other party';
DEFINE FIELD OVERWRITE copies      ON call TYPE int DEFAULT 1;
DEFINE INDEX OVERWRITE call_device_time      ON call FIELDS device, occurred_at;
DEFINE INDEX OVERWRITE call_counterpart_time ON call FIELDS counterpart, occurred_at;
DEFINE INDEX OVERWRITE call_sender_time      ON call FIELDS sender, occurred_at;
DEFINE INDEX OVERWRITE call_discovered       ON call FIELDS discovered_at;
DEFINE FIELD OVERWRITE call_records ON call COMPUTED <~(sms_backup_call FIELD call);   -- link back to raw rows, as message.sms_records (03:232)

COMMIT TRANSACTION;
