DEFINE TABLE OVERWRITE katrina_sms_raw TYPE ANY SCHEMALESS COMMENT 'Raw SMS and MMS from Katrina-held backups. Same row shape and dedupe as sms_raw. run is the first import and runs lists every import containing the row.' PERMISSIONS NONE;
DEFINE INDEX OVERWRITE katrina_sms_raw_body_fts ON katrina_sms_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75);
DEFINE INDEX OVERWRITE katrina_sms_raw_parts_fts ON katrina_sms_raw FIELDS parts.text FULLTEXT ANALYZER case_text BM25(1.2,0.75);
DEFINE INDEX OVERWRITE katrina_sms_raw_runs ON katrina_sms_raw FIELDS runs.*;
DEFINE INDEX OVERWRITE katrina_sms_raw_thread ON katrina_sms_raw FIELDS thread_key;
