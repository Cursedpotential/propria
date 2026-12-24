DEFINE TABLE OVERWRITE imessage_raw TYPE ANY SCHEMALESS COMMENT 'Native iMessage raw records for the sms Cell; run is the first source run and runs lists all contributing runs' PERMISSIONS NONE;
DEFINE INDEX OVERWRITE imessage_raw_body_fts ON imessage_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75);
DEFINE INDEX OVERWRITE imessage_raw_runs ON imessage_raw FIELDS runs.*;
DEFINE INDEX OVERWRITE imessage_raw_thread ON imessage_raw FIELDS thread_key;
