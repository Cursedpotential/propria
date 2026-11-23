-- Phase 4 review draft. Separate exact-statement approval is required before live use.
-- Source: 05 §1.3; 07 B1–B3. Written message table is the proposed option B.
-- Schema only. Runtime roles, data copies, and package execution are separate.

USE NS analysis DB main;

BEGIN TRANSACTION;

DEFINE TABLE OVERWRITE source_file TYPE NORMAL SCHEMAFULL COMMENT 'One original file adopted into a container; id = the catalog\'s initial file hash (D13); geo export linked, not id-equal' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE thread TYPE NORMAL SCHEMAFULL COMMENT 'One chosen conversation thread on one device; id = [device, platform, native_thread_id]' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE message TYPE NORMAL SCHEMAFULL COMMENT 'One message per side; id = [device, match_key]; written by the normalization step from raw + identity + holder; rebuildable' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE sms_backup_sms TYPE NORMAL SCHEMAFULL COMMENT 'One distinct <sms> record of one device in a chosen thread; every attribute verbatim; id = [device, record_sha256]' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE sms_backup_mms TYPE NORMAL SCHEMAFULL COMMENT 'One distinct <mms> record; id = [device, record_sha256]' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE source_provenance TYPE NORMAL SCHEMAFULL COMMENT 'Matt 19:38 provenance table; id = [subject, aspect, rev]; ordinary data' PERMISSIONS NONE;
DEFINE TABLE OVERWRITE same_message TYPE RELATION IN message OUT message ENFORCED SCHEMAFULL COMMENT 'Same communication from the other side or another form; in = lower id; Matt decides' PERMISSIONS NONE;

DEFINE FIELD OVERWRITE initial_hash_algo ON source_file TYPE 'sha1' | 'sha256' COMMENT 'Which hash the id is (A26)';
DEFINE FIELD OVERWRITE container_id   ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE package_id     ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE catalog_key    ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE b2_bucket      ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE b2_key         ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE b2_version_id  ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE file_name      ON source_file TYPE string;
DEFINE FIELD OVERWRITE format         ON source_file TYPE string;          -- [SEEN LIVE: geo2 export.format]
DEFINE FIELD OVERWRITE mime           ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE size_bytes     ON source_file TYPE int;
DEFINE FIELD OVERWRITE fs_created_at  ON source_file TYPE none | datetime;
DEFINE FIELD OVERWRITE fs_modified_at ON source_file TYPE none | datetime;
DEFINE FIELD OVERWRITE fs_accessed_at ON source_file TYPE none | datetime;
DEFINE FIELD OVERWRITE embedded       ON source_file TYPE object FLEXIBLE DEFAULT {};   -- [SEEN LIVE: geo2 visited.raw object FLEXIBLE]
DEFINE FIELD OVERWRITE embedded_extra ON source_file TYPE object FLEXIBLE DEFAULT {};
-- SMS Backup & Restore XML file level. [Claude] home and names; values verbatim
DEFINE FIELD OVERWRITE xml_root_element ON source_file TYPE none | string COMMENT 'smses or calls';
DEFINE FIELD OVERWRITE xml_root       ON source_file TYPE none | object FLEXIBLE
  COMMENT 'Every root-element attribute verbatim under its own name';   -- [SEEN LIVE: geo2 visited.derived none | object FLEXIBLE]
   -- declared sub-fields under a `none | object FLEXIBLE` parent: [UNTESTED: U10]
