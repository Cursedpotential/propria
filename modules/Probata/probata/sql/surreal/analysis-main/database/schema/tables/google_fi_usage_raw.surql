DEFINE TABLE OVERWRITE google_fi_usage_raw TYPE ANY SCHEMALESS COMMENT 'Original Google Fi call/text/RCS carrier usage events; no original message body, never normalized as message' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE run ON google_fi_usage_raw TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs ON google_fi_usage_raw TYPE array<string> DEFAULT [] PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs.* ON google_fi_usage_raw TYPE string PERMISSIONS FULL;
DEFINE INDEX OVERWRITE google_fi_usage_source ON google_fi_usage_raw FIELDS source_sha256;
DEFINE INDEX OVERWRITE google_fi_usage_date ON google_fi_usage_raw FIELDS date_sort;
