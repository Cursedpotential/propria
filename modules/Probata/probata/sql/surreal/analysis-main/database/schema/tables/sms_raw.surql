DEFINE TABLE OVERWRITE sms_raw TYPE ANY SCHEMALESS COMMENT 'The one raw table for SMS and MMS exports (Matt 2026-12-03 12:44): one row per message, its XML attributes as written; id is made from the other party number, the original timestamp and the direction (Matt 14:43). An MMS the phone stored as several elements is one row with all their parts (Matt 15:07); each part names its element in record_id and record_hash. run is the export that first brought the row; runs lists every export that contained it' PERMISSIONS NONE;
DEFINE INDEX OVERWRITE sms_raw_body_fts ON sms_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75);
DEFINE INDEX OVERWRITE sms_raw_parts_fts ON sms_raw FIELDS parts.text FULLTEXT ANALYZER case_text BM25(1.2,0.75);
DEFINE INDEX OVERWRITE sms_raw_runs ON sms_raw FIELDS runs.*;
DEFINE INDEX OVERWRITE sms_raw_thread ON sms_raw FIELDS thread_key;
