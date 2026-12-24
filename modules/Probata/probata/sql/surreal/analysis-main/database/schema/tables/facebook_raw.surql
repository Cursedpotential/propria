DEFINE TABLE OVERWRITE facebook_raw TYPE ANY SCHEMALESS COMMENT 'Native raw Facebook Messenger export records (every field preserved verbatim); run is the first source run and runs lists all contributing runs' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE run ON facebook_raw TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs ON facebook_raw TYPE array<string> DEFAULT [] PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs.* ON facebook_raw TYPE string PERMISSIONS FULL;
DEFINE INDEX OVERWRITE facebook_raw_body_fts ON facebook_raw FIELDS body FULLTEXT ANALYZER case_text BM25(1.2,0.75);