DEFINE FIELD OVERWRITE xml_root.count       ON source_file TYPE none | string COMMENT 'Records the file declares; reconciled on every ingest';
DEFINE FIELD OVERWRITE xml_root.backup_set  ON source_file TYPE none | string COMMENT 'Shared by every file of one backup run';
DEFINE FIELD OVERWRITE xml_root.backup_date ON source_file TYPE none | string COMMENT 'Java date, milliseconds';
DEFINE FIELD OVERWRITE xml_root.type        ON source_file TYPE none | string COMMENT 'archive, on Archive backups only';
DEFINE FIELD OVERWRITE xml_prolog ON source_file TYPE none | object FLEXIBLE COMMENT 'The leading XML comment (app version, creation time) and the xml-stylesheet line, verbatim';   -- sub-fields [UNTESTED: U10]
DEFINE FIELD OVERWRITE xml_prolog.comment    ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE xml_prolog.stylesheet ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE parent_file    ON source_file TYPE none | record<source_file> REFERENCE ON DELETE REJECT;   -- [SEEN LIVE: geo2 track_point.track none | record<track> … REFERENCE ON DELETE REJECT]
DEFINE FIELD OVERWRITE parent_relation ON source_file TYPE none | 'mms_part' | 'sidecar' | 'archive_member';
DEFINE FIELD OVERWRITE geo_export     ON source_file TYPE none | record COMMENT 'export:<sha256> after the geo move (then narrow to record<export>)';
DEFINE FIELD OVERWRITE device         ON source_file TYPE none | record<device>;   -- device.third_party_device is the one party flag
DEFINE FIELD OVERWRITE holder         ON source_file TYPE none | record<person> COMMENT 'Whose device or account the file came from, by name (decided at P1; aspect device_holder)';   -- [SEEN LIVE: geo2 export.person none | record<person>]
DEFINE FIELD OVERWRITE platform       ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE account        ON source_file TYPE none | record<identifier>;
DEFINE FIELD OVERWRITE device_timezone ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE tz_source      ON source_file TYPE none | string;
DEFINE FIELD OVERWRITE acquired_at    ON source_file TYPE none | datetime;
DEFINE FIELD OVERWRITE acquisition_method ON source_file TYPE none | string COMMENT 'How Matt got it; needed for every flagged (third_party_device) source';
DEFINE FIELD OVERWRITE discovered_at  ON source_file TYPE none | datetime;
DEFINE FIELD OVERWRITE superseded_by  ON source_file TYPE none | record<source_file> REFERENCE ON DELETE REJECT;
DEFINE INDEX OVERWRITE source_file_geo_export ON source_file FIELDS geo_export;

DEFINE FIELD OVERWRITE device       ON thread TYPE record<device>;
DEFINE FIELD OVERWRITE platform     ON thread TYPE string;
DEFINE FIELD OVERWRITE counterparts ON thread TYPE array<record<identifier>> DEFAULT [];
DEFINE FIELD OVERWRITE is_group     ON thread TYPE bool;
DEFINE FIELD OVERWRITE selection    ON thread TYPE record<review_decision>;
DEFINE INDEX OVERWRITE thread_counterparts ON thread FIELDS counterparts.*;    -- A5/C4 [DOCUMENTED: define/indexes]
DEFINE FIELD OVERWRITE conversation_key  ON thread TYPE string COMMENT '= native_thread_id in the id [device, \'sms\', conversation_key]';
DEFINE FIELD OVERWRITE participants_raw  ON thread TYPE array<string> DEFAULT [] COMMENT 'Addresses as SyncTech wrote them, for display';
DEFINE FIELD OVERWRITE selected          ON thread TYPE bool DEFAULT false COMMENT 'Written together with selection; true when the latest decision is select';
DEFINE FIELD OVERWRITE counterpart_label ON thread TYPE none | string COMMENT 'fn::sbr_label(counterparts)';
DEFINE INDEX OVERWRITE thread_selected ON thread FIELDS selected;

-- identifiers
DEFINE FIELD OVERWRITE device          ON message TYPE record<device>;
DEFINE FIELD OVERWRITE thread          ON message TYPE record<thread> REFERENCE ON DELETE REJECT;
DEFINE FIELD OVERWRITE platform        ON message TYPE string;
DEFINE FIELD OVERWRITE kind            ON message TYPE 'sms' | 'mms' | 'chat' | 'email' | 'other';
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
DEFINE INDEX OVERWRITE message_device_time      ON message FIELDS device, occurred_at;   -- composite [SEEN LIVE: geo2 visited_start (in, start)]
DEFINE INDEX OVERWRITE message_thread_time      ON message FIELDS thread, occurred_at;
DEFINE INDEX OVERWRITE message_counterpart_time ON message FIELDS counterpart, occurred_at;
DEFINE INDEX OVERWRITE message_sender_time      ON message FIELDS sender, occurred_at;
DEFINE INDEX OVERWRITE message_discovered       ON message FIELDS discovered_at;
DEFINE INDEX OVERWRITE message_body ON message FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75);   -- [SEEN LIVE: platform turn_content]

