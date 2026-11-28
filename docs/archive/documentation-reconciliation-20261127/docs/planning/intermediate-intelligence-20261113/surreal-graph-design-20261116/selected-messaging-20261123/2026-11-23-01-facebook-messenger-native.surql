-- Candidate for the consolidated Analysis review. Target analysis/main.
-- The owner-selected thread and verified Intake generation are prerequisites of the writer.
-- One native occurrence per [generation_key, context_ordinal]. Identical source
-- text can occur twice and must not collapse because a candidate match key agrees.

BEGIN TRANSACTION;

DEFINE TABLE facebook_messenger_json TYPE NORMAL SCHEMAFULL PERMISSIONS NONE
  COMMENT 'One native Messenger JSON record from an owner-selected conversation';
DEFINE TABLE facebook_messenger_html TYPE NORMAL SCHEMAFULL PERMISSIONS NONE
  COMMENT 'One native Messenger HTML record from an owner-selected conversation';

DEFINE FIELD OVERWRITE is_group ON thread TYPE none | bool
  COMMENT 'Unknown when the selected source does not establish the full participant roster';

DEFINE FIELD facebook_messenger_json_envelope ON source_file TYPE none | object FLEXIBLE
  COMMENT 'Complete original JSON thread envelope apart from its separately retained messages array';
DEFINE FIELD facebook_messenger_html_envelope ON source_file TYPE none | object FLEXIBLE
  COMMENT 'Source-level HTML metadata including any written time offset and original thread labels';

DEFINE FIELD source_file ON facebook_messenger_json TYPE record<source_file> REFERENCE ON DELETE REJECT;
DEFINE FIELD thread ON facebook_messenger_json TYPE record<thread> REFERENCE ON DELETE REJECT;
DEFINE FIELD package_id ON facebook_messenger_json TYPE string;
DEFINE FIELD occurrence_id ON facebook_messenger_json TYPE string;
DEFINE FIELD version_id ON facebook_messenger_json TYPE string;
DEFINE FIELD generation ON facebook_messenger_json TYPE string;
DEFINE FIELD generation_key ON facebook_messenger_json TYPE string;
DEFINE FIELD context_ordinal ON facebook_messenger_json TYPE int;
DEFINE FIELD context_record_id ON facebook_messenger_json TYPE string;
DEFINE FIELD source_pos ON facebook_messenger_json TYPE string;
DEFINE FIELD source_ref ON facebook_messenger_json TYPE string;
DEFINE FIELD b2_version_id ON facebook_messenger_json TYPE string;
DEFINE FIELD byte_start ON facebook_messenger_json TYPE int ASSERT $value >= 0;
DEFINE FIELD byte_end ON facebook_messenger_json TYPE int ASSERT $value > $this.byte_start;
DEFINE FIELD record_kind ON facebook_messenger_json TYPE string;
DEFINE FIELD record_status ON facebook_messenger_json TYPE 'parsed' | 'rejected';
DEFINE FIELD source_raw_base64 ON facebook_messenger_json TYPE string COMMENT 'Exact original record bytes as base64, including explicit JSON nulls and original HTML encoding';
DEFINE FIELD record_sha256 ON facebook_messenger_json TYPE string
  COMMENT 'SHA-256 of the exact original record bytes, distinct from identity and candidate matching';
DEFINE FIELD source_row ON facebook_messenger_json TYPE none | object FLEXIBLE
  COMMENT 'Queryable JSON projection when an object is available. Exact bytes are retained separately';
DEFINE FIELD message ON facebook_messenger_json TYPE none | record<message> REFERENCE ON DELETE REJECT;
DEFINE INDEX facebook_messenger_json_thread ON facebook_messenger_json FIELDS thread;
DEFINE INDEX facebook_messenger_json_message ON facebook_messenger_json FIELDS message;
DEFINE INDEX facebook_messenger_json_generation ON facebook_messenger_json FIELDS generation_key, context_ordinal UNIQUE;

DEFINE FIELD source_file ON facebook_messenger_html TYPE record<source_file> REFERENCE ON DELETE REJECT;
DEFINE FIELD thread ON facebook_messenger_html TYPE record<thread> REFERENCE ON DELETE REJECT;
DEFINE FIELD package_id ON facebook_messenger_html TYPE string;
DEFINE FIELD occurrence_id ON facebook_messenger_html TYPE string;
DEFINE FIELD version_id ON facebook_messenger_html TYPE string;
DEFINE FIELD generation ON facebook_messenger_html TYPE string;
DEFINE FIELD generation_key ON facebook_messenger_html TYPE string;
DEFINE FIELD context_ordinal ON facebook_messenger_html TYPE int;
DEFINE FIELD context_record_id ON facebook_messenger_html TYPE string;
DEFINE FIELD source_pos ON facebook_messenger_html TYPE string;
DEFINE FIELD source_ref ON facebook_messenger_html TYPE string;
DEFINE FIELD b2_version_id ON facebook_messenger_html TYPE string;
DEFINE FIELD byte_start ON facebook_messenger_html TYPE int ASSERT $value >= 0;
DEFINE FIELD byte_end ON facebook_messenger_html TYPE int ASSERT $value > $this.byte_start;
DEFINE FIELD record_kind ON facebook_messenger_html TYPE string;
DEFINE FIELD record_status ON facebook_messenger_html TYPE 'parsed' | 'rejected';
DEFINE FIELD source_raw_base64 ON facebook_messenger_html TYPE string COMMENT 'Exact original record bytes as base64, including explicit JSON nulls and original HTML encoding';
DEFINE FIELD record_sha256 ON facebook_messenger_html TYPE string
  COMMENT 'SHA-256 of the exact original record bytes, distinct from identity and candidate matching';
DEFINE FIELD source_block ON facebook_messenger_html TYPE none | string
  COMMENT 'Original HTML record slice decoded as source text, with exact bytes pinned by source position and SHA-256';
DEFINE FIELD message ON facebook_messenger_html TYPE none | record<message> REFERENCE ON DELETE REJECT;
DEFINE INDEX facebook_messenger_html_thread ON facebook_messenger_html FIELDS thread;
DEFINE INDEX facebook_messenger_html_message ON facebook_messenger_html FIELDS message;
DEFINE INDEX facebook_messenger_html_generation ON facebook_messenger_html FIELDS generation_key, context_ordinal UNIQUE;

DEFINE FIELD facebook_messenger_json_records ON message COMPUTED <~(facebook_messenger_json FIELD message);
DEFINE FIELD facebook_messenger_html_records ON message COMPUTED <~(facebook_messenger_html FIELD message);

COMMIT TRANSACTION;
