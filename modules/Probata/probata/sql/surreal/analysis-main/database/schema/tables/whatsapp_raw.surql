DEFINE TABLE OVERWRITE whatsapp_raw TYPE ANY SCHEMALESS COMMENT 'Native raw WhatsApp export records (every field preserved verbatim); run is the first source run and runs lists all contributing runs' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE run ON whatsapp_raw TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs ON whatsapp_raw TYPE array<string> DEFAULT [] PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs.* ON whatsapp_raw TYPE string PERMISSIONS FULL;
