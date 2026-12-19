DEFINE TABLE OVERWRITE google_photos_comment_raw TYPE ANY SCHEMALESS COMMENT 'Raw Google Photos comments and conversations extracted from Takeout JSON sidecars and OCR screenshots (front-and-center comms normalized into message); run is the first source run and runs lists all contributing runs' PERMISSIONS NONE;
DEFINE FIELD OVERWRITE run ON google_photos_comment_raw TYPE string PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs ON google_photos_comment_raw TYPE array<string> DEFAULT [] PERMISSIONS FULL;
DEFINE FIELD OVERWRITE runs.* ON google_photos_comment_raw TYPE string PERMISSIONS FULL;