DEFINE FIELD OVERWRITE device        ON sms_backup_sms TYPE record<device>;
DEFINE FIELD OVERWRITE record_sha256 ON sms_backup_sms TYPE string;      -- Matt 2026-11-16 02:11 "fucking hash them": confirms identical records across cumulative backups
DEFINE FIELD OVERWRITE package_id    ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE generation    ON sms_backup_sms TYPE string;
DEFINE FIELD OVERWRITE kept_in ON sms_backup_sms TYPE array<object> DEFAULT [];                 -- C1 [SEEN LIVE: platform package.members + members.*]
DEFINE FIELD OVERWRITE kept_in.*.file      ON sms_backup_sms TYPE record<source_file>;       -- nested link: no REFERENCE (refused on nested fields) [DOCUMENTED: record-references]
DEFINE FIELD OVERWRITE kept_in.*.positions ON sms_backup_sms TYPE array<string>;
DEFINE FIELD OVERWRITE multiplicity ON sms_backup_sms TYPE int DEFAULT 1;
-- verbatim attributes: exactly the <sms> attributes SyncTech's field page names
--   (docs/references/files/sms-backup-restore/synctech-xml-fields.md "SMS messages"), in its order, each verbatim under its own name.
--   `read` back-quoted, not renamed, because it is the attribute's own name (C7)
DEFINE FIELD OVERWRITE protocol       ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE address        ON sms_backup_sms TYPE none | string;     -- [SEEN LIVE: geo2 lived_at.address as a field name]
DEFINE FIELD OVERWRITE date           ON sms_backup_sms TYPE none | string;     -- `date` seen unquoted live (C7)
DEFINE FIELD OVERWRITE date_sent      ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE type           ON sms_backup_sms TYPE none | string;     -- `type` seen unquoted live (C7)
DEFINE FIELD OVERWRITE subject        ON sms_backup_sms TYPE none | string;     -- [SEEN LIVE: geo2 export.subject]
DEFINE FIELD OVERWRITE body           ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE toa            ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE sc_toa         ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE service_center ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE `read`         ON sms_backup_sms TYPE none | string;     -- [UNTESTED: back-quoted `read`; read INFO FOR TABLE after define]
DEFINE FIELD OVERWRITE status         ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE locked         ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE sub_id         ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE readable_date  ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE contact_name   ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE s_chat         ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE extra          ON sms_backup_sms TYPE object FLEXIBLE DEFAULT {}
  COMMENT 'Every attribute the page does not name (a newer app version, a phone-specific column), verbatim under its own name (capture guarantee)';
DEFINE FIELD OVERWRITE message ON sms_backup_sms TYPE none | record<message> REFERENCE ON DELETE REJECT;   -- [SEEN LIVE: geo2 track_point.track]
DEFINE INDEX OVERWRITE sms_backup_sms_message   ON sms_backup_sms FIELDS message;
DEFINE INDEX OVERWRITE sms_backup_sms_kept_file ON sms_backup_sms FIELDS kept_in.*.file;   -- A5/C1 [DOCUMENTED: define/indexes "Indexing an array field"]

DEFINE FIELD OVERWRITE device        ON sms_backup_mms TYPE record<device>;
DEFINE FIELD OVERWRITE record_sha256 ON sms_backup_mms TYPE string;      -- Matt 2026-11-16 02:11 "fucking hash them": confirms identical records across cumulative backups
DEFINE FIELD OVERWRITE package_id    ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE generation    ON sms_backup_mms TYPE string;
DEFINE FIELD OVERWRITE kept_in ON sms_backup_mms TYPE array<object> DEFAULT [];                 -- C1 [SEEN LIVE: platform package.members + members.*]
DEFINE FIELD OVERWRITE kept_in.*.file      ON sms_backup_mms TYPE record<source_file>;       -- nested link: no REFERENCE (refused on nested fields) [DOCUMENTED: record-references]
DEFINE FIELD OVERWRITE kept_in.*.positions ON sms_backup_mms TYPE array<string>;
DEFINE FIELD OVERWRITE multiplicity ON sms_backup_mms TYPE int DEFAULT 1;
DEFINE FIELD OVERWRITE address ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE date ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE date_sent ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE msg_box ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE m_type ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE `read` ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE status ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE locked ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE sub_id ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE ct_t ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE text_only ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE m_size ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE m_id ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE tr_id ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE restricted ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE readable_date ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE contact_name ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE extra          ON sms_backup_mms TYPE object FLEXIBLE DEFAULT {}
  COMMENT 'Every attribute the page does not name (a newer app version, a phone-specific column), verbatim under its own name (capture guarantee)';
