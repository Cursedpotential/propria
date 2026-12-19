DEFINE TABLE OVERWRITE email_raw TYPE ANY SCHEMALESS COMMENT 'Native raw email records (Gmail/MBOX/EML headers and bodies preserved verbatim); run is the first source run and runs lists all contributing runs' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE run ON email_raw TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs ON email_raw TYPE array<string> DEFAULT [] PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs.* ON email_raw TYPE string PERMISSIONS FULL;
