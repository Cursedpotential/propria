DEFINE TABLE OVERWRITE sms_raw TYPE ANY SCHEMALESS COMMENT 'The one raw table for SMS and MMS exports (Matt 2026-12-03 12:44): one row per XML element, its attributes as written, id = the element hash. run is the export that first brought the row; runs lists every export that contained it' PERMISSIONS NONE;
DEFINE INDEX OVERWRITE sms_raw_runs ON sms_raw FIELDS runs.*;
DEFINE INDEX OVERWRITE sms_raw_thread ON sms_raw FIELDS thread_key;