DEFINE FIELD OVERWRITE message ON sms_backup_mms TYPE none | record<message> REFERENCE ON DELETE REJECT;   -- [SEEN LIVE: geo2 track_point.track]
DEFINE INDEX OVERWRITE sms_backup_mms_message   ON sms_backup_mms FIELDS message;
DEFINE INDEX OVERWRITE sms_backup_mms_kept_file ON sms_backup_mms FIELDS kept_in.*.file;   -- A5/C1 [DOCUMENTED: define/indexes "Indexing an array field"]
DEFINE FIELD OVERWRITE parts ON sms_backup_mms TYPE array<object> FLEXIBLE DEFAULT [];          -- C1: the part's "Other columns" (name, chset, cid …) stay in the part, under their own names [DOCUMENTED: define/field FLEXIBLE]
DEFINE FIELD OVERWRITE parts.*.seq   ON sms_backup_mms TYPE none | string;     -- the <part> attributes the page names: seq, ct, cl, text, data
DEFINE FIELD OVERWRITE parts.*.ct    ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE parts.*.cl    ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE parts.*.text  ON sms_backup_mms TYPE none | string;     -- the message text, for text/plain parts; kept as `text`, the attribute's own name [UNTESTED: U2]
   -- `data` (base64): decoded in processing to attachments/<name> beside the XML (E1-ENGINE-DESIGN §2i); the bytes are kept as that file,
   --   not repeated here as a string. [Claude] For the completeness check, `data` counts as captured when `file` and `relative_path` are set
DEFINE FIELD OVERWRITE parts.*.file          ON sms_backup_mms TYPE none | record<source_file>;   -- the decoded attachment; its id is its own initial hash (sha256, D11)
DEFINE FIELD OVERWRITE parts.*.relative_path ON sms_backup_mms TYPE none | string;               -- 'attachments/<name>', relative to the XML's folder (E1 §2i)
DEFINE FIELD OVERWRITE addrs ON sms_backup_mms TYPE array<object> FLEXIBLE DEFAULT [];
DEFINE FIELD OVERWRITE addrs.*.address ON sms_backup_mms TYPE none | string;   -- the <addr> attributes the page names: address, type, charset
DEFINE FIELD OVERWRITE addrs.*.type    ON sms_backup_mms TYPE none | string;   -- 137 from, 151 to, 130 cc, 129 bcc (page)
DEFINE FIELD OVERWRITE addrs.*.charset ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE attachment_files ON sms_backup_mms TYPE array<record<source_file>>
  VALUE parts.*.file.filter(|$f| $f != NONE) ?? [] REFERENCE ON DELETE REJECT;   -- [DOCUMENTED: define/field caption_objects VALUE … REFERENCE]; filter [UNTESTED: closure inside VALUE on 4.0.1]

DEFINE FIELD OVERWRITE subject ON source_provenance TYPE record;              -- [SEEN LIVE: geo2 review_flag.about]
DEFINE FIELD OVERWRITE aspect  ON source_provenance TYPE 'device' | 'device_holder' | 'third_party_device' | 'discovered_at' | 'device_timezone' | 'platform'
  | 'account' | 'acquired_at' | 'acquisition_method' | 'thread_counterparts' | 'message_sender' | 'message_recipients' | 'message_thread';
DEFINE FIELD OVERWRITE fact ON source_provenance TYPE object FLEXIBLE COMMENT '{ v: <the value> }; renamed from `value`, wrapped because an object in `any` on SCHEMAFULL is unproven (C2, C7)';
DEFINE FIELD OVERWRITE basis       ON source_provenance TYPE string;
DEFINE FIELD OVERWRITE proposed_by ON source_provenance TYPE string;
DEFINE FIELD OVERWRITE state       ON source_provenance TYPE 'proposed' | 'decided';
DEFINE FIELD OVERWRITE decision    ON source_provenance TYPE none | record<review_decision>;   -- [UNTESTED: link type to a table defined later in the same transaction; or define review_decision first]
DEFINE FIELD OVERWRITE recorded_at ON source_provenance TYPE datetime DEFAULT time::now();

DEFINE FIELD OVERWRITE method         ON same_message TYPE string;
DEFINE FIELD OVERWRITE method_version ON same_message TYPE string;
DEFINE FIELD OVERWRITE basis          ON same_message TYPE object FLEXIBLE;
DEFINE FIELD OVERWRITE state          ON same_message TYPE 'proposed' | 'confirmed' | 'rejected' DEFAULT 'proposed';
DEFINE FIELD OVERWRITE decision       ON same_message TYPE none | record<review_decision>;
DEFINE INDEX OVERWRITE same_message_pair ON same_message FIELDS in, out UNIQUE;   -- [SEEN LIVE: geo2 recorded_unique (in, out) UNIQUE]

