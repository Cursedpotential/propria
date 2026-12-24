DEFINE TABLE OVERWRITE google_voice_raw TYPE ANY SCHEMALESS COMMENT 'Native Google Voice raw records for the sms Cell; run is the first source run and runs lists all contributing runs' PERMISSIONS NONE;
DEFINE INDEX OVERWRITE google_voice_raw_body_fts ON google_voice_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75);
DEFINE INDEX OVERWRITE google_voice_raw_runs ON google_voice_raw FIELDS runs.*;
DEFINE INDEX OVERWRITE google_voice_raw_thread ON google_voice_raw FIELDS thread_key;
