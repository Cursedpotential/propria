DEFINE TABLE OVERWRITE snapchat_raw TYPE ANY SCHEMALESS COMMENT 'Native raw Snapchat export and screenshot-derived records (every field preserved verbatim); run is the first source run and runs lists all contributing runs' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE run ON snapchat_raw TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs ON snapchat_raw TYPE array<string> DEFAULT [] PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs.* ON snapchat_raw TYPE string PERMISSIONS FULL;