DEFINE FIELD OVERWRITE conversation_key ON sms_backup_sms TYPE none | string
  COMMENT 'fn::sbr_conversation_key(address, addrs, own lines of the device); the thread is thread:[device, \'sms\', conversation_key]';
DEFINE FIELD OVERWRITE match_key ON sms_backup_sms TYPE none | array
  COMMENT '[kind, address as written, fn::sbr_direction(type), date as written, crypto::sha256(body)]; one message per side (03 §key table; D4b)';
DEFINE FIELD OVERWRITE kept_in.*.generation     ON sms_backup_sms TYPE string COMMENT 'SBV generation_id the copy came from';
DEFINE FIELD OVERWRITE kept_in.*.generation_key ON sms_backup_sms TYPE string COMMENT 'propria/platform context_record.generation_key (plain value: no cross-db link)';
DEFINE FIELD OVERWRITE kept_in.*.package_id ON sms_backup_sms TYPE string;
DEFINE FIELD OVERWRITE kept_in.*.b2_version_id ON sms_backup_sms TYPE none | string;
DEFINE FIELD OVERWRITE kept_in.*.occurrences ON sms_backup_sms TYPE array<object> DEFAULT [];
DEFINE FIELD OVERWRITE kept_in.*.occurrences.*.source_pos ON sms_backup_sms TYPE string;
DEFINE FIELD OVERWRITE kept_in.*.occurrences.*.context_ordinal ON sms_backup_sms TYPE int;
DEFINE FIELD OVERWRITE kept_in.*.occurrences.*.context_record_id ON sms_backup_sms TYPE string;
DEFINE INDEX OVERWRITE sms_backup_sms_conversation ON sms_backup_sms FIELDS device, conversation_key;
DEFINE INDEX OVERWRITE sms_backup_sms_match        ON sms_backup_sms FIELDS device, match_key;

DEFINE FIELD OVERWRITE conversation_key ON sms_backup_mms TYPE none | string
  COMMENT 'fn::sbr_conversation_key(address, addrs, own lines of the device); the thread is thread:[device, \'sms\', conversation_key]';
DEFINE FIELD OVERWRITE match_key ON sms_backup_mms TYPE none | array
  COMMENT '[kind, address as written, fn::sbr_direction(msg_box), date as written, sha256 of joined text/plain parts]; one message per side (03 §key table; D4b)';
DEFINE FIELD OVERWRITE kept_in.*.generation     ON sms_backup_mms TYPE string COMMENT 'SBV generation_id the copy came from';
DEFINE FIELD OVERWRITE kept_in.*.generation_key ON sms_backup_mms TYPE string COMMENT 'propria/platform context_record.generation_key (plain value: no cross-db link)';
DEFINE FIELD OVERWRITE kept_in.*.package_id ON sms_backup_mms TYPE string;
DEFINE FIELD OVERWRITE kept_in.*.b2_version_id ON sms_backup_mms TYPE none | string;
DEFINE FIELD OVERWRITE kept_in.*.occurrences ON sms_backup_mms TYPE array<object> DEFAULT [];
DEFINE FIELD OVERWRITE kept_in.*.occurrences.*.source_pos ON sms_backup_mms TYPE string;
DEFINE FIELD OVERWRITE kept_in.*.occurrences.*.context_ordinal ON sms_backup_mms TYPE int;
DEFINE FIELD OVERWRITE kept_in.*.occurrences.*.context_record_id ON sms_backup_mms TYPE string;
DEFINE INDEX OVERWRITE sms_backup_mms_conversation ON sms_backup_mms FIELDS device, conversation_key;
DEFINE INDEX OVERWRITE sms_backup_mms_match        ON sms_backup_mms FIELDS device, match_key;

DEFINE FIELD OVERWRITE sms_records     ON message COMPUTED <~(sms_backup_sms FIELD message);   -- link back to raw rows → kept_in.*.file.package_id, .generation
DEFINE FIELD OVERWRITE mms_records     ON message COMPUTED <~(sms_backup_mms FIELD message);

COMMIT TRANSACTION;
