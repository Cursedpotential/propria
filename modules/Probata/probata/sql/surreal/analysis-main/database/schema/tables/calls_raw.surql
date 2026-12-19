DEFINE TABLE OVERWRITE calls_raw TYPE ANY SCHEMALESS COMMENT 'Native raw call-log records (every attribute preserved verbatim); run is the first source run and runs lists all contributing runs' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE run ON calls_raw TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs ON calls_raw TYPE array<string> DEFAULT [] PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs.* ON calls_raw TYPE string PERMISSIONS FULL;
