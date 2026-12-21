DEFINE TABLE OVERWRITE textnow_raw TYPE ANY SCHEMALESS COMMENT 'Native TextNow raw records; run is the first source run and runs lists all contributing runs' PERMISSIONS NONE;
DEFINE INDEX OVERWRITE textnow_raw_runs ON textnow_raw FIELDS runs.*;
DEFINE INDEX OVERWRITE textnow_raw_thread ON textnow_raw FIELDS thread_key;
